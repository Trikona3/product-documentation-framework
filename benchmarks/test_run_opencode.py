"""Unit tests and an optional real-CLI smoke test with a local inference fixture."""
from contextlib import redirect_stdout
from decimal import Decimal
from http.server import BaseHTTPRequestHandler
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sqlite3
import sys
import tempfile
from threading import Thread
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from opencode_container import UnixRelay
from opencode_container import stage_refreshed_auth
import run_opencode as runner
import review_opencode as reviewer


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
            {"type": "benchmark_auth_preflight", "provider_connected": True, "model_listed": True,
             "catalog_exit_code": 0, "auth_exit_code": 0},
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
        self.assertEqual(data["auth_preflight"], {
            "provider_connected": True, "model_listed": True,
            "catalog_exit_code": 0, "auth_exit_code": 0,
        })

    def test_catalog_limits_are_applied_only_to_known_openai_models(self):
        luna = runner.configuration("openai", "gpt-6-luna")
        self.assertEqual(luna["providers"]["openai"]["models"]["gpt-6-luna"]["limit"],
                         {"context": 272000, "input": 272000, "output": 128000})
        self.assertNotIn("providers", runner.configuration("openai", "unknown-model"))
        self.assertNotIn("providers", runner.configuration("fixture", "gpt-6-luna"))
        plugin = runner.configuration("openai", "gpt-6.2-sol", codex_plugin=True)
        self.assertEqual(plugin["plugins"], ["/opt/opencode-plugin/node_modules/oc-codex-multi-auth"])
        self.assertIn({"action": "plugin.use", "resource": "oc-codex-multi-auth", "effect": "allow"},
                      plugin["policies"])

    def test_auth_refresh_preserves_only_active_provider_credential(self):
        with tempfile.TemporaryDirectory() as room:
            source = Path(room) / "source.db"
            target = Path(room) / "auth.db"
            with sqlite3.connect(source) as database:
                database.executescript(
                    "CREATE TABLE credential(id TEXT, integration_id TEXT, active INT, time_updated INT);"
                    "CREATE TABLE migration(id TEXT);"
                    "CREATE TABLE session_v2(id TEXT);"
                    "CREATE TABLE project(id TEXT);"
                    "INSERT INTO credential VALUES('keep','openai',1,2);"
                    "INSERT INTO credential VALUES('other','mcp',1,1);"
                    "INSERT INTO migration VALUES('schema-version');"
                    "INSERT INTO session_v2 VALUES('private-session');"
                    "INSERT INTO project VALUES('private-project');"
                )
            stage_refreshed_auth(source, "openai", target)
            self.assertTrue(runner.valid_auth_snapshot(target, "openai"))
            with sqlite3.connect(target) as database:
                self.assertEqual(database.execute("SELECT id FROM credential").fetchone(), ("keep",))
                self.assertEqual(database.execute("SELECT count(*) FROM migration").fetchone(), (1,))
                self.assertEqual(database.execute("SELECT count(*) FROM session_v2").fetchone(), (0,))
                self.assertEqual(database.execute("SELECT count(*) FROM project").fetchone(), (0,))

    def test_budget_estimation_accepts_round_trip_values(self):
        for value in ("0", "0.05", "1.50"):
            self.assertEqual(runner.dollars(value), Decimal(value))
        for value in ("-0.01", "NaN", "Infinity", "abc"):
            with self.subTest(value=value), self.assertRaises(runner.argparse.ArgumentTypeError):
                runner.dollars(value)

    @unittest.skipUnless(shutil.which("node"), "requires Node.js for the plugin auth snapshot helper")
    def test_plugin_auth_snapshot_contains_only_selected_pool_account(self):
        with tempfile.TemporaryDirectory() as room:
            source = Path(room) / "pool.json"
            target = Path(room) / "snapshot.json"
            accounts = [
                {"accountId": "private-a", "accessToken": "secret-a", "refreshToken": "refresh-a"},
                {"accountId": "private-b", "accessToken": "secret-b", "refreshToken": "refresh-b"},
            ]
            source.write_text(json.dumps({"version": 1, "accounts": accounts, "activeIndex": 0,
                                          "activeIndexByFamily": {"gpt-6.2-sol": 1}}))
            script = Path(runner.ROOT / "snapshot_codex_plugin_auth.mjs")
            result = subprocess.run(["node", str(script), str(source), str(target), "1"],
                                    capture_output=True, text=True, check=True)
            snapshot = json.loads(target.read_text())
            self.assertEqual(snapshot["accounts"], [accounts[1]])
            self.assertEqual(snapshot["activeIndex"], 0)
            self.assertEqual(snapshot["activeIndexByFamily"], {"gpt-6.2-sol": 0})
            self.assertNotIn("secret-b", result.stdout + result.stderr)

    def test_blind_review_prompt_has_evidence_but_no_arm_metadata(self):
        with tempfile.TemporaryDirectory() as room:
            inputs = Path(room) / "inputs"
            runner.freeze_inputs(inputs, None, ["none"])
            blind = {"scenario": "event-driven", "edits": {"docs/sharing.md": "# Proposal"}}
            prompt = reviewer.review_prompt("event-driven", inputs, blind)
            self.assertIn("judging/expected.md", prompt)
            self.assertIn("source/observations.md", prompt)
            self.assertIn('"docs/sharing.md"', prompt)
            for identity in ("openspec", "spec-kit", "agent-skills", "custom"):
                self.assertNotIn(identity, prompt.lower())
            self.assertNotIn("requested_model", prompt)

    def test_review_scores_are_bounded_and_complete(self):
        review = {
            "reviewer": "clean session",
            "scores": {key: 3 for key in reviewer.SCORE_KEYS},
            "rationale": "Each deduction cites a specific supplied passage.",
            "critical_errors": [], "human_corrections": None,
        }
        self.assertEqual(reviewer.validate_review(review), review)
        malformed = {**review, "scores": {**review["scores"], "accuracy": 5}}
        with self.assertRaises(ValueError):
            reviewer.validate_review(malformed)

    def test_timeout_removes_only_the_named_container(self):
        args = SimpleNamespace(endpoint=["api.example.com", "auth.example.com"],
                                credential_env=[], timeout=1, image="test",
                                auth_db=None, plugin_auth=None)
        with patch.object(subprocess, "run", side_effect=[
            subprocess.TimeoutExpired("docker", 1), subprocess.CompletedProcess("docker", 0)
        ]) as call:
            self.assertEqual(runner.invoke(args, "/socket", [], "opencode", None, None), (None, True))
        command = call.call_args_list[0].args[0]
        self.assertIn("--network", command)
        self.assertEqual(command[command.index("--network") + 1], "none")
        self.assertIn("--read-only", command)
        self.assertIn("api.example.com:127.0.0.1",
                      command[command.index("--add-host") + 1])
        second_host = command.index("--add-host", command.index("--add-host") + 1)
        self.assertEqual(command[second_host + 1], "auth.example.com:127.0.0.2")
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
                  patch.object(runner, "run_one", return_value=("completed", True)) as run,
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
            args = SimpleNamespace(endpoint=["fixture.invalid"], credential_env=[], timeout=30,
                                   image=os.environ["OPENCODE_TEST_IMAGE"], out=out,
                                   auth_db=None, plugin_auth=None, debug_opencode=False)
            config = runner.configuration("fixture")
            config["providers"] = {
                "fixture": {"package": "@opencode/ai/providers/openai-compatible",
                            "settings": {"baseURL": "http://127.0.0.1:443/v1", "apiKey": "fixture"},
                            "models": {"documentation": {}}}
            }
            with UnixRelay(relay / f"{args.endpoint[0]}.sock", args.endpoint[0]) as server:
                server.RequestHandlerClass = CompletionFixture
                server.requests = []
                (relay / f"{args.endpoint[0]}.sock").chmod(0o666)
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
            self.assertEqual(statuses, [("completed", True)] * len(candidates), diagnostics)


if __name__ == "__main__":
    unittest.main()
