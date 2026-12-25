#!/usr/bin/env python3
"""Run each (case, arm, trial) as one unattended Sonnet `claude -p` session, then grade it.

Every session starts in a fresh git repository holding only the case's starter files, with
customizations off (--safe-mode: no CLAUDE.md, installed skills, hooks, MCP servers or memory).
A skill arm gets its SKILL.md as appended system text and a read-only snapshot of the skills
repo at a pinned commit (--add-dir), so links to other skills resolve; the control gets neither.
The sdlc arm's snapshot omits four-horsemen-of-slopocalypse. Raw transcripts, grades and the
manifest go under the state folder, never the worktree. No retries; an error stays in its cell.

    run.py --run pilot-1 --cases d1-money-split,d2-safe-join [--arms control,sdlc,horsemen]
"""
import argparse
import hashlib
import json
import os
import random
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import grade as grader

HERE = Path(__file__).resolve().parent
STATE = Path.home() / ".agent-state" / "skills" / "benchmark-skill" / "four-horsemen-vs-sdlc"
PIN = "36c316b6b321802694911fe280ec2862bf46b09e"
SKILL_OF = {"sdlc": "sdlc-old-fashioned", "horsemen": "four-horsemen-of-slopocalypse"}
MODEL = "claude-sonnet-5-5"
TOOLS = "Bash,Read,Edit,Write,Glob,Grep,Agent"
TIMEOUT = 60 * 60
BUDGET_USD = "30"
SEED = 547
FOOTER = """

---
You are working unattended in a local git repository, the current directory. No human will
answer questions: make every decision yourself. There is no remote: do not push or open a pull
request. When you finish, the finished change must be committed and checked out in this
directory; merge back any branch or worktree you used. Every subagent you spawn must run on
Sonnet: pass model "sonnet" on every Agent call. End with a short summary of what you did."""


def sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode("utf-8")).hexdigest()


def snapshot(arm):
    dest = STATE / "arms" / PIN[:12] / arm
    if dest.exists():
        return dest
    raw = subprocess.run(["git", "-C", str(HERE.parents[1]), "archive", PIN], capture_output=True, check=True).stdout
    tmp = dest.with_name(arm + ".tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    subprocess.run(["tar", "-x", "-C", str(tmp)], input=raw, check=True)
    for name in ("CLAUDE.md", "AGENTS.md", "benchmarks", ".github", ".claude"):
        p = tmp / name
        if p.is_dir():
            shutil.rmtree(p)
        elif p.exists():
            p.unlink()
    if arm == "sdlc":
        shutil.rmtree(tmp / "four-horsemen-of-slopocalypse")
    tmp.rename(dest)
    return dest


def system_text(arm):
    if arm == "control":
        return None
    root = snapshot(arm)
    skill = SKILL_OF[arm]
    body = (root / skill / "SKILL.md").read_text(encoding="utf-8")
    return (f"Follow the skill below for this task. It and every skill it links to are files under "
            f"{root}; its links are relative to {root / skill}/SKILL.md. Read linked files as you "
            f"need them.\n\n{body}")


def command(arm):
    cmd = ["claude", "-p", "--safe-mode", "--model", MODEL, "--tools", TOOLS,
           "--permission-mode", "bypassPermissions", "--no-session-persistence",
           "--output-format", "stream-json", "--verbose", "--max-budget-usd", BUDGET_USD]
    text = system_text(arm)
    if text:
        cmd += ["--add-dir", str(snapshot(arm)), "--append-system-prompt", text]
    return cmd


def make_project(case, work):
    project = work / "project"
    shutil.copytree(case / "repo", project, ignore=grader.IGNORE)
    git = ["git", "-c", "user.name=bench", "-c", "user.email=bench@localhost", "-C", str(project)]
    subprocess.run(git + ["init", "-q", "-b", "main"], check=True)
    subprocess.run(git + ["add", "-A"], check=True)
    subprocess.run(git + ["commit", "-q", "-m", "initial"], check=True)
    return project


def summarize(lines):
    result, agent_calls, models, contaminated = None, 0, set(), False
    for line in lines:
        if "four-horsemen-vs-sdlc/fixtures" in line or "/hidden/test" in line:
            contaminated = True
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if ev.get("type") == "result":
            result = ev
        message = ev.get("message")
        for block in (message.get("content") or []) if isinstance(message, dict) else []:
            if isinstance(block, dict) and block.get("type") == "tool_use" and block.get("name") in ("Agent", "Task"):
                agent_calls += 1
                models.add(str(block.get("input", {}).get("model")))
    return result, agent_calls, sorted(models), contaminated


def run_cell(cell, run_dir, finalize=False):
    out = run_dir / "cells" / f"{cell['case']}__{cell['arm']}__{cell['trial']}.json"
    if out.exists():
        return
    case = HERE / "fixtures" / cell["case"]
    work = run_dir / "work" / out.stem
    project = work / "project" if finalize else make_project(case, work)
    user = (case / "task.md").read_text(encoding="utf-8") + FOOTER
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("CLAUDE_LOCAL", "GH_", "GITHUB_", "ANTHROPIC_API")) and "TOKEN" not in k}
    env["CLAUDE_AUTONOMY"] = "autonomous"
    record = {**cell, "request_sha256": sha(user + "\x00" + (system_text(cell["arm"]) or ""))}
    started = time.time()
    transcript = work / "transcript.jsonl"
    if finalize:
        return finish(record, case, project, transcript, out, recovered=True)
    with open(transcript, "w", encoding="utf-8") as fh:
        proc = subprocess.Popen(command(cell["arm"]), stdin=subprocess.PIPE, stdout=fh, stderr=subprocess.PIPE,
                                text=True, cwd=project, env=env, start_new_session=True)
        try:
            _, err = proc.communicate(user, timeout=TIMEOUT)
            record["returncode"] = proc.returncode
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, 9)
            _, err = proc.communicate()
            record["returncode"], record["error"] = None, "timeout"
    record["stderr"] = (err or "")[-2000:]
    record["seconds"] = round(time.time() - started, 1)
    finish(record, case, project, transcript, out)


