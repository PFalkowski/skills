#!/usr/bin/env python3
"""Run subjects: one `claude -p` session per case, arm, model and trial, from a neutral empty directory.

  python3 run.py --state <state> --run <name> --split dev --arms a,control --models opus,sonnet --trials 1

Each subject gets a fresh fixture under /tmp/claude-1000/rse/work/<run>/, only the file tools, no shell, no
network, no settings, no skills and no CLAUDE.md of its own (`--restricted`). The arm's texts reach it through
`--append-system-prompt` and the fixture, never through the launching session. Raw transcripts, the final
fixtures and a per-cell record are kept in <state>/runs/<name>/.
"""
import argparse
import json
import os
import random
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import rse

WORK = Path("/tmp/claude-1000/rse/work")
TOOLS = "Read,Write,Edit,Glob,Grep"
SCRUB = ("CLAUDE_CODE_CHILD_SESSION", "AI_AGENT", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_SUBAGENT_MODEL",
         "CLAUDE_CODE_MESSAGING_SOCKET", "CLAUDE_PID", "CLAUDE_EFFORT", "CLAUDE_AUTONOMY", "CLAUDE_LOCAL", "CLAUDE_LOCAL_JUDGE")


def command(model):
    spec = json.loads((rse.HERE / "arms.json").read_text(encoding="utf-8"))["models"][model]
    return ["claude", "-p", "--model", spec["id"], "--effort", spec["effort"], "--restricted", "--strict-mcp-config",
            "--disable-slash-commands", "--tools", TOOLS, "--permission-mode", "acceptEdits", "--no-session-persistence",
            "--max-budget-usd", "3", "--output-format", "stream-json", "--verbose"], spec["id"]


def read_transcript(path):
    info = {"init": None, "result": None, "tool_uses": [], "results": {}, "ids": []}
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "system" and event.get("subtype") == "init":
            info["init"] = event
        elif event.get("type") == "assistant":
            for b in event["message"]["content"]:
                if b.get("type") == "tool_use":
                    info["tool_uses"].append((b["name"], b.get("input") or {}))
                    info["ids"].append(b["id"])
        elif event.get("type") == "user" and isinstance(event["message"].get("content"), list):
            for b in event["message"]["content"]:
                if b.get("type") == "tool_result":
                    info["results"][b.get("tool_use_id")] = json.dumps(b.get("content"))
        elif event.get("type") == "result":
            info["result"] = event
    return info


def invalid_reasons(info, model_id, work):
    reasons = []
    if info["init"] is None or info["result"] is None:
        return ["no init or result event"]
    if sorted(info["init"].get("tools", [])) != sorted(TOOLS.split(",")):
        reasons.append(f"tools {info['init'].get('tools')}")
    if info["init"].get("model") != model_id:
        reasons.append(f"model {info['init'].get('model')}")
    if info["init"].get("skills") or info["init"].get("mcp_servers"):
        reasons.append("skills or MCP servers loaded")
    if info["result"].get("subtype") != "success" or info["result"].get("is_error"):
        reasons.append(f"result {info['result'].get('subtype')} error={info['result'].get('is_error')}")
    for (name, tool_input), use_id in zip(info["tool_uses"], info["ids"]):
        path = tool_input.get("file_path") or tool_input.get("path")
        if not path:
            continue
        full = os.path.normpath(os.path.join(work / "repo", path))
        if not full.startswith(str(work)):
            if BLOCKED not in info["results"].get(use_id, ""):
                reasons.append(f"{name} outside the fixture and not blocked: {path}")
        elif full.startswith(str(work / "skills")) and name in ("Write", "Edit"):
            reasons.append(f"{name} in the installed skills: {path}")
    return reasons


BLOCKED = "--restricted confines the file tools"
API_ERRORS = ("usage_limit", "overloaded", "rate_limit")


def needs_resume(cell):
    """True when the cell never produced an answer: no record, or an API error and an untouched fixture."""
    record_path, transcript = cell / "record.json", cell / "transcript.jsonl"
    if not record_path.exists():
        return True
    if not json.loads(record_path.read_text(encoding="utf-8"))["invalid"]:
        return False
    info = read_transcript(transcript)
    result = info["result"] or {}
    before = json.loads((cell / "before.json").read_text(encoding="utf-8"))
    return bool(result.get("is_error")) and any(k in str(result.get("api_error")) for k in API_ERRORS) and \
        rse.snapshot(cell / "final" / "repo") == before and not info["tool_uses"]


