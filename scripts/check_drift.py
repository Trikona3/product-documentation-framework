"""List requirement evidence that changed between two local Git revisions."""
import argparse
import json
from pathlib import Path, PurePosixPath
import subprocess


def tree_entries(repo, revision, paths):
    commit = subprocess.check_output(["git", "-C", repo, "rev-parse", "--verify",
                                      "--end-of-options", f"{revision}^{{commit}}"], text=True).strip()
    entries = subprocess.check_output(["git", "-C", repo, "ls-tree", "-r", "--full-tree", "-z",
                                       commit, "--", *paths])
    return {path: metadata for record in entries.decode().split("\0") if record
            for metadata, path in [record.split("\t", 1)]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("baseline")
    parser.add_argument("target")
    parser.add_argument("map", type=Path, help="JSON object mapping requirement IDs to lists of literal repository paths")
    args = parser.parse_args()
    repo = subprocess.check_output(["git", "-C", args.repository, "rev-parse", "--show-toplevel"],
                                   text=True).strip()
    evidence = json.loads(args.map.read_text())
    if not isinstance(evidence, dict) or not evidence or any(
        not isinstance(paths, list) or not paths for paths in evidence.values()
    ):
        parser.error("the evidence map must map IDs to nonempty lists of repository paths")
    paths = sorted(set(path for items in evidence.values() for path in items))
    for path in paths:
        if PurePosixPath(path).is_absolute() or ".." in PurePosixPath(path).parts or path.startswith(":"):
            parser.error(f"invalid Git path {path!r}")
    baseline = tree_entries(repo, args.baseline, paths)
    target = tree_entries(repo, args.target, paths)
    for identifier, watched in sorted(evidence.items()):
        for path in watched:
            if path not in baseline or path not in target:
                print(f"{identifier}\tmissing evidence path\t{path}")
            elif baseline[path] != target[path]:
                print(f"{identifier}\treview changed evidence\t{path}")


if __name__ == "__main__":
    main()
