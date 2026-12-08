"""Relay TLS to one fixed endpoint; start OpenCode inside a networkless container."""
from ipaddress import ip_address
import json
import os
from pathlib import Path
import shutil
import sqlite3
import selectors
import socket
import socketserver
import subprocess
import sys
from threading import Thread


def relay(first, second):
    with selectors.DefaultSelector() as selector:
        selector.register(first, selectors.EVENT_READ, second)
        selector.register(second, selectors.EVENT_READ, first)
        while selector.get_map():
            ready = selector.select(timeout=300)
            if not ready:
                return
            for key, _ in ready:
                data = key.fileobj.recv(65536)
                if data:
                    try:
                        key.data.sendall(data)
                    except (BrokenPipeError, ConnectionResetError):
                        return
                else:
                    selector.unregister(key.fileobj)
                    try:
                        key.data.shutdown(socket.SHUT_WR)
                    except (OSError, ConnectionError):
                        return


class RelayHandler(socketserver.BaseRequestHandler):
    def handle(self):
        with self.server.connect() as upstream:
            relay(self.request, upstream)


class UnixRelay(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True

    def __init__(self, path, host):
        super().__init__(str(path), RelayHandler)
        self.host = host

    def connect(self):
        for family, kind, protocol, _, address in socket.getaddrinfo(
            self.host, 443, type=socket.SOCK_STREAM
        ):
            if not ip_address(address[0]).is_global:
                continue
            upstream = socket.socket(family, kind, protocol)
            upstream.settimeout(20)
            try:
                upstream.connect(address)
            except OSError:
                upstream.close()
                continue
            upstream.settimeout(300)
            return upstream
        raise OSError("No public address for the configured inference endpoint could be reached")


class LoopbackRelay(socketserver.ThreadingTCPServer):
    daemon_threads = True

    def __init__(self, address, socket_path):
        super().__init__(address, RelayHandler)
        self.socket_path = socket_path

    def connect(self):
        upstream = socket.socket(socket.AF_UNIX)
        try:
            upstream.connect(self.socket_path)
        except OSError:
            upstream.close()
            raise
        return upstream


def run_opencode(command, env, expected_model=None, has_auth=False):
    cli = ["/usr/local/bin/opencode"]
    if "run" not in command:
        return subprocess.run(cli + command, env=env, stdin=subprocess.DEVNULL).returncode
    if has_auth:
        try:
            auth = subprocess.run(cli + ["--standalone", "auth", "list"], env=env,
                                  stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True, timeout=8)
            provider = expected_model.split("/", 1)[0] if expected_model else ""
            connected = auth.returncode == 0 and provider.lower() in auth.stdout.lower()
            auth_code = auth.returncode
        except subprocess.TimeoutExpired:
            connected, auth_code = False, None
        # Only report booleans, never provider account labels or credential material.
        print(json.dumps({"type": "benchmark_auth_preflight",
                          "provider_connected": connected,
                          "auth_exit_code": auth_code}), flush=True)
    session_ids = set()
    with subprocess.Popen(cli + command, env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE) as process:
        for line in process.stdout:
            sys.stdout.buffer.write(line)
            sys.stdout.buffer.flush()
            try:
                session = json.loads(line).get("sessionID")
            except (ValueError, AttributeError):
                continue
            if isinstance(session, str):
                session_ids.add(session)
        code = process.wait()
    if code:
        return code
    if len(session_ids) != 1:
        print(json.dumps({"type": "benchmark_model_observation", "models": [],
                          "error": "Expected one CLI session"}))
        return code
    session_id = session_ids.pop()
    print(json.dumps({"type": "benchmark_session_observation", "session_id": session_id}), flush=True)
    exported = subprocess.run(
        cli + ["--standalone", "session", "export", session_id],
        env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
    )
    try:
        if exported.returncode:
            raise ValueError("Session export failed")
        messages = json.loads(exported.stdout)["messages"]
        models = [message["model"] for message in messages if message["type"] == "assistant"]
        observation = {
            "models": sorted({f"{model['providerID']}/{model['id']}" for model in models}),
            "variants": sorted({model["variant"] for model in models if model.get("variant")}),
        }
    except (ValueError, KeyError, TypeError):
        observation = {"models": [], "error": "Could not decode assistant model from CLI session export"}
    print(json.dumps({"type": "benchmark_model_observation", **observation}))
    return code


def stage_refreshed_auth(database, provider, destination="/refresh/opencode.db"):
    """Copy forward only a rotated provider credential, never session or project rows."""
    connection = sqlite3.connect(database)
    try:
        active = connection.execute(
            "SELECT id FROM credential WHERE integration_id=? AND active=1 "
            "ORDER BY time_updated DESC LIMIT 1", (provider,),
        ).fetchone()
        if active is None:
            raise ValueError("No active provider credential")
        tables = connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND sql IS NOT NULL"
        ).fetchall()
        for (table,) in tables:
            if table not in {"credential", "migration"}:
                escaped = table.replace('"', '""')
                connection.execute(f'DELETE FROM "{escaped}"')
        connection.execute(
            "DELETE FROM credential WHERE integration_id != ? OR id != ?", (provider, active[0])
        )
        connection.commit()
        connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        connection.execute("PRAGMA journal_mode=DELETE")
        connection.execute("VACUUM")
    finally:
        connection.close()
    refreshed = Path(destination)
    shutil.copyfile(database, refreshed)
    refreshed.chmod(0o600)


