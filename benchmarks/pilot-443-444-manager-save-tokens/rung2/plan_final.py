#!/usr/bin/env python3
"""Size the candidates for the 67 USD run of 2026-12-09 by simulation (no session), with plan_designs.py's functions.

  python3 plan_final.py sizing-designs.json 62 one > sizing-final-result.json

Same frozen inputs as plan_designs.py (regraded dev rates, intraclass correlations, declared effects, 300 simulations,
seed 7, dev data only) with the cap changed. A design fits when its planned maximum at 110 percent of the measured
session costs (arm B and the 2.1.340 build may cost more than arm A on 2.1.336), plus the isolation checks already
charged and the sessions that can be in flight when the ledger nears the cap, stays at or under the cap. The allowance is the unused reservation
of four Opus sessions in flight, 4 x (1.00 - 0.15) = 3.40 USD (0.15 is the 0.137 USD an
Opus session costs, at 110 percent); Opus runs last, and Sonnet's six in flight hold less.

The last block, `point_estimate_gate`, is for information only: the chance of the chosen design if the sensitivity gate
read the observed A-minus-control effect, as the fixed design did, instead of its one-sided lower bound.
"""
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import efficient_pinned as eff
import plan_designs as pd

CAP_USD = 67.0
DRIFT = 1.10
ISOLATION_USD = 0.19
IN_FLIGHT_USD = 3.4
OPUS = {"26": {"sweep-handwritten": 8, "handoff-long": 8, "no-loss": 3, "keep": 7},
        "39": {"sweep-handwritten": 12, "handoff-long": 12, "no-loss": 5, "keep": 10},
        "52": {"sweep-handwritten": 16, "handoff-long": 16, "no-loss": 6, "keep": 14},
        "65": {"sweep-handwritten": 20, "handoff-long": 20, "no-loss": 8, "keep": 17}}


def priced(cfg, factor):
    out = copy.deepcopy(cfg)
    for m in out["models"].values():
        m["usd_a"] *= factor
        m["usd_control"] *= factor
    return out


def opus_row(cfg, alloc, with_chance=True):
    sub = {"clusters": sum(alloc.values()), "cases": alloc,
           **pd.worst(cfg, "opus", alloc, pd.ONE, 2, 1, [1.0])}
    if with_chance:
        sub.update(pd.simulate(cfg, "opus", alloc, pd.ONE, 2, 1, [1.0]))
    return sub


def main_cost(cfg, room, design, arms):
    alloc = pd.allocation(cfg, room)
    return alloc, pd.worst(cfg, "sonnet", alloc, design, arms, 2, cfg["looks"])


def fits(cfg, main, sub):
    return (main["usd"] + sub["usd"]) * DRIFT + ISOLATION_USD + IN_FLIGHT_USD <= CAP_USD


def candidate(cfg, name, room, design, arms, sub):
    alloc, worst = main_cost(cfg, room, design, arms)
    row = {"design": name, "clusters": sum(alloc.values()), "cases": alloc}
    row.update(pd.simulate(cfg, "sonnet", alloc, design, arms, 2, cfg["looks"]))
    row["sonnet_max_sessions"], row["sonnet_max_usd"] = worst["sessions"], round(worst["usd"], 1)
    row["opus_clusters"], row["opus_sessions"], row["opus_usd"] = sub["clusters"], round(sub["sessions"]), round(sub["usd"], 1)
    row["total_sessions_expected"] = row["expected_sessions"] + round(sub["sessions"])
    row["total_sessions_max"] = worst["sessions"] + round(sub["sessions"])
    row["total_usd_expected"] = round(row["expected_usd"] + sub["expected_usd"] + ISOLATION_USD, 1)
    row["total_usd_max"] = round(worst["usd"] + sub["usd"] + ISOLATION_USD, 1)
    row["total_usd_max_with_drift_and_in_flight"] = round((worst["usd"] + sub["usd"]) * DRIFT + ISOLATION_USD + IN_FLIGHT_USD, 1)
    row["fits"] = fits(cfg, worst, sub)
    row["opus_chance_of_improvement"] = sub["chance_improvement"]
    row["opus_share_skill_not_visible"] = sub["share_skill_not_visible"]
    return row


def point_estimate(cfg, room, design, arms):
    real = eff.estimate

    def point(*args, **kwargs):
        got = real(*args, **kwargs)
        if got is not None:
            got["sensitivity_low"] = got["sensitivity"]
        return got

    eff.estimate = point
    try:
        alloc = pd.allocation(cfg, room)
        return pd.simulate(cfg, "sonnet", alloc, design, arms, 2, cfg["looks"])
    finally:
        eff.estimate = real


def run(cfg):
    out = {"inputs": "sizing-designs.json", "cap_usd": CAP_USD, "drift": DRIFT, "isolation_usd": ISOLATION_USD, "in_flight_usd": IN_FLIGHT_USD}
    opus = {k: opus_row(cfg, alloc) for k, alloc in OPUS.items()}
    out["opus_subsamples"] = opus
    base = opus["26"]
    rows = []
    rows.append(candidate(cfg, "two arms (0 / 1), no isolation, all 200 clusters", 62, pd.ONE, 2, base))
    best = None
    for room in range(24, 63):
        _, worst = main_cost(cfg, room, pd.FOUR, 3)
        if fits(cfg, worst, base):
            best = room
    rows.append(candidate(cfg, "four edits, half fraction, 3 arms per case (isolation), largest that fits", best, pd.FOUR, 3, base))
    rows.append(candidate(cfg, "four edits, half fraction, 3 arms per case (isolation), all 200 clusters (does not fit)", 62, pd.FOUR, 3, base))
    for k in list(OPUS)[1:]:
        rows.append(candidate(cfg, f"two arms, all 200 clusters, Opus subsample of {k} clusters", 62, pd.ONE, 2, opus[k]))
    out["candidates"] = rows
    return out


if __name__ == "__main__":
    cfg = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    result = run(cfg)
    if len(sys.argv) > 2:
        room, name = int(sys.argv[2]), sys.argv[3]
        design, arms = (pd.ONE, 2) if name == "one" else (pd.FOUR, 3)
        result["point_estimate_gate"] = {"design": name, "room": room, **point_estimate(cfg, room, design, arms)}
    print(json.dumps(result, indent=1))
