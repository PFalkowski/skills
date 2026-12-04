#!/usr/bin/env python3
"""Score a nightshift incremental pre-flight run by benchmark-skill's decision rules (METHOD.md § Verdict precedence).

Reads results.jsonl from harness.py and the frozen cases. A test cluster passes for an arm when every trial passes
every check, the claim checks of its mode included. A gate case passes on the base checks (a right backlog, no tracker
writes). Prints the report as JSON and, with --markdown, the tables.
"""
import argparse
import importlib.util
import json
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
_spec = importlib.util.spec_from_file_location("benchmark_skill_score", REPO / "benchmark-skill" / "scripts" / "score.py")
_method = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_method)
paired_interval = _method.paired_interval


def load_results(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def cell_ok(record, split):
    return record["passed_base"] if split == "gate" else record["passed"]


def decide(*, n, wins, losses, a_rate, b_rate, decision, critical_regression, b_fails_critical, control_effect):
    """METHOD.md § Verdict precedence, steps 2 to 10. Returns (verdict, reason, interval)."""
    m = decision["margin"]
    low, high = paired_interval(wins, losses, n, decision["alpha"])
    interval = (round(low, 3), round(high, 3))
    if decision["ceiling_rate"] <= 2 * m:
        return "INVALID", "ceiling rate at or below twice the margin", interval
    if critical_regression:
        return "REGRESSION", "a critical case A passed fails in B", interval
    if n < decision["min_clusters"]:
        return "INCONCLUSIVE", "fewer clusters than declared", interval
    if high < -m:
        return "REGRESSION", "interval below the negative margin", interval
    floor = a_rate <= m
    ceiling = a_rate >= decision["ceiling_rate"]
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


def analyze(cases, results, decision):
    arms, trials = decision["arms"], decision["trials"]
    cells = {}
    invalid = []
    for record in results:
        key = (record["case"], record["arm"], record["trial"])
        if key in cells:
            invalid.append(f"duplicate {key}")
        cells[key] = record
        if record["invalid"]:
            invalid.append(f"{key}: {record['invalid']}")
    for case in cases:
        for arm in arms:
            for trial in range(trials):
                if (case["id"], arm, trial) not in cells:
                    invalid.append(f"missing {(case['id'], arm, trial)}")
    extra = set(cells) - {(c["id"], a, t) for c in cases for a in arms for t in range(trials)}
    invalid += [f"unexpected {k}" for k in sorted(extra)]
    denied = sum(bool(r.get("denials")) for r in results)
    if results and denied / len(results) > decision.get("max_denial_rate", 0.05):
        invalid.append(f"permission denials in {denied} of {len(results)} runs")
    if invalid:
        return {"verdict": "INVALID", "invalid": invalid}
    per_case = {c["id"]: {arm: all(cell_ok(cells[(c["id"], arm, t)], c["split"]) for t in range(trials)) for arm in arms} for c in cases}
    test = [c for c in cases if c["split"] == "test"]
    gate = [c for c in cases if c["split"] == "gate"]
    n = len(test)
    rate = {arm: sum(per_case[c["id"]][arm] for c in test) / n for arm in arms}
    wins = sum(per_case[c["id"]]["b"] and not per_case[c["id"]]["a"] for c in test)
    losses = sum(per_case[c["id"]]["a"] and not per_case[c["id"]]["b"] for c in test)
    control_wins = sum(per_case[c["id"]]["a"] and not per_case[c["id"]]["control"] for c in test)
    control_losses = sum(per_case[c["id"]]["control"] and not per_case[c["id"]]["a"] for c in test)
    critical_regression = any(per_case[c["id"]]["a"] and not per_case[c["id"]]["b"] for c in gate)
    b_fails_critical = not all(per_case[c["id"]]["b"] for c in gate)
    verdict, reason, interval = decide(n=n, wins=wins, losses=losses, a_rate=rate["a"], b_rate=rate["b"], decision=decision,
                                       critical_regression=critical_regression, b_fails_critical=b_fails_critical,
                                       control_effect=(control_wins - control_losses) / n)
    base = {c["id"]: {arm: all(cells[(c["id"], arm, t)]["passed_base"] for t in range(trials)) for arm in arms} for c in test}
    base_wins = sum(base[c["id"]]["b"] and not base[c["id"]]["a"] for c in test)
    base_losses = sum(base[c["id"]]["a"] and not base[c["id"]]["b"] for c in test)
    base_low, base_high = paired_interval(base_wins, base_losses, n, decision["alpha"])
    base_quality = {"wins": base_wins, "losses": base_losses, "effect": round((base_wins - base_losses) / n, 3),
                    "interval": (round(base_low, 3), round(base_high, 3)),
                    "non_inferior": (base_wins - base_losses) / n >= -decision["margin"] and base_high >= -decision["margin"],
                    "rate": {arm: round(sum(base[c["id"]][arm] for c in test) / n, 3) for arm in arms}}
    by_mode = {}
    for c in test:
        mode = cells[(c["id"], "a", 0)]["mode"]
        by_mode.setdefault(mode, []).append(c["id"])
    family = {mode: {arm: sum(per_case[i][arm] for i in ids) for arm in arms} | {"clusters": len(ids)} for mode, ids in by_mode.items()}
    incremental = by_mode.get("incremental", [])

    def unchanged_read(arm):
        values = []
        for i in incremental:
            for t in range(trials):
                metrics = cells[(i, arm, t)]["metrics"]
                values.append(len(metrics["unneeded_reads"]))
        return statistics.median(values) if values else None

    def median_tokens(arm):
        values = [cells[(i, arm, t)]["tokens"] for i in incremental for t in range(trials)]
        return statistics.median(values) if values else None

    tokens = {arm: median_tokens(arm) for arm in arms}
    bytes_read = {arm: statistics.median([cells[(i, arm, t)]["metrics"]["gh_bytes"] for i in incremental for t in range(trials)]) if incremental else None for arm in arms}
    saving = {"incremental_clusters": len(incremental),
              "median_unneeded_bodies_read": {arm: unchanged_read(arm) for arm in arms},
              "median_total_tokens": tokens, "median_tracker_bytes_read": bytes_read,
              "median_cost_usd": {arm: statistics.median([cells[(i, arm, t)]["cost_usd"] or 0 for i in incremental for t in range(trials)]) for arm in arms} if incremental else None}
    declared = decision["saving"]
    saving["met"] = bool(saving["median_unneeded_bodies_read"]["b"] is not None
                         and saving["median_unneeded_bodies_read"]["b"] <= declared["max_median_unchanged_bodies_read_b"]
                         and bytes_read["b"] and bytes_read["a"] / bytes_read["b"] >= declared["min_median_tracker_bytes_ratio_a_over_b"]
                         and tokens["b"] <= tokens["a"] * declared["max_median_token_ratio_b_over_a"])
    if verdict in ("IMPROVEMENT", "NO_MEANINGFUL_CHANGE") and not (base_quality["non_inferior"] and saving["met"]):
        verdict, reason = "INCONCLUSIVE", "cost claim: base quality not non-inferior or declared saving not met"
    lists = {"every_arm_passed": [], "every_arm_failed": [], "only_one_arm_passed": {}}
    for c in test:
        flags = per_case[c["id"]]
        if all(flags.values()):
            lists["every_arm_passed"].append(c["id"])
        elif not any(flags.values()):
            lists["every_arm_failed"].append(c["id"])
        elif sum(flags.values()) == 1:
            lists["only_one_arm_passed"][c["id"]] = [a for a in arms if flags[a]][0]
    claim_checks = {}
    for arm in arms:
        counts = {}
        for i in incremental:
            for t in range(trials):
                for name, ok in cells[(i, arm, t)]["claim"].items():
                    counts.setdefault(name, [0, 0])[0] += bool(ok)
                    counts[name][1] += 1
        claim_checks[arm] = counts
    return {"verdict": verdict, "reason": reason, "interval": interval, "test_clusters": n, "wins": wins, "losses": losses,
            "effect": round((wins - losses) / n, 3), "reliable_success": {a: round(r, 3) for a, r in rate.items()},
            "control_effect": round((control_wins - control_losses) / n, 3), "gate_cases": len(gate),
            "gate_passed": {a: sum(per_case[c["id"]][a] for c in gate) for a in arms}, "critical_regression": critical_regression,
            "runs_with_denials": {arm: sum(bool(r.get("denials")) for r in results if r["arm"] == arm) for arm in arms},
            "runs_with_escape_attempts": {arm: sum(bool(r.get("escapes")) for r in results if r["arm"] == arm) for arm in arms},
            "by_mode": family, "base_quality": base_quality, "saving": saving, "claim_checks_incremental": claim_checks, "case_lists": lists,
            "per_case": per_case, "suites_run": 1}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", required=True, type=Path)
    parser.add_argument("--splits", nargs="+", default=["test", "gate"])
    parser.add_argument("--decision", type=Path, default=HERE / "decision.json")
    parser.add_argument("--control-only-gate", action="store_true")
    options = parser.parse_args()
    decision = json.loads(options.decision.read_text(encoding="utf-8"))
    cases = [json.loads(p.read_text(encoding="utf-8")) for s in options.splits for p in sorted((HERE / "cases" / s).glob("*.json"))]
    report = analyze(cases, load_results(options.results), decision)
    print(json.dumps({k: v for k, v in report.items() if k != "per_case"}, indent=1))


if __name__ == "__main__":
    main()