def main():
    request = json.load(sys.stdin)
    os.umask(0o077)
    home = Path("/tmp/home")
    for directory in (home, Path("/tmp/work")):
        directory.mkdir()
    config = home / ".config" / "opencode"
    config.mkdir(parents=True)
    (config / "opencode.json").write_text(json.dumps(request["config"]), encoding="utf-8")
    data = home / ".local" / "share" / "opencode"
    data.mkdir(parents=True)
    if request.get("plugin_auth"):
        plugin_data = home / ".opencode"
        plugin_data.mkdir(exist_ok=True)
        shutil.copyfile("/plugin-auth/oc-codex-multi-auth-accounts.json",
                        plugin_data / "oc-codex-multi-auth-accounts.json")
        (plugin_data / "oc-codex-multi-auth-accounts.json").chmod(0o600)
        (plugin_data / "openai-codex-auth-config.json").write_text(json.dumps({
            "rotationStrategy": "sticky",
            "spendCredits": False,
            "retryProfile": "conservative",
            "retryBudgetOverrides": {
                "authRefresh": 1, "network": 0, "server": 0,
                "rateLimitShort": 0, "rateLimitGlobal": 0, "emptyResponse": 0,
            },
            "retryAllAccountsRateLimited": False,
            "retryAllAccountsMaxRetries": 0,
            "unsupportedCodexPolicy": "strict",
            "models": {
                model: {"options": {"reasoningEffort": "medium", "serviceTier": "default"}}
                for model in ("gpt-6-luna", "gpt-6.2-sol")
            },
            "credentialSnapshots": False,
            "autoUpdate": False,
            "quotaNotifications": {"enabled": False, "autoProtectCredits": False},
        }), encoding="utf-8")
    if request.get("auth_db"):
        # Copy only the runner-staged auth snapshot; keep session writes in private storage.
        shutil.copyfile("/credential/opencode.db", data / "opencode.db")
    os.chdir("/tmp/work")
    env = {name: os.environ[name] for name in request["credential_env"] if name in os.environ}
    env.update(PATH="/usr/local/bin:/usr/bin:/bin", HOME=str(home), LANG="C.UTF-8",
               XDG_CONFIG_HOME=str(config.parent), OPENCODE_DB=str(data / "opencode.db"))
    if request.get("plugin_auth"):
        env.update(CODEX_AUTH_PER_PROJECT_ACCOUNTS="0", CODEX_AUTH_SPEND_CREDITS="0",
                   CODEX_AUTH_RETRY_ALL_RATE_LIMITED="0", CODEX_AUTH_DISABLE_GPT6_AUTO_FALLBACK="1",
                   CODEX_AUTH_SYNC_CODEX_CLI="0", CODEX_AUTH_AUTO_UPDATE="0",
                   CODEX_AUTH_CREDENTIAL_SNAPSHOTS="0", OPENCODE_SKIP_EMAIL_HYDRATE="1")
    servers = []
    try:
        for hostname, address in request["endpoints"]:
            server = LoopbackRelay((address, 443), f"/relay/{hostname}.sock")
            Thread(target=server.serve_forever, daemon=True).start()
            servers.append(server)
        code = run_opencode(request["command"], env, request.get("expected_model"),
                            bool(request.get("auth_db")))
        expected_model = request.get("expected_model")
        if request.get("auth_db") and expected_model and "run" in request["command"]:
            try:
                stage_refreshed_auth(data / "opencode.db", expected_model.split("/", 1)[0])
                print(json.dumps({"type": "benchmark_auth_refresh", "updated": True}), flush=True)
            except (OSError, sqlite3.Error, ValueError):
                print(json.dumps({"type": "benchmark_auth_refresh", "updated": False,
                                  "error": "Could not stage an auth-only credential update"}), flush=True)
        if request.get("plugin_auth") and expected_model and "run" in request["command"]:
            try:
                pool = json.loads((plugin_data / "oc-codex-multi-auth-accounts.json").read_text())
                if (not isinstance(pool.get("accounts"), list) or len(pool["accounts"]) != 1
                        or pool.get("activeIndex") != 0
                        or any(not isinstance(account.get("refreshToken"), str)
                               or not isinstance(account.get("accessToken"), str)
                               for account in pool["accounts"])):
                    raise ValueError("Not a single-account auth pool")
                refreshed = Path("/refresh/oc-codex-multi-auth-accounts.json")
                shutil.copyfile(plugin_data / "oc-codex-multi-auth-accounts.json", refreshed)
                refreshed.chmod(0o600)
                print(json.dumps({"type": "benchmark_auth_refresh", "updated": True}), flush=True)
            except (OSError, ValueError, TypeError):
                print(json.dumps({"type": "benchmark_auth_refresh", "updated": False,
                                  "error": "Could not stage refreshed single-account pool"}), flush=True)
        return code
    finally:
        for server in servers:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    raise SystemExit(main())
