#!/usr/bin/env python3
"""Run and score the efficient design (README.md, adopted amendment) with harness.py and benchmark-skill's efficient.py.

  efficient_run.py schedule --model sonnet|opus            the case order, looks and session bounds; no session runs
  efficient_run.py run --model M --state DIR --claude BIN  gates first, then one batch of cases per declared look, stopping
                                                           when every claim is decided, a gate regresses, or the spend cap is near
  efficient_run.py report --model M --state DIR            the verdict from the recorded rows, plus the declared saving checks

One state folder per model. A run resumes from the rows already in DIR/results.jsonl.
"""
import argparse
import importlib.util
import json
import os
import statistics
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fixturegen  # noqa: E402
import score as folder_score  # noqa: E402

REPO = HERE.parent.parent
_spec = importlib.util.spec_from_file_location("benchmark_skill_efficient", REPO / "benchmark-skill" / "scripts" / "efficient.py")
efficient = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(efficient)

ARM_BITS = {"control": "control", "a": "0", "b": "1"}
MODELS = {
    "sonnet": {"id": "claude-sonnet-5-5", "gate_trials": 2, "subsample": None, "session_budget_usd": "0.6", "assumed_session_max_usd": 0.20,
               "spend_cap_usd": 20.0},
    "opus": {"id": "claude-opus-5-5", "gate_trials": 1, "subsample": {"seed": 442, "fraction": 0.25}, "looks": [1.0],
             "session_budget_usd": "1.0", "assumed_session_max_usd": 0.45, "spend_cap_usd": 16.0},
}


def load_cases(split):
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted((HERE / "cases" / split).glob("*.json"))]


def case_modes():
    return {c["id"]: fixturegen.build(c)["key"]["mode"] for s in ("test", "gate") for c in load_cases(s)}


def experiment(model):
    plan = json.loads((HERE / "plan.json").read_text(encoding="utf-8"))
    frozen = json.loads((HERE / "decision.json").read_text(encoding="utf-8"))
    cfg = MODELS[model]
    modes = case_modes()
    cases = [{"id": c["id"], "stratum": "incremental" if modes[c["id"]] == "incremental" else "full"} for c in load_cases("test")]
    total = sum(s["cases"] for s in plan["strata"].values())
    decision = {**{k: frozen[k] for k in ("margin", "alpha", "min_clusters", "quality_floor", "ceiling_rate", "last_allowed_suite", "earlier_suite_effects")},
                "futility": plan["decision"]["futility"], "sampling": "representative", "holdout_frozen": True, "grader_validated": True}
    spec = {"edits": plan["edits"], "cases": cases, "gate_cases": [c["id"] for c in load_cases("gate")], "gate_trials": cfg["gate_trials"],
            "mix": {s: v["cases"] / total for s, v in plan["strata"].items()}, "seed": plan["seed"], "looks": cfg.get("looks", plan["looks"]),
            "control_fraction": plan["control_fraction"], "arms_per_case": plan["arms_per_case"], "decision": decision}
    if cfg["subsample"]:
        spec["subsample"] = cfg["subsample"]
    return spec


def read_rows(state):
    path = Path(state) / "results.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()] if path.exists() else []


def to_rows(results, gates):
    rows = []
    for r in results:
        if r["case"] in gates:
            rows.append({"case": r["case"], "arm": ARM_BITS[r["arm"]], "trial": r["trial"], "pass": bool(r["passed_base"])})
        else:
            rows.append({"case": r["case"], "arm": ARM_BITS[r["arm"]], "pass": bool(r["passed"])})
    return rows


def analyse(spec, sched, results):
    """efficient.py's verdict from the rows, or INVALID for an invalid run, a duplicate cell, or too many permission denials."""
    problems = [f"{r['case']} {r['arm']} {r['trial']}: {r['invalid']}" for r in results if r["invalid"]]
    denied = sum(bool(r.get("denials")) for r in results)
    if results and denied / len(results) > 0.15:
        problems.append(f"permission denials in {denied} of {len(results)} runs")
    if problems:
        return {"verdict": "INVALID", "errors": problems}
    try:
        obs, gate = efficient.to_obs(spec, sched, to_rows(results, {g["case"] for g in sched["gates"]}))
    except (ValueError, KeyError) as exc:
        return {"verdict": "INVALID", "errors": [str(exc)]}
    return efficient.evaluate(spec, sched, obs, gate)