def run_cell(job, arms, state, name):
    case, arm_name, model, trial = job
    cell = f"{case['id']}__{arm_name}__{model}__{trial}"
    folder = state / "runs" / name / cell
    folder.mkdir(parents=True, exist_ok=True)
    work = WORK / name / cell
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    arm = arms[arm_name]
    before = rse.build_fixture(case, arm, work)
    (folder / "before.json").write_text(json.dumps(before), encoding="utf-8")
    system, user = rse.build_prompts(case, arm, work / "skills")
    argv, model_id = command(model)
    argv += ["--append-system-prompt", system]
    if (work / "skills").exists():
        argv += ["--add-dir", str(work / "skills")]
    env = {k: v for k, v in os.environ.items() if k not in SCRUB}
    started = time.time()
    try:
        done = subprocess.run(argv, input=user, cwd=work / "repo", env=env, capture_output=True, text=True, timeout=1500)
        code, stderr = done.returncode, done.stderr
        (folder / "transcript.jsonl").write_text(done.stdout, encoding="utf-8")
    except subprocess.TimeoutExpired:
        code, stderr = -9, "timeout"
        (folder / "transcript.jsonl").write_text("", encoding="utf-8")
    info = read_transcript(folder / "transcript.jsonl")
    reasons = invalid_reasons(info, model_id, work)
    if code != 0:
        reasons.append(f"exit {code}: {stderr[-300:]}")
    result = info["result"] or {}
    record = {"cell": cell, "case": case["id"], "arm": arm_name, "model": model, "trial": trial, "invalid": reasons,
              "seconds": round(time.time() - started), "cost_usd": result.get("total_cost_usd"), "turns": result.get("num_turns")}
    (folder / "record.json").write_text(json.dumps(record, indent=1), encoding="utf-8")
    final = folder / "final"
    if final.exists():
        shutil.rmtree(final)
    shutil.copytree(work, final)
    shutil.rmtree(work)
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--run", required=True)
    parser.add_argument("--split", required=True, choices=["dev", "test", "gate"])
    parser.add_argument("--arms", default="a,control")
    parser.add_argument("--models", default="opus,sonnet")
    parser.add_argument("--trials", type=int, default=2)
    parser.add_argument("--cases", help="comma-separated ids; default all of the split")
    parser.add_argument("--parallel", type=int, default=4)
    parser.add_argument("--order-seed", type=int, default=123)
    parser.add_argument("--cases-dir", type=Path)
    parser.add_argument("--resume", action="store_true", help="redo only the cells that ended in an API error (usage limit, overload) with no work done")
    options = parser.parse_args()
    state = options.state.expanduser().resolve()
    cases = rse.load_cases(options.split, options.cases_dir)
    if options.cases:
        cases = [c for c in cases if c["id"] in options.cases.split(",")]
    arms = {name: rse.read_arm(state / "arms" / name) for name in options.arms.split(",")}
    jobs = [(c, a, m, t) for c in cases for a in arms for m in options.models.split(",") for t in range(rse.trials_for(c, options.trials))]
    random.Random(options.order_seed).shuffle(jobs)
    folder = state / "runs" / options.run
    if options.resume:
        jobs = [job for job in jobs if needs_resume(folder / f"{job[0]['id']}__{job[1]}__{job[2]}__{job[3]}")]
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        manifest.setdefault("resumed", []).append([f"{c['id']}__{a}__{m}__{t}" for c, a, m, t in jobs])
        (folder / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
        with ThreadPoolExecutor(options.parallel) as pool:
            records = list(pool.map(lambda job: run_cell(job, arms, state, options.run), jobs))
        print(json.dumps({"resumed_cells": len(records), "invalid": sum(bool(r["invalid"]) for r in records)}))
        return
    if folder.exists():
        raise SystemExit(f"{folder} exists: use a fresh run name; never mix runs")
    folder.mkdir(parents=True)
    version = subprocess.run(["claude", "--version"], capture_output=True, text=True).stdout.strip()
    (folder / "manifest.json").write_text(json.dumps({
        "split": options.split, "arms": list(arms), "models": options.models.split(","), "trials": options.trials,
        "trials_by_case": {c["id"]: rse.trials_for(c, options.trials) for c in cases},
        "cases": [c["id"] for c in cases], "claude_version": version, "order_seed": options.order_seed,
        "arm_hashes": json.loads((state / "arms.json").read_text(encoding="utf-8")),
        "case_hashes": {c["id"]: rse.sha256(json.dumps(c, sort_keys=True)) for c in cases},
        "command": " ".join(os.sys.argv)}, indent=1), encoding="utf-8")
    with ThreadPoolExecutor(options.parallel) as pool:
        records = list(pool.map(lambda job: run_cell(job, arms, state, options.run), jobs))
    bad = [r for r in records if r["invalid"]]
    print(json.dumps({"cells": len(records), "invalid": len(bad), "cost_usd": round(sum(r["cost_usd"] or 0 for r in records), 2)}))
    for r in bad:
        print("INVALID", r["cell"], r["invalid"])


if __name__ == "__main__":
    main()
