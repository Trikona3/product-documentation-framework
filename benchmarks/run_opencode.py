"""Run the existing benchmark with OpenCode V2 in disposable Docker containers."""
import argparse
from decimal import Decimal, InvalidOperation
import hashlib
import io
import itertools
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from threading import Thread
import time
import uuid

from opencode_container import UnixRelay
from run import BASE, CANDIDATES, PINS, PROMPT, ROOT, SCENARIOS, changes, digest


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def freeze_inputs(directory, upstream, candidates):
    """Stage the exact tracked upstream bytes, without running upstream workflows."""
    shutil.copytree(BASE, directory / "fixtures")
    for name in ("candidates.json", "scenarios.json", "judging/expected.md"):
        target = directory / name
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    for candidate in candidates:
        for entry in CANDIDATES[candidate]:
            repo, relative = entry.split("/", 1)
            target = directory / candidate / "candidate"
            if repo == "@framework":
                shutil.copytree(ROOT.parent / relative, target / relative)
                continue
            git = ["git", "-C", str(upstream / repo)]
            revision = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
            if revision != PINS[repo]:
                raise ValueError(f"{repo} must be at {PINS[repo]}")
            archive = subprocess.check_output([*git, "archive", revision, "--", relative])
            with tarfile.open(fileobj=io.BytesIO(archive)) as files:
                for item in files:
                    if item.isdir():
                        continue
                    if not item.isfile():
                        raise ValueError(f"Unexpected entry in pinned candidate: {item.name}")
                    path = target / item.name
                    if not path.resolve().is_relative_to(target.resolve()):
                        raise ValueError(f"Invalid pinned path: {item.name}")
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(files.extractfile(item).read())


def evidence(directory):
    return {path.relative_to(directory).as_posix(): path.read_text(encoding="utf-8")
            for path in sorted(directory.rglob("*")) if path.is_file()}


def prompt_for(inputs, candidate, scenario):
    files = evidence(inputs / "fixtures") | evidence(inputs / candidate)
    return (PROMPT + SCENARIOS[scenario]
            + "\n\nThe following JSON object supplies the complete contents of the available "
              "files, keyed by their relative paths. Consult them as files; no tool is needed.\n"
            + json.dumps(files, ensure_ascii=False))


def configuration(provider):
    return {
        "update": "disable",
        "permissions": [{"action": "*", "resource": "*", "effect": "deny"}],
        "policies": [
            {"action": action, "resource": "*", "effect": "deny"}
            for action in ("tool.use", "skill.use", "mcp.use", "websearch.use", "provider.use")
        ] + [{"action": "provider.use", "resource": provider, "effect": "allow"}],
        "snapshots": False,
        "compaction": {"auto": False},
    }


def read_events(raw):
    text = []
    usage = {}
    models = set()
    variants = set()
    errors = []
    calls = 0
    finishes = []
    cli_costs = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        try:
            event = json.loads(line)
            kind = event["type"]
        except (ValueError, KeyError, TypeError):
            errors.append("Malformed OpenCode JSON event")
            continue
        part = event.get("part", {})
        if kind == "benchmark_model_observation":
            models.update(event["models"])
            variants.update(event.get("variants", []))
            if event.get("error"):
                errors.append(event["error"])
        elif kind == "error":
            errors.append(event.get("error", event))
        elif kind == "text":
            text.append(part["text"])
        elif kind == "tool_use":
            calls += 1
        elif kind == "step_finish":
            finishes.append(part.get("reason"))
            cli_costs.append(part.get("cost"))
            tokens = part.get("tokens") or {}
            cache = tokens.get("cache") or {}
            for key, value in (
                ("input_tokens", tokens.get("input")),
                ("output_tokens", tokens.get("output")),
                ("reasoning_tokens", tokens.get("reasoning")),
                ("cached_input_tokens", cache.get("read")),
                ("cache_write_tokens", cache.get("write")),
            ):
                if value is not None:
                    usage[key] = usage.get(key, 0) + value
        model = part.get("model") or event.get("model")
        if isinstance(model, dict) and model.get("providerID") and model.get("modelID"):
            models.add(f'{model["providerID"]}/{model["modelID"]}')
        elif isinstance(model, str):
            models.add(model)
    return "".join(text), {
        "usage": usage or None, "tool_calls": calls, "observed_models": sorted(models),
        "observed_variants": sorted(variants), "errors": errors, "finish_reasons": finishes,
        "cli_catalog_cost_usd": (sum(cli_costs) if cli_costs and None not in cli_costs else None),
    }


