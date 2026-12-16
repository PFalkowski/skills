#!/usr/bin/env python3
"""Provisional sizing of the scored run by simulation, with the gate rule's own functions (efficient.py of the `benchmark-skill/observed-gap-gate` branch).

PROVISIONAL: the final sizing is run after that branch merges, from the then-current efficient.py. This script only wraps `beta_truth` and `simulate` of that file
(passed with --efficient, a read-only copy of the branch) to count, over many simulated experiments, how often the full claim ends IMPROVEMENT, NO_MEANINGFUL_CHANGE or
INCONCLUSIVE and why, which `efficient.py plan` does not print (it reports only the chance of the one verdict the declared effect calls for).

  python3 size_provisional.py --efficient <checkout>/benchmark-skill/scripts --plan plan.json --counts 60 100 140 200
plan.json: {"edits": ["e2"], "strata": {"registered": {"cases": 45, "a": .., "control": .., "icc": ..}, ...}, "effects": {"e2": {"missing": 0.5}},
            "usd": {"a": .., "control": ..}, "sims": 300, "seed": 7}. "cases" are the declared mix weights (they also split every n by the mix).
"""
import argparse
import copy
import importlib
import json
import random
import sys
from collections import Counter


def tally(eff, plan, n, rng, sims):
    shares = {s: v["cases"] for s, v in plan["strata"].items()}
    total = sum(shares.values())
    counts = {s: max(1, round(n * shares[s] / total)) for s in shares}
    spec = {"edits": plan["edits"], "generators": {}, "gate_cases": [], "looks": plan.get("looks", [0.4, 0.7, 1.0]), "control_fraction": 1.0,
            "arms_per_case": len(plan["edits"]) + 1, "gate_trials": 2, "decision": plan.get("decision", {}), "mix": shares,
            "cases": [{"id": f"{s}{i}", "stratum": s} for s in sorted(counts) for i in range(counts[s])]}
    verdicts, reasons, used, maximum = Counter(), Counter(), [], 0
    for _ in range(sims):
        run_spec = {**spec, "seed": rng.randrange(10**9)}
        report = eff.simulate(run_spec, eff.beta_truth(run_spec, plan, rng), rng)
        claim = report["claims"].get("full", {})
        verdicts[claim.get("verdict")] += 1
        if claim.get("reason"):
            reasons[claim["reason"]] += 1
        used.append(report["sessions"])
        maximum = report["max_sessions"]
    mean = sum(used) / sims
    return {"cases": sum(counts.values()), "per_stratum": counts, "verdicts": {k: round(v / sims, 3) for k, v in verdicts.items()},
            "reasons": {k: round(v / sims, 3) for k, v in reasons.items()}, "mean_sessions": round(mean), "max_sessions": maximum,
            "usd_expected": round(mean * (2 * plan["usd"]["a"] + plan["usd"]["control"]) / 3, 2),
            "usd_max": round(maximum * (2 * plan["usd"]["a"] + plan["usd"]["control"]) / 3, 2)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--efficient", required=True)
    p.add_argument("--plan", required=True)
    p.add_argument("--counts", type=int, nargs="+", required=True)
    options = p.parse_args()
    sys.path.insert(0, options.efficient)
    eff = importlib.import_module("efficient")
    base = json.load(open(options.plan, encoding="utf-8"))
    equal = copy.deepcopy(base)
    equal["effects"] = {e: {} for e in base["edits"]}
    out = {"declared": [], "equal_arms": []}
    for n in options.counts:
        rng = random.Random(base.get("seed", 7) + n)
        out["declared"].append(tally(eff, base, n, rng, base.get("sims", 300)))
        out["equal_arms"].append(tally(eff, equal, n, random.Random(base.get("seed", 7) + n), base.get("sims", 300)))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
