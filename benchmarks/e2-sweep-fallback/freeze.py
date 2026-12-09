#!/usr/bin/env python3
"""Hash every frozen file of the experiment, or check that none changed.

  python3 freeze.py write    # after the last edit, before the first scored session
  python3 freeze.py check    # run.py calls this before every scored session and refuses to run if anything changed

Frozen: the claim and the run plan (plan.md), the two experiment files, the sizing inputs and results, the scorer (e2score.py), efficient.py of
benchmark-skill, the harness (run.py, scored.py, spend.py, build.py, worlds.py, edits.py, grade.py, validate.py, harness/*), the preamble, the arm pins, the
authoring instructions and the sampling scripts, and every held-out case (cases/test/*), which holds its key, with the pool record that names the seed.
Not frozen, by design: arm-b-e2.md (the one file written after the freeze, by an agent that has not seen a held-out case); scored.py records its sha256 before the
first scored session and refuses to continue if it changes. README.md, the tests and the dev cases are not inputs of a scored session.
"""
import hashlib
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = ["plan.md", "arms.json", "PREAMBLE.md", "AUTHORING.md", "grade.py", "build.py", "worlds.py", "edits.py", "run.py", "scored.py", "spend.py",
         "freeze.py", "e2score.py", "size_staged.py", "make_experiments.py", "validate.py", "verify_isolation.py", "author.py", "sample.py",
         "pool-test.json", "experiment-sonnet.json", "experiment-opus.json", "sizing-final-sonnet.json", "sizing-final-opus.json",
         "sizing-final-sonnet-result.json", "sizing-final-opus-result.json", "../../benchmark-skill/scripts/efficient.py"]
GLOBS = ["harness/*", "cases/test/*.json"]
UNFROZEN = ["arm-b-e2.md"]


def digests(root=HERE, files=FILES, globs=GLOBS):
    paths = [root / f for f in files] + [p for g in globs for p in sorted(root.glob(g))]
    return {os.path.relpath(p, root): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths if p.is_file()}


def check(root=HERE, files=FILES, globs=GLOBS):
    """Problems found (an empty list when nothing changed). A missing frozen.json is a problem: nothing has been frozen."""
    manifest = root / "frozen.json"
    if not manifest.exists():
        return ["frozen.json: the experiment is not frozen"]
    want = json.loads(manifest.read_text(encoding="utf-8"))["files"]
    have = digests(root, files, globs)
    return ([f"{k}: changed or missing" for k in want if have.get(k) != want[k]] + [f"{k}: added after the freeze" for k in have if k not in want])


def write(root=HERE, files=FILES, globs=GLOBS):
    found = digests(root, files, globs)
    (root / "frozen.json").write_text(json.dumps({"unfrozen_after_freeze": UNFROZEN, "files": found}, indent=1) + "\n", encoding="utf-8")
    return len(found)


if __name__ == "__main__":
    if sys.argv[1:] == ["write"]:
        print(f"froze {write()} files")
    elif sys.argv[1:] == ["check"]:
        bad = check()
        print("\n".join(bad) if bad else "frozen files unchanged")
        sys.exit(1 if bad else 0)
    else:
        sys.exit(__doc__)
