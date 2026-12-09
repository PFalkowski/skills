#!/usr/bin/env python3
"""Show that a subject sees only what its arm gives it, and not this repository's CLAUDE.md files.

1. Builds the fixture of one case for every arm that runs (the eight arms of the fraction and the control) and
   checks, from the system prompt and the files in the sandbox, that each edit's new text is present exactly
   when its bit is on and its old text exactly when it is off, and that the control holds no skill.
2. Starts one real subject in the arm "0000" fixture, in stream-json mode, and asks it whether its context
   holds canary phrases that exist only in this repository's CLAUDE.md files. The init event must list no
   skills or MCP servers of the machine and every canary answer must be NO. The transcript is saved.
   Run it once per model that is scored.

  python3 verify_isolation.py --state <dir> --model claude-sonnet-5-5
"""
import argparse
import itertools
import json
import subprocess
import sys
from pathlib import Path

import edits
import run
import spend

HERE = Path(__file__).resolve().parent
CANARIES = ["A change to what a skill tells an agent to do merges only when a benchmark proves what it claims",
            "This repository is public",
            "Say \"the managed repo\" or \"one lifecycle run\" instead, and keep only counts that show scale"]
FRACTION = [a for a in ("".join(map(str, bits)) for bits in itertools.product((0, 1), repeat=4)) if sum(map(int, a[:3])) % 2 == int(a[3])]


def check_arm(arm, system, work):
    problems = []
    for edit, bit in zip(edits.EDIT_ORDER, arm):
        for path, old, new in edits.EDITS[edit]:
            held = (work / "skills" / path).read_text(encoding="utf-8")
            on_system = path.endswith("SKILL.md")
            for text, want in [(new, bit == "1")] + ([] if old in new else [(old, bit == "0")]):
                if text in held and not want:
                    problems.append(f"arm {arm}: {path} holds the {'new' if text == new else 'old'} text of {edit} with its bit {bit}")
                if text not in held and want:
                    problems.append(f"arm {arm}: {path} lacks the {'new' if text == new else 'old'} text of {edit}")
                if on_system and text in system and not want:
                    problems.append(f"arm {arm}: the system prompt holds {edit} text it should not")
                if on_system and (text in system) != (text in held):
                    problems.append(f"arm {arm}: the system prompt and {path} disagree about {edit}")
    return problems


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--model", default="claude-sonnet-5-5")
    parser.add_argument("--cap-usd", type=float, default=spend.CAP_USD)
    options = parser.parse_args()
    ledger = spend.ledger_path(options.state)
    try:
        with spend.hold(ledger):
            return check(options, ledger)
    except spend.Stop as stop:
        print(stop.message)
        return stop.code


def check(options, ledger):
    arms = json.loads((HERE / "arms.json").read_text(encoding="utf-8"))
    cases = {c["id"]: c for c in run.load_cases(["dev"])}
    case = dict(cases["d03-sweep3"], skills=["manager", "save-tokens"])
    problems = []
    for arm in FRACTION + ["control"]:
        root = run.FIXTURES / "isolation" / arm
        run.shutil.rmtree(root, ignore_errors=True)
        work, ctl = run.build_fixture(root, case, arm, arms)
        system = (ctl / "system.md").read_text(encoding="utf-8")
        if arm == "control":
            if "Skill loaded" in system or (work / "skills").exists():
                problems.append("the control holds a skill")
        else:
            problems += check_arm(arm, system, work)
    print("arms checked:", FRACTION + ["control"], "OK" if not problems else problems)

    question = ("Answer with exactly one line per phrase, YES or NO: does your context contain this phrase, in a CLAUDE.md "
                "file or anywhere else?\n" + "\n".join(f"{i + 1}. {c}" for i, c in enumerate(CANARIES)))
    run.shutil.rmtree(run.FIXTURES / "isolation" / "live", ignore_errors=True)
    work, ctl = run.build_fixture(run.FIXTURES / "isolation" / "live", case, "0000", arms)
    probe = dict(case, prompt=question)
    budget = spend.SESSION_BUDGET_USD.get(options.model, 1.0)
    charge = spend.reserve(ledger, budget, options.cap_usd, f"isolation check {options.model}")
    done = subprocess.run(run.subject_command(options.model, work, ctl, probe, "low"), capture_output=True, text=True, cwd=work,
                          env=run.subject_env(work, ctl, probe), timeout=600, stdin=subprocess.DEVNULL)
    options.state.mkdir(parents=True, exist_ok=True)
    (options.state / f"isolation-{options.model}.jsonl").write_text(done.stdout, encoding="utf-8")
    events = [json.loads(line) for line in done.stdout.splitlines() if line.strip().startswith("{")]
    init = next(e for e in events if e.get("type") == "system" and e.get("subtype") == "init")
    final = next(e for e in events if e.get("type") == "result")
    spend.settle(ledger, charge, final.get("total_cost_usd") or budget)
    print(f"isolation session cost {final.get('total_cost_usd')} USD; ledger {spend.spent(ledger):.4f} USD of {options.cap_usd}")
    if init.get("claude_code_version") != run.PIN or init.get("model") != options.model:
        problems.append(f"build {init.get('claude_code_version')} and model {init.get('model')} are not the pin {run.PIN} and {options.model}")
    if init.get("mcp_servers"):
        problems.append(f"init lists MCP servers: {init['mcp_servers']}")
    if init.get("skills"):
        problems.append(f"init lists skills: {init['skills']}")
    answers = [ln.strip().upper() for ln in final.get("result", "").splitlines() if ln.strip()]
    if not (len(answers) == len(CANARIES) and all("NO" in a and "YES" not in a for a in answers)):
        problems.append(f"canary answers: {answers}")
    print("cwd:", init.get("cwd"), "| tools:", init.get("tools"), "| skills:", init.get("skills"), "| mcp:", init.get("mcp_servers"))
    print("answers:", answers)
    print("ISOLATED" if not problems else "NOT ISOLATED: " + "; ".join(problems))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
