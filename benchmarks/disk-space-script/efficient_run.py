#!/usr/bin/env python3
"""Run the efficient design for original to a: sessions in the seeded order, a look after each planned chunk, a stop at the first decision.

  efficient_run.py --run-id ID [--designs sonnet opus] [--jobs N] [--max-usd 40] [--max-sessions 600] [--dry-run]

One ledger file (LEDGER, under the state folder) holds every session of every run of this comparison, so the 40 US dollar and 600 session
limits cover all runs, a rerun after an INVALID one included. A killed or record-less session is charged its whole per-session budget.
An exclusive lock file beside the ledger is held for the whole run (a second runner refuses), and the ledger is read again before every batch.
The runner refuses to start when what is left cannot cover the planned maximum.

Uses efficient_pinned.py (benchmark-skill's efficient.py with the sensitivity gate reading the arm under test) for the
schedule and the verdicts. Arm "0" is `original`, arm "1" is `a`. One run per case and arm; gate cases run first.
Rows go to rows-<model>.jsonl and the reports to report.json under the run folder.
"""
import argparse
import fcntl
import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cases as caselib  # noqa: E402
import efficient_pinned as eff  # noqa: E402
import freeze  # noqa: E402
import harness  # noqa: E402

ARM_NAMES = {"0": "original", "1": "a", "control": "control"}
SESSION_RESERVE_USD = harness.CONFIG["max_budget_usd"]
LIMIT_USD, LIMIT_SESSIONS = 40.0, 600
PILOT_MEAN_USD = {"sonnet": 0.050, "opus": 0.100}
LEDGER = harness.STATE / "disk-space-original-to-a.ledger.jsonl"
LOCK = LEDGER.with_suffix(".lock")


def design(model):
    return json.loads((HERE / f"design-{model}.json").read_text(encoding="utf-8"))


def chunks(spec, sched):
    """Sessions per batch of work: the gate runs alone first, then each look's cases."""
    def jobs(row):
        return [(row["case"], arm, 0) for arm in row["arms"]] + ([(row["case"], "control", 0)] if row["control"] else [])
    gates = [(g["case"], arm, t) for g in sched["gates"] for arm in g["arms"] for t in range(g["trials"])]
    bounds, out, start = sched["looks"], [gates], 0
    for stop in bounds:
        out.append([j for row in sched["cases"][start:stop] for j in jobs(row)])
        start = stop
    return out


def maximum(models=("sonnet", "opus")):
    return {m: eff.sessions(eff.schedule(design(m))) for m in models}


