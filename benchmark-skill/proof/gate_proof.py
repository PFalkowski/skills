#!/usr/bin/env python3
"""Proof of the observed-gap sensitivity gate against the lower-bound gate it replaces. The plan is gate-plan.json.

  python3 gate_proof.py            rewrites gate_results.json (about 30 seconds on 32 cores; --workers N to change)
  python3 gate_proof.py --check-old OLD_EFFICIENT.py   confirms the old-rule stand-in below matches the pre-change script

Each experiment draws its schedule, case probabilities and run outcomes once and analyses them under both rules, looks and futility
stops included, so the comparison is paired. Everything is seeded from the plan's seed prefix.
"""
import argparse
import functools
import importlib.util
import json
import math
import multiprocessing
import os
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "scripts"))
sys.path.insert(0, str(HERE))
import efficient  # noqa: E402
import simulate as S  # noqa: E402

PLAN = json.loads((HERE / "gate-plan.json").read_text(encoding="utf-8"))
ALPHA = PLAN["alpha"]
MARGIN = 0.10
RULE = {"gate": "new"}
REAL_ESTIMATE = efficient.estimate


def gate_estimate(obs, order, strata, mix, k, contrasts, levels):
    """The new rule is `efficient.estimate` as it stands. The old rule puts the one-sided lower bound where the gap was."""
    got = REAL_ESTIMATE(obs, order, strata, mix, k, contrasts, levels)
    if RULE["gate"] == "new" or got is None or got["sensitivity"] is None:
        return got
    ctl = {}
    for c in order:
        base = [y for bits, y in obs[c]["runs"] if not any(bits)]
        if obs[c]["control"] and base:
            ctl.setdefault(strata[c], []).append(sum(base) / len(base) - sum(obs[c]["control"]) / len(obs[c]["control"]))
    norm = sum(mix[s] for s in ctl)
    w = {s: mix[s] / norm for s in ctl}
    var = sum(w[s] ** 2 * sum((x - sum(d) / len(d)) ** 2 for x in d) / (len(d) - 1) / len(d) for s, d in ctl.items())
    df = max(1, sum(len(d) for d in ctl.values()) - len(ctl))
    return {**got, "sensitivity": got["sensitivity"] - efficient.tq(1 - ALPHA / 2, df) * math.sqrt(var)}


efficient.estimate = gate_estimate


def wilson(k, n, z=1.959964):
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, centre - half), min(1.0, centre + half)


@functools.lru_cache(maxsize=None)
def beta_inputs(mix):
    m = PLAN["mixes"][mix]
    spec = json.loads((ROOT / m["spec"]).read_text(encoding="utf-8"))
    if "sizing" in m:
        sizing = json.loads((ROOT / m["sizing"]).read_text(encoding="utf-8"))
        a, icc = sizing["models"][m["model"]]["a"], sizing["icc"]
    else:
        a, icc = m["a_rates"], m["icc"]
    counts = {}
    for c in spec["cases"]:
        counts[c["stratum"]] = counts.get(c["stratum"], 0) + 1
    return spec, a, icc, counts


def margin_of(mix):
    return MARGIN if PLAN["mixes"][mix]["kind"] == "pool" else beta_inputs(mix)[0]["decision"]["margin"]


def build_pool(mix, rng, gap, effect):
    cases, w, mu, pools = S.draw_cases(mix, rng)
    arms = ["0", "1"]
    truth = S.truth_for(cases, w, mu, pools, [effect], arms, rng)
    a_mean = sum(w[s] * sum(c[2] for c in cases if c[1] == s) / sum(c[1] == s for c in cases) for s in w)
    q = gap / a_mean
    assert 0 <= q <= 1, (mix, gap, a_mean)
    for cid, _, pa, _ in cases:
        truth[cid]["control"] = pa * (1 - q)
    gates = [f"g{i}" for i in range(S.GATES)]
    truth.update({g: {"p": {a: 1.0 for a in arms}, "control": 1.0} for g in gates})
    spec = {"edits": ["edit"], "generators": {}, "cases": [{"id": c[0], "stratum": c[1]} for c in cases], "gate_cases": gates,
            "mix": w, "seed": rng.randrange(10**9), "looks": S.LOOKS, "control_fraction": S.CONTROL, "arms_per_case": 2,
            "decision": {"margin": MARGIN, "alpha": ALPHA}}
    return spec, truth