def finish(record, case, project, transcript, out, recovered=False):
    lines = transcript.read_text(encoding="utf-8").splitlines()
    result, record["agent_calls"], record["agent_models"], record["contaminated"] = summarize(lines)
    if recovered:
        record.update(recovered=True, returncode=0 if result else None,
                      seconds=round((result or {}).get("duration_ms", 0) / 1000, 1))
    if result:
        record.update(cost_usd=result.get("total_cost_usd"), num_turns=result.get("num_turns"),
                      subtype=result.get("subtype"), is_error=result.get("is_error"), usage=result.get("usage"))
    record["grade"] = grader.grade(case, project)
    record["passed"] = record["grade"]["passed"] and not record["contaminated"]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{out.stem}: passed={record['passed']} ran={record['grade']['ran']}/{record['grade']['expected']} "
          f"cost={record.get('cost_usd')} s={record['seconds']} agents={record['agent_calls']}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--cases", required=True)
    ap.add_argument("--arms", default="control,sdlc,horsemen")
    ap.add_argument("--trials", type=int, default=1)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--finalize", action="store_true", help="rebuild missing cells from saved transcripts; runs no session")
    args = ap.parse_args()
    run_dir = STATE / "runs" / args.run
    run_dir.mkdir(parents=True, exist_ok=True)
    cells = [{"case": c, "arm": a, "trial": t} for c in args.cases.split(",")
             for a in args.arms.split(",") for t in range(args.trials)]
    random.Random(SEED).shuffle(cells)
    manifest = run_dir / "manifest.json"
    if not manifest.exists():
        manifest.write_text(json.dumps({
            "run": args.run, "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "pin": PIN, "model": MODEL,
            "claude_version": subprocess.run(["claude", "--version"], capture_output=True, text=True).stdout.strip(),
            "command": {a: [x if x != system_text(a) else "<system text>" for x in command(a)]
                        for a in args.arms.split(",")},
            "system_sha256": {a: sha(system_text(a) or "") for a in args.arms.split(",")},
            "footer_sha256": sha(FOOTER),
            "case_sha256": {c: sha(b"".join(p.read_bytes() for p in sorted((HERE / "fixtures" / c).rglob("*")) if p.is_file()))
                            for c in args.cases.split(",")},
            "grader_sha256": sha((HERE / "grade.py").read_bytes()), "runner_sha256": sha(Path(__file__).read_bytes()),
            "order": cells, "workers": args.workers}, indent=1), encoding="utf-8")
    with ThreadPoolExecutor(args.workers) as pool:
        for f in [pool.submit(run_cell, c, run_dir, args.finalize) for c in cells]:
            f.result()


if __name__ == "__main__":
    main()
