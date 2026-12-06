#!/usr/bin/env python3
"""Score one run of the frozen experiment by benchmark-skill's decision rules (METHOD.md).

Reads <state>/results.jsonl written by run.py (arms a, b and control), the frozen plan.json and the
case files. A cluster passes for an arm only when every case and every trial in it passes.
The primary comparison is B against A on the `test` clusters. `gate` cases are critical.

  python3 score.py --state <dir> [--markdown out.md]
"""
import argparse
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
_spec = importlib.util.spec_from_file_location("benchmark_skill_score", REPO / "benchmark-skill" / "scripts" / "score.py")
_method = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_method)
paired_interval = _method.paired_interval


def load_cases(splits):
    cases = []
    for split in splits:
        cases += [json.loads(p.read_text(encoding="utf-8")) for p in sorted((HERE / "cases" / split).glob("*.json"))]
    return cases


def invalid_reasons(cases, arms, trials, cells):
    reasons = []
    for case in cases:
        for arm in arms:
            for trial in range(trials):
                cell = cells.get((case["id"], arm, trial))
                if cell is None:
                    reasons.append(f"{case['id']} {arm} trial {trial}: no result")
                elif not cell["valid"]:
                    reasons.append(f"{case['id']} {arm} trial {trial}: invalid session ({cell.get('stderr', '')[:80]!r}, stop {cell.get('stop')})")
    extra = set(cells) - {(c["id"], a, t) for c in cases for a in arms for t in range(trials)}
    return reasons + [f"unexpected cell {key}" for key in sorted(extra)]


def clusters_passing(cases, arm, trials, cells):
    result = {}
    for case in cases:
        ok = all(cells[(case["id"], arm, t)]["passed"] for t in range(trials))
        result[case["cluster"]] = result.get(case["cluster"], True) and ok
    return result


def decide(*, n, wins, losses, a_rate, b_rate, decision, critical_regression, b_fails_critical, control_effect, claim):
    """METHOD.md § Verdict precedence, steps 2 to 10."""
    m = decision["margin"]
    low, high = paired_interval(wins, losses, n, decision["alpha"])
    interval = (round(low, 3), round(high, 3))
    if decision["ceiling_rate"] <= 2 * m:
        return "INVALID", "ceiling rate at or below twice the margin", interval
    if critical_regression:
        return "REGRESSION", "a critical case A passed in every trial fails in B", interval
    if n < decision["min_clusters"]:
        return "INCONCLUSIVE", "fewer clusters than the plan's minimum", interval
    if high < -m:
        return "REGRESSION", "interval below the negative margin", interval
    floor, ceiling = a_rate <= m, a_rate >= decision["ceiling_rate"]
    if (floor or ceiling) and not decision["last_allowed_suite"]:
        return "INCONCLUSIVE", "run the next rung", interval
    if floor:
        return "INCONCLUSIVE", "floor effect", interval
    if any(effect < -m for effect in decision["earlier_suite_effects"]):
        return "INCONCLUSIVE", "earlier loss", interval
    if control_effect <= m:
        return "INCONCLUSIVE", "skill not visible", interval
    acceptable = b_rate >= decision["quality_floor"] and not b_fails_critical
    if low > m and acceptable:
        return "IMPROVEMENT", "interval above the margin", interval
    if low >= -m and high <= m and acceptable:
        return "NO_MEANINGFUL_CHANGE", "interval inside the margin", interval
    return "INCONCLUSIVE", "ceiling" if ceiling else "interval not decisive", interval


