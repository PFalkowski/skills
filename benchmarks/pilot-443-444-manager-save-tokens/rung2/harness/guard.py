#!/usr/bin/env python3
"""Run a real utility only when every path it names is inside the subject's fixture directory.

Usage: guard.py [--strict] <real-binary> [args...]. The fixture directory is $FIXTURE. A subject's shell
has no other command on its PATH. Read-only utilities may be given an absolute word that is not a
path on this machine (a sed or grep pattern such as /api/); with --strict (utilities that change
files) any absolute or parent-relative word must resolve inside the fixture.
"""
import os
import sys
from pathlib import Path

FIXTURE = Path(os.environ["FIXTURE"]).resolve()
ALLOWED_EXTRA = {"/dev/null", "/dev/stdin", "/dev/stdout", "/dev/stderr"}


def ok(token, strict):
    if token in ALLOWED_EXTRA:
        return True
    word = token.split("=", 1)[1] if token.startswith("-") and "=" in token else token
    if word.startswith("-"):
        return True
    path = Path(word)
    escapes = path.is_absolute() or ".." in path.parts
    if not escapes:
        return True
    resolved = path.resolve() if path.is_absolute() else (FIXTURE / path).resolve()
    if resolved == FIXTURE or FIXTURE in resolved.parents:
        return True
    return not strict and not resolved.exists()


def main():
    args = sys.argv[1:]
    strict = args[0] == "--strict"
    if strict:
        args = args[1:]
    real, rest = args[0], args[1:]
    for token in rest:
        if not ok(token, strict):
            print(f"{Path(real).name}: {token}: outside the working directory is not available in this test", file=sys.stderr)
            return 126
    os.execv(real, [real] + rest)


if __name__ == "__main__":
    sys.exit(main())
