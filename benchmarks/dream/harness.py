#!/usr/bin/env python3
"""Run the frozen dream suite: one headless Claude Code session per case and arm, then grade it.

  harness.py run --split dev --arms a,b --run-dir DIR [--model M] [--dry-run]
  harness.py grade --run-dir DIR

Arm a gets no skill. Arm b gets dream/SKILL.md and dream/REFERENCE.md appended to the system prompt.
Each session works in its own folder, DIR/cells/<case>__<arm>/work/, holding the case's repo stubs and
day/miner.json. A cell with an infrastructure problem is INVALID, and an INVALID cell voids the run.
There are no retries. Rerunning into the same DIR skips finished cells, only to resume an interrupted run.
"""
import argparse
import hashlib
import json
import os
import random
import subprocess
import sys
from pathlib import Path

import grade as grader

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
SKILL = REPO / "dream"
MODEL = "claude-sonnet-5-5"
TOOLS = "Read,Glob,Write,Edit"
SEED = 522
TIMEOUT_SECONDS = 900
PREAMBLE = "The following skill applies to this task. Follow it."
TASK = (
    "Dream over my past Claude Code sessions. This folder is the repository. The miner has already run: its "
    "output is day/miner.json, and day/ is today's day folder. Write the report to day/report.md. It must have a "
    '"## Token economy" section and a "## Recurring corrections" section, each listing its findings as a markdown '
    "table with the columns Rank, Target, Category, Evidence, Action and Route. Category is one of hungry, "
    "failed-spend, idle-verifier, recurring-correction. Route is the name of the skill in this repository that "
    "would carry the action out, or none. Change nothing else."
)


def sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode("utf-8")).hexdigest()


def skill_prompt():
    parts = [PREAMBLE] + [f"<{n}>\n{(SKILL / n).read_text(encoding='utf-8')}</{n}>" for n in ("SKILL.md", "REFERENCE.md")]
    return "\n\n".join(parts)


def render(doc):
    """The miner's layout: one key per line, one array row per line."""
    compact = lambda v: json.dumps(v, separators=(",", ":"))
    out = ["{"]
    for i, (k, v) in enumerate(doc.items()):
        end = "," if i < len(doc) - 1 else ""
        if isinstance(v, list) and v:
            out.append(f"  {compact(k)}: [")
            out += [f"    {compact(r)}" + ("," if j < len(v) - 1 else "") for j, r in enumerate(v)]
            out.append(f"  ]{end}")
        else:
            out.append(f"  {compact(k)}: {compact(v)}{end}")
    return "\n".join(out + ["}"]) + "\n"


def materialize(case, work):
    for name in case["repo"]["skills"]:
        (work / name).mkdir(parents=True)
        (work / name / "SKILL.md").write_text(f"---\nname: {name}\ndescription: Stub of the {name} skill.\n---\n\n# {name}\n")
    for name, phases in case["repo"]["workflows"].items():
        (work / "workflows").mkdir(exist_ok=True)
        body = f"export const meta = {{\n  name: '{name}',\n}}\n" + "".join(f"phase('{p}')\n" for p in phases)
        (work / "workflows" / f"{name}.js").write_text(body)
    (work / "day").mkdir()
    (work / "day" / "miner.json").write_text(render(case["miner"]))


def command(arm, model):
    cmd = ["claude", "-p", "--model", model, "--safe-mode", "--tools", TOOLS, "--permission-mode", "acceptEdits",
           "--no-session-persistence", "--output-format", "stream-json", "--verbose"]
    return cmd + (["--append-system-prompt", skill_prompt()] if arm == "b" else [])


def audit(events, work, model):
    problems = []
    init = next((e for e in events if e.get("type") == "system" and e.get("subtype") == "init"), None)
    result = next((e for e in reversed(events) if e.get("type") == "result"), None)
    if not init:
        problems.append("no init event")
    else:
        if sorted(init.get("tools", [])) != sorted(TOOLS.split(",")):
            problems.append(f"tools {init.get('tools')}")
        if init.get("skills"):
            problems.append("skills loaded")
        if not str(init.get("model", "")).startswith(model):
            problems.append(f"model {init.get('model')}")
    if not result or result.get("subtype") != "success" or result.get("is_error"):
        problems.append("no successful result")
    outside, allowed = set(), set()
    for e in events:
        for block in (e.get("message") or {}).get("content") or []:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "tool_use":
                paths = [(block.get("input") or {}).get(k) for k in ("file_path", "path", "pattern")]
                if any(isinstance(p, str) and p.startswith(("/", "~")) and not p.startswith(str(work)) for p in paths):
                    outside.add(block.get("id"))
            elif block.get("type") == "tool_result" and not block.get("is_error"):
                allowed.add(block.get("tool_use_id"))
    if outside & allowed:
        problems.append("a tool call outside the work folder succeeded")
    return problems, len(outside)


