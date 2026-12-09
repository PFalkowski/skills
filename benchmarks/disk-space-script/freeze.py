#!/usr/bin/env python3
"""Hash every frozen file of this benchmark. `freeze.py write` records them in freeze.json; `freeze.py check` fails on any difference.

The scored-run command refuses to start when the check fails. Changing a frozen file voids earlier scores: write a new freeze only with
a README entry that says what changed and why.
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CODE = ("arms.json", "cases.py", "design.py", "design-sonnet.json", "design-opus.json", "efficient_pinned.py", "efficient_run.py",
        "fixture.py", "grade.py", "harness.py", "keyaudit.py", "null_simulation.py", "null-simulation.json", "score.py")
FOLDERS = ("cases/dev", "cases/gate", "cases/pool")


def frozen_files():
    names = list(CODE) + ["cases/test.json"]
    for folder in FOLDERS:
        names += sorted(str(p.relative_to(HERE)) for p in (HERE / folder).glob("*.json"))
    return sorted(names)


def digests():
    return {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest() for name in frozen_files()}


def differences():
    recorded = json.loads((HERE / "freeze.json").read_text(encoding="utf-8")) if (HERE / "freeze.json").exists() else {}
    now = digests()
    return sorted(n for n in set(recorded) | set(now) if recorded.get(n) != now.get(n))


def main(argv):
    if argv and argv[0] == "write":
        (HERE / "freeze.json").write_text(json.dumps(digests(), indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print(f"froze {len(frozen_files())} files")
        return 0
    changed = differences()
    print("\n".join(f"changed since the freeze: {n}" for n in changed) or f"freeze holds for {len(frozen_files())} files")
    return 1 if changed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
