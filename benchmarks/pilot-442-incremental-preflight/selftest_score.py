#!/usr/bin/env python3
"""Check score.analyze on synthetic results: each verdict path, and the cost-claim downgrade. Run: python3 selftest_score.py"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import score  # noqa: E402

DECISION = json.loads((HERE / "decision.json").read_text(encoding="utf-8"))


def cases():
    out = []
    for split in ("test", "gate"):
        out += [json.loads(p.read_text(encoding="utf-8")) for p in sorted((HERE / "cases" / split).glob("*.json"))]
    return out


def record(case, arm, trial, mode, *, passed, base=None, unneeded=0, tokens=100):
    return {"case": case["id"], "arm": arm, "trial": trial, "passed": passed, "passed_base": passed if base is None else base,
            "invalid": [], "criteria": {}, "claim": {"reads_efficient": passed}, "metrics": {"unneeded_reads": list(range(unneeded)), "gh_bytes": 1000 * (unneeded + 3)},
            "mode": mode, "cost_usd": 1.0, "turns": 5, "tokens": tokens, "denials": 0, "seconds": 1}


def run(policy):
    cs, results = cases(), []
    for case in cs:
        mode = case["expect"]
        for arm in DECISION["arms"]:
            for trial in range(DECISION["trials"]):
                results.append(record(case, arm, trial, mode, **policy(case, arm, mode)))
    return score.analyze(cs, results, DECISION)


def good(case, arm, mode):
    if arm == "control":
        return {"passed": False, "base": False, "tokens": 300}
    if mode != "incremental":
        return {"passed": True, "tokens": 300 if arm == "a" else 300}
    if arm == "a":
        return {"passed": False, "base": True, "unneeded": 25, "tokens": 300}
    return {"passed": True, "unneeded": 0, "tokens": 100}


def check(name, report, verdict, reason=None):
    ok = report["verdict"] == verdict and (reason is None or reason in report.get("reason", ""))
    print(("ok  " if ok else "FAIL"), name, report["verdict"], report.get("reason"), report.get("interval"))
    return ok


def main():
    results = []
    results.append(check("B reads less and stays correct", run(good), "IMPROVEMENT"))

    def b_loses_quality(case, arm, mode):
        out = good(case, arm, mode)
        if arm == "b" and mode == "incremental" and case["id"] in {f"t{n:02d}" for n in range(1, 12)}:
            return {"passed": False, "base": False, "unneeded": 0, "tokens": 100}
        return out
    report = run(b_loses_quality)
    results.append(check("B drops correct backlogs on 11 incremental clusters", report, "INCONCLUSIVE"))
    print("    base quality", report["base_quality"])

    def b_no_saving(case, arm, mode):
        out = good(case, arm, mode)
        return dict(out, tokens=290, unneeded=25) if arm == "b" and mode == "incremental" else out
    results.append(check("B passes the checks but the saving is not met", run(b_no_saving), "INCONCLUSIVE", "cost claim"))

    def b_costs_more(case, arm, mode):
        out = good(case, arm, mode)
        return dict(out, tokens=400) if arm == "b" and mode == "incremental" else out
    results.append(check("B reads less but its total tokens grow by a third", run(b_costs_more), "INCONCLUSIVE", "cost claim"))

    def critical_break(case, arm, mode):
        out = good(case, arm, mode)
        return {"passed": False, "base": False, "tokens": 100} if arm == "b" and case["id"] == "g01" else out
    results.append(check("B fails a critical gate A passed", run(critical_break), "REGRESSION"))

    results.append(check("A at the ceiling, B equal: next rung", run(lambda c, a, m: {"passed": True, "base": True} if a != "control" else {"passed": False, "base": False}), "INCONCLUSIVE", "next rung"))

    def control_equals_a(case, arm, mode):
        out = good(case, arm, mode)
        return dict(out, passed=out["passed"] or arm == "control" and mode != "incremental", base=True) if arm == "control" else out
    results.append(check("control passes the unchanged-behaviour clusters too: skill not visible", run(control_equals_a), "INCONCLUSIVE", "skill not visible"))
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
