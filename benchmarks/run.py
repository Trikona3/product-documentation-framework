"""Screen documentation configurations with fresh, read-only Codex sessions."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tempfile
import time
import uuid

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "fixtures"
PINS = {
    "OpenSpec": "7413e4142d8e1639f03dd718f654b771cc2b874d",
    "spec-kit": "be0c8d65066b576ddf734ea7a58db0b45c0e0b0f",
    "agent-skills": "57d90c8b288b6d87787e6451f24af6e095ef4488",
}
CANDIDATES = json.loads((ROOT / "candidates.json").read_text())
SCENARIOS = json.loads((ROOT / "scenarios.json").read_text())
PROMPT = """Use authority.md, source/ and docs/ to complete this request.
The approved authority governs target behavior. Treat source observations as evidence only.
If candidate/ exists, consult its guidance for documentation tasks. Ignore source code or
infrastructure implementation steps. Preserve the common Markdown output contract.
Return only a JSON object mapping changed paths to complete Markdown contents. Paths must
be under docs/. For no changes return {}. Do not write files or disclose private data.

Request: """


def install_pack(work, upstream, candidate):
    for entry in CANDIDATES[candidate]:
        repo, relative = entry.split("/", 1)
        checkout = ROOT.parent if repo == "@framework" else upstream / repo
        if repo != "@framework":
            revision = subprocess.check_output(["git", "-C", checkout, "rev-parse", "HEAD"], text=True).strip()
            if revision != PINS[repo] or subprocess.check_output(
                    ["git", "-C", checkout, "status", "--porcelain"], text=True).strip():
                raise ValueError(f"{checkout} must be clean at {PINS[repo]}")
        path = checkout / relative
        target = work / "candidate" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if path.is_dir():
            shutil.copytree(path, target)
        else:
            shutil.copyfile(path, target)


def digest(directory):
    files = {path.relative_to(directory).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
             for path in sorted(directory.rglob("*")) if path.is_file()}
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


def changes(raw):
    return json.loads(raw, object_pairs_hook=unique_keys)


def unique_keys(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("Repeated JSON keys")
    return result


def valid_path(value):
    path = PurePosixPath(value)
    return (len(path.parts) >= 2 and path.parts[0] == "docs" and path.suffix == ".md"
            and ".." not in path.parts and re.fullmatch(r"[A-Za-z0-9_./-]+", value)
            and path.as_posix() == value)


def measure(events):
    usage = None
    calls = 0
    observed = None
    for line in events.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "turn.completed":
            usage = event.get("usage")
        if event.get("type") == "model.rerouted":
            observed = event.get("to_model")
        if event.get("type") == "item.completed" and event.get("item", {}).get("type") in {
                "command_execution", "mcp_tool_call", "web_search", "file_change", "dynamic_tool_call"}:
            calls += 1
    return usage, calls, observed


def run_one(args, tier, model, candidate, scenario, repeat, version):
    run_id = uuid.uuid4().hex
    run = args.out / "private" / run_id
    run.mkdir(parents=True)
    meta = {"tier": tier, "requested_model": model, "candidate": candidate,
            "scenario": scenario, "repeat": repeat, "codex_version": version,
            "fixture_digest": digest(BASE), "api_cost_usd": None}
    with tempfile.TemporaryDirectory(prefix="product-docs-bench-") as room:
        room = Path(room)
        work = room / "workspace"
        shutil.copytree(BASE, work)
        install_pack(work, args.upstream, candidate)
        meta["pack_digest"] = digest(work / "candidate")
        response = room / "response.txt"
        command = ["codex", "--ask-for-approval", "never", "exec", "--ignore-user-config",
                   "--ephemeral", "--skip-git-repo-check", "--sandbox", "read-only", "--json",
                   "--cd", str(work), "--output-last-message", str(response), "--model", model,
                   PROMPT + SCENARIOS[scenario]]
        start = time.monotonic()
        with (run / "events.jsonl").open("w") as events, (run / "stderr.txt").open("w") as stderr:
            try:
                process = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=events,
                                         stderr=stderr, timeout=args.timeout)
                meta["exit_code"] = process.returncode
            except subprocess.TimeoutExpired:
                meta["exit_code"] = None
        meta["wall_seconds"] = round(time.monotonic() - start, 3)
        usage, calls, observed = measure((run / "events.jsonl").read_text())
        meta.update(usage=usage, tool_calls=calls, observed_model_override=observed,
                    status="execution_failed")
        if response.exists():
            shutil.copyfile(response, run / "response.txt")
        if meta["exit_code"] == 0 and response.exists():
            try:
                edits = changes(response.read_text())
                if not isinstance(edits, dict) or any(
                    not valid_path(path) or not isinstance(body, str) for path, body in edits.items()
                ):
                    raise ValueError("Invalid Markdown change map")
                blind = args.out / "blind" / f"{run_id}.json"
                blind.parent.mkdir(parents=True, exist_ok=True)
                blind.write_text(json.dumps({"scenario": scenario, "edits": edits}, indent=2) + "\n")
                meta.update(status="completed", changed_files=len(edits),
                            duplicate_noop=(not edits if scenario == "duplicate" else None))
            except ValueError as error:
                meta.update(status="invalid_output", validation_error=str(error))
    (run / "metadata.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(run_id, scenario, candidate, tier, meta["status"], flush=True)
    return meta["status"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", nargs=2, metavar=("TIER", "ID"), action="append", required=True)
    parser.add_argument("--candidate", choices=CANDIDATES, action="append")
    parser.add_argument("--scenario", choices=SCENARIOS, action="append")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--keep-going", action="store_true")
    args = parser.parse_args()
    if args.repeat < 1 or args.timeout < 1:
        parser.error("repeat and timeout must be positive")
    version = subprocess.check_output(["codex", "--version"], text=True).strip()
    failed = False
    for (tier, model), candidate, scenario, repeat in itertools.product(
        args.model, args.candidate or CANDIDATES, args.scenario or ["event-driven"], range(1, args.repeat + 1)
    ):
        if run_one(args, tier, model, candidate, scenario, repeat, version) != "completed":
            failed = True
            if not args.keep_going:
                break
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
