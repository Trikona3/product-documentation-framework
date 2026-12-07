"""Validate stable requirement IDs and explicit requirement references."""
import argparse
from pathlib import Path
import re
import sys

IDENTIFIER = r"[A-Z][A-Z0-9]*-\d{3,}"
DEFINITION = re.compile(rf"^- \*\*({IDENTIFIER})\*\* — ", re.M)
REFERENCE = re.compile(rf"\[req:({IDENTIFIER})\]")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")


def markdown_body(source):
    fence = None
    for line in source.splitlines():
        marker = FENCE.match(line)
        if fence is None and marker:
            fence = marker[1]
        elif fence is not None and marker and marker[1].startswith(fence) and not marker[2].strip():
            fence = None
        elif fence is None:
            yield line


def validate(root):
    files = sorted(root.rglob("*.md"))
    definitions = {}
    references = []
    errors = [] if files else [f"{root}: no Markdown files"]
    for path in files:
        if path.is_symlink():
            errors.append(f"{path}: symbolic link")
            continue
        body = "\n".join(markdown_body(path.read_text(encoding="utf-8")))
        for identifier in DEFINITION.findall(body):
            if identifier in definitions:
                errors.append(f"{path}: duplicate {identifier} (first in {definitions[identifier]})")
            definitions.setdefault(identifier, path)
        references.extend((path, identifier) for identifier in REFERENCE.findall(body))
    errors.extend(f"{path}: unresolved {identifier}" for path, identifier in references
                  if identifier not in definitions)
    return errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("docs", type=Path)
    errors = validate(parser.parse_args().docs)
    for error in errors:
        print(error, file=sys.stderr)
    sys.exit(bool(errors))
