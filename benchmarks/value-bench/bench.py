#!/usr/bin/env python3
"""value-bench command line: verify-jail, freeze, verify."""
import argparse
import hashlib
import re
import shutil
import sys
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(HERE))
import harness  # noqa: E402

PLATFORM_FILES = ("harness.py", "stats.py", "bench.py")
HOME_PATH = re.compile(r"(?<![\w.~-])/(home|Users)/[^/\s]|^[dl-][rwxsStT-]{9}[.+@]?\s+\d+\s+\S+\s+\S+\s+\d+", re.M)


def home_path_hits(text):
    return [m.group(0) for m in HOME_PATH.finditer(text)]


def freeze(root, files, out):
    out.write_text("".join(f"{hashlib.sha256((root / f).read_bytes()).hexdigest()}  {f}\n" for f in sorted(files)))


def verify(root, frozen):
    changed = []
    for line in frozen.read_text().splitlines():
        digest, name = line.split("  ", 1)
        path = root / name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            changed.append(name)
    return changed


def adapter_files(adapter):
    folder = HERE / adapter
    own = [p.relative_to(HERE).as_posix() for p in sorted(folder.rglob("*"))
           if p.is_file() and p.suffix in (".py", ".json") and "__pycache__" not in p.parts]
    return [*PLATFORM_FILES, *own]


def verify_jail(state):
    marker = f"vb-{uuid.uuid4().hex[:12]}"
    watched = [harness.REAL_CONFIG, harness.HOME / ".claude.json"]
    before = harness.config_listing(watched)
    problems = harness.verify_jail(state / marker, REPO)
    shutil.rmtree(state / marker)
    problems += harness.listing_problems(before, harness.config_listing(watched), harness.REAL_CONFIG, marker)
    for problem in problems:
        print(f"FAIL {problem}")
    print("verify-jail: " + ("FAILED" if problems else "the jail holds"))
    return 1 if problems else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("verify-jail", "freeze", "verify"))
    parser.add_argument("--adapter", default="memory-palace")
    parser.add_argument("--state", type=Path, default=harness.STATE)
    args = parser.parse_args(argv)
    frozen = HERE / args.adapter / "FROZEN.sha256"
    if args.command == "verify-jail":
        return verify_jail(args.state)
    if args.command == "freeze":
        freeze(HERE, adapter_files(args.adapter), frozen)
        return 0
    changed = verify(HERE, frozen)
    print("\n".join(f"changed since the freeze: {name}" for name in changed) or "frozen files match")
    return 1 if changed else 0


if __name__ == "__main__":
    sys.exit(main())
