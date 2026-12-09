#!/usr/bin/env python3
"""Size the two-step claim of e2 by simulation, deciding every simulated experiment with the scorer itself (e2score.decide) on synthetic rows.

Per simulated experiment: case pass probabilities from the plan's rates (efficient.beta_truth, Beta draws with the declared intraclass correlation),
one A, one B and (on a share of the cases) one control session per cluster as the schedule of each group says, rows in run.py's shape, then
e2score.decide, so the sizing simulates exactly the rule that will be scored: step 2 is read, and its sessions run, only after step 1 is IMPROVEMENT.
B is assumed to cost what A costs per session, and the same plan is also priced with B at twice A (`usd.b_factor`, default 2).

  python3 size_staged.py --plan sizing-final-sonnet.json
The efficient.py used is benchmark-skill/scripts/efficient.py of this checkout.
"""
import argparse
import json
import random
from collections import Counter

import e2score
from e2score import decide

STRATA_REST = ("registered", "prefixed", "no-sweep")


def experiment(plan, sizes, rng):
    cases = [{"id": f"{s}{i}", "stratum": s} for s, n in sizes.items() for i in range(n)]
    groups = {"step1": {"strata": ["missing"], "seed": rng.randrange(10**9)}}
    if any(s in sizes for s in STRATA_REST):
        groups["step2"] = {"strata": [s for s in STRATA_REST if s in sizes], "seed": rng.randrange(10**9)}
    return {"mix": {s: v["cases"] for s, v in plan["strata"].items()}, "margin": 0.10, "looks": plan.get("looks", [0.4, 0.7, 1.0]),
            "control_fraction": plan.get("control_fraction", 0.5), "gate": plan.get("gate", True), "floor": plan.get("floor", True), "groups": groups, "cases": cases}


def rows_of(eff, spec, truth, rng):
    rows = []
    for name in spec["groups"]:
        for row in eff.schedule(e2score.group_spec(spec, name))["cases"]:
            t = truth[row["case"]]
            rows += [{"case": row["case"], "arm": a, "pass": rng.random() < t["p"][a]} for a in row["arms"]]
            if row["control"]:
                rows.append({"case": row["case"], "arm": "control", "pass": rng.random() < t["control"]})
    return rows


def cost(report, usd, b_factor):
    used = [report["step1"], *([report["step2"]] if report.get("step2", {}).get("read") else [])]
    return sum(g["cases_used"] * usd["a"] * (1 + b_factor) + g["controls"] * usd["control"] for g in used)


def max_sessions_and_cost(eff, spec, usd, b_factor):
    n = c = 0
    for name in spec["groups"]:
        rows = eff.schedule(e2score.group_spec(spec, name))["cases"]
        ctl = sum(r["control"] for r in rows)
        n += 2 * len(rows) + ctl
        c += len(rows) * usd["a"] * (1 + b_factor) + ctl * usd["control"]
    return n, c


def one_cell(eff, plan, n2, nrest, effect2, rest_effect, rng):
    sizes = {"missing": n2, **nrest}
    usd, factor, sims = plan["usd"], plan["usd"].get("b_factor", 2), plan["sims"]
    out, sessions, spend, spend2 = Counter(), [], [], []
    for _ in range(sims):
        spec = experiment(plan, sizes, rng)
        planx = {**plan, "effects": {"e2": {"missing": effect2, **{s: rest_effect for s in STRATA_REST}}}}
        truth = eff.beta_truth({"edits": ["e2"], "generators": {}, "gate_cases": [], "cases": spec["cases"]}, planx, rng)
        report = decide(eff, spec, rows_of(eff, spec, truth, rng))
        out["step1_" + report["step1"]["verdict"]] += 1
        if report.get("step2", {}).get("read"):
            out["step2_" + str(report["step2"]["verdict"])] += 1
            out["gate_" + ("pass" if report["gate"]["passes"] else "fail")] += 1
        out["claim_pass"] += report["status"] == "PASS"
        sessions.append(report["sessions"]["total"])
        spend.append(cost(report, usd, 1))
        spend2.append(cost(report, usd, factor))
    n1 = out["step1_IMPROVEMENT"]
    smax, cmax = max_sessions_and_cost(eff, experiment(plan, sizes, rng), usd, 1)
    cmax2 = max_sessions_and_cost(eff, experiment(plan, sizes, rng), usd, factor)[1]
    rate = lambda prefix, base: {k[len(prefix):]: round(v / base, 3) for k, v in sorted(out.items()) if k.startswith(prefix)} if base else {}
    return {"sizes": sizes, "sims": sims, "step1": rate("step1_", sims), "step2_given_step1_improvement": rate("step2_", n1),
            "gate_given_step2_read": rate("gate_", sum(v for k, v in out.items() if k.startswith("gate_"))),
            "claim_pass_all_three": round(out["claim_pass"] / sims, 3), "sessions_expected": round(sum(sessions) / sims), "sessions_max": smax,
            "usd_expected": round(sum(spend) / sims, 2), "usd_max": round(cmax, 2),
            f"usd_expected_b_at_{factor}x_a": round(sum(spend2) / sims, 2), f"usd_max_b_at_{factor}x_a": round(cmax2, 2)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--plan", required=True)
    o = p.parse_args()
    eff = e2score.load_efficient()
    plan = json.load(open(o.plan, encoding="utf-8"))
    result = {"plan": o.plan, "scenarios": {}}
    for name, e2 in plan["effect_scenarios"].items():
        for rest_name, rest in plan.get("rest_scenarios", {"none": 0.0}).items():
            rng = random.Random(f"{plan['seed']}-{name}-{rest_name}")
            n2 = plan["sizes"]["missing"]
            result["scenarios"][f"s2_effect_{name}__rest_effect_{rest_name}"] = one_cell(
                eff, plan, n2, {s: n for s, n in plan["sizes"].items() if s != "missing"}, e2, rest, rng)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
