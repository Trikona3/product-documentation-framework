"""Relay TLS to one fixed endpoint; start OpenCode inside a networkless container."""
from ipaddress import ip_address
import json
import os
from pathlib import Path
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
                    key.data.sendall(data)
                else:
                    selector.unregister(key.fileobj)
                    key.data.shutdown(socket.SHUT_WR)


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

    def connect(self):
        upstream = socket.socket(socket.AF_UNIX)
        try:
            upstream.connect("/relay/inference.sock")
        except OSError:
            upstream.close()
            raise
        return upstream


def run_opencode(command, env):
    cli = ["/usr/local/bin/opencode"]
    if "run" not in command[:2]:
        return subprocess.run(cli + command, env=env, stdin=subprocess.DEVNULL).returncode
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
    exported = subprocess.run(
        cli + ["--standalone", "session", "export", session_ids.pop()],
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


def main():
    request = json.load(sys.stdin)
    os.umask(0o077)
    home = Path("/tmp/home")
    for directory in (home, Path("/tmp/work")):
        directory.mkdir()
    config = home / ".config" / "opencode"
    config.mkdir(parents=True)
    (config / "opencode.json").write_text(json.dumps(request["config"]), encoding="utf-8")
    os.chdir("/tmp/work")
    env = {name: os.environ[name] for name in request["credential_env"] if name in os.environ}
    env.update(PATH="/usr/local/bin:/usr/bin:/bin", HOME=str(home), LANG="C.UTF-8",
               XDG_CONFIG_HOME=str(config.parent))
    with LoopbackRelay(("127.0.0.1", 443), RelayHandler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        return run_opencode(request["command"], env)


if __name__ == "__main__":
    raise SystemExit(main())
