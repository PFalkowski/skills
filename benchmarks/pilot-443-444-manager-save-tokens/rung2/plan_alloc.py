#!/usr/bin/env python3
"""Size a run whose cases per stratum are not proportional to the mix: the same simulation as `efficient.py plan`.

`efficient.py plan` draws the cases of each stratum in proportion to the mix. This run samples the room strata
more heavily than the mix (the estimate weights each stratum by the mix, so that is valid), so this script calls
the same functions of efficient.py (`schedule`, `simulate`, `beta_truth`) with the declared case counts.

  python3 plan_alloc.py plan.json              # plan.json: the fields of `efficient.py plan` plus "allocations"
"""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "benchmark-skill" / "scripts"))
import efficient as eff


def run(p):
    rng = random.Random(p.get("seed", 1))
    dec = eff.decision({"decision": p["decision"]})
    mix = {s: v["cases"] for s, v in p["strata"].items()}
    total = sum(mix.values())
    effect = {e: sum(mix[s] / total * p["effects"].get(e, {}).get(s, 0.0) for s in mix) for e in p["edits"]}
    expected = {"full": sum(effect.values()), **effect}
    want = {c: "IMPROVEMENT" if x > dec["margin"] else "REGRESSION" if x < -dec["margin"] else "NO_MEANINGFUL_CHANGE" for c, x in expected.items()}
    out = []
    for alloc in p["allocations"]:
        base = {"edits": p["edits"], "generators": p["generators"], "gate_cases": [f"g{i}" for i in range(p["gate_cases"])],
                "cases": [{"id": f"{s}{i}", "stratum": s} for s in sorted(alloc) for i in range(alloc[s])],
                "looks": p["looks"], "control_fraction": p["control_fraction"], "arms_per_case": p["arms_per_case"],
                "gate_trials": p["gate_trials"], "decision": p["decision"], "mix": mix}
        hit, used, mx = dict.fromkeys(expected, 0), [], 0
        for _ in range(p["sims"]):
            spec = {**base, "seed": rng.randrange(10**9)}
            r = eff.simulate(spec, eff.beta_truth(spec, p, rng), rng)
            for c in expected:
                hit[c] += r["claims"].get(c, {}).get("verdict") == want[c]
            used.append(r["sessions"])
            mx = r["max_sessions"]
        mean = sum(used) / p["sims"]
        out.append({"cases": alloc, "n": sum(alloc.values()), "chance": {c: round(h / p["sims"], 2) for c, h in hit.items()},
                    "mean_sessions": round(mean), "max_sessions": mx,
                    "usd": {m: {"expected": round(mean * u, 1), "max": round(mx * u, 1)} for m, u in p["models"].items()}})
    return {"expected_effect": {c: round(x, 3) for c, x in expected.items()}, "expected_verdict": want, "rows": out}


if __name__ == "__main__":
    print(json.dumps(run(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))), indent=1))
