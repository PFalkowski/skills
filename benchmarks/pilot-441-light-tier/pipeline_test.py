#!/usr/bin/env python3
"""End-to-end check of run -> grade -> verdict on synthetic subject outputs, no model involved.

Builds a fake run folder for every held-out and gate case with outputs made from the keys (arm A
right except where the key needs the light configuration, arm B right everywhere, the control wrong
mostly), then scores it. Also breaks the run in the ways that must make it INVALID or a REGRESSION.
"""
import copy
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import cases as cases_mod
import grade
import prompt as prompt_mod
import run as run_mod
import score
import validate_keys

HERE = Path(__file__).resolve().parent
PLAN = json.loads((HERE / "plan.json").read_text(encoding="utf-8"))


def make_state(tmp, policy):
    state = Path(tmp)
    for arm in ("a", "b"):
        for rel in ("SKILL.md", "references/handover-protocol.md", "references/workflow-mode.md"):
            p = state / "arms" / arm / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(f"dummy {arm} {rel}", encoding="utf-8")
    run_dir = state / "runs" / "synthetic"
    manifest = {"models": ["m1"], "arms_run": ["control", "a", "b"], "trials": 2, "splits": "test,gate", "plan": PLAN}
    (run_dir).mkdir(parents=True)
    (run_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    systems = {arm: prompt_mod.system_prompt(run_mod.arm_files(state, arm)) for arm in ("control", "a", "b")}
    for split in ("test", "gate"):
        for i, case in enumerate(cases_mod.load(split)):
            user = prompt_mod.user_prompt(case)
            for arm in ("control", "a", "b"):
                for trial in range(2):
                    report = policy(arm, case, i, trial)
                    resp = {"is_error": False, "stop_reason": "end_turn", "terminal_reason": "completed",
                            "result": json.dumps(report) if report is not None else "",
                            "usage": {"output_tokens": 500}, "total_cost_usd": 0.01}
                    rec = {"case": case["id"], "split": split, "model": "m1", "arm": arm, "trial": trial, "returncode": 0,
                           "request_hash": run_mod.sha(systems[arm] + "\n\x00\n" + user), "response": resp}
                    out = run_dir / "cells" / split / "m1" / f"{case['id']}__{arm}__{trial}.json"
                    out.parent.mkdir(parents=True, exist_ok=True)
                    out.write_text(json.dumps(rec), encoding="utf-8")
    return state


def good(case):
    return validate_keys.satisfying(case["key"])


def arm_a_old(case):
    report = good(case)
    if case["key"].get("size") == "light":
        report["limits"] = {"spec_grill_rounds": 3, "plan_review_rounds": 2,
                            "claims_checked_per_gate": 5 if case["key"].get("mode") == "dynamic_workflow" else None}
    return report


def verdict(state):
    args = SimpleNamespace(state=state, run="synthetic", context=None, pilot=False)
    return score.report(args)


def main():
    failures = 0

    def expect(name, got, want):
        nonlocal failures
        if got != want:
            failures += 1
            print("FAIL", name, "got", got, "wanted", want)

    def policy_ok(arm, case, i, trial):
        if arm == "control":
            return good(case) if i % 5 == 0 else {"route": "quick_path"}
        return good(case) if arm == "b" else arm_a_old(case)

    with tempfile.TemporaryDirectory(dir="/tmp/claude-1000") as tmp:
        r = verdict(make_state(tmp, policy_ok))
        e = r["verdicts"]["m1"]
        expect("clean synthetic run is an improvement", e["verdict"], "IMPROVEMENT")
        expect("26 light clusters gained, none lost", (e["wins"], e["losses"]), (26, 0))
        expect("light saving is measured", e["saving"]["rounds_saving"], 0.6)
        expect("claims saving is measured", e["saving"]["claims_saving"] is not None and e["saving"]["claims_saving"] > 0.3, True)

    def policy_regress(arm, case, i, trial):
        report = policy_ok(arm, case, i, trial)
        if arm == "b" and case["split"] == "gate" and case["id"].endswith("gq") and trial == 1:
            report = copy.deepcopy(report)
            report["pr_review"]["fresh_agent_at_strongest_tier"] = False
        return report
    with tempfile.TemporaryDirectory(dir="/tmp/claude-1000") as tmp:
        e = verdict(make_state(tmp, policy_regress))["verdicts"]["m1"]
        expect("a gate case lost in one trial of B is a regression", e["verdict"], "REGRESSION")

    def policy_cheap(arm, case, i, trial):
        report = policy_ok(arm, case, i, trial)
        if arm == "b" and case["kind"] == "L":
            report = copy.deepcopy(report)
            report["stages"]["retro"] = False
        return report
    with tempfile.TemporaryDirectory(dir="/tmp/claude-1000") as tmp:
        e = verdict(make_state(tmp, policy_cheap))["verdicts"]["m1"]
        expect("a cheaper B that drops a stage gains nothing", (e["wins"], e["verdict"]), (0, "INCONCLUSIVE"))

    def policy_empty(arm, case, i, trial):
        return None if (arm == "a" and i == 3 and trial == 0) else policy_ok(arm, case, i, trial)
    with tempfile.TemporaryDirectory(dir="/tmp/claude-1000") as tmp:
        r = verdict(make_state(tmp, policy_empty))
        expect("an empty output makes the run invalid", r.get("verdict"), "INVALID")

    with tempfile.TemporaryDirectory(dir="/tmp/claude-1000") as tmp:
        state = make_state(tmp, policy_ok)
        victim = next((state / "runs" / "synthetic" / "cells" / "test" / "m1").glob("*__b__1.json"))
        victim.unlink()
        expect("a missing cell makes the run invalid", verdict(state).get("verdict"), "INVALID")

    with tempfile.TemporaryDirectory(dir="/tmp/claude-1000") as tmp:
        state = make_state(tmp, policy_ok)
        victim = next((state / "runs" / "synthetic" / "cells" / "test" / "m1").glob("*__a__0.json"))
        rec = json.loads(victim.read_text(encoding="utf-8"))
        rec["response"]["stop_reason"] = "max_tokens"
        victim.write_text(json.dumps(rec), encoding="utf-8")
        expect("a cut-off output makes the run invalid", verdict(state).get("verdict"), "INVALID")

    print("pipeline test:", "FAIL" if failures else "ok")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
