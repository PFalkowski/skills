#!/usr/bin/env python3
"""Simulate the Opus experiment (its 12 sampled clusters, one look, six gates) under declared truths with the pinned efficient.py.

Run: python3 simulate_opus.py [simulations]     Prints, per scenario, how often each verdict and reason comes out.
The gates are taken as passed by both arms, so a gate REGRESSION is not simulated: it happens exactly when B fails a gate A passes.
"""
import collections
import copy
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import efficient_run as er  # noqa: E402

MARGIN = 0.10


def scenarios(plan):
    mix = {s: v["cases"] for s, v in plan["strata"].items()}
    total = sum(mix.values())
    a_full = plan["strata"]["full"]["a"]
    worse = -MARGIN * total / mix["full"] / a_full
    return {"expected: B reliable on 70% of incremental clusters": (0.7, 0.0),
            "B no better than A": (0.0, 0.0),
            "B worse than A by the margin (-0.10 overall, all in unchanged-behaviour clusters)": (0.0, worse * a_full),
            "B fails every unchanged-behaviour cluster A passes (about -0.32 overall)": (0.0, -a_full)}


def main(sims):
    plan = json.loads((HERE / "plan.json").read_text(encoding="utf-8"))
    spec = er.experiment("opus")
    rng = random.Random(plan["seed"])
    for name, (inc, full) in scenarios(plan).items():
        p = copy.deepcopy(plan)
        p["effects"] = {"e": {"incremental": inc, "full": full}}
        count = collections.Counter()
        for _ in range(sims):
            s = {**spec, "seed": rng.randrange(10**9)}
            report = er.efficient.simulate(s, er.efficient.beta_truth(s, p, rng), rng)
            claim = report["claims"].get("full") or {"verdict": report["stop"], "reason": ""}
            count[(claim["verdict"], claim.get("reason", ""))] += 1
        print(name)
        for (verdict, reason), n in sorted(count.items(), key=lambda kv: -kv[1]):
            print(f"  {n / sims:.3f}  {verdict}  {reason}")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 2000)