def build_beta(mix, rng, gap, effect):
    base, a, icc, counts = beta_inputs(mix)
    spec = {**base, "seed": rng.randrange(10**9)}
    total = sum(counts.values())
    w = {s: n / total for s, n in counts.items()}
    q = gap / sum(w[s] * a[s] for s in w)
    assert 0 <= q <= 1, (mix, gap)
    room = {s: (1 - a[s]) if effect >= 0 else a[s] for s in w}
    scale = effect / sum(w[s] * room[s] for s in w)
    plan = {"strata": {s: {"cases": counts[s], "a": a[s], "control": a[s] * (1 - q), "icc": icc[s]} for s in w},
            "effects": {spec["edits"][0]: {s: scale * room[s] for s in w}}}
    return spec, efficient.beta_truth(spec, plan, rng)


def experiment(mix, gap, effect, seed):
    rng = random.Random(seed)
    spec, truth = (build_pool if PLAN["mixes"][mix]["kind"] == "pool" else build_beta)(mix, rng, gap, effect)
    data_seed = rng.randrange(10**9)
    margin, out = margin_of(mix), {}
    for rule in ("old", "new"):
        RULE["gate"] = rule
        report = efficient.simulate(spec, truth, random.Random(data_seed))
        claim = report["claims"]["full"]
        sens = report["looks"][claim["look"] - 1]["sensitivity"] if claim["look"] else None
        out[rule] = (claim["verdict"], claim["reason"], report["sessions"], sens is not None and sens > margin)
    RULE["gate"] = "new"
    return out


def scenarios():
    out = []
    large, offsets = PLAN["gaps"]["large"], PLAN["gaps"]["offsets_from_margin"]
    reps = PLAN["replicates"]
    for mix in PLAN["mixes"]:
        m = margin_of(mix)
        gaps = {"large": large, "margin+0.05": round(m + 0.05, 4)}
        for o in offsets:
            out.append({"mix": mix, "group": "null", "id": f"null-gap{round(m + o, 4)}", "gap": round(m + o, 4), "effect": 0.0,
                        "reps": reps["false_verdict_rows"]})
        out.append({"mix": mix, "group": "null", "id": f"null-gap{large}", "gap": large, "effect": 0.0, "reps": reps["false_verdict_rows"]})
        for sign, label in ((1, "+margin"), (-1, "-margin")):
            for gname in PLAN["gaps"]["boundary"]:
                out.append({"mix": mix, "group": "boundary", "id": f"boundary{label}-gap{gname}", "gap": gaps[gname],
                            "effect": sign * m, "reps": reps["false_verdict_rows"]})
        for x in PLAN["effects"]["power"]:
            for gname in PLAN["gaps"]["power"]:
                out.append({"mix": mix, "group": "power", "id": f"power{x}-gap{gname}", "gap": gaps[gname], "effect": x,
                            "reps": reps["power_rows"]})
    return out


def run_chunk(task):
    index, scn, start, stop, prefix = task
    return index, [experiment(scn["mix"], scn["gap"], scn["effect"], f"{prefix}/{scn['mix']}/{scn['id']}/{i}") for i in range(start, stop)]


def summarise(scn, results):
    n, row = len(results), dict(scn)
    row["n"] = n
    for rule in ("old", "new"):
        verdicts, reasons = {}, {}
        for v, reason, _, _ in (r[rule] for r in results):
            verdicts[v] = verdicts.get(v, 0) + 1
            if v == "INCONCLUSIVE":
                reasons[reason] = reasons.get(reason, 0) + 1
        row[rule] = {"verdicts": verdicts, "inconclusive_reasons": reasons, "gate_open": sum(r[rule][3] for r in results),
                     "mean_sessions": round(sum(r[rule][2] for r in results) / n, 1)}
        for v in ("IMPROVEMENT", "REGRESSION", "NO_MEANINGFUL_CHANGE"):
            row[rule][v] = [verdicts.get(v, 0), n, *map(lambda x: round(x, 4), wilson(verdicts.get(v, 0), n))]
        decisive = sum(verdicts.get(v, 0) for v in ("IMPROVEMENT", "NO_MEANINGFUL_CHANGE"))
        row[rule]["improvement_or_nmc"] = [decisive, n, *map(lambda x: round(x, 4), wilson(decisive, n))]
    row["paired"] = {"verdict_differs": sum(r["old"][0] != r["new"][0] for r in results),
                     "improvement_only_new": sum(r["new"][0] == "IMPROVEMENT" != r["old"][0] for r in results),
                     "improvement_only_old": sum(r["old"][0] == "IMPROVEMENT" != r["new"][0] for r in results),
                     "regression_only_new": sum(r["new"][0] == "REGRESSION" != r["old"][0] for r in results),
                     "regression_only_old": sum(r["old"][0] == "REGRESSION" != r["new"][0] for r in results)}
    return row


