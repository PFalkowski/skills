#!/usr/bin/env python3
"""Run and score the filing-bar benchmark. Subjects are separate `claude -p` sessions started in an empty directory."""
import argparse
import concurrent.futures
import hashlib
import importlib.util
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(HERE))
import cells  # noqa: E402
import grader  # noqa: E402
import prompts  # noqa: E402

PLAN = json.loads((HERE / "plan.json").read_text(encoding="utf-8"))
NEUTRAL = Path("/tmp/claude-1000/neutral")
ARMS = ("control", "a", "b")


def load_cases(splits):
    return [json.loads(p.read_text(encoding="utf-8")) for s in splits for p in sorted((HERE / "cases" / s).glob("*.json"))]


def git_show(ref, path):
    return subprocess.run(["git", "-C", str(REPO), "show", f"{ref}:{path}"], check=True, capture_output=True).stdout


def prepare(state):
    """Snapshot both arms' skill files outside the worktree and record their hashes."""
    manifest = {}
    paths = sorted({p for files in prompts.BUNDLE.values() for p in files})
    for arm, ref in (("a", PLAN["old_ref"]), ("b", PLAN["new_ref"])):
        for path in paths:
            data = git_show(ref, path)
            target = state / "arms" / arm / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            manifest[f"{arm}:{path}"] = hashlib.sha256(data).hexdigest()
    (state / "arms.sha256.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(json.dumps(manifest, indent=1))


def arm_files(state, arm, surface):
    if arm == "control":
        return None
    return {p: (state / "arms" / arm / p).read_text(encoding="utf-8") for p in prompts.BUNDLE[surface]}


def one_call(state, model, arm, case, trial, neutral):
    out = state / "runs" / model / arm / f"{case['id']}.{trial}.json"
    if out.exists():
        return
    prompt = prompts.build(case, arm_files(state, arm, case["surface"]))
    cmd = ["claude", "-p", "--model", model, "--effort", PLAN["effort"], "--tools", "", "--disable-slash-commands",
           "--no-session-persistence", "--setting-sources", "", "--system-prompt", prompts.SYSTEM,
           "--output-format", "json"]
    start = time.time()
    done = subprocess.run(cmd, input=prompt, text=True, capture_output=True, cwd=neutral, timeout=1200)
    record = {"model": model, "arm": arm, "case": case["id"], "trial": trial, "elapsed": round(time.time() - start, 1),
              "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(), "exit": done.returncode, "stderr": done.stderr[-2000:]}
    try:
        record["cli"] = json.loads(done.stdout)
    except json.JSONDecodeError:
        record["stdout"] = done.stdout
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, indent=1), encoding="utf-8")


def run(state, model, arms, splits, trials, workers, only):
    neutral = NEUTRAL
    neutral.mkdir(parents=True, exist_ok=True)
    cases = [c for c in load_cases(splits) if not only or c["id"] in only]
    jobs = [(arm, c, t) for c in cases for arm in arms for t in range(trials)]
    with concurrent.futures.ThreadPoolExecutor(workers) as pool:
        futures = [pool.submit(one_call, state, model, arm, c, t, neutral) for arm, c, t in jobs]
        for f in concurrent.futures.as_completed(futures):
            f.result()
    print(f"ran {len(jobs)} calls for {model}")


def load_record(state, model, arm, case_id, trial):
    path = state / "runs" / model / arm / f"{case_id}.{trial}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def invalid_reason(record, model):
    if record is None:
        return "missing"
    cli = record.get("cli")
    if record["exit"] != 0 or not cli or cli.get("is_error"):
        return "cli error"
    if cli.get("stop_reason") != "end_turn" or not str(cli.get("result", "")).strip():
        return f"stop_reason {cli.get('stop_reason')} or empty"
    if set(cli.get("modelUsage", {})) != {model}:
        return f"model usage {sorted(cli.get('modelUsage', {}))}"
    if cli.get("num_turns", 1) != 1 or cli.get("permission_denials"):
        return "extra turns or denials"
    return None


