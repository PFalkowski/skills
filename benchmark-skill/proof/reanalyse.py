#!/usr/bin/env python3
"""Proof (c): re-analyse the three scored runs with the efficient design, over many seeds.

For each seed: a seeded case order and control subsample, one randomly chosen trial per case and arm, the control on
a quarter of the cases, the gate cases with both of their trials. Writes real_results.json.
"""
import argparse
import json
import random
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import efficient  # noqa: E402

REAL = json.loads((HERE / "real_runs.json").read_text(encoding="utf-8"))
ORIGINAL = {
    ("439", "claude-opus-5-5"): ("IMPROVEMENT", 0.60), ("439", "claude-sonnet-5-5"): ("IMPROVEMENT", 0.60),
    ("440", "claude-opus-5-5"): ("IMPROVEMENT", 0.70), ("440", "claude-sonnet-5-5"): ("IMPROVEMENT", 0.70),
    ("441", "claude-opus-5-5"): ("REGRESSION", 0.60), ("441", "claude-sonnet-5-5"): ("INCONCLUSIVE", 0.60),
}
LOOKS, CONTROL = [0.4, 0.7, 1.0], 0.25


def one(bench, model, seed):
    data = REAL[bench][model]
    rng = random.Random(f"{bench}-{model}-{seed}")
    tests = [c for c in data["cases"] if c[3] == "test"]
    gates = [c for c in data["cases"] if c[3] == "gate"]
    spec = {"edits": ["edit"], "cases": [{"id": c[0], "stratum": c[1]} for c in tests], "gate_cases": [c[0] for c in gates],
            "seed": seed, "looks": LOOKS, "control_fraction": CONTROL,
            "decision": {"margin": 0.10, "alpha": 0.05, "quality_floor": ORIGINAL[(bench, model)][1],
                         "last_allowed_suite": False, "earlier_suite_effects": []}}
    sched = efficient.schedule(spec)
    pick = lambda arm, cid: data["pass"][arm][cid][rng.randrange(data["trials"])] == "1"
    rows = []
    for r in sched["cases"]:
        rows += [{"case": r["case"], "arm": a, "pass": pick("a" if a == "0" else "b", r["case"])} for a in r["arms"]]
        if r["control"]:
            rows.append({"case": r["case"], "arm": "control", "pass": pick("control", r["case"])})
    for g in sched["gates"]:
        for arm, key in zip(g["arms"], ("a", "b")):
            rows += [{"case": g["case"], "arm": arm, "trial": t, "pass": data["pass"][key][g["case"]][t] == "1"}
                     for t in range(g["trials"])]
    obs, gate = efficient.to_obs(spec, sched, rows)
    report = efficient.evaluate(spec, sched, obs, gate)
    used = efficient.sessions(sched, report["cases_used"]) if report["stop"] != "critical case" else \
        sum(len(g["arms"]) * g["trials"] for g in sched["gates"])
    return report["claims"]["full"]["verdict"], report["claims"]["full"].get("reason", ""), used, efficient.sessions(sched)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=250)
    args = ap.parse_args(argv)
    out = {}
    for (bench, model), (original, _) in ORIGINAL.items():
        data = REAL[bench][model]
        original_sessions = len(data["cases"]) * 3 * data["trials"]
        got = [one(bench, model, s) for s in range(args.seeds)]
        verdicts = {}
        for v, _, _, _ in got:
            verdicts[v] = verdicts.get(v, 0) + 1
        used = [g[2] for g in got]
        out[f"{bench} {model}"] = {
            "original_verdict": original, "seeds": args.seeds, "new_verdicts": verdicts,
            "matches_original": round(verdicts.get(original, 0) / args.seeds, 3),
            "turned_into_improvement": verdicts.get("IMPROVEMENT", 0) if original != "IMPROVEMENT" else None,
            "original_sessions": original_sessions, "planned_max_sessions": got[0][3],
            "median_sessions": statistics.median(used), "min_sessions": min(used), "max_sessions": max(used),
            "median_saving": round(1 - statistics.median(used) / original_sessions, 3),
        }
    out["total"] = {"original_sessions": sum(v["original_sessions"] for v in out.values()),
                    "median_sessions": sum(v["median_sessions"] for v in out.values())}
    out["total"]["median_saving"] = round(1 - out["total"]["median_sessions"] / out["total"]["original_sessions"], 3)
    (HERE / "real_results.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
