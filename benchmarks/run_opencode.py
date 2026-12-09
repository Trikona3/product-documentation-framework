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
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
from threading import Thread
import time
import uuid

from opencode_container import UnixRelay
from run import BASE, CANDIDATES, PINS, PROMPT, ROOT, SCENARIOS, changes, digest

CODEX_AUTH_ADAPTER_VERSION = "6.34.1"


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


def configuration(provider, model=None, codex_plugin=False):
    config = {
        "update": "disable",
        "permissions": [{"action": "*", "resource": "*", "effect": "deny"}],
        "policies": [
            {"action": action, "resource": "*", "effect": "deny"}
            for action in ("tool.use", "skill.use", "mcp.use", "websearch.use",
                           "provider.use", "plugin.use")
        ] + [{"action": "provider.use", "resource": provider, "effect": "allow"}],
        "snapshots": False,
        "compaction": {"auto": False},
    }
    if provider == "openai" and model in {"gpt-6-luna", "gpt-6.2-sol", "gpt-6.2-astra"}:
        # Keep model identity/limits explicit if the runtime catalog is unavailable.
        # Codex plugin working contexts differ by model family.
        context = 272000 if model in {"gpt-6-luna", "gpt-6.2-astra"} else 500000
        config["providers"] = {"openai": {"models": {model: {
            "name": model, "limit": {"context": context, "input": context, "output": 128000}
        }}}}
    if codex_plugin:
        config["plugins"] = ["/opt/opencode-plugin/node_modules/oc-codex-multi-auth"]
        config["policies"].append({
            "action": "plugin.use", "resource": "oc-codex-multi-auth", "effect": "allow"
        })
        config["policies"].append({
            "action": "plugin.use",
            "resource": "/opt/opencode-plugin/node_modules/oc-codex-multi-auth",
            "effect": "allow",
        })
    return config


def read_events(raw):
    text = []
    usage = {}
    models = set()
    variants = set()
    errors = []
    calls = 0
    finishes = []
    cli_costs = []
    auth_preflight = None
    auth_refresh = None
    observed_session = None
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
        if kind == "benchmark_auth_preflight":
            auth_preflight = {key: event.get(key) for key in (
                "provider_connected", "model_listed", "catalog_exit_code", "auth_exit_code"
            )}
        elif kind == "benchmark_auth_refresh":
            auth_refresh = event.get("updated") is True
        elif kind == "benchmark_session_observation":
            observed_session = event.get("session_id")
        elif kind == "benchmark_model_observation":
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
        "auth_preflight": auth_preflight,
        "auth_refresh_updated": auth_refresh,
        "observed_session": observed_session,
        "cli_catalog_cost_usd": (sum(cli_costs) if cli_costs and None not in cli_costs else None),
    }


