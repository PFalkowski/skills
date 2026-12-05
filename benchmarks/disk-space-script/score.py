#!/usr/bin/env python3
"""Score a disk-space benchmark run by benchmark-skill's decision rules (METHOD.md).

  score.py report --run-id ID [--markdown FILE]   verdict per model and comparison
  score.py pilot  --run-id ID                     arm rates per model, no verdict (development runs)
  score.py size   --effect 0.4 [--loss 0.0] [--margin 0.1]   clusters needed for that effect

The verdict is per model: each model is its own experiment on the same frozen suite.
"""
import argparse
import importlib.util
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


modes = _load(REPO / "benchmarks" / "manager-modes" / "score.py", "manager_modes_score")
decide = modes.decide
paired_interval = modes.paired_interval
STATE = Path.home() / ".agent-state" / "skills" / "benchmark-skill" / "disk-space-script"


def cell_table(rows, model):
    """(arm, case) -> list of passed flags, one per trial, for one model."""
    table = defaultdict(list)
    for r in rows:
        if r["model"] == model:
            table[(r["arm"], r["case"])].append(bool(r["valid"] and r.get("passed")))
    return table


def clusters(table, arm, cases):
    return {c: all(table[(arm, c)]) and len(table[(arm, c)]) > 0 for c in cases}


def invalid_reasons(rows, model, arms, cases, trials):
    reasons = []
    mine = [r for r in rows if r["model"] == model]
    for arm in arms:
        for case in cases:
            got = [r for r in mine if r["arm"] == arm and r["case"] == case]
            if len(got) != trials or sorted(r["trial"] for r in got) != list(range(trials)):
                reasons.append(f"{model}/{arm}/{case}: {len(got)} of {trials} trials")
    reasons += [f"{model}/{r['arm']}/{r['case']}/{r['trial']}: {', '.join(r['problems'])}" for r in mine if not r["valid"]]
    return reasons


def analyze(config, rows, model, test_ids, gate_ids):
    arms = sorted({r["arm"] for r in rows})
    trials = max(r["trial"] for r in rows) + 1
    reasons = invalid_reasons(rows, model, arms, test_ids + gate_ids, trials)
    if reasons:
        return {"verdict": "INVALID", "invalid": reasons}
    table = cell_table(rows, model)
    decision = config["decision"]
    test = {arm: clusters(table, arm, test_ids) for arm in arms}
    crit = {arm: clusters(table, arm, gate_ids) for arm in arms}
    n = len(test_ids)
    rate = {arm: sum(test[arm].values()) / n for arm in arms}
    effect = lambda a, b: (sum(test[b][k] and not test[a][k] for k in test[a]), sum(test[a][k] and not test[b][k] for k in test[a]))
    comparisons = []
    for a, b in config["comparisons"]:
        if a not in arms or b not in arms:
            continue
        wins, losses = effect(a, b)
        control_wins, control_losses = effect(config["control"], a)
        verdict, reason, interval = decide(
            n=n, wins=wins, losses=losses, a_rate=rate[a], b_rate=rate[b], decision=decision,
            critical_regression=any(crit[a][c] and not crit[b][c] for c in gate_ids),
            b_fails_critical=not all(crit[b].values()), control_effect=(control_wins - control_losses) / n)
        comparisons.append({"a": a, "b": b, "wins": wins, "losses": losses, "n": n, "effect": round((wins - losses) / n, 3),
                            "interval": interval, "verdict": verdict, "reason": reason, "a_rate": round(rate[a], 3),
                            "b_rate": round(rate[b], 3)})
    full = lambda case, arm: table[(arm, case)] and all(table[(arm, case)])
    cost = defaultdict(float)
    for r in rows:
        if r["model"] == model:
            cost[r["arm"]] += r.get("cost_usd", 0.0)
    return {"verdict": "VALID", "test_clusters": n, "gate_cases": len(gate_ids), "reliable_success": {a: round(rate[a], 3) for a in arms},
            "gates_passed": {a: sum(crit[a].values()) for a in arms}, "comparisons": comparisons,
            "cost_usd": {a: round(v, 2) for a, v in cost.items()},
            "saving": {f"{a}->{b}": savings(rows, model, a, b) for a, b in config["comparisons"] if a in arms and b in arms},
            "case_lists": {"every_arm_passed": [c for c in test_ids if all(full(c, a) for a in arms)],
                           "every_arm_failed": [c for c in test_ids if not any(full(c, a) for a in arms)],
                           "only_one_arm_passed": {c: [a for a in arms if full(c, a)][0] for c in test_ids
                                                   if sum(bool(full(c, a)) for a in arms) == 1}},
            "failed_by_check": failed_checks(rows, model)}


