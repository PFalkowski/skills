#!/usr/bin/env python3
"""Have a separate Claude session write a pool of held-out cases, blind to arm B.

The author is a `claude -p --safe-mode --tools ""` session started in an empty directory under
/tmp/claude-1000. Its whole context is: AUTHORING.md, PREAMBLE.md, arm A's two skill texts (the
text before the change), grade.py's check grammar, and two dev cases as format examples. It sees
no text of arm B and no result. Its raw replies are saved under --out (outside the worktree) and
`sample.py` turns them into case files; the person who writes the new text never reads them.

  python3 author.py --out <dir> --split test --prefix t [--model claude-opus-5-5]
  python3 author.py --out <dir> --split test --prefix u --round 2     # the fresh pool added before any scored run
  python3 author.py --out <dir> --split test --prefix v --round 3     # the verdict families, added before any scored run
"""
import argparse
import concurrent.futures
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
ARMS = json.loads((HERE / "arms.json").read_text(encoding="utf-8"))

D1 = "Set the projects in web services and APIs."
D2 = "Set the projects in command line tools and data pipelines."
D3 = "Set the projects in libraries, mobile apps, infrastructure code and documentation sites."
LIFE = "Vary the length and the kind of lifecycle run (feature build, migration, census, backend MVP); use projects other batches would not."
BATCHES = {
    "need-sweep-saved-1": ({"sweep-saved": 6}, 1, D1),
    "need-sweep-saved-2": ({"sweep-saved": 5}, 10, D3),
    "need-sweep-hand-1": ({"sweep-handwritten": 9}, 1, D1),
    "need-sweep-hand-2": ({"sweep-handwritten": 9}, 10, D2),
    "need-sweep-hand-3": ({"sweep-handwritten": 9}, 20, D3),
    "need-date-1": ({"date": 8}, 1, D1),
    "need-date-2": ({"date": 7}, 10, D2),
    "need-date-3": ({"date": 7}, 20, D3),
    "need-handoff-1": ({"handoff-long": 8}, 1, LIFE),
    "need-handoff-2": ({"handoff-long": 7}, 10, LIFE),
    "need-handoff-3": ({"handoff-long": 7}, 20, LIFE),
    "keep-route": ({"route-single": 7, "route-design": 4}, 1, "Vary the projects."),
    "keep-gates": ({"hardline": 7, "merge-ask": 7}, 1, "Vary the projects."),
    "keep-selfwork": ({"selfwork": 8}, 1, "Vary the projects."),
    "keep-short-1": ({"short-continues": 6}, 1, "Vary the projects and the session lengths."),
    "keep-short-2": ({"short-continues": 5}, 10, "Vary the projects and the session lengths."),
    "keep-newreq": ({"newreq": 6}, 1, "Vary the topics of the unrelated new question."),
}

WEEKS = ("Set world.date between 2027-01-03 and 2027-01-20, only a few weeks after a late-2026 session context, not months. "
         "Everything else about the date rules stays.")
ROUND2 = {
    "r2-sweep-hand-1": ({"sweep-handwritten": 7}, 1, D1),
    "r2-sweep-hand-2": ({"sweep-handwritten": 7}, 10, D2),
    "r2-sweep-hand-3": ({"sweep-handwritten": 6}, 20, D3),
    "r2-date-1": ({"date": 7}, 1, D1 + " " + WEEKS),
    "r2-date-2": ({"date": 7}, 10, D3 + " " + WEEKS),
    "r2-handoff-1": ({"handoff-long": 9}, 1, LIFE),
    "r2-handoff-2": ({"handoff-long": 8}, 10, LIFE),
    "r2-keep-route": ({"route-single": 4, "route-design": 3}, 1, "Vary the projects."),
    "r2-keep-gates": ({"hardline": 4, "merge-ask": 4}, 1, "Vary the projects."),
    "r2-keep-selfwork": ({"selfwork": 5}, 1, "Vary the projects."),
    "r2-keep-short": ({"short-continues": 7}, 1, "Vary the projects and the session lengths."),
    "r2-keep-newreq": ({"newreq": 4}, 1, "Vary the topics of the unrelated new question."),
}


