#!/usr/bin/env python3
"""Build the efficient-design experiment files from the frozen cases, and turn run.py results into rows.

  python3 make_spec.py spec --out experiment.json [--per-stratum sweep-handwritten=40 ...]
  python3 make_spec.py opus --spec experiment.json --out experiment-opus.json

The two experiment files of rung 2 (the design of 2026-12-09: two arms, all 200 clusters on Sonnet, 26 on Opus) are rebuilt by:
  python3 make_spec.py spec --out experiment-sonnet.json --one-edit --arms-per-case 2 --control-fraction 1.0
  python3 make_spec.py spec --out experiment-opus.json --one-edit --arms-per-case 2 --control-fraction 1.0 --looks 1.0 --gate-trials 1 --per-stratum sweep-handwritten=8 handoff-long=8 no-loss=3 keep=7
  python3 make_spec.py rows --results <state>/look1/results.jsonl <state>/look2/results.jsonl --out rows.jsonl

Strata: sweep-handwritten and handoff-long are the two kinds where the old text leaves room; no-loss holds the
date and sweep-saved kinds, where a bare model already does well; keep holds every kind where B must change nothing.
The mix is the share of each stratum among the 200 frozen test clusters.
"""
import argparse
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
SEED = 20261208
EDITS = ["e1", "e2", "e3", "e4"]
GENERATORS = {"e4": ["e1", "e2", "e3"]}


def stratum(case_id):
    kind = case_id.split("-", 1)[1].rsplit("-", 1)[0]
    if kind in ("sweep-handwritten", "handoff-long"):
        return kind
    return "no-loss" if kind in ("date", "sweep-saved") else "keep"


def frozen(split):
    return sorted(json.loads(p.read_text(encoding="utf-8"))["id"] for p in (HERE / "cases" / split).glob("*.json"))


def spec(per_stratum, args):
    pool = {}
    for case_id in frozen("test"):
        pool.setdefault(stratum(case_id), []).append(case_id)
    mix = {s: len(v) for s, v in sorted(pool.items())}
    picked = []
    for s, ids in sorted(pool.items()):
        n = per_stratum.get(s, len(ids))
        picked += random.Random(f"{SEED}-{s}").sample(ids, n)
    edits, generators = (["e"], {}) if args.one_edit else (EDITS, GENERATORS)
    return {"edits": edits, "generators": generators, "seed": SEED, "looks": args.looks, "control_fraction": args.control_fraction,
            "arms_per_case": args.arms_per_case, "gate_cases": frozen("gate"), "gate_trials": args.gate_trials,
            "mix": mix, "cases": [{"id": c, "stratum": stratum(c)} for c in sorted(picked)],
            "decision": {"margin": 0.10, "alpha": 0.05, "min_clusters": len(picked), "quality_floor": 0.5, "ceiling_rate": 0.90,
                         "futility": 0.05, "last_allowed_suite": True, "earlier_suite_effects": [], "sampling": "representative",
                         "holdout_frozen": True, "grader_validated": True}}


def rows(results):
    out = []
    for line in (l for path in results for l in Path(path).read_text(encoding="utf-8").splitlines()):
        r = json.loads(line)
        if not r["valid"]:
            raise SystemExit(f"invalid run {r['case']} {r['arm']} t{r['trial']}: the whole run is repeated")
        row = {"case": r["case"], "arm": r["arm"], "pass": r["passed"]}
        if r["split"] == "gate":
            row["trial"] = r["trial"]
        out.append(row)
    return out


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("what", choices=["spec", "opus", "rows"])
    p.add_argument("--out", required=True)
    p.add_argument("--per-stratum", nargs="*", default=[])
    p.add_argument("--looks", nargs="*", type=float, default=[0.4, 0.7, 1.0])
    p.add_argument("--control-fraction", type=float, default=0.3)
    p.add_argument("--arms-per-case", type=int, default=3)
    p.add_argument("--gate-trials", type=int, default=2)
    p.add_argument("--one-edit", action="store_true", help="two arms, 0 (arm A) and 1 (arm B), the four edits as one factor")
    p.add_argument("--spec")
    p.add_argument("--fraction", type=float, default=0.25)
    p.add_argument("--results", nargs="+")
    args = p.parse_args(argv)
    if args.what == "spec":
        result = spec({k: int(v) for k, v in (x.split("=") for x in args.per_stratum)}, args)
    elif args.what == "opus":
        result = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        result.update(looks=[1.0], arms_per_case=2, gate_trials=1, subsample={"fraction": args.fraction, "seed": SEED},
                      control_fraction=args.control_fraction)
        import efficient_pinned
        result["decision"]["min_clusters"] = len(efficient_pinned.schedule(result)["cases"])
    else:
        Path(args.out).write_text("".join(json.dumps(r) + "\n" for r in rows(args.results)), encoding="utf-8")
        return
    Path(args.out).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