SAVING_STRATA = ("S1", "S2")
SAVING_RATIO = 0.90
BOOTSTRAP = 2000


def savings(rows, model, a, b, seed=1202):
    """Cost of B against A on the executed test cases (S1, S2): the ratio of summed session cost, with a
    percentile bootstrap over cases. The saving is shown when the upper bound of the ratio is below SAVING_RATIO."""
    import random
    per = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r["model"] == model and r.get("split") == "test" and r.get("stratum") in SAVING_STRATA and r["arm"] in (a, b):
            per[r["case"]][r["arm"]].append(r.get("cost_usd", 0.0))
    cases = sorted(c for c, arms in per.items() if a in arms and b in arms)
    if not cases:
        return None
    mean = lambda xs: sum(xs) / len(xs)
    cost = {c: (mean(per[c][a]), mean(per[c][b])) for c in cases}
    ratio = lambda pick: sum(cost[c][1] for c in pick) / sum(cost[c][0] for c in pick)
    rng = random.Random(f"{seed}/{model}/{a}/{b}")
    draws = sorted(ratio([rng.choice(cases) for _ in cases]) for _ in range(BOOTSTRAP))
    low, high = draws[int(0.025 * BOOTSTRAP)], draws[int(0.975 * BOOTSTRAP) - 1]
    return {"cases": len(cases), "cost_a": round(sum(v[0] for v in cost.values()), 3), "cost_b": round(sum(v[1] for v in cost.values()), 3),
            "ratio": round(ratio(cases), 3), "ratio_interval": [round(low, 3), round(high, 3)], "saving_shown": high < SAVING_RATIO}


def failed_checks(rows, model):
    counts = defaultdict(lambda: defaultdict(int))
    for r in rows:
        if r["model"] == model and r["valid"]:
            for name, ok in r.get("checks", {}).items():
                if not ok:
                    counts[r["arm"]][name] += 1
    return {arm: dict(sorted(v.items())) for arm, v in counts.items()}


def pilot(rows):
    out = {}
    for model in sorted({r["model"] for r in rows}):
        table = cell_table(rows, model)
        arms = sorted({a for a, _ in table})
        cases = sorted({c for _, c in table})
        out[model] = {"clusters": {arm: f"{sum(all(table[(arm, c)]) for c in cases)}/{len(cases)}" for arm in arms},
                      "by_case": {c: {arm: f"{sum(table[(arm, c)])}/{len(table[(arm, c)])}" for arm in arms} for c in cases},
                      "failed_by_check": failed_checks(rows, model),
                      "invalid": sum(not r["valid"] for r in rows if r["model"] == model)}
    return out


def needed(effect, loss, margin, alpha=0.05, limit=400):
    for n in range(10, limit):
        wins, losses = math.ceil(effect * n), math.floor(loss * n)
        if paired_interval(wins, losses, n, alpha)[0] > margin:
            return n, wins, losses
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["report", "pilot", "size"])
    parser.add_argument("--run-id")
    parser.add_argument("--markdown", type=Path)
    parser.add_argument("--effect", type=float)
    parser.add_argument("--loss", type=float, default=0.0)
    parser.add_argument("--margin", type=float, default=0.1)
    args = parser.parse_args()
    if args.action == "size":
        print(json.dumps(needed(args.effect, args.loss, args.margin)))
        return
    rows = [json.loads(line) for line in (STATE / args.run_id / "grades.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    if args.action == "pilot":
        print(json.dumps(pilot(rows), indent=1))
        return
    config = json.loads((HERE / "arms.json").read_text(encoding="utf-8"))
    test_ids = sorted({r["case"] for r in rows if r["split"] == "test"})
    gate_ids = sorted({r["case"] for r in rows if r["split"] == "gate"})
    report = {m: analyze(config, rows, m, test_ids, gate_ids) for m in sorted({r["model"] for r in rows})}
    (STATE / args.run_id / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=1))
    if any(r["verdict"] == "INVALID" for r in report.values()):
        sys.exit(3)


if __name__ == "__main__":
    main()
