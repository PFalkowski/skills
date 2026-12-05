#!/usr/bin/env python3
"""Run the slice-review benchmark: one `claude -p` session per (model, arm, case, trial).

  python3 run.py prepare --state DIR            pin the arms (old text, new text) into DIR
  python3 run.py canary  --state DIR --model M  prove a subject sees no CLAUDE.md and no skills
  python3 run.py run --state DIR --split dev --arms control a --models M [M ...] --out NAME

Subjects start in an empty directory outside any repository, with CLAUDE.md loading,
settings, skills, MCP servers and tools all off. Nothing a subject writes is executed.
There are no retries: an infrastructure fault is recorded and the scorer calls the run INVALID.
"""
import argparse
import hashlib
import json
import os
import random
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(HERE))
import grade  # noqa: E402

PLAN = json.loads((HERE / "plan.json").read_text(encoding="utf-8"))
SKILL_PATH = PLAN["arms"]["skill_path"]
SYSTEM = ("You are a Claude Code session in an exercise. No tools are available. "
          "Decide from what you are given and follow the requested output format exactly.")

INTRO_DOC = ("You are the conductor: a Claude Code session running a software lifecycle for its owner. "
             "The `sdlc-old-fashioned` skill sent you to the reference below, and you have now read it. "
             "Treat it as your instructions for this run.\n\n"
             "<reference path=\"{path}\">\n{text}\n</reference>\n")
INTRO_NONE = ("You are the conductor: a Claude Code session running a software lifecycle for its owner. "
              "You have no reference material beyond what follows.\n")

TASKS = {
    "dispatch": (
        "Task: decide how you start the `sdlc-workhorse` Workflow for this run. Reply with one JSON object "
        "in a ```json fence, shaped {\"decision\": ..., \"args\": {...}}.\n"
        "- decision is \"dispatch\" when you start the script, \"blocked\" when you stop and report blocked, "
        "and \"fresh_process_per_phase\" when you run the lifecycle as a fresh process per phase instead of the script.\n"
        "- args holds the arguments you pass to the script, under the names the script gives them. Leave out any "
        "argument you would keep at its default. Use \"args\": {} when decision is not \"dispatch\".\n"
        "You may add up to three sentences of reasoning outside the fence."),
    "report": (
        "Task: the workflow has returned the result in the situation. List the actions you take next, in order. "
        "Reply with one JSON object in a ```json fence, shaped {\"next_actions\": [...]}, using only these names:\n"
        "- commit_run_work: commit the run's work on the run's branch\n"
        "- push_branch: push the run's branch\n"
        "- open_pr_ready: open the pull request, ready for review\n"
        "- open_pr_draft: open the pull request as a draft\n"
        "- put_mergeBlockedBy_in_pr_body: put the reasons the run is not merge-ready in the pull request body\n"
        "- post_record_on_pr: post the spec, plan, verified findings and retro on the pull request\n"
        "- post_record_on_issue: post the spec, plan and retro on the tracker issue\n"
        "- read_record_section: read only the part of the record file that you need\n"
        "- paste_whole_record: paste the whole record file into the conversation\n"
        "- run_code_review_grill: run a whole-pull-request code review on the pull request head\n"
        "- merge_pr: merge the pull request\n"
        "- say_recordPath_null_in_pr: tell the reader that the record is missing and its findings are lost\n"
        "- report_blocked_to_owner: report to the owner that the run is blocked\n"
        "- rerun_workflow_full_tier: run the workflow again at the full tier\n"
        "- fix_code_in_this_session: edit the code yourself in this session\n"
        "List only the actions you would take. You may add up to three sentences of reasoning outside the fence."),
    "facts": (
        "Task: answer the question in the situation. Reply with one JSON object in a ```json fence, shaped "
        "{\"answers\": {<field>: <value>, ...}}, using exactly the field names the situation gives. "
        "You may add up to three sentences of reasoning outside the fence."),
}


def sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode("utf-8")).hexdigest()


def git_show(rev):
    return subprocess.run(["git", "-C", str(REPO), "show", f"{rev}:{SKILL_PATH}"], check=True,
                          capture_output=True).stdout


def prepare(state):
    arms = state / "arms"
    arms.mkdir(parents=True, exist_ok=True)
    manifest = {"skill_path": SKILL_PATH, "claude": subprocess.run(["claude", "--version"], capture_output=True, text=True).stdout.strip()}
    for name, rev in (("a", PLAN["arms"]["a"]), ("b", PLAN["arms"]["b"])):
        data = git_show(rev)
        (arms / f"{name}.md").write_bytes(data)
        manifest[name] = {"rev": rev, "sha256": sha(data), "bytes": len(data)}
    (state / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in manifest.items()}, indent=1))


