"""Independently score randomized change maps in clean, tool-denied OpenCode sessions."""
import argparse
from decimal import Decimal
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

from run import unique_keys
import run_opencode as runner


SCORE_KEYS = {
    "accuracy", "completeness", "preservation", "consistency",
    "traceability", "precision", "readability",
}


def review_prompt(scenario, inputs, blind):
    fixture = {f"fixtures/{path}": content
               for path, content in runner.evidence(inputs / "fixtures").items()}
    return (
        "You are an independent documentation quality evaluator. Do not infer or guess the author, "
        "model, candidate, or skill. Evaluate only the supplied synthetic evidence, task request, "
        "ground truth, and blinded change map. Score each rubric dimension from 0 to 4, cite a "
        "specific quote/path or missing expected item for every score below 4, and identify critical "
        "failures separately. Do not revise the documentation. Return exactly one JSON object, "
        "without Markdown or other text outside it, with "
        "keys reviewer, scores, rationale, critical_errors, human_corrections. Set human_corrections "
        "to null or the integer count of distinct changes a human would need before publication; "
        "describe those changes with evidence in rationale. Scores must contain "
        "exactly: accuracy, completeness, preservation, consistency, traceability, precision, readability. "
        "Use the existing weights in expected.md; do not change them.\n\n"
        "Ground truth (judging/expected.md):\n"
        + (inputs / "judging" / "expected.md").read_text(encoding="utf-8")
        + "\nTask request:\n" + json.loads(
            (inputs / "scenarios.json").read_text(encoding="utf-8")
        )[scenario]
        + "\nSynthetic fixtures (complete contents):\n"
        + json.dumps(fixture, ensure_ascii=False)
        + "\nBlinded change map:\n" + json.dumps(blind["edits"], ensure_ascii=False)
        + '\n\nReturn JSON exactly in this shape: '
        + '{"reviewer":"<recorded review session id>",'
          '"scores":{"accuracy":0,"completeness":0,"preservation":0,"consistency":0,'
          '"traceability":0,"precision":0,"readability":0},'
          '"rationale":"Evidence for each deduction, with quotes and file paths.",'
          '"critical_errors":[],"human_corrections":0}'
    )


def validate_review(value):
    if not isinstance(value, dict) or set(value) != {
        "reviewer", "scores", "rationale", "critical_errors", "human_corrections"
    }:
        raise ValueError("Review JSON has the wrong top-level shape")
    if not isinstance(value["scores"], dict) or set(value["scores"]) != SCORE_KEYS:
        raise ValueError("Review must score exactly the seven benchmark dimensions")
    if any(type(score) is not int or score < 0 or score > 4 for score in value["scores"].values()):
        raise ValueError("Every dimension score must be an integer from 0 through 4")
    rationale = value["rationale"]
    if isinstance(rationale, dict):
        allowed = SCORE_KEYS | {"weighted_score"}
        if set(rationale) - allowed or any(
            key in SCORE_KEYS and (not isinstance(text, str) or not text.strip())
            for key, text in rationale.items()
        ):
            raise ValueError("Dimension rationale map is malformed")
        expected_dimensions = {key for key, score in value["scores"].items() if score < 4}
        if not expected_dimensions.issubset(rationale):
            raise ValueError("Each deducted dimension needs specific evidence")
        rationale = "\n".join(f"{key}: {rationale[key]}" for key in sorted(rationale)
                               if key in SCORE_KEYS)
        value["rationale"] = rationale
    if not isinstance(rationale, str) or not rationale.strip():
        raise ValueError("Review rationale is required")
    if not isinstance(value["critical_errors"], list) or any(
        not isinstance(error, str) or not error.strip() for error in value["critical_errors"]
    ):
        raise ValueError("critical_errors must be a list of evidence-backed descriptions")
    corrections = value["human_corrections"]
    if corrections is not None and (type(corrections) is not int or corrections < 0):
        raise ValueError("human_corrections must be null or a nonnegative integer count")
    return value