def invoke(args, room, command, provider, stdout, stderr):
    name = f"docs-bench-{uuid.uuid4().hex}"
    docker = [
        "docker", "run", "--rm", "-i", "--pull=never", "--name", name,
        "--network", "none", "--read-only", "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges:true", "--user", "65534:65534",
        "--sysctl", "net.ipv4.ip_unprivileged_port_start=0",
        "--pids-limit", "128", "--memory", "1g",
        "--tmpfs", "/tmp:rw,nosuid,nodev,size=192m,mode=1777",
        "--mount", f"type=bind,src={room},dst=/relay,readonly",
        "--add-host", f"{args.endpoint}:127.0.0.1",
    ]
    for variable in args.credential_env:
        docker.extend(["--env", variable])
    request = dict(command=command, config=configuration(provider), credential_env=args.credential_env)
    try:
        process = subprocess.run(
            [*docker, args.image], input=json.dumps(request).encode(), stdout=stdout,
            stderr=stderr, timeout=args.timeout,
        )
        return process.returncode, False
    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "rm", "-f", name], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=30, check=False)
        return None, True


def run_one(args, room, inputs, tier, model, candidate, scenario, repeat, provenance):
    run_id = uuid.uuid4().hex
    run = args.out / "private" / run_id
    run.mkdir(parents=True, mode=0o700)
    prompt = prompt_for(inputs, candidate, scenario)
    resolved, _, variant = model.partition("#")
    command = ["--standalone", "run", "--archived", "--title", "Documentation benchmark",
               "--format", "json", "--model", model, "--", prompt]
    start = time.monotonic()
    with (run / "events.jsonl").open("wb") as events, (run / "stderr.txt").open("wb") as stderr:
        exit_code, timed_out = invoke(args, room, command, model.split("/", 1)[0], events, stderr)
    duration = round(time.monotonic() - start, 3)
    answer, telemetry = read_events((run / "events.jsonl").read_text(encoding="utf-8", errors="replace"))
    meta = dict(provenance, **telemetry, tier=tier, requested_model=model,
                requested_variant=variant or None, candidate=candidate, scenario=scenario, repeat=repeat,
                prompt_sha256=sha256(prompt.encode()), pack_digest=digest(inputs / candidate),
                exit_code=exit_code, timed_out=timed_out, wall_seconds=duration,
                api_cost_usd=None, status="execution_failed")
    if answer:
        (run / "response.txt").write_text(answer, encoding="utf-8")
    if exit_code == 0 and not telemetry["errors"] and telemetry["finish_reasons"]:
        try:
            if telemetry["tool_calls"]:
                raise ValueError("Unexpected tool call in a prompt-only experiment")
            if telemetry["observed_models"] != [resolved]:
                raise ValueError("OpenCode did not confirm exactly the requested model")
            if variant and telemetry["observed_variants"] != [variant]:
                raise ValueError("OpenCode did not confirm exactly the requested variant")
            if telemetry["finish_reasons"][-1] != "stop":
                raise ValueError("OpenCode did not report a normal stop")
            edits = changes(answer)
        except ValueError as error:
            meta.update(status="invalid_output", validation_error=str(error))
        else:
            blind = args.out / "blind" / f"{uuid.uuid4().hex}.json"
            blind.parent.mkdir(exist_ok=True, mode=0o700)
            blind.write_text(json.dumps({"scenario": scenario, "edits": edits}, indent=2) + "\n",
                             encoding="utf-8")
            meta.update(status="completed", blind_id=blind.stem, changed_files=len(edits),
                        duplicate_noop=(not edits if scenario == "duplicate" else None))
    (run / "metadata.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(tier, candidate, scenario, repeat, meta["status"], flush=True)
    return meta["status"]


def dollars(value):
    try:
        amount = Decimal(value)
        if amount.is_finite() and amount >= 0:
            return amount
    except InvalidOperation:
        pass
    raise argparse.ArgumentTypeError("expected a finite, nonnegative USD amount")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", nargs=2, metavar=("TIER", "PROVIDER/ID[#VARIANT]"),
                        action="append", required=True)
    parser.add_argument("--candidate", choices=CANDIDATES, action="append")
    scenarios = parser.add_mutually_exclusive_group()
    scenarios.add_argument("--scenario", choices=SCENARIOS, action="append")
    scenarios.add_argument("--all-scenarios", action="store_true")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--image", required=True)
    parser.add_argument("--endpoint", required=True, help="sole HTTPS hostname reachable from containers")
    parser.add_argument("--credential-env", action="append", default=[])
    parser.add_argument("--billing-basis", required=True)
    parser.add_argument("--max-budget-usd", type=dollars, required=True)
    parser.add_argument("--reserve-per-run-usd", type=dollars, required=True)
    behavior = parser.add_mutually_exclusive_group()
    behavior.add_argument("--fail-fast", action="store_true")
    behavior.add_argument("--keep-going", action="store_true")
    args = parser.parse_args()
    if sys.platform != "linux" or args.repeat < 1 or args.timeout < 1:
        parser.error("use a Linux Docker host with positive repeat and timeout")
    if not re.fullmatch(r"[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", args.endpoint):
        parser.error("endpoint must be a DNS hostname")
    if (len({tier for tier, _ in args.model}) != len(args.model)
            or any(not re.fullmatch(r"[\w.-]+/[\w./:-]+(#[\w.-]+)?", mid) for _, mid in args.model)):
        parser.error("specify one exact provider/model[#variant] per distinct tier")
    credential_names = {"ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OPENCODE_API_KEY", "OPENROUTER_API_KEY"}
    if set(args.credential_env) - credential_names or any(not os.environ.get(n) for n in args.credential_env):
        parser.error("only explicitly allowed provider API key variables already set in the shell may be forwarded")
    if args.credential_env and not args.reserve_per_run_usd:
        parser.error("credentialed runs require a positive reservation and a provider-side spending limit")
    args.out.mkdir(parents=True, mode=0o700, exist_ok=False)
    image_id = subprocess.check_output(
        ["docker", "image", "inspect", "--format", "{{.Id}}", args.image], text=True
    ).strip()
    args.image = image_id
    candidates = tuple(dict.fromkeys(args.candidate or CANDIDATES))
    selected = SCENARIOS if args.all_scenarios else dict.fromkeys(args.scenario or ["event-driven"])
    inputs = args.out / "inputs"
    freeze_inputs(inputs, args.upstream, candidates)
    provenance = {
        "image_id": image_id, "endpoint": args.endpoint, "fixture_digest": digest(inputs / "fixtures"),
        "candidate_definitions_sha256": sha256((inputs / "candidates.json").read_bytes()),
        "scenarios_sha256": sha256((inputs / "scenarios.json").read_bytes()),
        "ground_truth_sha256": sha256((inputs / "judging/expected.md").read_bytes()),
        "pins": PINS, "billing_basis": args.billing_basis,
        "reserved_per_run_usd": str(args.reserve_per_run_usd),
    }
    reserved = Decimal(0)
    failed = False
    with tempfile.TemporaryDirectory(prefix="docs-relay-") as scratch:
        room = Path(scratch)
        room.chmod(0o711)
        socket_path = room / "inference.sock"
        with UnixRelay(socket_path, args.endpoint) as server:
            socket_path.chmod(0o666)
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with tempfile.TemporaryFile() as version:
                    code, _ = invoke(args, room, ["--version"], args.model[0][1].split("/")[0],
                                     version, None)
                    version.seek(0)
                    provenance["opencode_version"] = version.read().decode().strip()
                    if code != 0 or not provenance["opencode_version"].startswith("opencode v2."):
                        raise ValueError("Isolated image did not report an OpenCode V2 version")
                for (tier, model), candidate, scenario, repeat in itertools.product(
                    args.model, candidates, selected, range(1, args.repeat + 1)
                ):
                    if reserved + args.reserve_per_run_usd > args.max_budget_usd:
                        print(f"Budget stop: USD {reserved} reserved; no further runs launched", flush=True)
                        return 2
                    reserved += args.reserve_per_run_usd
                    status = run_one(args, room, inputs, tier, model, candidate, scenario, repeat, provenance)
                    if status != "completed":
                        failed = True
                        if not args.keep_going:
                            break
            finally:
                server.shutdown()
                thread.join()
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