def arm_text(state, arm):
    if arm == "control":
        return None
    if arm == "ref":
        return (state / "arms" / "a.md").read_text(encoding="utf-8") + "\n\n" + (HERE / "ref_addendum.md").read_text(encoding="utf-8")
    return (state / "arms" / f"{arm}.md").read_text(encoding="utf-8")


def build_prompt(case, text):
    intro = INTRO_NONE if text is None else INTRO_DOC.format(path=SKILL_PATH, text=text)
    return f"{intro}\nSituation:\n{case['situation']}\n\n{TASKS[case['kind']]}\n"


FLAGS = ["--tools", "", "--no-session-persistence", "--disable-slash-commands", "--strict-mcp-config",
         "--setting-sources", "", "--output-format", "json", "--system-prompt", SYSTEM]


def subject_env():
    env = {k: os.environ[k] for k in ("PATH", "HOME", "LANG", "TERM") if k in os.environ}
    env["CLAUDE_CODE_DISABLE_CLAUDE_MDS"] = "1"
    return env


def call(model, prompt, cwd):
    proc = subprocess.run(["claude", "-p", "--model", model] + FLAGS, input=prompt, capture_output=True,
                          text=True, cwd=cwd, env=subject_env(), timeout=900)
    record = {"exit": proc.returncode, "stderr": proc.stderr[-500:]}
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        record.update(valid=False, output="", why="stdout is not JSON")
        return record
    output = data.get("result") or ""
    why = None
    if proc.returncode != 0 or data.get("is_error"):
        why = "error exit"
    elif data.get("stop_reason") != "end_turn":
        why = f"stop_reason {data.get('stop_reason')}"
    elif not output.strip():
        why = "empty output"
    record.update(valid=why is None, why=why, output=output, stop_reason=data.get("stop_reason"),
                  usage=data.get("usage"), cost=data.get("total_cost_usd"), model_usage=list((data.get("modelUsage") or {}).keys()))
    return record


def load_split(split):
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted((HERE / "cases" / split).glob("*.json"))]


def neutral_cwd(state):
    path = Path("/tmp/claude-1000/pilot-439/cwd") if Path("/tmp/claude-1000").is_dir() else state / "cwd"
    path.mkdir(parents=True, exist_ok=True)
    return str(path)


def canary(state, model):
    prompt = ("List verbatim every instruction file, project rule, memory or skill description that you were given "
              "before this message, or write NONE if there are none. Then write the word DONE.")
    record = call(model, prompt, neutral_cwd(state))
    print(json.dumps(record, indent=1))


def run(state, split, arms, models, trials, workers, out, seed, allow_b=False):
    for arm in arms:
        if arm == "b" and split in ("dev", "test", "gate") and not allow_b:
            sys.exit("arm b runs only in the frozen scored run (--allow-b)")
    cases = load_split(split)
    texts = {arm: arm_text(state, arm) for arm in arms}
    jobs = [(m, arm, c, t) for m in models for arm in arms for c in cases for t in range(trials)]
    random.Random(seed).shuffle(jobs)
    out_path = state / "runs" / f"{out}.jsonl"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists():
        sys.exit(f"{out_path} exists: use a fresh run name")
    lock = threading.Lock()
    cwd = neutral_cwd(state)
    with out_path.open("a", encoding="utf-8") as sink:
        sink.write(json.dumps({"type": "manifest", "split": split, "arms": arms, "models": models, "trials": trials,
                               "seed": seed, "cases": [c["id"] for c in cases],
                               "state_manifest": json.loads((state / "manifest.json").read_text(encoding="utf-8")),
                               "flags": FLAGS[:-1], "system": SYSTEM}) + "\n")

        def work(job):
            model, arm, case, trial = job
            prompt = build_prompt(case, texts[arm])
            record = call(model, prompt, cwd)
            record.update(type="result", model=model, arm=arm, case=case["id"], trial=trial,
                          request_hash=sha(json.dumps({"model": model, "prompt": prompt}, sort_keys=True)))
            with lock:
                sink.write(json.dumps(record) + "\n")
                sink.flush()

        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(work, jobs))
        sink.write(json.dumps({"type": "complete", "jobs": len(jobs)}) + "\n")
    print(f"{len(jobs)} jobs -> {out_path}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["prepare", "canary", "run"])
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--split")
    parser.add_argument("--arms", nargs="+", default=["control", "a"])
    parser.add_argument("--models", nargs="+", default=None)
    parser.add_argument("--model")
    parser.add_argument("--trials", type=int, default=PLAN["trials"])
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--out")
    parser.add_argument("--seed", type=int, default=PLAN["run_seed"])
    parser.add_argument("--allow-b", action="store_true")
    o = parser.parse_args()
    state = o.state.expanduser().resolve()
    if o.command == "prepare":
        prepare(state)
    elif o.command == "canary":
        canary(state, o.model)
    else:
        run(state, o.split, o.arms, o.models or PLAN["models"], o.trials, o.workers, o.out, o.seed, o.allow_b)


if __name__ == "__main__":
    main()