def score(state, model, splits, arms):
    spec = importlib.util.spec_from_file_location("manager_modes_score", REPO / "benchmarks" / "manager-modes" / "score.py")
    method = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(method)
    trials = PLAN["trials"]
    cases = load_cases(splits)
    invalid, passed = [], {}
    unparsed = 0
    for case in cases:
        for arm in arms:
            for t in range(trials):
                record = load_record(state, model, arm, case["id"], t)
                reason = invalid_reason(record, model)
                if reason:
                    invalid.append(f"{case['id']} {arm} {t}: {reason}")
                    continue
                g = grader.grade(case, record["cli"]["result"])
                unparsed += not g["parsed"]
                passed[(case["id"], arm, t)] = g["passed"]
    total = len(cases) * len(arms) * trials
    if invalid or unparsed > 0.05 * total:
        return {"verdict": "INVALID", "invalid": invalid[:20], "unparsed": unparsed, "of": total}
    test = [c for c in cases if c["split"] == "test"]

    def cluster(arm):
        return {c["cluster"]: all(passed[(c["id"], arm, t)] for t in range(trials)) for c in test}

    def crit(arm):
        return {c["id"]: all(passed[(c["id"], arm, t)] for t in range(trials)) for c in cases if c["critical"]}

    cl = {arm: cluster(arm) for arm in arms}
    n = len(test)
    rate = {arm: sum(cl[arm].values()) / n for arm in arms}
    decision = dict(PLAN["decision"])
    effect = lambda x, y: (sum(cl[y][k] and not cl[x][k] for k in cl[x]), sum(cl[x][k] and not cl[y][k] for k in cl[x]))
    wins, losses = effect("a", "b")
    cw, cl_ = effect("control", "a")
    verdict, reason, interval = method.decide(
        n=n, wins=wins, losses=losses, a_rate=rate["a"], b_rate=rate["b"], decision=decision,
        critical_regression=any(crit("a")[c] and not crit("b")[c] for c in crit("a")),
        b_fails_critical=not all(crit("b").values()), control_effect=(cw - cl_) / n)
    by_stratum = {}
    for c in test:
        s = "change" if cells.needs_change(c) else "same"
        by_stratum.setdefault(s, {arm: [0, 0] for arm in arms})
        for arm in arms:
            by_stratum[s][arm][0] += cl[arm][c["cluster"]]
            by_stratum[s][arm][1] += 1
    return {"verdict": verdict, "reason": reason, "model": model, "n": n, "wins": wins, "losses": losses,
            "interval": interval, "rate": rate, "critical": {arm: crit(arm) for arm in arms},
            "by_stratum": by_stratum, "unparsed": unparsed,
            "case_lists": {
                "every_arm_passed": [c["id"] for c in test if all(cl[a][c["cluster"]] for a in arms)],
                "every_arm_failed": [c["id"] for c in test if not any(cl[a][c["cluster"]] for a in arms)],
                "only_one_arm": {c["id"]: [a for a in arms if cl[a][c["cluster"]]][0] for c in test
                                 if sum(cl[a][c["cluster"]] for a in arms) == 1}}}


def report(state, model, splits, arms):
    """Per case and arm: trials passed and the wrong item ids. Used on dev cases for calibration."""
    totals = {arm: [0, 0] for arm in arms}
    for case in load_cases(splits):
        row = [case["id"], "change" if cells.needs_change(case) else "same"]
        for arm in arms:
            outcomes = []
            for t in range(PLAN["trials"]):
                record = load_record(state, model, arm, case["id"], t)
                reason = invalid_reason(record, model)
                if reason:
                    outcomes.append(f"INVALID({reason})")
                    continue
                g = grader.grade(case, record["cli"]["result"])
                outcomes.append("ok" if g["passed"] else "wrong:" + ",".join(g["wrong"]))
            full = all(o == "ok" for o in outcomes)
            totals[arm][0] += full
            totals[arm][1] += 1
            row.append(f"{arm}={'|'.join(outcomes)}")
        print("  ".join(row))
    print({arm: f"{a}/{b}" for arm, (a, b) in totals.items()})


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("prepare", "run", "score", "report"):
        p = sub.add_parser(name)
        p.add_argument("--state", required=True, type=Path)
        if name != "prepare":
            p.add_argument("--model", required=True)
            p.add_argument("--splits", nargs="+", default=["test", "gate"])
            p.add_argument("--arms", nargs="+", default=list(ARMS))
        if name == "run":
            p.add_argument("--trials", type=int, default=PLAN["trials"])
            p.add_argument("--workers", type=int, default=4)
            p.add_argument("--only", nargs="*")
    o = parser.parse_args()
    state = o.state.expanduser().resolve()
    if o.cmd == "prepare":
        prepare(state)
    elif o.cmd == "run":
        run(state, o.model, o.arms, o.splits, o.trials, o.workers, o.only)
    elif o.cmd == "report":
        report(state, o.model, o.splits, o.arms)
    else:
        print(json.dumps(score(state, o.model, o.splits, o.arms), indent=1))


if __name__ == "__main__":
    main()
