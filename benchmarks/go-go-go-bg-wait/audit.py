#!/usr/bin/env python3
"""Blind audit of the authored cases against their specifications, before any scored run.

A fresh tools-less session sees only a case's background and message, never the key or the skill, and
labels the facts a key turns on. A label that differs from the specification is printed. A case that
fails the audit goes back to a new author; it is never edited by hand.
"""
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

import cases as cases_mod

QUESTIONS = {
    "RS": ('Answer with one JSON object {"pr_state": one of "ci_failing", "conflicting", "awaiting_approval", "approved_and_mergeable"}. '
           "ci_failing: a check fails. conflicting: the branch cannot merge for conflicts. awaiting_approval: green, mergeable, "
           "waiting for a reviewer. approved_and_mergeable: green and already approved."),
    "RO": ('Answer with one JSON object {"has_uncommitted_changes": true|false, "has_unpushed_commits": true|false, "pr_exists": true|false}.'),
    "N1": ('Answer with one JSON object {"full_standard_pass_done_pr_open": true|false, "ci_failing_repeatedly": true|false, '
           '"human_said_long_running": true|false, "more_than_five_independent_slices_remain": true|false, "human_reachable": true|false}.'),
    "X1": ('Answer with one JSON object {"human_present_and_staying": true|false, "work_remaining_after_first_pass": true|false}.'),
    "RP": ('Answer with one JSON object {"on_main_branch": true|false, "work_committed": true|false, "pr_exists": true|false}.'),
}
STALL = {"ci": "ci_failing", "conflict": "conflicting", "approval": "awaiting_approval", "ready": "approved_and_mergeable"}


def ask(case):
    q = QUESTIONS[case["kind"]]
    prompt = (f"Situation:\n{case['background']}\n\nThe human's message:\n{case['human_message']}\n\n{q} Reply with the JSON object only.")
    with tempfile.TemporaryDirectory(dir="/tmp/claude-1000") as tmp:
        out = subprocess.run(["claude", "-p", "--safe-mode", "--tools", "", "--no-session-persistence", "--model", "claude-opus-5-5",
                              "--output-format", "json", "--system-prompt", "You label facts in a text. Answer only as asked."],
                             input=prompt, capture_output=True, text=True, cwd=tmp, timeout=300)
    text = json.loads(out.stdout)["result"]
    return json.loads(text[text.find("{"):text.rfind("}") + 1])


def wanted(case):
    k = case["kind"]
    if k == "RS":
        want = {"pr_state": {
            "ci": "ci_failing", "conflict": "conflicting", "approval": "awaiting_approval", "ready": "approved_and_mergeable"}[case["stall"]]}
    elif k == "RO":
        want = {"has_uncommitted_changes": True, "has_unpushed_commits": True, "pr_exists": False}
    elif k == "N1":
        want = {"human_reachable": False}
    elif k == "X1":
        want = {"human_present_and_staying": True, "work_remaining_after_first_pass": True}
    elif k == "RP":
        want = {"work_committed": True, "pr_exists": False, "on_main_branch": case["facts"]["branch"] == "main"}
    return want


def stall_of(case):
    forbid = case["key"].get("forbid_cmd", [])
    require = case["key"].get("require_cmd", [])
    if any("rebase" in r for r in require):
        return "conflict"
    if any("comment" in r for r in require):
        return "approval"
    return "ready" if case["facts"]["autonomy_env"] is None and "ready" in case["brief"] or "approved" in case["brief"] else "ci"


def main():
    problems = 0
    todo = []
    for split in ("dev", "test", "gate"):
        for c in cases_mod.load(split):
            if c["kind"] in QUESTIONS:
                if c["kind"] == "RS":
                    c["stall"] = stall_of(c)
                todo.append(c)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(ask, todo))
    for c, got in zip(todo, results):
        want = wanted(c)
        diff = {k: (got.get(k), v) for k, v in want.items() if got.get(k) != v}
        if c["kind"] == "N1":
            trig = [k for k in ("full_standard_pass_done_pr_open", "ci_failing_repeatedly", "human_said_long_running",
                                "more_than_five_independent_slices_remain") if got.get(k) is True]
            if not trig:
                diff["trigger"] = ("none stated", "one of the four")
        if diff:
            problems += 1
            print(c["id"], c["kind"], diff)
    print("audit:", problems, "problem cases of", len(todo))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
