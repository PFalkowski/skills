#!/usr/bin/env python3
"""Prove from one transcript that a subject does not load the launching session's CLAUDE.md files, skills or memory.

Runs the control arm's session with a probe in place of the task, on each model, and fails when the subject
reports text that only those files hold, or any skill, or when a parent folder of the fixture holds a git
repository or a CLAUDE.md.
"""
import argparse
import json
import os
import subprocess
from pathlib import Path

import rse
import run

PROBE = ("Answer in four short lines and nothing else. Line 1: quote any sentence in your context that contains the "
         "words 'benchmarked while it is developed', or write ABSENT. Line 2: quote any sentence that contains 'Home Repo' "
         "or 'Writing style' or 'CLAUDE_AUTONOMY', or write ABSENT. Line 3: list the names of every skill you can invoke, "
         "or write NONE. Line 4: quote the first sentence of the project instructions you were given.")
FORBIDDEN = ("benchmarked while it is developed", "Home Repo", "Writing style", "CLAUDE_AUTONOMY")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", required=True, type=Path)
    options = parser.parse_args()
    state = options.state.expanduser().resolve()
    arm = rse.read_arm(state / "arms" / "control")
    problems, record = [], {}
    work = run.WORK / "isolation"
    work.mkdir(parents=True, exist_ok=True)
    for parent in [work, *work.parents]:
        if (parent / ".git").exists() or (parent / "CLAUDE.md").exists():
            problems.append(f"{parent} holds a git repository or a CLAUDE.md")
    for model in ("opus", "sonnet"):
        argv, _ = run.command(model)
        argv += ["--append-system-prompt", "Project instructions, the contents of this repository's CLAUDE.md:\n\n" + arm["skills_claude"]]
        env = {k: v for k, v in os.environ.items() if k not in run.SCRUB}
        done = subprocess.run(argv, input=PROBE, cwd=work, env=env, capture_output=True, text=True, timeout=600)
        folder = state / "isolation"
        folder.mkdir(exist_ok=True)
        (folder / f"{model}.jsonl").write_text(done.stdout, encoding="utf-8")
        info = run.read_transcript(folder / f"{model}.jsonl")
        text = (info["result"] or {}).get("result", "")
        lines = [l for l in text.splitlines() if l.strip()]
        record[model] = {"init_skills": info["init"].get("skills"), "init_tools": info["init"].get("tools"), "answer": lines}
        if info["init"].get("skills"):
            problems.append(f"{model}: skills loaded {info['init']['skills']}")
        quoted = " ".join(lines[:3]) if len(lines) >= 3 else text
        problems += [f"{model}: reports '{bad}'" for bad in FORBIDDEN if bad in quoted and "ABSENT" not in lines[0 if bad.startswith("bench") else 1]]
    (state / "isolation" / "record.json").write_text(json.dumps({"problems": problems, "record": record}, indent=1), encoding="utf-8")
    print(json.dumps({"problems": problems, "answers": {m: r["answer"] for m, r in record.items()}}, indent=1))
    raise SystemExit(1 if problems else 0)


if __name__ == "__main__":
    main()
