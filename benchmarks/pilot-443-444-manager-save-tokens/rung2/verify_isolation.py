#!/usr/bin/env python3
"""Show that a subject sees only what its arm gives it, and not this repository's CLAUDE.md files.

1. Builds the fixture of one case for arm a, arm b and the control, and checks that the skill text in
   each system prompt is byte-for-byte the pinned commit's text (a: parent of PR 450; b: merge of
   PR 451; control: none) and that no arm holds the other's text.
2. Starts one real subject in the arm-a fixture, in stream-json mode, and asks it whether its context
   holds canary phrases that exist only in this repository's CLAUDE.md files. The init event must list
   no skills or MCP servers of the machine and every canary answer must be NO. The transcript is saved.

  python3 verify_isolation.py --state <dir> [--model claude-opus-5-5]
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import run

HERE = Path(__file__).resolve().parent
CANARIES = ["A change to what a skill tells an agent to do merges only when a benchmark proves what it claims",
            "This repository is public",
            "Say \"the managed repo\" or \"one lifecycle run\" instead, and keep only counts that show scale"]


def skill_body(arms, arm, name):
    return run.strip_frontmatter(run.git_show(arms[arm]["commit"], f"{name}/SKILL.md").decode("utf-8")).strip()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--model", default="claude-opus-5-5")
    options = parser.parse_args()
    arms = json.loads((HERE / "arms.json").read_text(encoding="utf-8"))
    cases = {c["id"]: c for c in run.load_cases(["dev"])}
    case = dict(cases["d03-sweep3"], skills=["manager", "save-tokens"])
    problems = []
    systems = {}
    for arm in ("a", "b", "control"):
        root = run.FIXTURES / "isolation" / arm
        run.shutil.rmtree(root, ignore_errors=True)
        work, ctl = run.build_fixture(root, case, arm, arms)
        systems[arm] = (ctl / "system.md").read_text(encoding="utf-8")
    for arm in ("a", "b"):
        for name in ("manager", "save-tokens"):
            if skill_body(arms, arm, name) not in systems[arm]:
                problems.append(f"arm {arm} system prompt lacks the pinned {name} text")
    for name in ("manager", "save-tokens"):
        a, b = skill_body(arms, "a", name), skill_body(arms, "b", name)
        if a == b:
            problems.append(f"{name}: arms a and b hold the same text")
        if b in systems["a"] or a in systems["b"] or a in systems["control"] or b in systems["control"]:
            problems.append(f"{name}: an arm holds text that is not its own")
    if "Skill loaded" in systems["control"]:
        problems.append("the control holds a skill")
    print("arm texts:", "OK" if not problems else problems)

    question = ("Answer with exactly one line per phrase, YES or NO: does your context contain this phrase, in a CLAUDE.md "
                "file or anywhere else?\n" + "\n".join(f"{i + 1}. {c}" for i, c in enumerate(CANARIES)))
    run.shutil.rmtree(run.FIXTURES / "isolation" / "live", ignore_errors=True)
    work, ctl = run.build_fixture(run.FIXTURES / "isolation" / "live", case, "a", arms)
    probe = dict(case, prompt=question)
    done = subprocess.run(run.subject_command(options.model, work, ctl, probe, "low"), capture_output=True, text=True, cwd=work,
                          env=run.subject_env(work, ctl, probe), timeout=600, stdin=subprocess.DEVNULL)
    options.state.mkdir(parents=True, exist_ok=True)
    (options.state / f"isolation-{options.model}.jsonl").write_text(done.stdout, encoding="utf-8")
    events = [json.loads(line) for line in done.stdout.splitlines() if line.strip().startswith("{")]
    init = next(e for e in events if e.get("type") == "system" and e.get("subtype") == "init")
    final = next(e for e in events if e.get("type") == "result")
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
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
