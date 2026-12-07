"""Unit tests and an optional real-CLI smoke test with a local inference fixture."""
from contextlib import redirect_stdout
from decimal import Decimal
from http.server import BaseHTTPRequestHandler
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from threading import Thread
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from opencode_container import UnixRelay
import run_opencode as runner


class RunnerTests(unittest.TestCase):
    def test_change_map(self):
        self.assertEqual(runner.changes('{"docs/a.md":"# A"}'), {"docs/a.md": "# A"})
        self.assertEqual(runner.changes("{}"), {})
        for output in ('[]', '```json\n{}\n```', '{"docs/a.md":null}', '{"other/a.md":"x"}',
                       '{"docs/../a.md":"x"}', '{"docs/a.md":"x","docs/a.md":"y"}'):
            with self.subTest(output=output), self.assertRaises(ValueError):
                runner.changes(output)

    def test_identical_prompt_and_evidence(self):
        with tempfile.TemporaryDirectory() as room:
            inputs = Path(room)
            runner.freeze_inputs(inputs, None, ["custom", "none"])
            baseline, custom = [runner.prompt_for(inputs, candidate, "event-driven")
                                .rsplit("\n", 1) for candidate in ("none", "custom")]
            self.assertEqual(baseline[0], custom[0])
            control, treatment = map(json.loads, [baseline[1], custom[1]])
            self.assertEqual(control, {key: value for key, value in treatment.items()
                                       if not key.startswith("candidate/")})
            self.assertNotIn("judging/expected.md", treatment)
            self.assertIn("candidate/skills/product-documentation/SKILL.md", treatment)

    def test_event_usage_and_error_are_recorded(self):
        events = [
            {"type": "step_finish", "part": {"reason": "stop", "cost": 0.02, "tokens": {
                "input": 12, "output": 5, "reasoning": 2, "cache": {"read": 3, "write": 4}}}},
            {"type": "tool_use", "part": {}},
            {"type": "error", "error": {"status": 429}},
            {"type": "benchmark_model_observation", "models": ["p/m"], "variants": ["high"]},
        ]
        text, data = runner.read_events("\n".join(map(json.dumps, events)))
        self.assertEqual(text, "")
        self.assertEqual(data["usage"], {"input_tokens": 12, "output_tokens": 5,
                                       "reasoning_tokens": 2, "cached_input_tokens": 3,
                                       "cache_write_tokens": 4})
        self.assertEqual(data["errors"], [{"status": 429}])
        self.assertEqual(data["tool_calls"], 1)
        self.assertEqual(data["cli_catalog_cost_usd"], 0.02)
        self.assertEqual(data["observed_models"], ["p/m"])
        self.assertEqual(data["observed_variants"], ["high"])

    def test_timeout_removes_only_the_named_container(self):
        args = SimpleNamespace(endpoint="example.com", credential_env=[], timeout=1, image="test")
        with patch.object(subprocess, "run", side_effect=[
            subprocess.TimeoutExpired("docker", 1), subprocess.CompletedProcess("docker", 0)
        ]) as call:
            self.assertEqual(runner.invoke(args, "/socket", [], "opencode", None, None), (None, True))
        command = call.call_args_list[0].args[0]
        self.assertIn("--network", command)
        self.assertEqual(command[command.index("--network") + 1], "none")
        self.assertIn("--read-only", command)
        self.assertEqual(call.call_args_list[1].args[0],
                         ["docker", "rm", "-f", command[command.index("--name") + 1]])

    def test_budget_stops_before_launching_an_unfunded_run(self):
        with tempfile.TemporaryDirectory() as room:
            args = ["run_opencode.py", "--model", "mid", "openai/test", "--candidate", "none",
                    "--upstream", room, "--out", f"{room}/runs", "--image", "test", "--endpoint",
                    "api.openai.com", "--billing-basis", "test", "--max-budget-usd", "0.19",
                    "--reserve-per-run-usd", "0.10", "--repeat", "3"]

            def version(*args):
                args[-2].write(b"opencode v2.4.5\n")
                return 0, False

            with (patch.object(sys, "argv", args), patch.object(runner, "invoke", side_effect=version),
                  patch.object(subprocess, "check_output", return_value="test-image"),
                  patch.object(runner, "run_one", return_value="completed") as run,
                  redirect_stdout(io.StringIO())):
                self.assertEqual(runner.main(), 2)
                self.assertEqual(run.call_count, 1)
            self.assertEqual(runner.dollars("0.10"), Decimal("0.10"))


