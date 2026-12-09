#!/usr/bin/env python3
"""The whole scored run, unattended, under the ledger lock: Sonnet's step 1, then step 2 only if step 1 is IMPROVEMENT, then Opus's S2 group.

  python3 scored.py --state-parent ~/.agent-state/skills/benchmark-skill/e2-sweep-fallback [--suffix final] [--continue]

State folders are <parent>/scored-<suffix>-<model>-<group>-look<N>; the ledger is <parent>/ledger.jsonl and its 60 USD cap counts everything charged
before. Each group runs look by look (0.4, 0.7, 1.0 of its cases, e2score.py cells); after every look the rows of the model are scored by e2score.py
and the group stops when its claim is decided. Step 2 (the other three strata, and so the whole-mix gate) runs only if step 1 is IMPROVEMENT. Opus runs
only if Sonnet's part of the frozen rule passed (otherwise no PR can follow and its sessions would be spent for nothing).
Before the first session it checks the frozen files, the build pin, that arm-b-e2.md is a finished paragraph, and records its sha256 (a later change of it is refused);
run.py checks the frozen files again before every session.

Exit codes: 0 finished (read <parent>/scored-<suffix>-final.json), 3 INVALID (a session failed, was empty, or ran on another build or model than the
pin; the whole run is repeated with a new suffix), 4 the spend cap or a second run holding the lock, 5 stopped by the usage limit, not void: the same
command plus --continue goes on in the same state folders, keeping every row and the ledger.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import e2score
import edits
import freeze
import run
import spend

MODELS = {"sonnet": (HERE / "experiment-sonnet.json", 6, HERE / "sizing-final-sonnet-result.json"),
          "opus": (HERE / "experiment-opus.json", 4, HERE / "sizing-final-opus-result.json")}


def planned_max_usd():
    """The largest spend the plan allows, with B at twice A's cost per session, from the frozen sizing results."""
    total = 0.0
    for _, _, result in MODELS.values():
        total += max(s["usd_max_b_at_2x_a"] for s in json.loads(result.read_text(encoding="utf-8"))["scenarios"].values())
    return total


def results_of(parent, suffix, name):
    paths = sorted(parent.glob(f"scored-{suffix}-{name}-*-look*/results.jsonl"))
    return [json.loads(line) for p in paths for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def one_model(parent, suffix, name, cap, extra):
    """Run one model's groups look by look. Returns (exit code, report)."""
    spec_path, jobs, _ = MODELS[name]
    spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    eff = e2score.load_efficient()
    report = None
    for group in spec["groups"]:
        if group == "step2" and (report is None or report["step1"]["verdict"] != "IMPROVEMENT"):
            break
        for look in range(1, len(spec["looks"]) + 1):
            state = parent / f"scored-{suffix}-{name}-{group}-look{look}"
            cells = parent / f"scored-{suffix}-{name}-{group}-look{look}.cells.json"
            cells.write_text(json.dumps(e2score.cells(eff, spec, group, look)), encoding="utf-8")
            code = run.main(["--state", str(state), "--model", spec["model"], "--effort", spec["effort"], "--cells", str(cells), "--jobs", str(jobs),
                             "--cap-usd", str(cap), *extra])
            if code:
                return code, report
            try:
                rows = e2score.rows_from_results(results_of(parent, suffix, name))
            except ValueError as err:
                print(f"INVALID: {err}", flush=True)
                return 3, report
            (parent / f"scored-{suffix}-{name}-rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
            report = e2score.decide(eff, spec, rows)
            (parent / f"scored-{suffix}-{name}-{group}-look{look}-analysis.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
            part = report[group]
            print(f"{name} {group} look {look}: verdict={part.get('verdict')} stop={part.get('stop')} status={report['status']}", flush=True)
            if part.get("verdict") is not None:
                break
    return 0, report


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--state-parent", required=True, type=Path)
    p.add_argument("--suffix", default="final")
    p.add_argument("--cap-usd", type=float, default=spend.CAP_USD)
    p.add_argument("--continue", dest="continue_run", action="store_true", help="go on after exit 5, in the same state folders")
    p.add_argument("--limit-grace-seconds", type=float, default=300)
    p.add_argument("--backoff-seconds", type=float, default=60)
    options = p.parse_args(argv)
    parent = options.state_parent.expanduser().resolve()
    problems = freeze.check()
    if problems:
        sys.exit("the frozen files changed: " + "; ".join(problems))
    if run.claude_version() != run.PIN:
        sys.exit(f"{run.CLAUDE} is not Claude Code {run.PIN}")
    try:
        arm_b = edits.b_paragraph()
    except edits.Placeholder as err:
        sys.exit(f"arm B is not written: {err}")
    pin = parent / f"scored-{options.suffix}-arm-b.sha256"
    digest = hashlib.sha256(arm_b.encode("utf-8")).hexdigest()
    if pin.exists() and pin.read_text(encoding="utf-8").strip() != digest:
        sys.exit("arm-b-e2.md changed since the first scored session of this run")
    ledger = parent / "ledger.jsonl"
    try:
        with spend.hold(ledger):
            left, need = options.cap_usd - spend.spent(ledger), planned_max_usd()
            resuming = options.continue_run and any(parent.glob(f"scored-{options.suffix}-sonnet-step1-look1"))
            if left < need and not resuming:
                print(f"STOP: {left:.2f} USD of the {options.cap_usd} USD cap is left, less than the {need:.2f} USD the run may need", flush=True)
                return 4
            pin.write_text(digest + "\n", encoding="utf-8")
            extra = ["--limit-grace-seconds", str(options.limit_grace_seconds), "--backoff-seconds", str(options.backoff_seconds)] + (["--continue"] if options.continue_run else [])
            reports = {}
            for name in ("sonnet", "opus"):
                if name == "opus" and not e2score.passes(reports["sonnet"]):
                    print("opus: not run, Sonnet's part of the frozen rule did not pass", flush=True)
                    break
                code, reports[name] = one_model(parent, options.suffix, name, options.cap_usd, extra)
                if code:
                    what = {3: "INVALID, repeat the whole run with a new suffix", 5: f"stopped by the usage limit; once it has reset, go on with: python3 scored.py --state-parent {parent} --suffix {options.suffix} --continue"}.get(code, "spend cap or lock")
                    print(f"{name}: exit {code} ({what})", flush=True)
                    return code
            opened = "opus" in reports and e2score.open_pr(reports["sonnet"], reports["opus"])
            (parent / f"scored-{options.suffix}-final.json").write_text(json.dumps({**reports, "open_pr": opened}, indent=1) + "\n", encoding="utf-8")
            print(f"done: {spend.spent(ledger):.2f} USD of {options.cap_usd} charged; skill-text PR allowed by the frozen rule: {opened}", flush=True)
            return 0
    except spend.Stop as stop:
        print(stop.message, flush=True)
        return stop.code


if __name__ == "__main__":
    sys.exit(main())