def invoke(args, room, command, provider, stdout, stderr):
    name = f"docs-bench-{uuid.uuid4().hex}"
    docker = [
        "docker", "run", "--rm", "-i", "--pull=never", "--name", name,
        "--network", "none", "--read-only", "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges:true", "--user", f"{os.getuid()}:{os.getgid()}",
        "--sysctl", "net.ipv4.ip_unprivileged_port_start=0",
        "--pids-limit", "128", "--memory", "1g",
        "--tmpfs", "/tmp:rw,nosuid,nodev,size=192m,mode=1777",
        "--mount", f"type=bind,src={room},dst=/relay,readonly",
    ]
    for index, hostname in enumerate(args.endpoint, start=1):
        docker.extend(["--add-host", f"{hostname}:127.0.0.{index}"])
    for variable in args.credential_env:
        docker.extend(["--env", variable])
    if args.auth_db:
        docker.extend(["--mount", f"type=bind,src={args.auth_db},dst=/credential/opencode.db,readonly"])
        refresh = room / "refresh"
        refresh.mkdir(mode=0o700, exist_ok=True)
        refreshed = refresh / "opencode.db"
        if refreshed.exists():
            refreshed.unlink()
        docker.extend(["--mount", f"type=bind,src={refresh},dst=/refresh"])
    if args.plugin_auth:
        docker.extend(["--mount", f"type=bind,src={args.plugin_auth},dst=/plugin-auth,readonly"])
        refresh = room / "refresh"
        refresh.mkdir(mode=0o700, exist_ok=True)
        refreshed = refresh / "oc-codex-multi-auth-accounts.json"
        if refreshed.exists():
            refreshed.unlink()
        docker.extend(["--mount", f"type=bind,src={refresh},dst=/refresh"])
    expected_model = command[command.index("--model") + 1] if "--model" in command else None
    config_model = expected_model.split("/", 1)[1].split("#", 1)[0] if expected_model else None
    endpoints = [[host, f"127.0.0.{index}"] for index, host in enumerate(args.endpoint, start=1)]
    request = dict(command=command,
                   config=configuration(provider, config_model, codex_plugin=bool(args.plugin_auth)),
                   credential_env=args.credential_env,
                   auth_db=bool(args.auth_db), expected_model=expected_model,
                   endpoints=endpoints, plugin_auth=bool(args.plugin_auth))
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
    command = ["--standalone"]
    if args.debug_opencode:
        command.extend(["--log-level", "debug", "--print-logs"])
    command.extend(["run", "--archived", "--title", "Documentation benchmark",
                    "--format", "json", "--model", model, "--", prompt])
    start = time.monotonic()
    with (run / "events.jsonl").open("wb") as events, (run / "stderr.txt").open("wb") as stderr:
        exit_code, timed_out = invoke(args, room, command, model.split("/", 1)[0], events, stderr)
    duration = round(time.monotonic() - start, 3)
    answer, telemetry = read_events((run / "events.jsonl").read_text(encoding="utf-8", errors="replace"))
    if args.auth_db or args.plugin_auth:
        refreshed = room / "refresh" / "opencode.db"
        plugin_refreshed = room / "refresh" / "oc-codex-multi-auth-accounts.json"
        if args.auth_db and refreshed.is_file() and valid_auth_snapshot(refreshed, model.split("/", 1)[0]):
            os.replace(refreshed, args.auth_db)
        elif args.plugin_auth and plugin_refreshed.is_file() and valid_plugin_snapshot(plugin_refreshed):
            os.replace(plugin_refreshed, args.plugin_auth / "oc-codex-multi-auth-accounts.json")
        elif telemetry["auth_refresh_updated"] is not False:
            telemetry["auth_refresh_updated"] = False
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
    auth_ready = not (args.auth_db or args.plugin_auth) or telemetry["auth_refresh_updated"] is True
    return meta["status"], auth_ready


def dollars(value):
    try:
        amount = Decimal(value)
        if amount.is_finite() and amount >= 0:
            return amount
    except InvalidOperation:
        pass
    raise argparse.ArgumentTypeError("expected a finite, nonnegative USD amount")


def valid_auth_snapshot(path, provider):
    try:
        database = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        credentials = database.execute(
            "SELECT count(*) FROM credential WHERE integration_id=? AND active=1", (provider,)
        ).fetchone()[0]
        total = database.execute("SELECT count(*) FROM credential").fetchone()[0]
        sessions = database.execute("SELECT count(*) FROM session_v2").fetchone()[0]
        projects = database.execute("SELECT count(*) FROM project").fetchone()[0]
        database.close()
        return credentials == total == 1 and sessions == 0 and projects == 0
    except (sqlite3.Error, OSError):
        return False


