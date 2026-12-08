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


PIN = json.loads((HERE / "arms.json").read_text(encoding="utf-8"))["claude_version"]
MODEL_ID = {"sonnet": "claude-sonnet-5-5", "opus": "claude-opus-5-5"}


def record(case, arm, mode, ok, base=None, trial=0, unneeded=0, gh=1000, tokens=1000, invalid=(), model="sonnet"):
    return {"claude_version": PIN, "model": MODEL_ID[model], "case": case, "arm": arm, "trial": trial, "passed": ok, "passed_base": ok if base is None else base, "invalid": list(invalid),
            "mode": mode, "cost_usd": 0.1, "denials": 0, "tokens": tokens, "metrics": {"unneeded_reads": [0] * unneeded, "gh_bytes": gh}}


def rows(model, b_reads_all=False, gate_b_fails=False, invalid_case=None):
    spec = er.experiment(model)
    sched = er.efficient.schedule(spec)
    modes = er.case_modes()
    out = []
    for g in sched["gates"]:
        for t in range(g["trials"]):
            out.append(record(g["case"], "a", modes[g["case"]], True, trial=t, model=model))
            out.append(record(g["case"], "b", modes[g["case"]], not (gate_b_fails and g["case"] == "g01"), trial=t, model=model))
    for row in sched["cases"]:
        c, mode = row["case"], modes[row["case"]]
        inc = mode == "incremental"
        out.append(record(c, "control", mode, False, unneeded=30 if inc else 0, gh=3000, model=model))
        out.append(record(c, "a", mode, not inc, base=True, unneeded=30 if inc else 0, gh=3000, model=model))
        out.append(record(c, "b", mode, True, base=True, unneeded=30 if b_reads_all and inc else 1 if inc else 0, gh=3000 if b_reads_all else 900, model=model))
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


def run_loop(cap=None, version=None, folder="final-sonnet"):
    """Drive er.run with a harness that writes scripted rows instead of starting sessions.
    Returns (rows written, exit code, the chunk sizes seen, spend at the end)."""
    _, _, everything = rows("sonnet")
    real_harness, real_cap = er.harness, er.TOTAL_CAP_USD
    chunks = []

    def fake(state, name, split, cases, arms, trials, env):
        chunks.append(len(cases) * len(arms) * trials)
        with (Path(state) / "results.jsonl").open("a", encoding="utf-8") as handle:
            for r in everything:
                if r["case"] in cases and r["arm"] in arms and r["trial"] < trials:
                    handle.write(json.dumps({**r, "claude_version": version or PIN}) + "\n")

    er.harness = fake
    if cap is not None:
        er.TOTAL_CAP_USD = cap
    try:
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            state = Path(tmp) / folder
            code = er.run("sonnet", state, "/x/" + PIN)
            return len(er.read_rows(state)), code, chunks, er.spent(state, 0.6)
    finally:
        er.harness, er.TOTAL_CAP_USD = real_harness, real_cap


def main():
    failures = []

    def check(name, ok):
        print("ok  " if ok else "FAIL", name)
        if not ok:
            failures.append(name)

    spec, sched, report = verdict()
    check("sonnet schedule has 50 cases, 6 gates, looks at 30, 40 and 50 cases", len(sched["cases"]) == 50 and len(sched["gates"]) == 6 and sched["looks"] == [30, 40, 50])
    check("sonnet worst case is 174 sessions", er.efficient.sessions(sched) == 174)
    check("an incremental stamp and copy win is IMPROVEMENT at the first look", report["claims"]["full"]["verdict"] == "IMPROVEMENT" and report["cases_used"] == 30)
    check("the saving is met when B reads few bodies", report["extras"]["saving"]["met"] and report["extras"]["base_quality"]["non_inferior"])
    check("no downgrade is recorded", "downgraded_from" not in report["extras"])
    _, _, over = verdict(b_reads_all=True)
    check("B reading everything downgrades IMPROVEMENT to INCONCLUSIVE", over["claims"]["full"]["verdict"] == "INCONCLUSIVE" and over["extras"].get("downgraded_from") == "IMPROVEMENT")
    _, _, gate = verdict(gate_b_fails=True)
    check("a gate A passes and B fails is REGRESSION", gate["claims"]["full"]["verdict"] == "REGRESSION" and gate["stop"] == "critical case")
    spec, sched, results = rows("sonnet", invalid_case=sched["cases"][0]["case"])
    check("an invalid run is INVALID", er.analyse(spec, sched, results, er.integrity_problems(results, "sonnet"))["verdict"] == "INVALID")
    check("a duplicate row is INVALID", er.analyse(spec, sched, results[:5] + results[:1])["verdict"] == "INVALID")
    opus_spec, opus_sched, _ = rows("opus")
    check("opus subsample is 12 clusters (8 incremental, 4 unchanged), 6 gates once per arm, 48 sessions",
          len(opus_sched["cases"]) == 12 and sorted(r["stratum"] for r in opus_sched["cases"]).count("incremental") == 8
          and er.efficient.sessions(opus_sched) == 48)
    opus = er.analyse(opus_spec, opus_sched, rows("opus")[2])
    opus = er.analyse(opus_spec, opus_sched, rows("opus")[2])
    check("opus is analysed at one look on its 12 clusters", opus["cases_used"] == 12 and opus["claims"]["full"]["verdict"] == "IMPROVEMENT")
    count, code, chunks, _ = run_loop()
    check("the run loop stops after the first look, 114 scripted sessions, never a chunk over 3", (count, code) == (114, 0) and max(chunks) <= 3)
    count, code, chunks, money = run_loop(cap=6.0)
    check("the run loop stops before a chunk that could cross the cap", code == 4 and money <= 6.0 < money + 3 * 0.6 and count == round(money * 10))
    other = tempfile.TemporaryDirectory()
    ledger = Path(other.name)
    (ledger / "final-opus").mkdir()
    (ledger / "final-opus" / "results.jsonl").write_text(json.dumps({**rows("opus")[2][0], "cost_usd": 39.5}) + "\n", encoding="utf-8")
    check("spend is counted across both models' folders", abs(er.spent(ledger / "final-sonnet", 0.6) - 39.5) < 1e-9)
    other.cleanup()
    count, code, _, _ = run_loop(version="2.1.999")
    check("a row off the pinned version stops the run INVALID after its first chunk", code == 3 and count <= 3)
    check("the opus experiment is its 12 sampled clusters with min_clusters 12", er.MODELS["opus"]["min_clusters"] == 12 and len(er.experiment("opus")["cases"]) == 12)
    print(f"{len(failures)} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
