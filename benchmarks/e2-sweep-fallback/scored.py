#!/usr/bin/env python3
"""The whole scored run, unattended, under the ledger lock: Sonnet's step 1, then step 2 only if step 1 is IMPROVEMENT, then Opus's S2 group.

  python3 scored.py --state-parent ~/.agent-state/skills/benchmark-skill/e2-sweep-fallback [--suffix final] [--continue]

State folders are <parent>/scored-<suffix>-<model>-<group>-look<N>; the ledger is <parent>/ledger.jsonl and its 60 USD cap counts everything charged
before. Each group runs look by look (0.4, 0.7, 1.0 of its cases, e2score.py cells); after every look the rows of the model are scored by e2score.py
and the group stops when its claim is decided. Step 2 (the other three strata, and so the whole-mix gate) runs only if step 1 is IMPROVEMENT. Opus runs
only if Sonnet's part of the frozen rule passed (otherwise no PR can follow and its sessions would be spent for nothing).
Before the first session it checks the frozen files, that frozen.json is the one in the freeze commit named by --freeze-commit, the build pin, that arm B's paragraph
is the frozen one (ARM_B_SHA256), that the cells of every look are those of looks.json, that the arm A pins still equal origin/main (a fresh start only: a resumed run keeps arm A from the pinned commit), and that <parent>/ledger.jsonl
already exists (a mistyped parent would otherwise start a fresh cap); run.py checks the frozen files again before every session.

Exit codes: 0 finished (read <parent>/scored-<suffix>-final.json), 3 INVALID (a session failed, was empty, or ran on another build or model than the pin, as METHOD.md
step 1 says), 4 the spend cap or a second run holding the lock. Both mean no verdict for that model; nothing is rerun automatically, and a rerun (another --suffix, or a
cap above 60 USD) is the owner's decision and needs --owner-authorised. 5 stopped by the usage limit, not void: the same command plus --continue goes on in the same state
folders, keeping every row and the ledger.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import e2score
import edits
import freeze
import run
import spend

MODELS = {"sonnet": (HERE / "experiment-sonnet.json", HERE / "sizing-final-sonnet-result.json"),
          "opus": (HERE / "experiment-opus.json", HERE / "sizing-final-opus-result.json")}
ARM_B_SHA256 = "3ce776e936edeb3793942b1459df3d75e88a58b35557dd14b1523c3ec6d23788"


def planned_max_usd():
    """The largest spend the plan allows, with B at twice A's cost per session, from the frozen sizing results."""
    total = 0.0
    for _, result in MODELS.values():
        total += max(s["usd_max_b_at_2x_a"] for s in json.loads(result.read_text(encoding="utf-8"))["scenarios"].values())
    return total


