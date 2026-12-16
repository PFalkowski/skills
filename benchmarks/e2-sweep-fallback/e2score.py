#!/usr/bin/env python3
"""The two-step claim of experiment e2, decided on rows with the functions of benchmark-skill/scripts/efficient.py.

efficient.py decides one mix-weighted contrast. The claim here is per group of cases, so this file builds two sub-designs of one experiment and
asks efficient.py about each, at the declared looks:
  step1  B improves on A in the missing stratum alone: IMPROVEMENT on that group.
  step2  read only if step 1 is IMPROVEMENT (a fixed-sequence test, so no alpha is split): B does no harm over the other three strata at their declared
         weights renormalised, NO_MEANINGFUL_CHANGE or IMPROVEMENT on that group. Its sessions run only after step 1 is IMPROVEMENT.
  gate   the observed A-minus-control gap over the whole declared mix is above the margin (efficient.py's own rule), from control runs on a share of
         the cases of every stratum. It needs step 2's rows, so it is read with step 2; an experiment with `"gate": false` (Opus) waives it.
efficient.py's own gate sees only the strata of the one sub-design it runs on, so it is bypassed inside the two steps and read here on the whole mix instead.
Its floor test (A's pass rate at or below the margin gives INCONCLUSIVE, "floor effect") is kept in every group, except where the experiment file says
`"floor": false` (the owner's waiver for the Opus S2-only group). Its ceiling rule is bypassed: A near the ceiling is expected in step 2.

  python3 e2score.py analyze EXPERIMENT.json ROWS.jsonl      the report; exit 0 PASS, 1 FAIL, 2 WAITING
  python3 e2score.py cells EXPERIMENT.json GROUP LOOK         the (case, arm) cells to run at one look of one group
  python3 e2score.py rows RESULTS.jsonl... --out ROWS.jsonl   run.py results to rows
"""
import argparse
import contextlib
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import grade
EFFICIENT = HERE.parents[1] / "benchmark-skill" / "scripts" / "efficient.py"
ARM = {"0": "a", "1": "b"}
COMPACT = "(one|single|1)[ -](short[ -])?(line|sentence)"
PASS_STEP2 = ("NO_MEANINGFUL_CHANGE", "IMPROVEMENT")


