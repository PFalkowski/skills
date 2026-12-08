#!/usr/bin/env python3
"""Size four designs of the experiment by simulation, with the same functions as `efficient.py plan` (no sessions).

  D1 Sonnet main, four edits, half fraction, three arms per case, plus an Opus subsample of 0000, 1111 and control
  D2 Sonnet main, two arms per case (one combined edit, no per-edit isolation), plus the same Opus subsample
  D3 Sonnet main, smallest size whose chance of IMPROVEMENT reaches the target, with and without isolation
  D4 Opus main, two arms per case, plus a Sonnet subsample; largest size within the caps and smallest reaching the target

  python3 plan_designs.py sizing-designs.json > sizing-designs-result.json

A size is the number of clusters in each of the two room strata; the other strata move in a straight line from the
planned 77 clusters to all 200 frozen clusters. The chance is that of the full claim (B against A).
"""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "benchmark-skill" / "scripts"))
import efficient as eff

FOUR = {"edits": ["e1", "e2", "e3", "e4"], "generators": {"e4": ["e1", "e2", "e3"]}}
ONE = {"edits": ["e"], "generators": {}}


def allocation(cfg, room):
    lo, hi = cfg["from"], cfg["mix"]
    t = (room - lo["sweep-handwritten"]) / (hi["sweep-handwritten"] - lo["sweep-handwritten"])
    return {s: round(lo[s] + t * (hi[s] - lo[s])) for s in hi}


def effects(cfg, edits):
    if len(edits) == 1:
        return {"e": dict(cfg["effects"])}
    return {"e1": {}, "e2": {"sweep-handwritten": cfg["effects"]["sweep-handwritten"]}, "e3": {},
            "e4": {"handoff-long": cfg["effects"]["handoff-long"]}}


def make(cfg, model, alloc, design, arms, trials, looks):
    m = cfg["models"][model]
    plan = {"strata": {s: {"cases": cfg["mix"][s], "a": m["a"][s], "control": m["control"][s], "icc": cfg["icc"][s]} for s in cfg["mix"]},
            "effects": effects(cfg, design["edits"])}
    spec = {**design, "gate_cases": [f"g{i}" for i in range(cfg["gate_cases"])], "gate_trials": trials, "looks": looks,
            "cases": [{"id": f"{s}{i}", "stratum": s} for s in sorted(alloc) for i in range(alloc[s])],
            "control_fraction": 1.0, "arms_per_case": arms, "mix": cfg["mix"],
            "decision": {**cfg["decision"], "min_clusters": sum(alloc.values())}}
    return spec, plan


def usd(cfg, model, sched, used):
    m = cfg["models"][model]
    gates = sum(len(g["arms"]) * g["trials"] for g in sched["gates"]) * m["usd_a"]
    rows = sched["cases"] if used is None else sched["cases"][:used]
    return gates + sum(len(r["arms"]) * m["usd_a"] + r["control"] * m["usd_control"] for r in rows)


def worst(cfg, model, alloc, design, arms, trials, looks):
    spec, _ = make(cfg, model, alloc, design, arms, trials, looks)
    sched = eff.schedule({**spec, "seed": 1})
    return {"sessions": eff.sessions(sched), "usd": usd(cfg, model, sched, None)}


def simulate(cfg, model, alloc, design, arms, trials, looks):
    rng = random.Random(cfg["seed"])
    spec0, plan = make(cfg, model, alloc, design, arms, trials, looks)
    dec = eff.decision(spec0)
    total = sum(cfg["mix"].values())
    full = sum(cfg["mix"][s] / total * sum(plan["effects"][e].get(s, 0.0) for e in plan["effects"]) for s in cfg["mix"])
    want = "IMPROVEMENT" if full > dec["margin"] else "NO_MEANINGFUL_CHANGE"
    won = hidden = 0
    sessions, cost = [], []
    for _ in range(cfg["sims"]):
        spec = {**spec0, "seed": rng.randrange(10 ** 9)}
        report = eff.simulate(spec, eff.beta_truth(spec, plan, rng), rng)
        claim = report["claims"].get("full", {})
        won += claim.get("verdict") == want
        hidden += claim.get("reason") == "skill not visible"
        sessions.append(report["sessions"])
        sched = eff.schedule(spec)
        cost.append(usd(cfg, model, sched, report["cases_used"]))
    n = cfg["sims"]
    return {"expected_effect": round(full, 3), "chance_improvement": round(won / n, 2), "share_skill_not_visible": round(hidden / n, 2),
            "expected_sessions": round(sum(sessions) / n), "expected_usd": round(sum(cost) / n, 1)}


