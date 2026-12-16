#!/usr/bin/env python3
"""Hash every frozen file of the experiment, or check that none changed.

  python3 freeze.py write    # after the last edit, before the first scored run
  python3 freeze.py check    # run.py calls this for any run that includes the test or gate split
Frozen: arms.json, plan.json, edits.py, make_spec.py, plan_alloc.py, plan_designs.py, plan_final.py, spend.py, scored.py, sizing-final-result.json, efficient_pinned.py, sizing.json, sizing-designs.json, experiment-*.json, verify_isolation.py, PREAMBLE.md, AUTHORING.md, compact.txt, grade.py, run.py, score.py,
validate.py, harness/*, cases/{test,gate}/*, examples/{test,gate}.json, pool-test.json, pool-gate.json, sizes.json, sizes-gate.json.
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = ["arms.json", "plan.json", "PREAMBLE.md", "AUTHORING.md", "compact.txt", "grade.py", "run.py", "score.py", "validate.py",
         "pool-test.json", "pool-gate.json", "sizes.json", "sizes-gate.json", "examples/test.json", "examples/gate.json",
         "edits.py", "make_spec.py", "plan_alloc.py", "plan_designs.py", "efficient_pinned.py", "sizing.json", "sizing-designs.json", "experiment-sonnet.json", "experiment-opus.json", "verify_isolation.py",
         "spend.py", "scored.py", "plan_final.py", "sizing-final-result.json"]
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