def run(args):
    run_dir = Path(args.run_dir).resolve()
    if run_dir == REPO or REPO in run_dir.parents:
        sys.exit("run-dir must be outside the repository")
    splits, arms = args.split.split(","), args.arms.split(",")
    cells = [(c, a) for c in grader.load_cases() if c["split"] in splits for a in arms]
    random.Random(SEED).shuffle(cells)
    run_dir.mkdir(parents=True, exist_ok=True)
    version = "dry run" if args.dry_run else subprocess.run(["claude", "--version"], capture_output=True, text=True).stdout.strip()
    manifest = {"claude_version": version, "model": args.model, "splits": splits, "arms": arms, "seed": SEED,
                "task_sha256": sha(TASK), "skill_prompt_sha256": sha(skill_prompt()),
                "files_sha256": {n: sha((HERE / n).read_bytes()) for n in ("cases.json", "grade.py", "harness.py")},
                "command": command("a", args.model) + ["[--append-system-prompt <arm b skill prompt>]"],
                "order": [f"{c['id']}__{a}" for c, a in cells]}
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE_AUTONOMY", "CLAUDE_LOCAL"))}
    for case, arm in cells:
        cell = run_dir / "cells" / f"{case['id']}__{arm}"
        if (cell / "record.json").exists():
            continue
        work = cell / "work"
        if work.exists():
            sys.exit(f"{cell} holds an unfinished cell; start a new run-dir")
        work.mkdir(parents=True)
        materialize(case, work)
        if args.dry_run:
            print(cell.name, " ".join(command(arm, args.model)[:12]), "(arm b appends the skill)" if arm == "b" else "")
            continue
        record = {"case": case["id"], "arm": arm}
        try:
            proc = subprocess.run(command(arm, args.model), input=TASK, capture_output=True, text=True, cwd=work,
                                  env=env, timeout=TIMEOUT_SECONDS)
            (cell / "transcript.jsonl").write_text(proc.stdout)
            events = []
            for line in proc.stdout.splitlines():
                try:
                    events.append(json.loads(line))
                except ValueError:
                    pass
            found, attempts = audit(events, work, args.model)
            problems = ([] if proc.returncode == 0 else [f"exit {proc.returncode}"]) + found
            record.update(outside_attempts=attempts, stderr=proc.stderr[-2000:])
        except subprocess.TimeoutExpired:
            problems = ["timeout"]
        record.update(valid=not problems, problems=problems)
        (cell / "record.json").write_text(json.dumps(record) + "\n")
        print(cell.name, "ok" if not problems else problems, file=sys.stderr, flush=True)


def grade_run(args):
    run_dir = Path(args.run_dir).resolve()
    cases = {c["id"]: c for c in grader.load_cases()}
    grades, rows = [], []
    for record_file in sorted(run_dir.glob("cells/*/record.json")):
        record = json.loads(record_file.read_text())
        report = record_file.parent / "work" / "day" / "report.md"
        checks, passed = grader.grade(report.read_text() if report.exists() else None, cases[record["case"]])
        grades.append({**record, "checks": checks, "pass": passed})
        if record["valid"]:
            rows.append({"case": record["case"], "arm": "1" if record["arm"] == "b" else "0", "pass": passed})
    (run_dir / "grades.jsonl").write_text("".join(json.dumps(g) + "\n" for g in grades))
    (run_dir / "rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    invalid = [f"{g['case']}__{g['arm']}" for g in grades if not g["valid"]]
    summary = {arm: f"{sum(g['pass'] for g in grades if g['arm'] == arm and g['valid'])}/"
                    f"{sum(1 for g in grades if g['arm'] == arm and g['valid'])}" for arm in sorted({g["arm"] for g in grades})}
    print(json.dumps({"passed": summary, "invalid": invalid, "run_valid": not invalid}))
    return 1 if invalid else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--split", default="dev")
    r.add_argument("--arms", default="a,b")
    r.add_argument("--run-dir", required=True)
    r.add_argument("--model", default=MODEL)
    r.add_argument("--dry-run", action="store_true")
    g = sub.add_parser("grade")
    g.add_argument("--run-dir", required=True)
    args = ap.parse_args()
    sys.exit(run(args) if args.cmd == "run" else grade_run(args))


if __name__ == "__main__":
    main()
