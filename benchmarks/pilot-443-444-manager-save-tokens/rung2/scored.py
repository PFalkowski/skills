#!/usr/bin/env python3
"""The whole scored run, unattended, under the ledger lock: Sonnet look by look, then the Opus subsample.

  python3 scored.py --state-parent ~/.agent-state/skills/benchmark-skill/pilot-443-444-rung2 --suffix final

State folders are <parent>/<suffix>-sonnet-look1 to 3 and <parent>/<suffix>-opus-look1; the ledger is <parent>/ledger.jsonl.
After every Sonnet look it writes <suffix>-sonnet-rows.jsonl and <suffix>-sonnet-look<N>-analysis.json and stops when
`efficient_pinned.py analyze` says so ("all claims decided" or "critical case"). Opus runs after Sonnet unless Sonnet was
INVALID or hit the cap. A rerun after INVALID or a cap stop uses a new suffix; the ledger and its cap are shared.

An API overload or server error is handled like it with a 60, 120 second backoff, and a cell that ends so a third time is INVALID.
A refusal by the account's usage limit is not INVALID: the refused session gets no row and runs again from scratch (see run.py),
after the reset the refusal reported plus 5 minutes. When the reset is more than 6 hours away or unknown, the run stops with exit 5;
the same command plus --continue goes on in the same state folders, keeping every row and the ledger.

Exit codes: 0 finished (read the two analysis files for the verdicts), 3 INVALID (a session failed, was empty, or ran on another
build or model than the pin; the run stops at the first one), 4 the spend cap or a second run holding the lock, 5 stopped by
the usage limit, not void (rerun the same command with --continue).
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import freeze
import make_spec
import run
import spend

PLANNED_MAX_USD = {"sonnet": 45.5, "opus": 11.8}
MODELS = {"sonnet": ("claude-sonnet-5-5", HERE / "experiment-sonnet.json", 6), "opus": ("claude-opus-5-5", HERE / "experiment-opus.json", 4)}


def analyze(spec, rows):
    done = subprocess.run([sys.executable, str(HERE / "efficient_pinned.py"), "analyze", str(spec), str(rows)], capture_output=True, text=True)
    return done.returncode, json.loads(done.stdout)


def one_model(parent, suffix, name, cap, extra):
    model, spec, jobs = MODELS[name]
    looks = json.loads(subprocess.run([sys.executable, str(HERE / "efficient_pinned.py"), "schedule", str(spec)], capture_output=True, text=True,
                                      check=True).stdout)["looks"]
    folders = []
    for look in range(1, len(looks) + 1):
        state = parent / f"{suffix}-{name}-look{look}"
        code = run.main(["--state", str(state), "--model", model, "--schedule", str(spec), "--look", str(look), "--jobs", str(jobs), "--cap-usd", str(cap), *extra])
        if code:
            return code
        folders.append(state)
        rows = parent / f"{suffix}-{name}-rows.jsonl"
        make_spec.main(["rows", "--results", *[str(f / "results.jsonl") for f in folders], "--out", str(rows)])
        _, report = analyze(spec, rows)
        (parent / f"{suffix}-{name}-look{look}-analysis.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
        print(f"{name} look {look}: stop={report.get('stop')} claims={ {c: v['verdict'] for c, v in report.get('claims', {}).items()} }", flush=True)
        if report.get("stop") in ("all claims decided", "critical case", "invalid") or look == len(looks):
            break
    return 0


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
    ledger = parent / "ledger.jsonl"
    try:
        with spend.hold(ledger):
            left = options.cap_usd - spend.spent(ledger)
            need = sum(PLANNED_MAX_USD.values())
            resuming = options.continue_run and (parent / f"{options.suffix}-sonnet-look1" / "results.jsonl").exists()
            if left < need and not resuming:
                print(f"STOP: {left:.2f} USD of the {options.cap_usd} USD cap is left, less than the {need:.2f} USD the run may need", flush=True)
                return 4
            extra = ["--limit-grace-seconds", str(options.limit_grace_seconds), "--backoff-seconds", str(options.backoff_seconds)] + (["--continue"] if options.continue_run else [])
            for name in ("sonnet", "opus"):
                code = one_model(parent, options.suffix, name, options.cap_usd, extra)
                if code:
                    what = {3: "INVALID, repeat the whole run with a new suffix", 5: "stopped by the usage limit; once it has reset, go on with: "
                            f"python3 scored.py --state-parent {parent} --suffix {options.suffix} --continue"}.get(code, "spend cap or lock")
                    print(f"{name}: exit {code} ({what})", flush=True)
                    return code
            print(f"done: {spend.spent(ledger):.2f} USD of {options.cap_usd} charged", flush=True)
            return 0
    except spend.Stop as stop:
        print(stop.message, flush=True)
        return stop.code


if __name__ == "__main__":
    sys.exit(main())