def criteria(rows):
    limit = PLAN["alpha_per_direction"]
    bad = [(r["mix"], r["id"], v) for r in rows if r["group"] in ("null", "boundary") for v in ("IMPROVEMENT", "REGRESSION")
           if r["new"][v][3] > limit]
    c1 = {"passed": not bad, "rows": sum(r["group"] in ("null", "boundary") for r in rows) * 2, "failures": bad,
          "worst_upper_bound": max(r["new"][v][3] for r in rows if r["group"] in ("null", "boundary") for v in ("IMPROVEMENT", "REGRESSION"))}
    low = [(r["mix"], r["id"], r["old"]["IMPROVEMENT"][0], r["new"]["IMPROVEMENT"][0]) for r in rows
           if r["group"] == "power" and r["new"]["IMPROVEMENT"][0] < r["old"]["IMPROVEMENT"][0]]
    low += [(r["mix"], r["id"], r["old"]["NO_MEANINGFUL_CHANGE"][0], r["new"]["NO_MEANINGFUL_CHANGE"][0]) for r in rows
            if r["group"] == "null" and r["new"]["NO_MEANINGFUL_CHANGE"][0] < r["old"]["NO_MEANINGFUL_CHANGE"][0]]
    c2 = {"passed": not low, "rows": sum(r["group"] in ("power", "null") for r in rows), "failures": low}
    c3 = {"mixes": {}}
    for mix in ("tier", "rung2"):
        pw = [r for r in rows if r["mix"] == mix and r["group"] == "power"]
        old, new = sum(r["old"]["IMPROVEMENT"][0] for r in pw), sum(r["new"]["IMPROVEMENT"][0] for r in pw)
        higher = sum(r["new"]["IMPROVEMENT"][0] > r["old"]["IMPROVEMENT"][0] for r in pw)
        c3["mixes"][mix] = {"old_sum": old, "new_sum": new, "rows_higher": higher, "rows": len(pw), "passed": new > old and higher >= 1}
    c3["passed"] = all(v["passed"] for v in c3["mixes"].values())
    return {"C1": c1, "C2": c2, "C3": c3}


def check_old(path):
    spec = importlib.util.spec_from_file_location("efficient_before", path)
    before = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(before)
    same = total = 0
    for mix in PLAN["mixes"]:
        m = margin_of(mix)
        for gap in (m - 0.05, m, m + 0.05):
            for i in range(60):
                rng = random.Random(f"check-old/{mix}/{gap}/{i}")
                spec_i, truth = (build_pool if PLAN["mixes"][mix]["kind"] == "pool" else build_beta)(mix, rng, max(gap, 0.0), 0.2)
                data_seed = rng.randrange(10**9)
                RULE["gate"] = "old"
                mine = efficient.simulate(spec_i, truth, random.Random(data_seed))
                RULE["gate"] = "new"
                theirs = before.simulate(spec_i, truth, random.Random(data_seed))
                total += 1
                same += mine["claims"] == theirs["claims"] and mine["sessions"] == theirs["sessions"]
    print(json.dumps({"experiments": total, "identical_reports": same}))
    return 0 if same == total else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    ap.add_argument("--check-old")
    ap.add_argument("--out", default=str(HERE / "gate_results.json"))
    ap.add_argument("--prefix", default=PLAN["seed_prefix"])
    ap.add_argument("--reps-scale", type=float, default=1.0, help="smoke runs only: scale every replicate count")
    args = ap.parse_args(argv)
    if args.check_old:
        return check_old(args.check_old)
    scns = scenarios()
    for s in scns:
        s["reps"] = max(2, round(s["reps"] * args.reps_scale))
    tasks = [(i, s, a, min(a + 50, s["reps"]), args.prefix) for i, s in enumerate(scns) for a in range(0, s["reps"], 50)]
    got = {i: [] for i in range(len(scns))}
    t0 = time.time()
    with multiprocessing.get_context("fork").Pool(args.workers) as pool:
        for done, (i, part) in enumerate(pool.imap_unordered(run_chunk, tasks), 1):
            got[i].extend(part)
            if done % 200 == 0:
                print(f"{done}/{len(tasks)} chunks, {time.time() - t0:.0f}s", flush=True)
    rows = [summarise(s, got[i]) for i, s in enumerate(scns)]
    out = {"plan": "gate-plan.json", "seed_prefix": args.prefix, "criteria": criteria(rows), "rows": rows, "seconds": round(time.time() - t0)}
    Path(args.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out["criteria"], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
