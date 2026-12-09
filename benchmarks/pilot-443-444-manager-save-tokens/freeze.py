#!/usr/bin/env python3
"""Hash every frozen file of the experiment, or check that none changed.

  python3 freeze.py write    # after the last edit, before the first scored run
  python3 freeze.py check    # run.py calls this for any run that includes the test or gate split
Frozen: arms.json, plan.json, PREAMBLE.md, AUTHORING.md, compact.txt, grade.py, run.py, score.py,
validate.py, harness/*, cases/{test,gate}/*, examples/{test,gate}.json, pool-test.json, pool-test-r2.json, pool-test-r3.json, retired-r3.json, sizes-r3.json.
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = ["arms.json", "plan.json", "PREAMBLE.md", "AUTHORING.md", "compact.txt", "grade.py", "run.py", "score.py", "validate.py",
         "pool-test.json", "pool-test-r2.json", "pool-test-r3.json", "retired-r3.json", "sizes-r3.json", "examples/test.json", "examples/gate.json"]
GLOBS = ["harness/*", "cases/test/*.json", "cases/gate/*.json"]


def digests():
    paths = [HERE / f for f in FILES] + [p for g in GLOBS for p in sorted(HERE.glob(g))]
    return {str(p.relative_to(HERE)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths if p.is_file()}


def check():
    want = json.loads((HERE / "frozen.json").read_text(encoding="utf-8"))
    have = digests()
    problems = [f"{k}: changed" for k in want if have.get(k) != want[k]] + [f"{k}: added after the freeze" for k in have if k not in want]
    return problems


if __name__ == "__main__":
    if sys.argv[1:] == ["write"]:
        (HERE / "frozen.json").write_text(json.dumps(digests(), indent=1) + "\n", encoding="utf-8")
        print(f"froze {len(digests())} files")
    elif sys.argv[1:] == ["check"]:
        bad = check()
        print("\n".join(bad) if bad else "frozen files unchanged")
        sys.exit(1 if bad else 0)
    else:
        sys.exit(__doc__)
