#!/usr/bin/env python3
"""Run subjects as separate `claude -p` sessions, one per (model, case, arm, trial).

Each session starts in an empty directory outside any repository, with every customization
switched off (`--safe-mode`: no CLAUDE.md, skills, hooks, MCP servers or memory) and no tools, so
the only context is the system prompt this script builds. A subject cannot read the repository,
the live skill install or another arm's text, and cannot touch the network or a file.

An infrastructure error is recorded in the cell and makes the run invalid. There are no retries.
Re-running into the same run folder skips finished cells only to resume an interrupted run.
"""
import argparse
import hashlib
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cases as cases_mod
import prompt as prompt_mod

HERE = Path(__file__).resolve().parent
PLAN = json.loads((HERE / "plan.json").read_text(encoding="utf-8"))
ARMS = ("control", "a", "b")
TIMEOUT_SECONDS = 600


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def arm_files(state, arm):
    if arm == "control":
        return []
    root = state / "arms" / arm
    out = []
    for rel in ("SKILL.md", "references/handover-protocol.md", "references/workflow-mode.md"):
        out.append((rel, (root / rel).read_text(encoding="utf-8")))
    return out


def command(model):
    return ["claude", "-p", "--safe-mode", "--tools", "", "--no-session-persistence", "--model", model,
            "--output-format", "json"]


def run_cell(cell, state, run_dir, workdir):
    out = run_dir / "cells" / cell["split"] / cell["model"] / f"{cell['case']}__{cell['arm']}__{cell['trial']}.json"
    if out.exists():
        return
    system = cell["system"]
    user = cell["user"]
    cmd = command(cell["model"]) + ["--system-prompt", system]
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE_AUTONOMY", "CLAUDE_LOCAL"))}
    started = time.time()
    record = {"case": cell["case"], "split": cell["split"], "model": cell["model"], "arm": cell["arm"],
              "trial": cell["trial"], "request_hash": sha(system + "\n\x00\n" + user), "cwd": str(workdir)}
    try:
        proc = subprocess.run(cmd, input=user, capture_output=True, text=True, cwd=workdir, env=env,
                              timeout=TIMEOUT_SECONDS)
        record.update(returncode=proc.returncode, stderr=proc.stderr[-2000:])
        try:
            record["response"] = json.loads(proc.stdout)
        except ValueError:
            record["response"] = None
            record["raw_stdout"] = proc.stdout[-4000:]
    except subprocess.TimeoutExpired:
        record.update(returncode=None, response=None, error="timeout")
    record["seconds"] = round(time.time() - started, 1)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", required=True, type=Path, help="folder made by prepare.py")
    ap.add_argument("--run", required=True, help="run id; a new run uses a new id")
    ap.add_argument("--splits", default="test,gate")
    ap.add_argument("--models", default=",".join(PLAN["models"]))
    ap.add_argument("--arms", default=",".join(ARMS))
    ap.add_argument("--only", default="", help="comma list of case ids; for pilots only")
    ap.add_argument("--trials", type=int, default=PLAN["trials"])
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    run_dir = args.state / "runs" / args.run
    run_dir.mkdir(parents=True, exist_ok=True)
    models = args.models.split(",")
    arms = args.arms.split(",")
    only = set(filter(None, args.only.split(",")))
    systems = {arm: prompt_mod.system_prompt(arm_files(args.state, arm)) for arm in arms}
    cells = []
    case_hashes = {}
    for split in args.splits.split(","):
        for case in cases_mod.load(split):
            if only and case["id"] not in only:
                continue
            user = prompt_mod.user_prompt(case)
            case_hashes[case["id"]] = sha(json.dumps({k: case[k] for k in sorted(case)}, sort_keys=True))
            for model in models:
                for arm in arms:
                    for trial in range(args.trials):
                        cells.append({"case": case["id"], "split": split, "model": model, "arm": arm, "trial": trial,
                                      "system": systems[arm], "user": user})
    random.Random(PLAN["seeds"]["order"]).shuffle(cells)
    manifest = {
        "run": args.run, "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "claude_version": subprocess.run(["claude", "--version"], capture_output=True, text=True).stdout.strip(),
        "command": command("<model>") + ["--system-prompt", "<arm system prompt>"], "plan": PLAN,
        "arms": json.loads((args.state / "arms.json").read_text(encoding="utf-8")),
        "system_prompt_sha256": {arm: sha(s) for arm, s in systems.items()},
        "schema_sha256": sha(prompt_mod.SCHEMA), "case_sha256": case_hashes,
        "grader_sha256": {n: hashlib.sha256((HERE / n).read_bytes()).hexdigest() for n in ("grade.py", "score.py", "prompt.py", "cases.py")},
        "cells": len(cells), "splits": args.splits, "models": models, "arms_run": arms, "trials": args.trials,
    }
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    scratch = Path(tempfile.mkdtemp(prefix="p441-neutral-", dir="/tmp/claude-1000"))
    try:
        if any(scratch.iterdir()):
            raise RuntimeError("the working directory of the subjects must be empty")
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = [pool.submit(run_cell, c, args.state, run_dir, scratch) for c in cells]
            for i, f in enumerate(futures, 1):
                f.result()
                if i % 20 == 0:
                    print(f"{i}/{len(cells)}", file=sys.stderr, flush=True)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    print(f"{len(cells)} cells in {run_dir}")


if __name__ == "__main__":
    main()
