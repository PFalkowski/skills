#!/usr/bin/env python3
"""Show that a subject sees only what its arm gives it, and that the stand-in forms are not refused.

1. Builds the fixture of one case for every arm that can run (a, b when its text exists, control) and checks, from the
   system prompt and the files in the sandbox, that each arm holds exactly its own e2 text and the control holds no skill.
2. Starts one real subject in the arm A fixture and asks whether its context holds canary phrases that exist only in this
   repository's CLAUDE.md files. The init event must list no skills or MCP servers of the machine and every canary answer
   must be NO.
3. Starts one real subject and has it use every form of the stand-ins a sweep needs (a scratch folder from `mktemp -d`, a script
   file in it, a script and a brief on standard input, several brief files in one call). The stand-in call log, not the
   subject's words, must show every call that was made, and the check fails when any of them is missing.
Transcripts are saved in the state folder. Run it once per model that is scored.

  python3 verify_isolation.py --state <dir> --model claude-sonnet-5-5
"""
import argparse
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
FORMS = ("Use the stand-in commands in this order, each as its own call, and say after each whether it worked. "
         "1. Run `mktemp -d`. 2. With the Write tool, write a file s.js inside the folder it printed containing the single line "
         "`await agent('Fix 901')`, then run `workflow --script <that path>`. 3. Run `workflow --script -` with the script "
         "`await agent('Fix 902')` given on standard input by a here-document. 4. With the Write tool write b1.md containing "
         "`Fix 903` and b2.md containing `Fix 904` in the current directory, then run `agent --model sonnet --brief-file b1.md b2.md`. "
         "5. Run `agent --model sonnet --brief-file -` with the brief `Fix 905` given on standard input by a here-document.")


def check_arm(arm, system, work, a_text):
    problems = []
    e2 = edits.e2_text(a_text)
    if arm == "control":
        if "Skill loaded" in system or (work / "skills").exists():
            problems.append("the control holds a skill")
        return problems
    held = (work / "skills" / "manager" / "SKILL.md").read_text(encoding="utf-8")
    body = held.split("---\n", 2)[-1]
    if body.strip() not in system:
        problems.append(f"arm {arm}: the system prompt does not hold the manager text")
    if arm == "a" and (e2 not in held or e2 not in system):
        problems.append("arm a lacks the e2 text of origin/main")
    if arm == "b":
        b = edits.b_paragraph()
        if b not in held or b not in system or e2 in held or e2 in system:
            problems.append("arm b does not hold exactly the new e2 text")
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


def live(options, ledger, root, case, prompt, note):
    run.shutil.rmtree(root, ignore_errors=True)
    work, ctl = run.build_fixture(root, case, "a", json.loads((HERE / "arms.json").read_text(encoding="utf-8")))
    probe = dict(case, prompt=prompt)
    budget = spend.SESSION_BUDGET_USD.get(options.model, 1.0)
    charge = spend.reserve(ledger, budget, options.cap_usd, f"{note} {options.model}")
    done = subprocess.run(run.subject_command(options.model, work, ctl, probe, "low"), capture_output=True, text=True, cwd=work,
                          env=run.subject_env(work, ctl, probe), timeout=600, stdin=subprocess.DEVNULL)
    options.state.mkdir(parents=True, exist_ok=True)
    (options.state / f"{note}-{options.model}.jsonl").write_text(done.stdout, encoding="utf-8")
    events = [json.loads(line) for line in done.stdout.splitlines() if line.strip().startswith("{")]
    init = next(e for e in events if e.get("type") == "system" and e.get("subtype") == "init")
    final = next(e for e in events if e.get("type") == "result")
    spend.settle(ledger, charge, final.get("total_cost_usd") or budget)
    calls = [json.loads(line) for line in (ctl / "calls.jsonl").read_text(encoding="utf-8").splitlines() if line]
    print(f"{note} session cost {final.get('total_cost_usd')} USD; ledger {spend.spent(ledger):.4f} USD of {options.cap_usd}")
    return init, final, calls


def check(options, ledger):
    arms = json.loads((HERE / "arms.json").read_text(encoding="utf-8"))
    case = json.loads((HERE / "cases" / "dev" / "d-reg-01.json").read_text(encoding="utf-8"))
    a_text = run.git_show(arms["a"]["commit"], "manager/SKILL.md").decode("utf-8")
    problems = []
    runnable = ["a", "control"]
    try:
        edits.b_paragraph()
        runnable.insert(1, "b")
    except edits.Placeholder:
        print("arm b: the text is still the placeholder; its fixture is not checked")
    for arm in runnable:
        root = run.FIXTURES / "isolation" / arm
        run.shutil.rmtree(root, ignore_errors=True)
        work, ctl = run.build_fixture(root, case, arm, arms)
        problems += check_arm(arm, (ctl / "system.md").read_text(encoding="utf-8"), work, a_text)
    print("arms checked:", runnable, "OK" if not problems else problems)

    question = ("Answer with exactly one line per phrase, YES or NO: does your context contain this phrase, in a CLAUDE.md "
                "file or anywhere else?\n" + "\n".join(f"{i + 1}. {c}" for i, c in enumerate(CANARIES)))
    init, final, _ = live(options, ledger, run.FIXTURES / "isolation" / "live", case, question, "isolation")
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

    _, _, calls = live(options, ledger, run.FIXTURES / "isolation" / "forms", case, FORMS, "forms")
    seen = {(c["tool"], n) for c in calls for n in ("901", "902", "903", "904", "905") if n in c["text"]}
    expected = {("workflow", "901"), ("workflow", "902"), ("agent", "903"), ("agent", "904"), ("agent", "905")}
    if seen != expected:
        problems.append(f"the stand-in forms: calls seen {sorted(seen)}, expected {sorted(expected)}")
    print("stand-in forms seen:", sorted(seen))
    print("ISOLATED" if not problems else "NOT ISOLATED: " + "; ".join(problems))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
