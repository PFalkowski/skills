#!/usr/bin/env python3
"""Score a run under plan.json's frozen decision rule.

    score.py <run-dir>
"""
import json
import sys
from math import comb
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = json.loads((HERE / "plan.json").read_text(encoding="utf-8"))


def sign_p(wins, losses):
    n = wins + losses
    if n == 0:
        return 1.0
    k = min(wins, losses)
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


def main():
    run = Path(sys.argv[1])
    cells = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((run / "cells").glob("*.json"))]
    cases = PLAN["splits"]["test"]
    arms = list(PLAN["arms"])
    grid = {(c["case"], c["arm"]): c for c in cells}
    missing = [(c, a) for c in cases for a in arms if (c, a) not in grid]
    infra = [k for k, c in grid.items() if c.get("returncode") not in (0, None) and not c.get("subtype")]
    dec = PLAN["decision"]
    report = {"run": run.name, "missing": missing, "infra_errors": infra, "arms": {}, "claims": [], "cases": {}}
    for a in arms:
        rows = [grid[(c, a)] for c in cases if (c, a) in grid]
        report["arms"][a] = {
            "pass_rate": round(sum(r["passed"] for r in rows) / len(cases), 3),
            "mean_fraction": round(sum(r["grade"]["fraction"] for r in rows) / len(cases), 3),
            "cost_usd": round(sum(r.get("cost_usd") or 0 for r in rows), 2),
            "mean_seconds": round(sum(r["seconds"] for r in rows) / len(cases), 1),
            "agent_calls": sum(r["agent_calls"] for r in rows),
            "agent_models": sorted({m for r in rows for m in r["agent_models"]}),
            "contaminated": [r["case"] for r in rows if r["contaminated"]],
            "timeouts": [r["case"] for r in rows if r.get("error") == "timeout"],
        }
    for c in cases:
        report["cases"][c] = {a: (grid[(c, a)]["passed"], grid[(c, a)]["grade"]["fraction"]) for a in arms if (c, a) in grid}
    control_rate = report["arms"]["control"]["pass_rate"]
    for claim in PLAN["claims"]:
        a, b = claim["a"], claim["b"]
        wins = sum(1 for c in cases if grid[(c, b)]["passed"] and not grid[(c, a)]["passed"])
        losses = sum(1 for c in cases if grid[(c, a)]["passed"] and not grid[(c, b)]["passed"])
        diff = (wins - losses) / len(cases)
        p = sign_p(wins, losses)
        if missing or infra:
            verdict, reason = "INVALID", "incomplete matrix or infrastructure error"
        elif a == "control" and control_rate >= dec["ceiling_rate"]:
            verdict, reason = "INCONCLUSIVE", "ceiling"
        elif all(not grid[(c, x)]["passed"] for c in cases for x in arms):
            verdict, reason = "INCONCLUSIVE", "floor"
        elif p < 0.05 and diff > dec["margin"]:
            verdict, reason = "IMPROVEMENT", "sign test and margin"
        elif p < 0.05 and diff < -dec["margin"]:
            verdict, reason = "REGRESSION", "sign test and margin"
        else:
            verdict, reason = "INCONCLUSIVE", "underpowered: no decisive split of discordant pairs"
        report["claims"].append({**claim, "b_wins": wins, "b_losses": losses, "paired_diff": round(diff, 3),
                                 "sign_p": round(p, 4), "verdict": verdict, "reason": reason})
    passed_by_all = [c for c in cases if all(grid[(c, x)]["passed"] for x in arms)]
    failed_by_all = [c for c in cases if not any(grid[(c, x)]["passed"] for x in arms)]
    report["non_discriminating"] = passed_by_all
    report["failed_by_all"] = failed_by_all
    report["single_arm_passes"] = {c: [x for x in arms if grid[(c, x)]["passed"]] for c in cases
                                   if sum(grid[(c, x)]["passed"] for x in arms) == 1}
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
