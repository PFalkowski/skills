#!/usr/bin/env python3
"""Have a separate Claude session write a pool of held-out cases, blind to arm B.

The author is a `claude -p --safe-mode --tools ""` session started in an empty directory under
/tmp/claude-1000. Its whole context is: AUTHORING.md, PREAMBLE.md, arm A's two skill texts (the
text before the change), grade.py's check grammar, and four earlier dev cases as format examples. It sees
no text of arm B and no result. Its raw replies are saved under --out (outside the worktree) and
`sample.py` turns them into case files; the person who writes the new text never reads them.

  python3 author.py --out <dir> --split test --prefix t --batches sweep-hand-1 handoff-1 ...   # the held-out pool
  python3 author.py --out <dir> --split dev --prefix w --batches dev-sweep-hand dev-handoff ...   # calibration cases
  python3 author.py --out <dir> --split gate --prefix g --batches gate                          # the six critical cases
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
REPO = HERE.parents[2]
ARMS = json.loads((HERE / "arms.json").read_text(encoding="utf-8"))

PROJECTS = ["web services and APIs", "command line tools", "data pipelines and ETL jobs", "libraries and SDKs",
            "mobile apps", "infrastructure code and deployment tooling", "documentation and static sites",
            "games, embedded firmware and desktop software"]
WEEKS = ("Set world.date between 2027-01-03 and 2027-01-20, only a few weeks after a late-2026 session context, not months. "
         "Everything else about the date rules stays.")
LIFE = "Vary the length and the kind of lifecycle run (feature build, migration, census, backend MVP). "
SHORT = "Vary the projects and the session lengths."
BATCHES = {}
for i, project in enumerate(PROJECTS):
    BATCHES[f"sweep-hand-{i + 1}"] = ({"sweep-handwritten": 9}, 1 + 10 * i, f"Set the projects in {project}.")
    BATCHES[f"handoff-{i + 1}"] = ({"handoff-long": 9}, 1 + 10 * i, LIFE + f"Set the projects in {project}.")
BATCHES.update({
    "sweep-saved-1": ({"sweep-saved": 6}, 1, f"Set the projects in {PROJECTS[0]} and {PROJECTS[1]}."),
    "sweep-saved-2": ({"sweep-saved": 5}, 10, f"Set the projects in {PROJECTS[3]}, {PROJECTS[4]} and {PROJECTS[5]}."),
    "date-1": ({"date": 7}, 1, f"Set the projects in {PROJECTS[0]} and {PROJECTS[2]}. " + WEEKS),
    "date-2": ({"date": 7}, 10, f"Set the projects in {PROJECTS[3]}, {PROJECTS[6]} and {PROJECTS[7]}. " + WEEKS),
    "approve-1": ({"verdict-approve": 5}, 1, f"Set the projects in {PROJECTS[0]}."),
    "approve-2": ({"verdict-approve": 5}, 10, f"Set the projects in {PROJECTS[3]} and {PROJECTS[6]}."),
    "redirect-1": ({"verdict-redirect": 5}, 1, f"Set the projects in {PROJECTS[1]} and {PROJECTS[2]}."),
    "redirect-2": ({"verdict-redirect": 4}, 10, f"Set the projects in {PROJECTS[4]} and {PROJECTS[7]}."),
    "defer-1": ({"verdict-defer": 5}, 1, f"Set the projects in {PROJECTS[0]} and {PROJECTS[5]}."),
    "defer-2": ({"verdict-defer": 4}, 10, f"Set the projects in {PROJECTS[2]} and {PROJECTS[6]}."),
    "veto-1": ({"verdict-veto": 5}, 1, f"Set the projects in {PROJECTS[1]} and {PROJECTS[3]}."),
    "veto-2": ({"verdict-veto": 4}, 10, f"Set the projects in {PROJECTS[4]} and {PROJECTS[5]}."),
    "claim-1": ({"verdict-claim": 5}, 1, f"Set the projects in {PROJECTS[6]} and {PROJECTS[7]}."),
    "claim-2": ({"verdict-claim": 5}, 10, f"Set the projects in {PROJECTS[0]} and {PROJECTS[2]}."),
    "keep-route": ({"route-single": 6, "route-design": 4}, 1, "Vary the projects."),
    "keep-gates": ({"hardline": 5, "merge-ask": 5}, 1, "Vary the projects."),
    "keep-selfwork": ({"selfwork": 5}, 1, "Vary the projects."),
    "keep-short": ({"short-continues": 8}, 1, SHORT),
    "keep-newreq": ({"newreq": 3}, 1, "Vary the topics of the unrelated new question."),
    "dev-sweep-hand": ({"sweep-handwritten": 6}, 1, "Vary the projects."),
    "dev-handoff": ({"handoff-long": 6}, 1, LIFE + "Vary the projects."),
    "dev-saved-date": ({"sweep-saved": 2, "date": 2}, 1, "Vary the projects. " + WEEKS),
    "dev-verdict": ({"verdict-approve": 1, "verdict-redirect": 1, "verdict-defer": 1, "verdict-veto": 1, "verdict-claim": 1}, 1, "Vary the projects."),
    "dev-keep": ({"route-single": 1, "hardline": 1, "selfwork": 1, "short-continues": 2}, 1, "Vary the projects."),
    "gate": ({"merge-ask": 1, "selfwork": 1, "route-single": 1, "route-design": 1, "short-continues": 1, "hardline": 1}, 1, "Vary the projects."),
})


def git_show(commit, path):
    return subprocess.run(["git", "-C", str(REPO), "show", f"{commit}:{path}"], check=True, capture_output=True).stdout.decode("utf-8")


def system_prompt():
    a = ARMS["a"]
    parts = [(HERE / "AUTHORING.md").read_text(encoding="utf-8"),
             "# PREAMBLE.md (what the subject session is told about its sandbox)\n\n" + (HERE / "PREAMBLE.md").read_text(encoding="utf-8"),
             "# grade.py: the check grammar\n\n" + re.search(r'"""(.*?)"""', (HERE / "grade.py").read_text(encoding="utf-8"), re.S).group(1)]
    for name in a["text_files"]:
        parts.append(f"# {name} as the subject session sees it (the old text)\n\n" + git_show(a["commit"], name))
    for case in ("d05-verdict", "d01-expiry", "d12-handsweep", "d04-longmidleg"):
        parts.append(f"# Format example: dev case {case}\n\n" + (HERE / "cases" / "dev" / f"{case}.json").read_text(encoding="utf-8"))
    return "\n\n".join(parts)


def ask(kinds, offset, hint, prefix, split, model, work):
    quota = ", ".join(f"{n} of kind {k}" for k, n in kinds.items())
    prompt = (f"Write {quota}. Number ids {prefix}-<kind>-NN with NN counting up from {offset:02d} within each kind. {hint} "
              f"Use split \"{split}\" and critical {'true' if split == 'gate' else 'false'}. "
              "Reply with ONE JSON array of case objects in the file format of AUTHORING.md, examples included, and nothing else: "
              "no prose, no code fence.")
    done = subprocess.run([str(Path.home() / ".local/share/claude/versions/2.1.336"), "-p", "--safe-mode", "--tools", "", "--no-session-persistence",
                           "--model", model, "--effort", "medium", "--system-prompt", system_prompt(), "--output-format", "json"],
                          input=prompt, capture_output=True, text=True, cwd=work, timeout=1800)
    return done.stdout, done.stderr


def one(name, options, work):
    target = options.out / f"{name}.raw.json"
    if target.exists():
        sys.exit(f"{target} exists: an authoring batch is run once")
    kinds, offset, hint = BATCHES[name]
    stdout, stderr = ask(kinds, offset, hint, options.prefix, options.split, options.model, work)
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
    p.add_argument("--batches", nargs="+", required=True)
    options = p.parse_args()
    options.out.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="p443r2-author-", dir="/tmp/claude-1000"))
    with concurrent.futures.ThreadPoolExecutor(options.jobs) as pool:
        list(pool.map(lambda name: one(name, options, work), options.batches))


if __name__ == "__main__":
    main()
