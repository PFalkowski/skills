#!/usr/bin/env python3
"""Check efficient_run.py's row conversion, early stop, gate regression, invalid runs and saving downgrade on scripted rows."""
import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import efficient_run as er  # noqa: E402


def record(case, arm, mode, ok, base=None, trial=0, unneeded=0, gh=1000, tokens=1000, invalid=()):
    return {"case": case, "arm": arm, "trial": trial, "passed": ok, "passed_base": ok if base is None else base, "invalid": list(invalid),
            "mode": mode, "cost_usd": 0.1, "denials": 0, "tokens": tokens, "metrics": {"unneeded_reads": [0] * unneeded, "gh_bytes": gh}}


def rows(model, b_reads_all=False, gate_b_fails=False, invalid_case=None):
    spec = er.experiment(model)
    sched = er.efficient.schedule(spec)
    modes = er.case_modes()
    out = []
    for g in sched["gates"]:
        for t in range(g["trials"]):
            out.append(record(g["case"], "a", modes[g["case"]], True, trial=t))
            out.append(record(g["case"], "b", modes[g["case"]], not (gate_b_fails and g["case"] == "g01"), trial=t))
    for row in sched["cases"]:
        c, mode = row["case"], modes[row["case"]]
        inc = mode == "incremental"
        out.append(record(c, "control", mode, False, unneeded=30 if inc else 0, gh=3000))
        out.append(record(c, "a", mode, not inc, base=True, unneeded=30 if inc else 0, gh=3000))
        out.append(record(c, "b", mode, True, base=True, unneeded=30 if b_reads_all and inc else 1 if inc else 0, gh=3000 if b_reads_all else 900))
    for r in out:
        if r["case"] == invalid_case:
            r["invalid"] = ["empty final message"]
    return spec, sched, out


def verdict(model="sonnet", **kw):
    spec, sched, results = rows(model, **kw)
    needed = {c["case"] for c in sched["cases"][:sched["looks"][0]]} | {g["case"] for g in sched["gates"]}
    results = [r for r in results if r["case"] in needed]
    report = er.analyse(spec, sched, results)
    if report.get("verdict") != "INVALID":
        report["extras"] = er.extras(spec, sched, results, report)
    return spec, sched, report


def run_loop(cap=None):
    """Drive er.run with a harness that writes scripted rows instead of starting sessions; returns (rows written, exit code)."""
    _, _, everything = rows("sonnet")
    real_harness, real_cap = er.harness, er.MODELS["sonnet"]["spend_cap_usd"]
    arm_of = {"a": "a", "b": "b", "control": "control"}

    def fake(state, name, split, cases, arms, trials, env):
        with (Path(state) / "results.jsonl").open("a", encoding="utf-8") as handle:
            for r in everything:
                if r["case"] in cases and arm_of[r["arm"]] in arms and r["trial"] < trials:
                    handle.write(json.dumps(r) + "\n")

    er.harness = fake
    if cap is not None:
        er.MODELS["sonnet"]["spend_cap_usd"] = cap
    code = None
    try:
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            try:
                er.run("sonnet", tmp, "/nonexistent")
            except SystemExit as stop:
                code = stop.code
            return len(er.read_rows(tmp)), code
    finally:
        er.harness, er.MODELS["sonnet"]["spend_cap_usd"] = real_harness, real_cap


def main():
    failures = []

    def check(name, ok):
        print("ok  " if ok else "FAIL", name)
        if not ok:
            failures.append(name)

    spec, sched, report = verdict()
    check("sonnet schedule has 40 cases, 6 gates, looks at 24, 32 and 40 cases", len(sched["cases"]) == 40 and len(sched["gates"]) == 6 and sched["looks"] == [24, 32, 40])
    check("sonnet worst case is 144 sessions", er.efficient.sessions(sched) == 144)
    check("an incremental stamp and copy win is IMPROVEMENT at the first look", report["claims"]["full"]["verdict"] == "IMPROVEMENT" and report["cases_used"] == 24)
    check("the saving is met when B reads few bodies", report["extras"]["saving"]["met"] and report["extras"]["base_quality"]["non_inferior"])
    check("no downgrade is recorded", "downgraded_from" not in report["extras"])
    _, _, over = verdict(b_reads_all=True)
    check("B reading everything downgrades IMPROVEMENT to INCONCLUSIVE", over["claims"]["full"]["verdict"] == "INCONCLUSIVE" and over["extras"].get("downgraded_from") == "IMPROVEMENT")
    _, _, gate = verdict(gate_b_fails=True)
    check("a gate A passes and B fails is REGRESSION", gate["claims"]["full"]["verdict"] == "REGRESSION" and gate["stop"] == "critical case")
    spec, sched, results = rows("sonnet", invalid_case=sched["cases"][0]["case"])
    check("an invalid run is INVALID", er.analyse(spec, sched, results)["verdict"] == "INVALID")
    check("a duplicate row is INVALID", er.analyse(spec, sched, results[:5] + results[:1])["verdict"] == "INVALID")
    opus_spec, opus_sched, _ = rows("opus")
    check("opus subsample is 10 clusters (6 incremental, 4 unchanged), 6 gates once per arm, 42 sessions",
          len(opus_sched["cases"]) == 10 and sorted(r["stratum"] for r in opus_sched["cases"]).count("incremental") == 6
          and er.efficient.sessions(opus_sched) == 42)
    opus = er.analyse(opus_spec, opus_sched, rows("opus")[2])
    opus = er.analyse(opus_spec, opus_sched, rows("opus")[2])
    check("opus is analysed at one look on its 10 clusters", opus["cases_used"] == 10 and opus["claims"]["full"]["verdict"] == "IMPROVEMENT")
    check("the run loop stops after the first look and runs 96 scripted sessions", run_loop() == (96, None))
    check("the run loop stops before a batch that would pass the spend cap", run_loop(cap=6.0) == (24, 4))
    print(f"{len(failures)} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
