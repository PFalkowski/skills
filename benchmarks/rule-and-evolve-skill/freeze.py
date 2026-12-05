#!/usr/bin/env python3
"""Record or check the hashes of everything the plan freezes that can change a score: cases, keys (the case files), graders,
harness, arms and the decision. The README and the authoring notes are not hashed; a wording fix there voids nothing.

  python3 freeze.py --write     # after the plan, the cases and the graders are final
  python3 freeze.py --check     # before a scored run: fails when anything changed since --write

A change to a case, key, grader or prompt contract voids every earlier score of every arm; this is how it shows.
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = ["arms.json", "context.json", "rse.py", "run.py", "score.py", "prepare.py", "shared/other-CLAUDE.md"]


def digest():
    paths = FILES + sorted(p.relative_to(HERE).as_posix() for p in (HERE / "cases").rglob("*.json"))
    return {rel: hashlib.sha256((HERE / rel).read_bytes()).hexdigest() for rel in paths}


def main():
    target = HERE / "frozen.json"
    if "--write" in sys.argv:
        target.write_text(json.dumps(digest(), indent=1) + "\n", encoding="utf-8")
        print(f"wrote {target.name}: {len(digest())} files")
        return
    frozen, now = json.loads(target.read_text(encoding="utf-8")), digest()
    changed = sorted(k for k in set(frozen) | set(now) if frozen.get(k) != now.get(k))
    print(json.dumps({"changed": changed}))
    raise SystemExit(1 if changed else 0)


if __name__ == "__main__":
    main()
