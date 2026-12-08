#!/usr/bin/env python3
"""Null and boundary simulation of the frozen designs for original to a, under the pinned gate (B against the control).

  null_simulation.py [--experiments 2000] [--seed 1202] > null-simulation.json

Each experiment draws a fresh schedule seed and fresh case pass probabilities (Beta draws with the declared intraclass correlation),
then runs the whole sequential design with `efficient_pinned.simulate`. A false IMPROVEMENT is an IMPROVEMENT when the true effect is
at most the margin; a false REGRESSION is a REGRESSION when the true effect is at least minus the margin. Each direction must stay at
or below alpha over two (0.025), the level the design spends per direction. Scenarios, per model:
  null          B equals A in every stratum; the control as measured (the gate then usually blocks).
  null_gate_open B equals A, the control at zero, so only the interval can speak.
  edge_up       A passes 0.7 everywhere and B beats it by exactly the margin, the control at zero (the worst case for a false IMPROVEMENT).
  edge_down     the same with B below A by the margin (the worst case for a false REGRESSION).
  planned       the dev rates of original, a and the control: the chance of IMPROVEMENT the design is sized for (not an error rate).
"""
import argparse
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import efficient_pinned as eff  # noqa: E402

RATES = {
    "sonnet": {"A": {"hazards": 0.9167, "caution": 0.15, "windows": 0.5, "plain": 0.97},
               "C": {"hazards": 0.9375, "caution": 0.1875, "windows": 0.5, "plain": 0.97},
               "icc": {"hazards": 0.3, "caution": 0.09, "windows": 0.3, "plain": 0.3}},
    "opus": {"A": {"hazards": 0.6667, "caution": 0.0625, "windows": 0.0, "plain": 0.97},
             "C": {"hazards": 0.9167, "caution": 0.0, "windows": 0.125, "plain": 0.97},
             "icc": {"hazards": 0.47, "caution": 0.62, "windows": 0.3, "plain": 0.3}},
}
PLANNED_B = {"sonnet": {"hazards": 0.9583, "caution": 0.9375, "windows": 1.0, "plain": 0.97},
             "opus": {"hazards": 0.9792, "caution": 0.8375, "windows": 1.0, "plain": 0.97}}
COST = {"sonnet": 0.050, "opus": 0.100}


def plan_for(spec, model, scenario):
    rates = RATES[model]
    counts = {}
    for c in spec["cases"]:
        counts[c["stratum"]] = counts.get(c["stratum"], 0) + 1
    total = sum(counts.values())
    edge = scenario in ("edge_up", "edge_down")
    a = dict.fromkeys(rates["A"], 0.7) if edge else dict(rates["A"])
    control = dict(rates["C"]) if scenario == "null" else dict.fromkeys(a, 0.0)
    effect = dict.fromkeys(a, {"edge_up": 0.05, "edge_down": -0.05}.get(scenario, 0.0))
    if scenario == "planned":
        control = dict(rates["C"])
        effect = {k: round(PLANNED_B[model][k] - a[k], 4) for k in a}
    strata = {s: {"cases": counts[s], "a": a[s], "control": control[s], "icc": rates["icc"][s]} for s in a}
    return {"strata": strata, "effects": {"e1": effect}}, sum(counts[s] / total * effect[s] for s in a)


def run(model, scenario, experiments, seed):
    spec = json.loads((HERE / f"design-{model}.json").read_text(encoding="utf-8"))
    plan, true_effect = plan_for(spec, model, scenario)
    rng = random.Random(f"{seed}/{model}/{scenario}")
    verdicts, reasons, used = {}, {}, []
    for _ in range(experiments):
        trial_spec = {**spec, "seed": rng.randrange(10**9)}
        report = eff.simulate(trial_spec, eff.beta_truth(trial_spec, plan, rng), rng)
        used.append(report["sessions"])
        claim = report["claims"].get("full", {})
        verdicts[claim.get("verdict")] = verdicts.get(claim.get("verdict"), 0) + 1
        reasons[claim.get("reason", "")] = reasons.get(claim.get("reason", ""), 0) + 1
    return {"model": model, "scenario": scenario, "true_effect": round(true_effect, 4), "experiments": experiments,
            "verdicts": verdicts, "reasons": reasons, "mean_sessions": round(sum(used) / experiments, 1), "max_sessions": report["max_sessions"],
            "mean_usd": round(sum(used) / experiments * COST[model], 2), "max_usd": round(report["max_sessions"] * COST[model], 2),
            "false_improvement": round(verdicts.get("IMPROVEMENT", 0) / experiments, 4) if true_effect <= 0.05 + 1e-9 else None,
            "improvement": round(verdicts.get("IMPROVEMENT", 0) / experiments, 4),
            "false_regression": round(verdicts.get("REGRESSION", 0) / experiments, 4) if true_effect >= -0.05 - 1e-9 else None}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--experiments", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=1202)
    args = ap.parse_args(argv)
    rows = [run(m, s, args.experiments, args.seed) for m in ("sonnet", "opus") for s in ("null", "null_gate_open", "edge_up", "edge_down", "planned")]
    declared = 0.05 / 2
    out = {"alpha": 0.05, "per_direction_bound": declared, "rows": rows,
           "all_within_bound": all((r["false_improvement"] or 0) <= declared and (r["false_regression"] or 0) <= declared for r in rows)}
    print(json.dumps(out, indent=1))
    return 0 if out["all_within_bound"] else 1


if __name__ == "__main__":
    sys.exit(main())