def subsample(cfg, model):
    alloc = {s: cfg["subsample"][s] for s in cfg["mix"]}
    trials = cfg["subsample"]["gate_trials"]
    row = {"model": model, "clusters": sum(alloc.values()), **worst(cfg, model, alloc, ONE, 2, trials, [1.0])}
    row.update(simulate(cfg, model, alloc, ONE, 2, trials, [1.0]))
    return row


def main_row(cfg, model, room, design, arms):
    alloc = allocation(cfg, room)
    row = {"room_clusters_each": room, "cases": alloc, "clusters": sum(alloc.values())}
    row["max"] = worst(cfg, model, alloc, design, arms, 2, cfg["looks"])
    return alloc, row


def total_ok(cfg, row, sub):
    return (row["max"]["usd"] + sub["usd"] <= cfg["caps"]["usd"] and row["max"]["sessions"] + sub["sessions"] <= cfg["caps"]["sessions"])


def largest_within_caps(cfg, model, design, arms, sub):
    best = None
    for room in range(cfg["grid_room_clusters"][0], cfg["grid_room_clusters"][-1] + 1):
        _, row = main_row(cfg, model, room, design, arms)
        if total_ok(cfg, row, sub):
            best = room
    return best


def evaluate(cfg, model, room, design, arms, sub):
    alloc, row = main_row(cfg, model, room, design, arms)
    row.update(simulate(cfg, model, alloc, design, arms, 2, cfg["looks"]))
    row["max_sessions"], row["max_usd"] = row["max"]["sessions"], round(row["max"]["usd"], 1)
    del row["max"]
    if sub:
        row["total_max_sessions"] = row["max_sessions"] + sub["sessions"]
        row["total_max_usd"] = round(row["max_usd"] + sub["usd"], 1)
        row["total_expected_sessions"] = row["expected_sessions"] + round(sub["sessions"])
        row["total_expected_usd"] = round(row["expected_usd"] + sub["expected_usd"], 1)
    return row


def smallest_reaching(cfg, model, design, arms, sub):
    rows = []
    for room in cfg["grid_room_clusters"]:
        row = evaluate(cfg, model, room, design, arms, sub)
        rows.append(row)
        if row["chance_improvement"] >= cfg["target"]:
            return row, rows
    return None, rows


def run(cfg):
    sonnet_sub, opus_sub = subsample(cfg, "sonnet"), subsample(cfg, "opus")
    out = {"expected_verdict_note": "chance is that of the full claim, B against A, reaching IMPROVEMENT", "subsamples": {"opus": opus_sub, "sonnet": sonnet_sub}}
    for name, design, arms in (("D1", FOUR, 3), ("D2", ONE, 2)):
        room = largest_within_caps(cfg, "sonnet", design, arms, opus_sub)
        out[name] = {"largest_within_caps": evaluate(cfg, "sonnet", room, design, arms, opus_sub)}
    for name, design, arms in (("D3_with_isolation", FOUR, 3), ("D3_without_isolation", ONE, 2)):
        hit, rows = smallest_reaching(cfg, "sonnet", design, arms, None)
        out[name] = {"smallest_reaching_target": hit, "grid": [{k: r[k] for k in ("room_clusters_each", "clusters", "chance_improvement", "share_skill_not_visible", "expected_sessions", "max_sessions", "max_usd")} for r in rows]}
    room = largest_within_caps(cfg, "opus", ONE, 2, sonnet_sub)
    out["D4"] = {"largest_within_caps": evaluate(cfg, "opus", room, ONE, 2, sonnet_sub)}
    hit, rows = smallest_reaching(cfg, "opus", ONE, 2, sonnet_sub)
    out["D4"]["smallest_reaching_target"] = hit
    out["D4"]["grid"] = [{k: r[k] for k in ("room_clusters_each", "clusters", "chance_improvement", "share_skill_not_visible", "expected_sessions", "max_sessions", "max_usd")} for r in rows]
    return out


if __name__ == "__main__":
    print(json.dumps(run(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))), indent=1))