def acquire_lock(path):
    """An exclusive OS lock held for the whole run; a second runner refuses, and a crashed run releases it."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    handle = Path(path).open("a")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        sys.exit(f"another run of this comparison holds {path}: refusing to start")
    return handle


def load_ledger(path):
    """US dollars and sessions charged to every run of this comparison so far: the last entry of each session key counts."""
    last = {}
    if path and Path(path).exists():
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            if line.strip():
                entry = json.loads(line)
                last[entry["key"]] = entry["usd"]
    return round(sum(last.values()), 4), len(last)


def record(path, key, usd):
    if path:
        with Path(path).open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"key": key, "usd": usd}) + "\n")


def charge(row):
    """A session with a result record costs what the CLI reports; a killed or record-less one costs its whole budget."""
    cost = row.get("cost_usd") or 0.0
    problems = row.get("problems", [])
    if cost <= 0 or "exit 124" in problems or "no result record" in problems or "not run" in problems:
        return max(cost, SESSION_RESERVE_USD)
    return cost


def ensure_room(spent, sessions, designs, max_usd=LIMIT_USD, max_sessions=LIMIT_SESSIONS):
    """Refuse to start when what is left of the one ledger cannot cover the planned maximum of the design."""
    caps = maximum(designs)
    planned_usd = round(sum(caps[m] * PILOT_MEAN_USD[m] for m in designs), 2)
    left_usd, left_sessions = round(max_usd - spent, 2), max_sessions - sessions
    if left_usd < planned_usd or left_sessions < sum(caps.values()):
        sys.exit(json.dumps({"stop": "not enough left in the ledger", "spent_usd": spent, "sessions_charged": sessions,
                             "left_usd": left_usd, "left_sessions": left_sessions, "planned_usd": planned_usd,
                             "planned_sessions": sum(caps.values())}))


def run_model(run_dir, model, state, args, files, by_id, ledger=None):
    spec = design(model)
    sched = eff.schedule(spec)
    rows, graded = [], []
    report = {"stop": None, "claims": {}}
    for index, chunk in enumerate(chunks(spec, sched)):
        for at in range(0, len(chunk), args.jobs):
            batch = chunk[at:at + args.jobs]
            if ledger:
                state["spent"], state["sessions"] = load_ledger(ledger)
            if state["spent"] + len(batch) * SESSION_RESERVE_USD > args.max_usd or state["sessions"] + len(batch) > args.max_sessions:
                report["stop"] = "budget"
                return report, rows, graded
            for case_id, arm, trial in batch:
                record(ledger, f"{run_dir.name}|{model}|{case_id}|{arm}|{trial}", SESSION_RESERVE_USD)
            stop = threading.Event()
            with ThreadPoolExecutor(args.jobs) as pool:
                list(pool.map(lambda j: harness.run_trial(run_dir, model, ARM_NAMES[j[1]], by_id[j[0]], j[2], files[ARM_NAMES[j[1]]], stop), batch))
            bad = None
            for case_id, arm, trial in batch:
                row = harness.grade_trial(run_dir, by_id[case_id], model, ARM_NAMES[arm], trial, 1)
                graded.append(row)
                usd = charge(row)
                record(ledger, f"{run_dir.name}|{model}|{case_id}|{arm}|{trial}", usd)
                state["spent"] += usd
                state["sessions"] += 1
                if not row["valid"]:
                    bad = bad or (case_id, row["problems"])
                else:
                    rows.append({"case": case_id, "arm": arm, "trial": trial, "pass": bool(row["passed"])})
            if bad:
                report["stop"] = "invalid"
                report["problems"] = {bad[0]: bad[1]}
                return report, rows, graded
            if stop.is_set():
                report["stop"] = "rate limited"
                return report, rows, graded
        obs, gate = eff.to_obs(spec, sched, rows)
        report = eff.evaluate(spec, sched, obs, gate)
        report["sessions"] = len(rows)
        if index == 0 and report["stop"] != "critical case":
            gate_ids = {g["case"] for g in sched["gates"]}
            if any(r["case"] in gate_ids and r["arm"] == "1" and not r["pass"] for r in rows):
                report.update(stop="gate blocked", claims={"full": {"verdict": "INCONCLUSIVE", "reason": "a failed a gate run: no gain can be claimed", "look": 0}})
        if report["stop"] in ("all claims decided", "critical case", "gate blocked"):
            break
    return report, rows, graded


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--designs", nargs="+", choices=["sonnet", "opus"], default=["sonnet", "opus"])
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--max-usd", type=float, default=40.0)
    ap.add_argument("--max-sessions", type=int, default=600)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    if args.max_usd > LIMIT_USD or args.max_sessions > LIMIT_SESSIONS:
        sys.exit("the declared limits are 40 US dollars and 600 sessions")
    caps = maximum(args.designs)
    spent, charged = load_ledger(LEDGER)
    print(json.dumps({"max_sessions_by_design": caps, "total": sum(caps.values()), "ledger_spent_usd": spent, "ledger_sessions": charged}))
    if args.dry_run:
        return 0
    if freeze.differences():
        sys.exit("a frozen file differs from freeze.json: " + ", ".join(freeze.differences()))
    if sum(caps.values()) > args.max_sessions:
        sys.exit("the design needs more sessions than --max-sessions")
    lock = acquire_lock(LOCK)
    spent, charged = load_ledger(LEDGER)
    ensure_room(spent, charged, args.designs, args.max_usd, args.max_sessions)
    run_dir = harness.STATE / args.run_id
    if run_dir.exists():
        sys.exit(f"{run_dir} exists; every run needs a new id")
    run_dir.mkdir(parents=True)
    by_id = {c["id"]: c for split in ("test", "gate") for c in caselib.load(split)}
    files = {arm: harness.arm_files(arm) for arm in ("original", "a", "control")}
    (run_dir / "manifest.json").write_text(json.dumps({
        "freeze_sha256": harness.sha256((HERE / "freeze.json").read_bytes()),
        "designs": {m: harness.sha256((HERE / f"design-{m}.json").read_bytes()) for m in args.designs},
        "efficient_pinned_sha256": harness.sha256((HERE / "efficient_pinned.py").read_bytes()),
        "grader_sha256": harness.sha256((HERE / "grade.py").read_bytes()), "arms": {a: harness.CONFIG["arms"][a] for a in files},
        "cli": harness.subprocess.run([harness.CLAUDE, "--version"], capture_output=True, text=True, check=True).stdout.strip(),
        "commit": harness.subprocess.run(["git", "-C", str(harness.REPO), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip(),
    }, indent=1), encoding="utf-8")
    state, reports = {"spent": spent, "sessions": charged}, {}
    for model in args.designs:
        report, rows, graded = run_model(run_dir, model, state, args, files, by_id, LEDGER)
        reports[model] = report
        (run_dir / f"rows-{model}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        (run_dir / f"grades-{model}.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in graded), encoding="utf-8")
        if report.get("stop") in ("invalid", "budget", "rate limited"):
            break
    out = {"spent_usd_all_runs": round(state["spent"], 2), "sessions_all_runs": state["sessions"], "reports": reports}
    (run_dir / "report.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))
    lock.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
