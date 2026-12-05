#!/usr/bin/env python3
"""Run one held-out case author: a `claude -p` session that sees only the frozen plan, AUTHORING.md, the old text and
the development cases as format examples. It never sees the changed text, any output of arm B, or any pilot result.

  python3 author.py --state <state> --name <author-name> --model opus --brief "<what to write>" --out <dir>

The author works in a fresh directory under /tmp/claude-1000/rse/author/<name>/ with file tools only and writes its case
files into `cases/`. They are copied to --out afterwards. The editor of the changed text never reads them.
"""
import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path

import rse
import run

ROOT = Path("/tmp/claude-1000/rse/author")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--name", required=True)
    parser.add_argument("--model", default="opus")
    parser.add_argument("--brief", required=True)
    parser.add_argument("--out", required=True, type=Path)
    options = parser.parse_args()
    state = options.state.expanduser().resolve()
    arm = rse.read_arm(state / "arms" / "a")
    work = ROOT / options.name
    if work.exists():
        shutil.rmtree(work)
    (work / "cases").mkdir(parents=True)
    (work / "examples").mkdir()
    (work / "PLAN.md").write_text((rse.HERE / "README.md").read_text(encoding="utf-8"), encoding="utf-8")
    (work / "AUTHORING.md").write_text((rse.HERE / "AUTHORING.md").read_text(encoding="utf-8"), encoding="utf-8")
    (work / "old-CLAUDE-section.md").write_text(arm["skills_claude"], encoding="utf-8")
    (work / "old-evolve-skill.md").write_text(arm["evolve"], encoding="utf-8")
    for case in rse.load_cases("dev"):
        (work / "examples" / f"{case['id']}.json").write_text(json.dumps(case, indent=2), encoding="utf-8")
    argv, _ = run.command(options.model)
    prompt = ("You are the author of held-out test cases for a benchmark. Read PLAN.md and AUTHORING.md first, then the old "
              "text and the examples. Your task:\n\n" + options.brief +
              "\n\nWrite one JSON file per case into the `cases/` directory. Write nothing else there.")
    env = {k: v for k, v in os.environ.items() if k not in run.SCRUB}
    done = subprocess.run(argv, input=prompt, cwd=work, env=env, capture_output=True, text=True, timeout=3000)
    (state / "author").mkdir(exist_ok=True)
    (state / "author" / f"{options.name}.jsonl").write_text(done.stdout, encoding="utf-8")
    info = run.read_transcript(state / "author" / f"{options.name}.jsonl")
    bad = [f"{n} outside the fixture: {i.get('file_path') or i.get('path')}" for n, i in info["tool_uses"]
           if (i.get("file_path") or i.get("path")) and not os.path.normpath(os.path.join(work, i.get("file_path") or i.get("path"))).startswith(str(work))]
    options.out.mkdir(parents=True, exist_ok=True)
    written = sorted((work / "cases").glob("*.json"))
    for path in written:
        shutil.copy(path, options.out / path.name)
    print(json.dumps({"written": len(written), "exit": done.returncode, "outside": bad, "init_skills": (info["init"] or {}).get("skills"),
                      "cost_usd": (info["result"] or {}).get("total_cost_usd")}))


if __name__ == "__main__":
    main()