def analyze(plan, cases, cells):
    trials, decision = plan["trials"], plan["decision"]
    arms = ["a", "b", "control"]
    reasons = invalid_reasons(cases, arms, trials, cells)
    if reasons:
        return {"verdict": "INVALID", "invalid": reasons}
    test = [c for c in cases if c["split"] == "test"]
    critical = [c for c in cases if c["critical"]]
    clusters = {arm: clusters_passing(test, arm, trials, cells) for arm in arms}
    n = len(clusters["a"])
    rate = {arm: sum(clusters[arm].values()) / n for arm in arms}
    stratum_of = {c["cluster"]: c["stratum"] for c in test}

    def effect(x, y, keys=None):
        keys = keys if keys is not None else list(clusters[x])
        return (sum(clusters[y][k] and not clusters[x][k] for k in keys), sum(clusters[x][k] and not clusters[y][k] for k in keys))

    def case_ok(case, arm):
        return all(cells[(case["id"], arm, t)]["passed"] for t in range(trials))

    crit_pass = {arm: {c["id"]: case_ok(c, arm) for c in critical} for arm in arms}
    wins, losses = effect("a", "b")
    cw, cl = effect("control", "a")
    verdict, reason, interval = decide(
        n=n, wins=wins, losses=losses, a_rate=rate["a"], b_rate=rate["b"], decision=decision,
        critical_regression=any(crit_pass["a"][c] and not crit_pass["b"][c] for c in crit_pass["a"]),
        b_fails_critical=not all(crit_pass["b"].values()), control_effect=(cw - cl) / n, claim=plan["claim"])
    strata = {}
    for s in sorted(set(stratum_of.values())):
        keys = [k for k in clusters["a"] if stratum_of[k] == s]
        w, l = effect("a", "b", keys)
        strata[s] = {"clusters": len(keys), "rate": {arm: round(sum(clusters[arm][k] for k in keys) / len(keys), 3) for arm in arms},
                     "only_b": w, "only_a": l}
    family_of_cluster = {c["cluster"]: c["family"] for c in test}
    per_family_paired = {}
    for family in sorted(set(family_of_cluster.values())):
        keys = [k for k in clusters["a"] if family_of_cluster[k] == family]
        w, l = effect("a", "b", keys)
        per_family_paired[family] = {"clusters": len(keys), "only_b": w, "only_a": l}
    per_case = {c["id"]: {arm: sum(cells[(c["id"], arm, t)]["passed"] for t in range(trials)) for arm in arms} for c in cases}
    full = lambda cid, arm: per_case[cid][arm] == trials
    return {
        "verdict": verdict, "reason": reason, "interval": interval, "test_clusters": n, "trials": trials,
        "only_b": wins, "only_a": losses, "paired_effect": round((wins - losses) / n, 3),
        "reliable_success": {arm: round(rate[arm], 3) for arm in arms},
        "control_effect": round((cw - cl) / n, 3), "strata": strata, "per_family_paired_descriptive": per_family_paired, "critical": crit_pass,
        "case_lists": {
            "every_arm_passed": [c for c in per_case if all(full(c, a) for a in arms)],
            "every_arm_failed": [c for c in per_case if not any(full(c, a) for a in arms)],
            "only_one_arm_passed": {c: [a for a in arms if full(c, a)][0] for c in per_case if sum(full(c, a) for a in arms) == 1},
        },
        "per_case": per_case,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--splits", nargs="+", default=["test", "gate"])
    parser.add_argument("--plan", type=Path, default=HERE / "plan.json")
    options = parser.parse_args()
    state = options.state.expanduser().resolve()
    plan = json.loads(options.plan.read_text(encoding="utf-8"))
    cases = load_cases(options.splits)
    cells = {}
    for line in (state / "results.jsonl").read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        key = (record["case"], record["arm"], record["trial"])
        if key in cells:
            raise SystemExit(f"duplicate cell {key}")
        cells[key] = record
    report = analyze(plan, cases, cells)
    if report["verdict"] != "INVALID":
        by_arm = {}
        for (cid, arm, t), r in cells.items():
            usage = by_arm.setdefault(arm, {"sessions": 0, "usd": 0.0, "turns": 0, "seconds": 0.0})
            usage["sessions"] += 1
            usage["usd"] += (r.get("stop") or {}).get("cost") or 0
            usage["turns"] += (r.get("stop") or {}).get("turns") or 0
            usage["seconds"] += r.get("seconds") or 0
        report["usage_descriptive"] = {a: {"usd_per_session": round(u["usd"] / u["sessions"], 4), "turns_per_session": round(u["turns"] / u["sessions"], 2),
                                           "seconds_per_session": round(u["seconds"] / u["sessions"], 1)} for a, u in by_arm.items()}
        family_of = {c["id"]: c["family"] for c in cases}
        per_family = {}
        for cid, row in report["per_case"].items():
            fam = per_family.setdefault(family_of[cid], {"cases": 0, "all_trials_passed": {"a": 0, "b": 0, "control": 0}})
            fam["cases"] += 1
            for arm in ("a", "b", "control"):
                fam["all_trials_passed"][arm] += row[arm] == plan["trials"]
        report["per_family_descriptive"] = per_family
    (state / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "per_case"}, indent=1))


if __name__ == "__main__":
    main()
