#!/usr/bin/env python3
"""Provisional sizing of the stratified claim ("option 1") by simulation, with the gate rule's own functions (efficient.py of origin/main, passed read-only).

efficient.py has no per-stratum claim: it tests one mix-weighted contrast. So each claim is a separate efficient.py run on a sub-design of the same simulated world:
  (i)   S2 alone: mix {missing: 1}, effect of B over A in S2.
  (ii)  S1+S3+S4 at their declared weights renormalised, true effect `rest_effect`; run only if (i) is IMPROVEMENT.
  (iii) the observed A-minus-control gap on the whole declared mix, from the control runs of every stratum.
The sensitivity gate of efficient.py (call(): "skill not visible", and the floor test on the A rate) is evaluated on the stratum set of the one design it sees, so for (i) and (ii)
it is bypassed (patched call) and reported by (iii) instead; `--keep-gates` leaves the floor test on for (i) so the "as written" figure is also printed.

  python3 size_staged.py --efficient <read-only copy dir of efficient.py> --plan plan.json
"""
import argparse
import importlib
import json
import random
import sys
from collections import Counter

STRATA_REST = ("registered", "prefixed", "no-sweep")


def split(counts_missing, counts_rest, mix):
    w = {s: mix[s] for s in STRATA_REST}
    t = sum(w.values())
    rest = {s: max(1, round(counts_rest * w[s] / t)) for s in STRATA_REST} if counts_rest else {}
    return {"missing": counts_missing, **rest}


def spec_for(strata, counts, mix, seed, control_fraction, tag):
    cases = [{"id": f"{s}{i}", "stratum": s} for s in strata for i in range(counts.get(s, 0))]
    return {"edits": ["e2"], "generators": {}, "gate_cases": [], "looks": [0.4, 0.7, 1.0], "control_fraction": control_fraction,
            "arms_per_case": 2, "gate_trials": 2, "decision": {}, "mix": {s: mix[s] for s in strata}, "cases": cases, "seed": seed}


def sessions_used(eff, spec, report):
    sched = eff.schedule(spec)
    n = report["cases_used"]
    total = eff.sessions(sched, n)
    return n, total - 2 * n, len(sched["cases"]), eff.sessions(sched) - 2 * len(sched["cases"])


def gap(eff, spec, truth, rng):
    """Observed mix-weighted A-minus-control gap of efficient.estimate: A run and one control run per sampled case."""
    sched = eff.schedule(spec)
    strata = {c["id"]: c["stratum"] for c in spec["cases"]}
    d = {s: [] for s in set(strata.values())}
    for row in sched["cases"]:
        if row["control"]:
            t = truth[row["case"]]
            d[row["stratum"]].append(float(rng.random() < t["p"]["0"]) - float(rng.random() < t["control"]))
    if not all(len(v) > 1 for v in d.values()):
        return None
    w = {s: spec["mix"][s] for s in d}
    z = sum(w.values())
    return sum(w[s] / z * sum(v) / len(v) for s, v in d.items())


