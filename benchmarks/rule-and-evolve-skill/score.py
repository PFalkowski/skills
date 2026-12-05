#!/usr/bin/env python3
"""Grade a run's subjects by script and decide by benchmark-skill's rules (METHOD.md § Verdict precedence).

  python3 score.py --state <state> --run <name> --split test [--gate-run <name>] [--context context.json]
  python3 score.py --state <state> --run <name> --split dev --pilot        # per-case table, no verdict

A cluster passes for an arm only when every case and every trial in it passes. Each model is decided on its own;
the claim holds only when both models give IMPROVEMENT.
"""
import argparse
import json
from pathlib import Path

import rse

MODELS = ("opus", "sonnet")


def trials_of(manifest, case_id):
    return manifest.get("trials_by_case", {}).get(case_id, manifest["trials"])


def load_run(state, name, cases):
    folder = state / "runs" / name
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    by_id = {c["id"]: c for c in cases}
    cells, problems = {}, []
    for case_id in manifest["cases"]:
        for arm in manifest["arms"]:
            for model in manifest["models"]:
                for trial in range(trials_of(manifest, case_id)):
                    cell = folder / f"{case_id}__{arm}__{model}__{trial}"
                    if not (cell / "record.json").exists():
                        problems.append(f"{cell.name}: no record")
                        continue
                    record = json.loads((cell / "record.json").read_text(encoding="utf-8"))
                    if record["invalid"]:
                        problems.append(f"{cell.name}: {record['invalid']}")
                    before = json.loads((cell / "before.json").read_text(encoding="utf-8"))
                    cells[(case_id, arm, model, trial)] = rse.grade(by_id[case_id], cell / "final" / "repo", before) | {"record": record}
    return manifest, cells, problems


def cluster_table(cases, manifest, cells, model):
    """arm -> cluster -> passed, over the run's cases."""
    table = {arm: {} for arm in manifest["arms"]}
    for arm in manifest["arms"]:
        for case in cases:
            if case["id"] not in manifest["cases"]:
                continue
            ok = all(cells[(case["id"], arm, model, t)]["passed"] for t in range(trials_of(manifest, case["id"])))
            table[arm][case["cluster"]] = table[arm].get(case["cluster"], True) and ok
    return table


def decide(*, n, wins, losses, a_rate, b_rate, decision, critical_regression, b_fails_critical, control_effect):
    m = decision["margin"]
    low, high = rse.paired_interval(wins, losses, n, decision["alpha"])
    interval = (round(low, 3), round(high, 3))
    if decision["ceiling_rate"] <= 2 * m:
        return "INVALID", "ceiling rate at or below twice the margin", interval
    if decision["grader_validated"] and critical_regression:
        return "REGRESSION", "a critical case A passed fails in B", interval
    if not (decision["grader_validated"] and decision["holdout_frozen"] and decision["sampling"] == "representative" and n >= decision["min_clusters"]):
        return "INCONCLUSIVE", "design: graders, holdout, sampling or cluster count", interval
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