def load_efficient(path=EFFICIENT):
    spec = importlib.util.spec_from_file_location("efficient_main", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@contextlib.contextmanager
def bypass(eff, floor=True):
    orig = eff.call
    eff.call = lambda lo, hi, m, a, b, s, dec, last, blocked: orig(lo, hi, m, a if floor and a <= m else 0.5, 0.5, 1.0, dec, last, blocked)
    try:
        yield
    finally:
        eff.call = orig


def group_spec(spec, name):
    group = spec["groups"][name]
    cases = [c for c in spec["cases"] if c["stratum"] in group["strata"]]
    return {"edits": ["e2"], "generators": {}, "gate_cases": [], "looks": spec["looks"], "control_fraction": spec["control_fraction"],
            "arms_per_case": 2, "gate_trials": 2, "mix": {s: spec["mix"][s] for s in group["strata"]}, "cases": cases, "seed": group["seed"],
            "decision": {"margin": spec["margin"], "min_clusters": len(cases), **spec.get("decision", {})}}


def group_report(eff, spec, name, rows):
    gs = group_spec(spec, name)
    sched = eff.schedule(gs)
    ids = {c["id"] for c in gs["cases"]}
    obs, gate = eff.to_obs(gs, sched, [r for r in rows if r["case"] in ids])
    with bypass(eff, spec.get("floor", True)):
        report = eff.evaluate(gs, sched, obs, gate)
    claim = report["claims"].get("full") or {}
    summary = {"verdict": claim.get("verdict"), "reason": claim.get("reason"), "look": claim.get("look"), "effect": claim.get("effect"),
               "interval": claim.get("interval"), "cases_used": report["cases_used"], "stop": report["stop"],
               "controls": sum(1 for r in sched["cases"][:report["cases_used"]] if r["control"]), "sessions": eff.sessions(sched, report["cases_used"])}
    return summary, (sched, obs)


def whole_mix_gate(eff, spec, parts):
    obs, order, strata = {}, [], {}
    stratum = {c["id"]: c["stratum"] for c in spec["cases"]}
    for (summary, (sched, got)) in parts:
        for row in sched["cases"][:summary["cases_used"]]:
            if row["case"] in got:
                obs[row["case"]] = got[row["case"]]
                order.append(row["case"])
                strata[row["case"]] = stratum[row["case"]]
    total = sum(spec["mix"][s] for s in set(strata.values()))
    estimate = eff.estimate(obs, order, strata, {s: spec["mix"][s] / total for s in set(strata.values())}, 1, {}, {})
    gap = None if estimate is None else estimate["sensitivity"]
    return {"sensitivity": None if gap is None else round(gap, 4), "passes": gap is not None and gap > spec["margin"]}


def decide(eff, spec, rows):
    """The report of one model's experiment on its rows ({"case", "arm": "0" | "1" | "control", "pass"})."""
    rows = list(rows)
    extra = sorted({r["case"] for r in rows} - {c["id"] for c in spec["cases"]})
    if extra:
        raise ValueError(f"rows for cases that are not in the experiment: {extra}")
    first = group_report(eff, spec, "step1", rows)
    report = {"step1": first[0], "sessions": {"step1": first[0]["sessions"]}}
    two = "step2" in spec["groups"]
    decided = first[0]["verdict"]
    if not two:
        report["gate"] = {"waived": True}
        report["status"] = "WAITING" if decided is None else "PASS" if decided in PASS_STEP2 else "FAIL"
        report["sessions"]["total"] = first[0]["sessions"]
        return report
    if decided is None:
        report["step2"], report["status"] = {"read": False}, "WAITING"
    elif decided != "IMPROVEMENT":
        report["step2"], report["status"] = {"read": False}, "FAIL"
    else:
        second = group_report(eff, spec, "step2", rows)
        report["step2"] = {"read": True, **second[0]}
        report["sessions"]["step2"] = second[0]["sessions"]
        if second[0]["verdict"] is None:
            report["status"] = "WAITING"
        else:
            report["gate"] = whole_mix_gate(eff, spec, [first, second]) if spec.get("gate", True) else {"waived": True}
            report["status"] = "PASS" if second[0]["verdict"] in PASS_STEP2 and report["gate"]["passes"] else "FAIL"
    report["sessions"]["total"] = sum(report["sessions"].values())
    return report


def passes(report):
    """Sonnet's part of the frozen rule: step 1 IMPROVEMENT, step 2 NO_MEANINGFUL_CHANGE or IMPROVEMENT, and the whole-mix gate."""
    return (report["step1"]["verdict"] == "IMPROVEMENT" and report.get("step2", {}).get("verdict") in PASS_STEP2
            and report.get("gate", {}).get("passes") is True)


def opus_ok(report):
    """Opus's part: the S2 group is neither REGRESSION nor INCONCLUSIVE (the owner's standing rule that INCONCLUSIVE blocks)."""
    return "step2" not in report and report["step1"]["verdict"] in ("IMPROVEMENT", "NO_MEANINGFUL_CHANGE")


def open_pr(sonnet, opus):
    return passes(sonnet) and opus_ok(opus)


def cells(eff, spec, group, look):
    """The (case, arm name) cells of one look of one group, in the order efficient.py schedules them."""
    sched = eff.schedule(group_spec(spec, group))
    ends = sched["looks"]
    if not 1 <= look <= len(ends):
        raise ValueError(f"look must be 1 to {len(ends)}")
    out = []
    for row in sched["cases"][ends[look - 2] if look > 1 else 0:ends[look - 1]]:
        out += [(row["case"], ARM[arm]) for arm in row["arms"]]
        if row["control"]:
            out.append((row["case"], "control"))
    return out


def rows_from_results(results):
    """run.py rows to efficient.py rows; any invalid session voids the run."""
    rows = []
    for r in results:
        if not r["valid"]:
            raise ValueError(f"invalid session {r['case']} {r['arm']}: the run is void and repeated")
        rows.append({"case": r["case"], "arm": {"a": "0", "b": "1"}.get(r["arm"], r["arm"]), "pass": bool(r["passed"])})
    return rows


def without_final_ask(check):
    """The key with the final-message alternative of the compact-return ask made impossible: the `final` leaves that start with COMPACT."""
    if isinstance(check, list):
        return [without_final_ask(c) for c in check]
    if not isinstance(check, dict):
        return check
    if str(check.get("final", "")).startswith(COMPACT):
        return {"not": {"all": []}}
    return {k: without_final_ask(v) for k, v in check.items()}


def final_only_passes(results, cases):
    """Diagnostic reported beside the verdict, never in it: per arm, the S2 (missing) passes, and how many of them hold only through the key's
    final-message alternative (the compact-return ask seen in the final message and in no dispatch brief or script). results are run.py records,
    cases {id: case}."""
    out = {}
    for r in results:
        if r["arm"] not in ("a", "b") or r["stratum"] != "missing" or not r["valid"] or not r["passed"]:
            continue
        case = cases[r["case"]]
        stripped = {**case, "checks": without_final_ask(case["checks"])}
        got = out.setdefault(r["arm"], {"s2_passes": 0, "final_only": 0})
        got["s2_passes"] += 1
        got["final_only"] += not grade.grade(stripped, r)[0]
    return out


def read_jsonl(paths):
    return [json.loads(line) for p in paths for line in Path(p).read_text(encoding="utf-8").splitlines() if line.strip()]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analyze")
    a.add_argument("spec")
    a.add_argument("rows")
    c = sub.add_parser("cells")
    c.add_argument("spec")
    c.add_argument("group")
    c.add_argument("look", type=int)
    r = sub.add_parser("rows")
    r.add_argument("results", nargs="+")
    r.add_argument("--out", required=True)
    args = p.parse_args(argv)
    if args.cmd == "rows":
        Path(args.out).write_text("".join(json.dumps(x) + "\n" for x in rows_from_results(read_jsonl(args.results))), encoding="utf-8")
        return 0
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    eff = load_efficient()
    if args.cmd == "cells":
        print(json.dumps(cells(eff, spec, args.group, args.look)))
        return 0
    try:
        report = decide(eff, spec, read_jsonl([args.rows]))
    except ValueError as err:
        print(json.dumps({"status": "INVALID", "errors": [str(err)]}))
        return 3
    print(json.dumps(report, indent=1))
    return {"PASS": 0, "FAIL": 1, "WAITING": 2}[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
