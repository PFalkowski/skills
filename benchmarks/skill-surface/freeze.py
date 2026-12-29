"""Freeze the suite: the SHA-256 of every file that decides a score, written to frozen.json.

  python3 freeze.py write     # once, before any scored session
  python3 freeze.py check     # run.py does this before any test or gate session
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FROZEN = HERE / "frozen.json"
FILES = ["PREAMBLE.md", "arms.json", "third-party.json", "surface.py", "grade.py", "run.py", "score.py", "harness/shim.py",
         "harness/guard.py", "AUTHORING.md", "author.py", "make_dev.py", "make_experiments.py",
         "cases/route-dev.json", "cases/route-dev2.json", "cases/route-test.json",
         "experiment-route.json", "experiment-route-opus.json", "../../benchmark-skill/scripts/efficient.py"]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write():
    FROZEN.write_text(json.dumps({f: digest(HERE / f) for f in FILES}, indent=1) + "\n", encoding="utf-8")


def check():
    if not FROZEN.exists():
        return ["frozen.json is missing"]
    frozen = json.loads(FROZEN.read_text(encoding="utf-8"))
    return [f"{f} changed" for f, h in frozen.items() if not (HERE / f).exists() or digest(HERE / f) != h]


if __name__ == "__main__":
    if sys.argv[1] == "write":
        write()
    problems = check()
    print("\n".join(problems) or "frozen files match")
    sys.exit(1 if problems else 0)