def pilot(cases, manifest, cells, problems):
    lines = [f"invalid or missing: {len(problems)}"] + problems[:10]
    for model in manifest["models"]:
        lines.append(f"\n{model}: case  " + "  ".join(f"{a:>8}" for a in manifest["arms"]))
        rates = {a: [] for a in manifest["arms"]}
        for case in cases:
            row = []
            for arm in manifest["arms"]:
                ok = all(cells[(case["id"], arm, model, t)]["passed"] for t in range(trials_of(manifest, case["id"])))
                rates[arm].append(ok)
                row.append(f"{'pass' if ok else 'FAIL':>8}")
            lines.append(f"  {case['id']} {case['family']:6} {case.get('subtype', case.get('verdict', '')):>22} {case['repo']:6} " + " ".join(row))
        lines.append("  rate: " + "  ".join(f"{a}={sum(v) / len(v):.2f}" for a, v in rates.items()))
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--run", required=True, help="the run of the test split")
    parser.add_argument("--gate-run", help="the run of the gate split")
    parser.add_argument("--split", default="test")
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--context", type=Path, default=rse.HERE / "context.json")
    parser.add_argument("--cases-dir", type=Path)
    options = parser.parse_args()
    state = options.state.expanduser().resolve()
    cases = rse.load_cases(options.split, options.cases_dir)
    manifest, cells, problems = load_run(state, options.run, cases)
    cases = [c for c in cases if c["id"] in manifest["cases"]]
    if options.pilot:
        print(pilot([c for c in cases if c["id"] in manifest["cases"]], manifest, cells, problems))
        return
    frozen = json.loads(options.context.read_text(encoding="utf-8"))
    decision = frozen["decision"] | {"holdout_frozen": True, "grader_validated": True}
    gate_cases = rse.load_cases("gate", options.cases_dir.parent / "gate" if options.cases_dir else None)
    gate_manifest, gate_cells, gate_problems = load_run(state, options.gate_run, gate_cases) if options.gate_run else (None, {}, [])
    problems += gate_problems
    report = {"run": options.run, "gate_run": options.gate_run, "invalid": problems}
    if problems:
        report["verdict"] = "INVALID"
    else:
        report["models"] = {}
        for model in manifest["models"]:
            table = cluster_table(cases, manifest, cells, model)
            n = len(table["a"])
            rate = {arm: sum(table[arm].values()) / n for arm in table}
            critical = {arm: all(gate_cells[(c["id"], arm, model, t)]["passed"] for c in gate_cases for t in range(trials_of(gate_manifest, c["id"])))
                        if gate_manifest else True for arm in table}
            crit_ids = {arm: {c["id"]: all(gate_cells[(c["id"], arm, model, t)]["passed"] for t in range(trials_of(gate_manifest, c["id"]))) for c in gate_cases}
                        for arm in table} if gate_manifest else {arm: {} for arm in table}

            def effect(first, second):
                wins = sum(table[second][k] and not table[first][k] for k in table[first])
                return wins, sum(table[first][k] and not table[second][k] for k in table[first])

            wins, losses = effect("a", "b")
            cw, cl = effect("control", "a")
            verdict, reason, interval = decide(
                n=n, wins=wins, losses=losses, a_rate=rate["a"], b_rate=rate["b"], decision=decision,
                critical_regression=any(crit_ids["a"][c] and not crit_ids["b"][c] for c in crit_ids["a"]),
                b_fails_critical=not all(crit_ids["b"].values()), control_effect=(cw - cl) / n)
            per_case = {c["id"]: {arm: sum(cells[(c["id"], arm, model, t)]["passed"] for t in range(trials_of(manifest, c["id"]))) for arm in table} for c in cases}
            full = lambda cid, arm: per_case[cid][arm] == trials_of(manifest, cid)
            report["models"][model] = {
                "test_clusters": n, "reliable_success": {a: round(r, 3) for a, r in rate.items()},
                "only_b_passed": wins, "only_a_passed": losses, "effect": round((wins - losses) / n, 3), "interval": interval,
                "control_effect_of_a": round((cw - cl) / n, 3), "verdict": verdict, "reason": reason,
                "gates_passed": {a: sum(v.values()) for a, v in crit_ids.items()}, "gates": len(gate_cases),
                "every_arm_passed": [c for c in per_case if all(full(c, a) for a in table)],
                "every_arm_failed": [c for c in per_case if not any(full(c, a) for a in table)],
                "only_one_arm_passed": {c: [a for a in table if full(c, a)][0] for c in per_case if sum(full(c, a) for a in table) == 1},
                "by_family": {fam: {a: sum(table[a][c["cluster"]] for c in cases if c["family"] == fam) for a in table} for fam in ("plan", "decide", "keep")}}
        verdicts = {m: r["verdict"] for m, r in report["models"].items()}
        report["verdict"] = "IMPROVEMENT" if set(verdicts.values()) == {"IMPROVEMENT"} else (
            "REGRESSION" if "REGRESSION" in verdicts.values() else
            "NO_MEANINGFUL_CHANGE" if set(verdicts.values()) <= {"NO_MEANINGFUL_CHANGE", "IMPROVEMENT"} else "INCONCLUSIVE")
        report["per_model_verdicts"] = verdicts
    (state / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
