#!/usr/bin/env python3
"""Score a run of the slice-review benchmark by benchmark-skill's decision rules (METHOD.md).

  python3 score.py --state DIR --runs RUN.jsonl [RUN2.jsonl ...] [--splits test gate] [--models M ...]

Regrades every stored output with grade.py. Each model is its own experiment. A run is INVALID
when any result is missing, duplicated, extra, empty, cut off or an infrastructure fault.
Comparisons: A against B (the claim) and control against A (the sensitivity gate).
"""
import argparse
import importlib.util
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import grade  # noqa: E402

_spec = importlib.util.spec_from_file_location("manager_modes_score", HERE.parent / "manager-modes" / "score.py")
_mm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mm)
decide = _mm.decide

PLAN = json.loads((HERE / "plan.json").read_text(encoding="utf-8"))


def read_results(paths):
    results, problems = {}, []
    for path in paths:
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            rec = json.loads(line)
            if rec["type"] != "result":
                continue
            key = (rec["model"], rec["arm"], rec["case"], rec["trial"])
            if key in results:
                problems.append(f"duplicate {key}")
            results[key] = rec
    return results, problems


def analyze(cases, results, arms, model, trials, decision, primary="test"):
    problems = []
    expected = {(model, arm, c["id"], t) for arm in arms for c in cases for t in range(trials)}
    have = {k for k in results if k[0] == model}
    problems += [f"missing {k}" for k in sorted(expected - have)] + [f"extra {k}" for k in sorted(have - expected)]
    problems += [f"{k}: {results[k].get('why')}" for k in sorted(have & expected) if not results[k].get("valid")]
    if problems:
        return {"verdict": "INVALID", "invalid": problems[:20], "invalid_count": len(problems)}
    passed, reasons = {}, {}
    for (m, arm, cid, t), rec in results.items():
        if m != model:
            continue
        case = next(c for c in cases if c["id"] == cid)
        ok, why = grade.grade(case, rec["output"])
        passed[(arm, cid, t)] = ok
        reasons[(arm, cid, t)] = why
    by_cluster = defaultdict(list)
    for c in cases:
        by_cluster[c["cluster"]].append(c["id"])
    test_clusters = sorted({c["cluster"] for c in cases if c["split"] == primary})

    def cluster_ok(arm, cluster):
        return all(passed[(arm, cid, t)] for cid in by_cluster[cluster] for t in range(trials))

    def case_ok(arm, cid):
        return all(passed[(arm, cid, t)] for t in range(trials))

    n = len(test_clusters)
    ok = {arm: {cl: cluster_ok(arm, cl) for cl in test_clusters} for arm in arms}
    rate = {arm: sum(ok[arm].values()) / n for arm in arms}
    critical = [c["id"] for c in cases if c["critical"]]
    crit = {arm: {cid: case_ok(arm, cid) for cid in critical} for arm in arms}

    def effect(x, y):
        wins = sum(ok[y][c] and not ok[x][c] for c in test_clusters)
        losses = sum(ok[x][c] and not ok[y][c] for c in test_clusters)
        return wins, losses

    report = {"verdict": "VALID", "model": model, "test_clusters": n, "trials": trials,
              "reliable_success": {a: round(rate[a], 3) for a in arms},
              "critical_passed": {a: f"{sum(crit[a].values())}/{len(critical)}" for a in arms}, "comparisons": []}
    family = {c["cluster"]: c["family"] for c in cases if c["split"] == primary}
    report["by_family"] = {f: {a: f"{sum(ok[a][cl] for cl in test_clusters if family[cl] == f)}/{sum(1 for cl in test_clusters if family[cl] == f)}" for a in arms}
                           for f in sorted(set(family.values()))}
    if "control" in arms and "a" in arms:
        cw, cl_ = effect("control", "a")
        control_effect = (cw - cl_) / n
    else:
        control_effect = None
    if "a" in arms and "b" in arms:
        wins, losses = effect("a", "b")
        verdict, reason, interval = decide(
            n=n, wins=wins, losses=losses, a_rate=rate["a"], b_rate=rate["b"], decision=decision,
            critical_regression=any(crit["a"][c] and not crit["b"][c] for c in critical),
            b_fails_critical=not all(crit["b"].values()),
            control_effect=control_effect if control_effect is not None else 1.0)
        report["comparisons"].append({"a": "a", "b": "b", "wins": wins, "losses": losses, "n": n,
                                      "effect": round((wins - losses) / n, 3), "interval": interval,
                                      "verdict": verdict, "reason": reason,
                                      "sensitivity_gate_checked": control_effect is not None})
    if control_effect is not None:
        report["control_to_a"] = {"wins": cw, "losses": cl_, "effect": round(control_effect, 3)}
    per_case = {c["id"]: {a: sum(passed[(a, c["id"], t)] for t in range(trials)) for a in arms} for c in cases}
    full = lambda cid, arm: per_case[cid][arm] == trials
    report["case_lists"] = {
        "every_arm_passed": [c for c in per_case if all(full(c, a) for a in arms)],
        "every_arm_failed": [c for c in per_case if not any(full(c, a) for a in arms)],
        "only_one_arm_passed": {c: [a for a in arms if full(c, a)][0] for c in per_case if sum(full(c, a) for a in arms) == 1},
    }
    report["per_case"] = per_case
    report["failure_reasons"] = {f"{a}/{cid}/{t}": reasons[(a, cid, t)] for (a, cid, t) in sorted(reasons) if not passed[(a, cid, t)]}
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--runs", required=True, nargs="+", type=Path)
    parser.add_argument("--splits", nargs="+", default=["test", "gate"])
    parser.add_argument("--models", nargs="+", default=PLAN["models"])
    parser.add_argument("--arms", nargs="+", default=["control", "a", "b"])
    parser.add_argument("--decision", type=Path, help="decision JSON overriding plan.json (frozen flags set at the run)")
    parser.add_argument("--primary", default="test", help="the split whose clusters form the estimate (dev for calibration)")
    parser.add_argument("--out", type=Path)
    o = parser.parse_args()
    decision = json.loads(o.decision.read_text(encoding="utf-8")) if o.decision else PLAN["decision"]
    cases = [c for split in o.splits for c in grade.load_cases([split])]
    results, problems = read_results(o.runs)
    reports = {}
    for model in o.models:
        reports[model] = analyze(cases, results, o.arms, model, PLAN["trials"], decision, o.primary)
        if problems:
            reports[model] = {"verdict": "INVALID", "invalid": problems}
    text = json.dumps(reports, indent=1)
    if o.out:
        o.out.write_text(text, encoding="utf-8")
    print(text if len(text) < 6000 else json.dumps({m: {k: v for k, v in r.items() if k not in ("per_case", "failure_reasons")} for m, r in reports.items()}, indent=1))


if __name__ == "__main__":
    main()
