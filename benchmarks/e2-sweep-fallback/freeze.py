#!/usr/bin/env python3
"""Hash every frozen file of the experiment, or check that none changed.

  python3 freeze.py write    # after the last edit, before the first scored session
  python3 freeze.py check    # run.py calls this before every scored session and refuses to run if anything changed

Frozen: the claim and the run plan (plan.md), the two experiment files, the sizing inputs and results, the scorer (e2score.py), efficient.py of
benchmark-skill, the harness (run.py, scored.py, spend.py, build.py, worlds.py, edits.py, grade.py, validate.py, harness/*), the preamble, the arm pins, the
authoring instructions and the sampling scripts, and every held-out case (cases/test/*), which holds its key, with the pool record that names the seed.
Also frozen: arm-b-e2.md (arm B, written blind before the freeze; scored.py also pins its paragraph sha256) and looks.json (the cells of every look of both
models). check_commit() compares frozen.json with the one in the named freeze commit. README.md, the tests and the dev cases are not inputs of a scored session.
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = ["plan.md", "arms.json", "PREAMBLE.md", "AUTHORING.md", "grade.py", "build.py", "worlds.py", "edits.py", "run.py", "scored.py", "spend.py",
         "freeze.py", "e2score.py", "size_staged.py", "make_experiments.py", "validate.py", "verify_isolation.py", "author.py", "sample.py",
         "pool-test.json", "arm-b-e2.md", "looks.json", "experiment-sonnet.json", "experiment-opus.json", "sizing-final-sonnet.json", "sizing-final-opus.json",
         "sizing-final-sonnet-result.json", "sizing-final-opus-result.json", "../../benchmark-skill/scripts/efficient.py"]
GLOBS = ["harness/*", "cases/test/*.json"]
UNFROZEN = []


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


def check_commit(commit, root=HERE):
    """Problems when frozen.json of the checkout is not byte for byte the one in the freeze commit, or the commit is not an ancestor of HEAD."""
    git = lambda *a: subprocess.run(["git", "-C", str(root), *a], capture_output=True)
    shown = git("show", f"{commit}:./frozen.json")
    if shown.returncode:
        return [f"freeze commit {commit}: no frozen.json there"]
    problems = [] if shown.stdout == (root / "frozen.json").read_bytes() else [f"frozen.json differs from the one in freeze commit {commit}"]
    if git("merge-base", "--is-ancestor", commit, "HEAD").returncode:
        problems.append(f"freeze commit {commit} is not an ancestor of HEAD")
    return problems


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