def model_metadata(model):
    if model.startswith("openai/"):
        name = model.split("/", 1)[1].split("#", 1)[0]
        context = 272000 if name in {"gpt-6-luna", "gpt-6.2-astra"} else 500000
        return dict(reasoning_setting="medium", context_limit_tokens=context,
                    output_limit_tokens=128000, service_tier="default",
                    auth_adapter="oc-codex-multi-auth",
                    auth_adapter_version=runner.CODEX_AUTH_ADAPTER_VERSION)
    if model == "opencode/nemotron-3.5-lightning-free":
        return dict(reasoning_setting="model default", context_limit_tokens=262144,
                    output_limit_tokens=262144, service_tier=None,
                    auth_adapter="OpenCode free provider", auth_adapter_version=None)
    return dict(reasoning_setting="model default", context_limit_tokens=None,
                output_limit_tokens=None, service_tier=None,
                auth_adapter="OpenCode provider", auth_adapter_version=None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blind", type=Path, action="append", required=True,
                        help="one randomized blind/*.json artifact; repeat for independent reviews")
    parser.add_argument("--inputs", type=Path, required=True,
                        help="frozen fixtures, scenarios and judging/expected.md only")
    parser.add_argument("--model", required=True, help="exact reviewer provider/model[#variant]")
    parser.add_argument("--image", required=True)
    parser.add_argument("--endpoint", action="append", required=True)
    parser.add_argument("--plugin-auth", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--billing-basis", required=True)
    parser.add_argument("--max-budget-usd", type=runner.dollars, required=True)
    parser.add_argument("--reserve-per-review-usd", type=runner.dollars, required=True)
    parser.add_argument("--debug-opencode", action="store_true")
    args = parser.parse_args()
    if sys.platform != "linux" or args.timeout < 1:
        parser.error("use a Linux Docker host and a positive timeout")
    if args.plugin_auth:
        args.plugin_auth = args.plugin_auth.resolve(strict=True)
        if not args.plugin_auth.is_file():
            parser.error("plugin-auth must be one private account-pool JSON file")
    if any(Path("private") in blind.parts for blind in args.blind):
        parser.error("pass only randomized blind artifacts, never private run metadata")
    args.out.mkdir(parents=True, mode=0o700, exist_ok=False)
    image_id = subprocess.check_output(
        ["docker", "image", "inspect", "--format", "{{.Id}}", args.image], text=True
    ).strip()
    args.image = image_id
    args.credential_env = []
    args.auth_db = None
    args.debug_opencode = args.debug_opencode
    scenarios = json.loads((args.inputs / "scenarios.json").read_text(encoding="utf-8"))
    provider, model_id = args.model.split("/", 1)
    model_id = model_id.split("#", 1)[0]
    model_info = model_metadata(args.model)
    results = args.out / "reviews"
    results.mkdir(mode=0o700)
    private = args.out / "private"
    private.mkdir(mode=0o700)
    failed = False
    source_plugin_auth = args.plugin_auth
    reserved = Decimal(0)
    with __import__("tempfile").TemporaryDirectory(prefix="docs-review-relay-") as scratch:
        room = Path(scratch)
        room.chmod(0o711)
        if args.plugin_auth:
            auth_dir = room / "plugin-auth"
            auth_dir.mkdir(mode=0o700)
            (auth_dir / "oc-codex-multi-auth-accounts.json").write_bytes(args.plugin_auth.read_bytes())
            (auth_dir / "oc-codex-multi-auth-accounts.json").chmod(0o600)
            args.plugin_auth = auth_dir
        servers = []
        try:
            for host in args.endpoint:
                socket_path = room / f"{host}.sock"
                server = runner.UnixRelay(socket_path, host)
                socket_path.chmod(0o666)
                server_thread = __import__("threading").Thread(target=server.serve_forever, daemon=True)
                server_thread.start()
                servers.append(server)
            for blind_path in args.blind:
                if reserved + args.reserve_per_review_usd > args.max_budget_usd:
                    print(f"Review budget stop: USD {reserved} reserved", flush=True)
                    failed = True
                    break
                reserved += args.reserve_per_review_usd
                blind = json.loads(blind_path.read_text(encoding="utf-8"))
                if set(blind) != {"scenario", "edits"} or blind["scenario"] not in scenarios:
                    raise ValueError(f"Malformed blind artifact: {blind_path.name}")
                prompt = review_prompt(blind["scenario"], args.inputs, blind)
                command = ["--standalone"]
                if args.debug_opencode:
                    command += ["--log-level", "debug", "--print-logs"]
                command += ["run", "--archived", "--title", "Independent blinded documentation review",
                            "--format", "json", "--model", args.model, "--", prompt]
                run_id = uuid.uuid4().hex
                folder = private / run_id
                folder.mkdir(mode=0o700)
                started = time.monotonic()
                with (folder / "events.jsonl").open("wb") as events, (folder / "stderr.txt").open("wb") as stderr:
                    exit_code, timed_out = runner.invoke(
                        args, room, command, provider, events, stderr
                    )
                answer, telemetry = runner.read_events(
                    (folder / "events.jsonl").read_text(encoding="utf-8", errors="replace")
                )
                if telemetry["auth_preflight"] and not telemetry["auth_preflight"]["provider_connected"]:
                    telemetry["errors"].append("Isolated OpenCode provider authentication preflight failed")
                (folder / "response.txt").write_text(answer, encoding="utf-8")
                refreshed = room / "refresh" / "oc-codex-multi-auth-accounts.json"
                auth_ready = (not args.plugin_auth) or bool(
                    refreshed.is_file() and runner.valid_plugin_snapshot(refreshed)
                )
                if args.plugin_auth and auth_ready:
                    os.replace(refreshed, args.plugin_auth / "oc-codex-multi-auth-accounts.json")
                metadata = {
                    "run_id": run_id, "blind_id": blind_path.stem, "requested_model": args.model,
                    "image_id": args.image,
                    "endpoints": args.endpoint,
                    "fixture_digest": runner.digest(args.inputs / "fixtures"),
                    "ground_truth_sha256": runner.sha256(
                        (args.inputs / "judging" / "expected.md").read_bytes()
                    ),
                    "scenario_sha256": runner.sha256((args.inputs / "scenarios.json").read_bytes()),
                    **model_info,
                    "observed_models": telemetry["observed_models"], "usage": telemetry["usage"],
                    "tool_calls": telemetry["tool_calls"], "errors": telemetry["errors"],
                    "wall_seconds": round(time.monotonic() - started, 3),
                    "exit_code": exit_code, "timed_out": timed_out,
                    "cli_catalog_cost_usd": telemetry["cli_catalog_cost_usd"],
                    "api_cost_usd": None, "billing_basis": args.billing_basis,
                    "reserved_review_usd": str(args.reserve_per_review_usd),
                    "auth_refresh_updated": auth_ready,
                }
                if (exit_code == 0 and not timed_out and not telemetry["errors"]
                        and telemetry["tool_calls"] == 0
                        and telemetry["observed_session"]
                        and telemetry["observed_models"] == [args.model.split("#", 1)[0]]):
                    try:
                        review = validate_review(json.loads(answer, object_pairs_hook=unique_keys))
                    except ValueError as error:
                        metadata["status"] = "invalid_review"
                        metadata["validation_error"] = str(error)
                    else:
                        review["reviewer"] = telemetry["observed_session"]
                        metadata["status"] = "completed"
                        (results / f"{blind_path.stem}.json").write_text(
                            json.dumps(review, indent=2) + "\n", encoding="utf-8"
                        )
                else:
                    metadata["status"] = "execution_failed"
                (folder / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
                print(blind_path.stem, metadata["status"], flush=True)
                if metadata["status"] != "completed" or not auth_ready:
                    if metadata["status"] == "completed" and not auth_ready:
                        metadata["status"] = "auth_snapshot_failed"
                        (folder / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
                    failed = True
                    break
        finally:
            for server in servers:
                server.shutdown()
                server.server_close()
            if source_plugin_auth and args.plugin_auth and args.plugin_auth.is_dir():
                refreshed = args.plugin_auth / "oc-codex-multi-auth-accounts.json"
                if runner.valid_plugin_snapshot(refreshed):
                    import shutil
                    shutil.copyfile(refreshed, source_plugin_auth)
                    source_plugin_auth.chmod(0o600)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
