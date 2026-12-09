"""Print the Codex app-server model catalog. Catalog membership is not an execution test."""
import json
import subprocess


def main():
    with subprocess.Popen(["codex", "app-server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True) as process:
        try:
            for message in (
                {"id": 1, "method": "initialize",
                 "params": {"clientInfo": {"name": "documentation_benchmark", "version": "0.1"}}},
                {"method": "initialized"},
                {"id": 2, "method": "model/list", "params": {"includeHidden": False}},
            ):
                process.stdin.write(json.dumps(message) + "\n")
            process.stdin.flush()
            for line in process.stdout:
                reply = json.loads(line)
                if reply.get("id") == 2:
                    if "error" in reply:
                        raise RuntimeError(reply["error"])
                    for model in reply["result"]["data"]:
                        print(model["id"], "(default)" if model.get("isDefault") else "")
                    return
            raise RuntimeError("Codex app-server closed before listing models")
        finally:
            process.terminate()


if __name__ == "__main__":
    main()