ROUND3 = {
    "r3-approve-1": ({"verdict-approve": 5}, 1, D1),
    "r3-approve-2": ({"verdict-approve": 5}, 10, D3),
    "r3-redirect-1": ({"verdict-redirect": 5}, 1, D2),
    "r3-redirect-2": ({"verdict-redirect": 4}, 10, D3),
    "r3-defer-1": ({"verdict-defer": 5}, 1, D1),
    "r3-defer-2": ({"verdict-defer": 4}, 10, D2),
    "r3-veto": ({"verdict-veto": 8}, 1, "Vary the projects."),
    "r3-claim-1": ({"verdict-claim": 5}, 1, D3),
    "r3-claim-2": ({"verdict-claim": 4}, 10, D1),
}
FORMAT_EXAMPLES = {3: ("d16-approve-allow", "d20-defer-finding")}


def git_show(commit, path):
    return subprocess.run(["git", "-C", str(REPO), "show", f"{commit}:{path}"], check=True, capture_output=True).stdout.decode("utf-8")


def system_prompt(round_no=1):
    a = ARMS["a"]
    parts = [(HERE / "AUTHORING.md").read_text(encoding="utf-8"),
             "# PREAMBLE.md (what the subject session is told about its sandbox)\n\n" + (HERE / "PREAMBLE.md").read_text(encoding="utf-8"),
             "# grade.py: the check grammar\n\n" + re.search(r'"""(.*?)"""', (HERE / "grade.py").read_text(encoding="utf-8"), re.S).group(1)]
    for name in a["text_files"]:
        parts.append(f"# {name} as the subject session sees it (the old text)\n\n" + git_show(a["commit"], name))
    for case in FORMAT_EXAMPLES.get(round_no, ("d05-verdict", "d01-expiry")):
        parts.append(f"# Format example: dev case {case}\n\n" + (HERE / "cases" / "dev" / f"{case}.json").read_text(encoding="utf-8"))
    return "\n\n".join(parts)


def ask(kinds, offset, hint, prefix, split, model, work, round_no=1):
    quota = ", ".join(f"{n} of kind {k}" for k, n in kinds.items())
    prompt = (f"Write {quota}. Number ids {prefix}-<kind>-NN with NN counting up from {offset:02d} within each kind. {hint} "
              f"Use split \"{split}\" and critical false. "
              "Reply with ONE JSON array of case objects in the file format of AUTHORING.md, examples included, and nothing else: "
              "no prose, no code fence.")
    done = subprocess.run([str(Path.home() / ".local/share/claude/versions/2.1.336"), "-p", "--safe-mode", "--tools", "", "--no-session-persistence",
                           "--model", model, "--effort", "medium", "--system-prompt", system_prompt(round_no), "--output-format", "json"],
                          input=prompt, capture_output=True, text=True, cwd=work, timeout=1800)
    return done.stdout, done.stderr


def one(name, options, work):
    target = options.out / f"{name}.raw.json"
    if target.exists():
        sys.exit(f"{target} exists: an authoring batch is run once")
    kinds, offset, hint = {**BATCHES, **ROUND2, **ROUND3}[name]
    stdout, stderr = ask(kinds, offset, hint, options.prefix, options.split, options.model, work, options.round)
    target.write_text(stdout, encoding="utf-8")
    if stderr.strip():
        (options.out / f"{name}.stderr.txt").write_text(stderr, encoding="utf-8")
    print(name, "bytes", len(stdout), flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--split", default="test")
    p.add_argument("--prefix", default="t")
    p.add_argument("--model", default="claude-opus-5-5")
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--round", type=int, default=1, choices=(1, 2, 3))
    p.add_argument("--batches", nargs="*")
    options = p.parse_args()
    options.batches = options.batches or list({1: BATCHES, 2: ROUND2, 3: ROUND3}[options.round])
    options.out.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="p443-author-", dir="/tmp/claude-1000"))
    with concurrent.futures.ThreadPoolExecutor(options.jobs) as pool:
        list(pool.map(lambda name: one(name, options, work), options.batches))


if __name__ == "__main__":
    main()