def one_cell(eff, orig_call, plan, n2, nrest, effect2, rest_effect, sims, rng, keep_floor):
    mix = {s: v["cases"] for s, v in plan["strata"].items()}
    allstrata = ["missing", *STRATA_REST]
    counts = split(n2, nrest, mix)
    f = plan.get("control_fraction", 0.5)
    margin = 0.10
    out = Counter()
    sess = []
    cost = []
    A, C = plan["usd"]["a"], plan["usd"]["control"]
    for _ in range(sims):
        full = spec_for(allstrata, counts, mix, rng.randrange(10**9), f, "full")
        planx = {**plan, "effects": {"e2": {"missing": effect2, **{s: rest_effect for s in STRATA_REST}}}}
        truth = eff.beta_truth(full, planx, rng)
        s1 = spec_for(["missing"], counts, mix, rng.randrange(10**9), f, "s2")
        eff.call = (lambda lo, hi, m, a, b, s, dec, last, blocked: orig_call(lo, hi, m, a, b, 1.0, dec, last, blocked)) if keep_floor else \
                   (lambda lo, hi, m, a, b, s, dec, last, blocked: orig_call(lo, hi, m, 0.5, 0.5, 1.0, dec, last, blocked))
        r1 = eff.simulate(s1, truth, rng)
        v1 = r1["claims"]["full"]["verdict"]
        out["i_" + v1] += 1
        n, ctl, nmax, ctlmax = sessions_used(eff, s1, r1)
        total_s, total_c, total_max, total_cmax = 2 * n + ctl, ctl, 2 * nmax + ctlmax, ctlmax
        cost_i, cost_max = 2 * n * A + ctl * C, 2 * nmax * A + ctlmax * C
        v2 = None
        if nrest:
            s2 = spec_for(list(STRATA_REST), counts, mix, rng.randrange(10**9), f, "rest")
            if v1 == "IMPROVEMENT":
                eff.call = lambda lo, hi, m, a, b, s, dec, last, blocked: orig_call(lo, hi, m, 0.5, 0.5, 1.0, dec, last, blocked)
                r2 = eff.simulate(s2, truth, rng)
                v2 = r2["claims"]["full"]["verdict"]
                out["ii_" + v2] += 1
                n2_, ctl2, _, _ = sessions_used(eff, s2, r2)
                total_s += 2 * n2_ + ctl2
                cost_i += 2 * n2_ * A + ctl2 * C
            nr = len([c for c in s2["cases"]])
            sch = eff.schedule(s2)
            total_max += eff.sessions(sch)
            cost_max += (2 * nr * A + (eff.sessions(sch) - 2 * nr) * C)
        if v1 == "IMPROVEMENT" and v2 == "NO_MEANINGFUL_CHANGE":
            out["joint"] += 1
        g = gap(eff, full, truth, rng)
        out["gate_none" if g is None else "gate_ok" if g > margin else "gate_not_visible"] += 1
        sess.append(total_s)
        cost.append(cost_i)
        smax, cmax = total_max, cost_max
    ok1 = out["i_IMPROVEMENT"]
    row = {"s2_clusters": n2, "rest_clusters": sum(counts[s] for s in STRATA_REST if s in counts), "rest_per_stratum": {s: counts[s] for s in STRATA_REST if s in counts},
           "i": {k[2:]: round(v / sims, 3) for k, v in sorted(out.items()) if k.startswith("i_")},
           "ii_given_i_improvement": {k[3:]: round(v / ok1, 3) for k, v in sorted(out.items()) if k.startswith("ii_")} if ok1 else {},
           "joint_i_improvement_and_ii_nmc": round(out["joint"] / sims, 3),
           "iii_whole_mix_gate": {k[5:]: round(v / sims, 3) for k, v in sorted(out.items()) if k.startswith("gate_")},
           "sessions_expected": round(sum(sess) / sims), "sessions_max": smax,
           "usd_expected": round(sum(cost) / sims, 2), "usd_max": round(cmax, 2)}
    return row


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--efficient", required=True)
    p.add_argument("--plan", required=True)
    p.add_argument("--keep-floor", action="store_true", help="leave efficient.py's floor test (A rate at or below the margin) on in (i)")
    o = p.parse_args()
    sys.path.insert(0, o.efficient)
    eff = importlib.import_module("efficient")
    orig = eff.call
    plan = json.load(open(o.plan, encoding="utf-8"))
    out = {"claim_scenarios": {}}
    for name, e2 in plan["effect_scenarios"].items():
        for rest_name, rest in plan["rest_scenarios"].items():
            rows = []
            for n2, nrest in plan["grid"]:
                rng = random.Random(f"{plan['seed']}-{name}-{rest_name}-{n2}-{nrest}")
                rows.append(one_cell(eff, orig, plan, n2, nrest, e2, rest, plan["sims"], rng, o.keep_floor))
            out["claim_scenarios"][f"s2_effect_{name}__rest_effect_{rest_name}"] = rows
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
