#!/usr/bin/env python3
"""Check efficient_run.py's row conversion, early stop, gate regression, invalid runs and saving downgrade on scripted rows."""
import contextlib
import fcntl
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


def run_loop(parent, folder="final-sonnet", cap=None, planned=None, version=None, kill_after=None):
    """Drive er.run with a harness that writes scripted rows instead of starting sessions.
    kill_after: the harness dies after writing that many rows of a chunk, as a killed session would.
    Returns (rows in the state folder, exit code, chunk sizes seen)."""
    _, _, everything = rows("sonnet")
    real = (er.harness, er.TOTAL_CAP_USD, dict(er.PLANNED_MAX_USD))
    chunks = []

    def fake(state, name, split, cases, arms, trials, env):
        chunks.append(len(cases) * len(arms) * trials)
        written = 0
        with (Path(state) / "results.jsonl").open("a", encoding="utf-8") as handle:
            for r in everything:
                if r["case"] in cases and r["arm"] in arms and r["trial"] < trials:
                    if kill_after is not None and written == kill_after:
                        raise RuntimeError("session killed")
                    handle.write(json.dumps({**r, "claude_version": version or PIN}) + "\n")
                    written += 1

    er.harness = fake
    if cap is not None:
        er.TOTAL_CAP_USD = cap
    if planned is not None:
        er.PLANNED_MAX_USD["sonnet"] = planned
    state = Path(parent) / folder
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            try:
                code = er.run("sonnet", state, "/x/" + PIN)
            except RuntimeError:
                code = "killed"
        return len(er.read_rows(state)), code, chunks
    finally:
        er.harness, er.TOTAL_CAP_USD = real[0], real[1]
        er.PLANNED_MAX_USD.update(real[2])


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
    with tempfile.TemporaryDirectory() as tmp:
        count, code, chunks = run_loop(tmp)
        check("the run loop stops after the first look, 114 scripted sessions, never a chunk over 3", (count, code) == (114, 0) and max(chunks) <= 3)
        check("the ledger holds the actual cost of every session (0.1 each)", abs(er.spent(Path(tmp) / "ledger.jsonl") - 11.4) < 1e-6)
    with tempfile.TemporaryDirectory() as tmp:
        count, code, chunks = run_loop(tmp, cap=6.0, planned=0.0)
        money = er.spent(Path(tmp) / "ledger.jsonl")
        check("the run loop stops before a chunk that could cross the cap", code == 4 and money <= 6.0 < money + 3 * 0.6 and count == round(money * 10))
    with tempfile.TemporaryDirectory() as tmp:
        ledger = Path(tmp) / "ledger.jsonl"
        count, code, _ = run_loop(tmp, version="2.1.999")
        first = er.spent(ledger)
        check("a row off the pinned version stops the run INVALID after its first chunk", code == 3 and count <= 3)
        count2, code2, chunks2 = run_loop(tmp, folder="final-sonnet-r2", cap=first + 5.0)
        check("a rerun after INVALID in a new folder sees the earlier spend and will not start when the rest cannot cover the plan",
              code2 == 4 and count2 == 0 and chunks2 == [] and first > 0)
        count3, code3, _ = run_loop(tmp, folder="final-sonnet-r3", cap=er.TOTAL_CAP_USD)
        check("a rerun with enough left runs and its spend adds to the ledger", code3 == 0 and er.spent(ledger) > first + 11)
    with tempfile.TemporaryDirectory() as tmp:
        ledger = Path(tmp) / "ledger.jsonl"
        count, code, _ = run_loop(tmp, kill_after=1)
        check("a killed session leaves its whole reservation charged, not the one row it wrote",
              code == "killed" and count == 1 and abs(er.spent(ledger) - 2 * 0.6) < 1e-6)
    with tempfile.TemporaryDirectory() as tmp:
        lock = (Path(tmp) / "ledger.lock").open("a")
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        count, code, chunks = run_loop(tmp)
        check("a second runner refuses to start while another holds the lock", code == 4 and count == 0 and chunks == [])
        fcntl.flock(lock, fcntl.LOCK_UN)
        lock.close()
        count, code, _ = run_loop(tmp)
        check("the lock is released after a run, so the next runner starts", code == 0 and count == 114)
    with tempfile.TemporaryDirectory() as tmp:
        with er.hold(Path(tmp) / "ledger.jsonl"):
            held = (Path(tmp) / "ledger.lock").open("a")
            try:
                fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
                other = "got the lock"
            except BlockingIOError:
                other = "refused"
            held.close()
        check("hold() takes a real OS lock that another open file cannot get", other == "refused")
    with tempfile.TemporaryDirectory() as tmp:
        for name, cost in (("neutral", 0.05), ("repo-default-flags", 0.07)):
            (Path(tmp) / f"isolation-{name}.jsonl").write_text(json.dumps({"type": "result", "total_cost_usd": cost}) + "\n", encoding="utf-8")
        check("an isolation session with no result counts at its full 1 USD", abs(er.isolation_cost(tmp) - (0.05 + 0.07 + 1.0)) < 1e-9)
    check("the opus experiment is its 12 sampled clusters with min_clusters 12", er.MODELS["opus"]["min_clusters"] == 12 and len(er.experiment("opus")["cases"]) == 12)
    print(f"{len(failures)} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