def extras(spec, sched, results, report):
    """The declared saving and the base-quality non-inferiority from decision.json, over the cases the run used."""
    frozen = json.loads((HERE / "decision.json").read_text(encoding="utf-8"))
    used = [r["case"] for r in sched["cases"][:report.get("cases_used", 0)]]
    by = {(r["case"], r["arm"]): r for r in results if r["case"] in used and r["trial"] == 0}
    modes = case_modes()
    incremental = [c for c in used if modes[c] == "incremental"]
    base = {a: {c: by[(c, a)]["passed_base"] for c in used if (c, a) in by} for a in ("a", "b")}
    wins = sum(base["b"][c] and not base["a"][c] for c in used)
    losses = sum(base["a"][c] and not base["b"][c] for c in used)
    n = len(used)
    low, high = folder_score.paired_interval(wins, losses, n, frozen["alpha"]) if n else (0.0, 0.0)
    effect = (wins - losses) / n if n else 0.0
    out = {"cases_used": n, "base_quality": {"wins": wins, "losses": losses, "effect": round(effect, 3), "interval": [round(low, 3), round(high, 3)],
                                             "non_inferior": effect >= -frozen["margin"] and high >= -frozen["margin"]}}
    if incremental:
        med = lambda arm, f: statistics.median(f(by[(c, arm)]) for c in incremental)
        unneeded = med("b", lambda r: len(r["metrics"]["unneeded_reads"]))
        bytes_a, bytes_b = med("a", lambda r: r["metrics"]["gh_bytes"]), med("b", lambda r: r["metrics"]["gh_bytes"])
        tokens_a, tokens_b = med("a", lambda r: r["tokens"]), med("b", lambda r: r["tokens"])
        d = frozen["saving"]
        out["saving"] = {"incremental_clusters": len(incremental), "median_unneeded_bodies_read_b": unneeded,
                         "tracker_bytes_ratio_a_over_b": round(bytes_a / bytes_b, 2) if bytes_b else None,
                         "token_ratio_b_over_a": round(tokens_b / tokens_a, 3) if tokens_a else None,
                         "met": bool(unneeded <= d["max_median_unchanged_bodies_read_b"] and bytes_b and bytes_a / bytes_b >= d["min_median_tracker_bytes_ratio_a_over_b"]
                                     and tokens_a and tokens_b <= tokens_a * d["max_median_token_ratio_b_over_a"])}
    claim = report.get("claims", {}).get("full")
    if claim and claim["verdict"] in ("IMPROVEMENT", "NO_MEANINGFUL_CHANGE") and not (out["base_quality"]["non_inferior"] and out.get("saving", {}).get("met")):
        out["downgraded_from"] = claim["verdict"]
        claim["verdict"], claim["reason"] = "INCONCLUSIVE", "cost claim: base quality not non-inferior or declared saving not met"
    return out


def harness(state, name, split, cases, arms, trials, env):
    command = [sys.executable, str(HERE / "harness.py"), "--state", str(state), "--run-name", name, "--splits", split, "--cases", *cases,
               "--arms", *arms, "--trials", str(trials), "--jobs", "3"]
    subprocess.run(command, env=env, check=True)


def run(model, state, claude):
    cfg, spec = MODELS[model], experiment(model)
    sched = efficient.schedule(spec)
    state = Path(state).expanduser().resolve()
    state.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "CLAUDE_BIN": str(HERE / "claude_model.sh"), "PILOT442_REAL_CLAUDE": str(claude), "PILOT442_MODEL": cfg["id"],
           "PILOT442_SESSION_BUDGET_USD": cfg["session_budget_usd"]}
    name = f"final-{model}"

    def spent():
        return sum(r["cost_usd"] or 0 for r in read_rows(state))

    def guard(sessions):
        need = sessions * cfg["assumed_session_max_usd"]
        if spent() + need > cfg["spend_cap_usd"]:
            print(f"STOP: spent {spent():.2f} USD plus {need:.2f} for the next batch would pass the {cfg['spend_cap_usd']} USD cap", flush=True)
            sys.exit(4)

    gates = [g["case"] for g in sched["gates"]]
    done = {(r["case"], r["arm"], r["trial"]) for r in read_rows(state)}
    if any((g, a, t) not in done for g in gates for a in ("a", "b") for t in range(cfg["gate_trials"])):
        guard(len(gates) * 2 * cfg["gate_trials"])
        harness(state, name, "gate", gates, ["a", "b"], cfg["gate_trials"], env)
    report = analyse(spec, sched, read_rows(state))
    for i, n_now in enumerate(sched["looks"]):
        if report.get("stop") in ("critical case", "all claims decided", "invalid") or report.get("verdict") == "INVALID":
            break
        rows = sched["cases"][:n_now]
        done = {(r["case"], r["arm"], r["trial"]) for r in read_rows(state)}
        todo_arms = [r["case"] for r in rows if any((r["case"], a, 0) not in done for a in ("a", "b"))]
        todo_control = [r["case"] for r in rows if r["control"] and (r["case"], "control", 0) not in done]
        guard(2 * len(todo_arms) + len(todo_control))
        if todo_arms:
            harness(state, name, "test", todo_arms, ["a", "b"], 1, env)
        if todo_control:
            harness(state, name, "test", todo_control, ["control"], 1, env)
        report = analyse(spec, sched, read_rows(state))
        print(f"look {i + 1} ({n_now} cases): stop={report.get('stop')} spent={spent():.2f} USD", flush=True)
    print(json.dumps(report.get("claims", report), indent=1))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["schedule", "run", "report"])
    parser.add_argument("--model", required=True, choices=sorted(MODELS))
    parser.add_argument("--state", type=Path)
    parser.add_argument("--claude", type=Path, help="the Claude Code binary to run subjects with")
    options = parser.parse_args()
    spec = experiment(options.model)
    sched = efficient.schedule(spec)
    if options.command == "schedule":
        print(json.dumps({"cases": [r["case"] for r in sched["cases"]], "looks": sched["looks"], "gates": [g["case"] for g in sched["gates"]],
                          "max_sessions": efficient.sessions(sched)}))
        return 0
    if not options.state:
        parser.error("--state is required")
    if options.command == "run":
        run(options.model, options.state, options.claude or Path.home() / ".local/share/claude/versions" / json.loads((HERE / "arms.json").read_text())["claude_version"])
        return 0
    results = read_rows(options.state)
    report = analyse(spec, sched, results)
    if report.get("verdict") != "INVALID":
        report["extras"] = extras(spec, sched, results, report)
    report["runs"] = len(results)
    report["spent_usd"] = round(sum(r["cost_usd"] or 0 for r in results), 2)
    print(json.dumps(report, indent=1))
    verdicts = {c["verdict"] for c in report.get("claims", {}).values()} or {report.get("verdict")}
    return 3 if "INVALID" in verdicts else 1 if "REGRESSION" in verdicts else 0 if verdicts <= {"IMPROVEMENT", "NO_MEANINGFUL_CHANGE"} else 2


if __name__ == "__main__":
    sys.exit(main())