def results_of(parent, suffix, name):
    paths = sorted(parent.glob(f"scored-{suffix}-{name}-*-look*/results.jsonl"))
    return [json.loads(line) for p in paths for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def frozen_looks():
    return json.loads((HERE / "looks.json").read_text(encoding="utf-8"))


def looks_problems():
    """The looks (cells to run) that differ from looks.json, computed from the experiment files."""
    eff, frozen, problems = e2score.load_efficient(), frozen_looks(), []
    for name, (spec_path, _) in MODELS.items():
        spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
        for group in spec["groups"]:
            for look in range(1, len(spec["looks"]) + 1):
                now = json.loads(json.dumps(e2score.cells(eff, spec, group, look)))
                if frozen.get(name, {}).get(group, [])[look - 1:look] != [now]:
                    problems.append(f"{name} {group} look {look}: the cells differ from looks.json")
    return problems


def test_cases():
    return {c["id"]: c for c in (json.loads(p.read_text(encoding="utf-8")) for p in sorted((HERE / "cases" / "test").glob("*.json")))}


def one_model(parent, suffix, name, cap, extra):
    """Run one model's groups look by look. Returns (exit code, report)."""
    spec = json.loads(Path(MODELS[name][0]).read_text(encoding="utf-8"))
    jobs = spec["jobs"]
    eff = e2score.load_efficient()
    report = None
    for group in spec["groups"]:
        if group == "step2" and (report is None or report["step1"]["verdict"] != "IMPROVEMENT"):
            break
        for look in range(1, len(spec["looks"]) + 1):
            state = parent / f"scored-{suffix}-{name}-{group}-look{look}"
            cells = parent / f"scored-{suffix}-{name}-{group}-look{look}.cells.json"
            cells.write_text(json.dumps(frozen_looks()[name][group][look - 1]), encoding="utf-8")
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
            report["final_only_diagnostic"] = e2score.final_only_passes(results_of(parent, suffix, name), test_cases())
            (parent / f"scored-{suffix}-{name}-{group}-look{look}-analysis.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
            part = report[group]
            print(f"{name} {group} look {look}: verdict={part.get('verdict')} stop={part.get('stop')} status={report['status']} final_only={report['final_only_diagnostic']}", flush=True)
            if part.get("verdict") is not None:
                break
    return 0, report


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--state-parent", required=True, type=Path)
    p.add_argument("--freeze-commit", required=True, help="the commit whose frozen.json must equal the one in this checkout")
    p.add_argument("--suffix", default="final")
    p.add_argument("--cap-usd", type=float, default=spend.CAP_USD)
    p.add_argument("--owner-authorised", action="store_true", help="only the owner may authorise: another --suffix, or a cap above the 60 USD of the plan")
    p.add_argument("--continue", dest="continue_run", action="store_true", help="go on after exit 5, in the same state folders")
    p.add_argument("--limit-grace-seconds", type=float, default=300)
    p.add_argument("--backoff-seconds", type=float, default=60)
    options = p.parse_args(argv)
    parent = options.state_parent.expanduser().resolve()
    if not re.fullmatch(r"[0-9a-f]{40}", options.freeze_commit):
        sys.exit("--freeze-commit must be the full 40-hex hash of the freeze commit")
    if (options.suffix != "final" or options.cap_usd > spend.CAP_USD) and not options.owner_authorised:
        sys.exit("another suffix or a cap above the plan's is a rerun that only the owner may authorise: it needs --owner-authorised")
    problems = freeze.check()
    if problems:
        sys.exit("the frozen files changed: " + "; ".join(problems))
    problems = freeze.check_commit(options.freeze_commit)
    if problems:
        sys.exit("the freeze commit does not match: " + "; ".join(problems))
    if run.claude_version() != run.PIN:
        sys.exit(f"{run.CLAUDE} is not Claude Code {run.PIN}")
    try:
        arm_b = edits.b_paragraph()
    except edits.Placeholder as err:
        sys.exit(f"arm B is not written: {err}")
    if hashlib.sha256(arm_b.encode("utf-8")).hexdigest() != ARM_B_SHA256:
        sys.exit("arm B differs from the frozen text")
    problems = looks_problems()
    if problems:
        sys.exit("the looks differ from looks.json: " + "; ".join(problems))
    resuming = options.continue_run and any(parent.glob(f"scored-{options.suffix}-sonnet-step1-look1"))
    if not resuming:
        problems = run.check_pins(run.ARMS)
        if problems:
            sys.exit("the arm A pins differ from origin/main: " + "; ".join(problems))
    ledger = parent / "ledger.jsonl"
    if not ledger.exists():
        sys.exit(f"{ledger} does not exist: a mistyped state parent would start a fresh cap; name the folder that holds the ledger of the experiment")
    try:
        with spend.hold(ledger):
            left, need = options.cap_usd - spend.spent(ledger), planned_max_usd()
            if left < need and not resuming:
                print(f"STOP: {left:.2f} USD of the {options.cap_usd} USD cap is left, less than the {need:.2f} USD the run may need. "
                      "No verdict; raising the cap is the owner's decision.", flush=True)
                return 4
            extra = ["--limit-grace-seconds", str(options.limit_grace_seconds), "--backoff-seconds", str(options.backoff_seconds)] + (["--continue"] if options.continue_run else [])
            reports = {}
            for name in ("sonnet", "opus"):
                if name == "opus" and not e2score.passes(reports["sonnet"]):
                    print("opus: not run, Sonnet's part of the frozen rule did not pass", flush=True)
                    break
                code, reports[name] = one_model(parent, options.suffix, name, options.cap_usd, extra)
                if code:
                    what = {3: f"no verdict for {name}: a session was invalid or failed; nothing is rerun automatically, a rerun is the owner's decision",
                            5: f"stopped by the usage limit; once it has reset, go on with: python3 scored.py --state-parent {parent} --freeze-commit {options.freeze_commit} --suffix {options.suffix} --continue"
                            }.get(code, f"no verdict for {name}: the spend cap or a second run holding the lock stopped the run; raising the cap or rerunning is the owner's decision")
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