class CompletionFixture(BaseHTTPRequestHandler):
    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.requests.append(request)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        base = {"id": "chatcmpl-fixture", "object": "chat.completion.chunk", "created": 1,
                "model": "documentation"}
        for chunk in (
            {"choices": [{"index": 0, "delta": {"role": "assistant", "content": "{}"},
                          "finish_reason": None}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
            {"choices": [], "usage": {"prompt_tokens": 300, "completion_tokens": 2, "total_tokens": 302}},
        ):
            self.wfile.write(f"data: {json.dumps(base | chunk)}\n\n".encode())
        self.wfile.write(b"data: [DONE]\n\n")

    def log_message(self, *args):
        pass


@unittest.skipUnless(os.getenv("OPENCODE_TEST_IMAGE"), "requires locally built Docker image")
class OpenCodeSmokeTest(unittest.TestCase):
    def test_real_cli_with_local_fixture(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            inputs = out / "inputs"
            upstream = os.getenv("OPENCODE_TEST_UPSTREAM")
            candidates = list(runner.CANDIDATES) if upstream else ["none"]
            runner.freeze_inputs(inputs, Path(upstream) if upstream else None, candidates)
            relay = out / "relay"
            relay.mkdir(mode=0o711)
            args = SimpleNamespace(endpoint="fixture.invalid", credential_env=[], timeout=30,
                                   image=os.environ["OPENCODE_TEST_IMAGE"], out=out)
            config = runner.configuration("fixture")
            config["providers"] = {
                "fixture": {"package": "@opencode/ai/providers/openai-compatible",
                            "settings": {"baseURL": "http://127.0.0.1:443/v1", "apiKey": "fixture"},
                            "models": {"documentation": {}}}
            }
            with UnixRelay(relay / "inference.sock", args.endpoint) as server:
                server.RequestHandlerClass = CompletionFixture
                server.requests = []
                (relay / "inference.sock").chmod(0o666)
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    with patch.object(runner, "configuration", return_value=config):
                        statuses = [runner.run_one(args, relay, inputs, "test", "fixture/documentation",
                                                   candidate, "event-driven", 1, {})
                                    for candidate in candidates]
                finally:
                    server.shutdown()
                    thread.join()
            self.assertEqual(len(server.requests), len(candidates))
            for candidate, request in zip(candidates, server.requests):
                self.assertEqual(request["model"], "documentation")
                self.assertFalse(request.get("tools"))
                user, = (message for message in request["messages"] if message["role"] == "user")
                self.assertEqual(user["content"], runner.prompt_for(inputs, candidate, "event-driven"))
                self.assertNotIn("judging/expected.md", json.dumps(request))
            diagnostics = []
            for run in (out / "private").iterdir():
                meta = json.loads((run / "metadata.json").read_text())
                diagnostics.append({name: (run / name).read_text()
                                    for name in ("events.jsonl", "stderr.txt")})
                self.assertEqual(meta["usage"]["output_tokens"], 2, diagnostics)
                self.assertEqual(meta["tool_calls"], 0)
                self.assertEqual(meta["observed_models"], ["fixture/documentation"], diagnostics)
                self.assertEqual(meta["observed_variants"], ["default"])
                blind = out / "blind" / f"{meta['blind_id']}.json"
                self.assertNotEqual(blind.stem, run.name)
                self.assertEqual(json.loads(blind.read_text()), {"scenario": "event-driven", "edits": {}})
            self.assertEqual(statuses, ["completed"] * len(candidates), diagnostics)


if __name__ == "__main__":
    unittest.main()