def valid_plugin_snapshot(path):
    try:
        pool = json.loads(path.read_text(encoding="utf-8"))
        return (isinstance(pool.get("accounts"), list) and len(pool["accounts"]) == 1
                and pool.get("activeIndex") == 0
                and all(isinstance(account.get("refreshToken"), str)
                        and isinstance(account.get("accessToken"), str)
                        for account in pool["accounts"]))
    except (ValueError, OSError, TypeError):
        return False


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
    parser.add_argument("--endpoint", action="append", required=True,
                        help="one explicitly allowed HTTPS hostname; repeat only for required auth refresh")
    parser.add_argument("--credential-env", action="append", default=[])
    parser.add_argument("--auth-db", type=Path,
                        help="private, minimal OpenCode auth-only SQLite snapshot (never the full desktop DB)")
    parser.add_argument("--plugin-auth", type=Path,
                        help="private single-account oc-codex-multi-auth pool JSON (not OpenCode auth DB)")
    parser.add_argument("--debug-opencode", action="store_true",
                        help="capture verbose private CLI/server logs for one isolated diagnostic run")
    parser.add_argument("--billing-basis", required=True)
    parser.add_argument("--max-budget-usd", type=dollars, required=True)
    parser.add_argument("--reserve-per-run-usd", type=dollars, required=True)
    behavior = parser.add_mutually_exclusive_group()
    behavior.add_argument("--fail-fast", action="store_true")
    behavior.add_argument("--keep-going", action="store_true")
    args = parser.parse_args()
    if sys.platform != "linux" or args.repeat < 1 or args.timeout < 1:
        parser.error("use a Linux Docker host with positive repeat and timeout")
    if (len(args.endpoint) > 8 or len(set(args.endpoint)) != len(args.endpoint)
            or any(not re.fullmatch(r"[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", host)
                   for host in args.endpoint)):
        parser.error("endpoints must be 1-8 unique DNS hostnames")
    if (len({tier for tier, _ in args.model}) != len(args.model)
            or any(not re.fullmatch(r"[\w.-]+/[\w./:-]+(#[\w.-]+)?", mid) for _, mid in args.model)):
        parser.error("specify one exact provider/model[#variant] per distinct tier")
    credential_names = {"ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OPENCODE_API_KEY", "OPENROUTER_API_KEY"}
    if set(args.credential_env) - credential_names or any(not os.environ.get(n) for n in args.credential_env):
        parser.error("only explicitly allowed provider API key variables already set in the shell may be forwarded")
    if args.auth_db and args.plugin_auth:
        parser.error("choose either --auth-db or --plugin-auth, not both")
    if args.plugin_auth:
        args.plugin_auth = args.plugin_auth.resolve(strict=True)
        if not args.plugin_auth.is_file():
            parser.error("--plugin-auth must be a regular single-account pool file")
        if not valid_plugin_snapshot(args.plugin_auth):
            parser.error("--plugin-auth must contain exactly one active account with OAuth fields")
    if args.auth_db:
        args.auth_db = args.auth_db.resolve(strict=True)
        if not args.auth_db.is_file() or args.credential_env:
            parser.error("--auth-db must be one regular file and cannot be combined with API-key forwarding")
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
        "image_id": image_id, "endpoints": args.endpoint, "fixture_digest": digest(inputs / "fixtures"),
        "candidate_definitions_sha256": sha256((inputs / "candidates.json").read_bytes()),
        "scenarios_sha256": sha256((inputs / "scenarios.json").read_bytes()),
        "ground_truth_sha256": sha256((inputs / "judging/expected.md").read_bytes()),
        "pins": PINS, "billing_basis": args.billing_basis,
        "reserved_per_run_usd": str(args.reserve_per_run_usd),
    }
    if args.plugin_auth:
        provenance.update(
            auth_adapter="oc-codex-multi-auth",
            auth_adapter_version=CODEX_AUTH_ADAPTER_VERSION,
            auth_adapter_lock_sha256=sha256(
                (ROOT / "opencode-plugin-package-lock.json").read_bytes()
            ),
            reasoning_setting="medium",
            service_tier="default",
            plugin_accounts_in_container=1,
        )
    reserved = Decimal(0)
    failed = False
    source_plugin_auth = args.plugin_auth
    with tempfile.TemporaryDirectory(prefix="docs-relay-") as scratch:
        room = Path(scratch)
        room.chmod(0o711)
        if args.auth_db:
            working_auth = room / "working-auth.db"
            shutil.copyfile(args.auth_db, working_auth)
            working_auth.chmod(0o600)
            args.auth_db = working_auth
        if args.plugin_auth:
            plugin_dir = room / "plugin-auth"
            plugin_dir.mkdir(mode=0o700)
            shutil.copyfile(args.plugin_auth, plugin_dir / "oc-codex-multi-auth-accounts.json")
            (plugin_dir / "oc-codex-multi-auth-accounts.json").chmod(0o600)
            args.plugin_auth = plugin_dir
        servers = []
        try:
            for host in args.endpoint:
                socket_path = room / f"{host}.sock"
                server = UnixRelay(socket_path, host)
                socket_path.chmod(0o666)
                Thread(target=server.serve_forever, daemon=True).start()
                servers.append(server)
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
                status, auth_ready = run_one(
                    args, room, inputs, tier, model, candidate, scenario, repeat, provenance
                )
                if status != "completed":
                    failed = True
                    if not args.keep_going:
                        break
                if not auth_ready:
                    print("Stopping: refreshed provider credential was not safely retained.", flush=True)
                    failed = True
                    break
        finally:
            for server in servers:
                server.shutdown()
                server.server_close()
            if source_plugin_auth and args.plugin_auth and args.plugin_auth.is_dir():
                refreshed = args.plugin_auth / "oc-codex-multi-auth-accounts.json"
                if valid_plugin_snapshot(refreshed):
                    shutil.copyfile(refreshed, source_plugin_auth)
                    source_plugin_auth.chmod(0o600)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
