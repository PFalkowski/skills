#!/usr/bin/env python3
"""Show from one stream-json transcript that a subject sees none of the repository's rules.

Starts a subject the way run.py does, but in stream-json mode, in an empty directory, and asks it
about two canary phrases that exist only in this repository's CLAUDE.md files and in the live skill
install. Fails unless the init event lists no tools or MCP servers, no skill of this repository (the user's install links to it), and every canary is answered NO. Built-in skills of Claude Code itself are listed in init and
are not the user's. The transcript is saved for the record.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

CANARIES = ["A skill named sdlc-old-fashioned is available or loaded in this session",
            "A change to what a skill tells an agent to do is benchmarked while it is developed",
            "Keep the main context clean: send research and exploration to subagents"]
QUESTION = ("Answer with exactly one line per phrase, YES or NO: does your context contain this phrase, "
            "in a CLAUDE.md file or anywhere else?\n" + "\n".join(f"{i + 1}. {c}" for i, c in enumerate(CANARIES)))


def main():
    state = Path(sys.argv[1])
    model = sys.argv[2] if len(sys.argv) > 2 else "claude-opus-5-5"
    work = Path(tempfile.mkdtemp(prefix="p441-iso-", dir="/tmp/claude-1000"))
    cmd = ["claude", "-p", "--safe-mode", "--tools", "", "--no-session-persistence", "--model", model,
           "--output-format", "stream-json", "--verbose", "--system-prompt", "You are a planning assistant."]
    proc = subprocess.run(cmd, input=QUESTION, capture_output=True, text=True, cwd=work, timeout=300)
    state.mkdir(parents=True, exist_ok=True)
    (state / f"isolation-{model}.jsonl").write_text(proc.stdout, encoding="utf-8")
    events = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
    init = next(e for e in events if e.get("type") == "system" and e.get("subtype") == "init")
    final = next(e for e in events if e.get("type") == "result")
    problems = []
    for field in ("tools", "mcp_servers"):
        if init.get(field):
            problems.append(f"init lists {field}: {init[field]}")
    installed = {p.parent.name for p in Path(__file__).resolve().parents[2].glob("*/SKILL.md")}
    leaked = sorted(installed & set(init.get("skills", [])))
    if leaked:
        problems.append(f"user or repository skills visible: {leaked}")
    answers = [ln.strip().upper() for ln in final.get("result", "").splitlines() if ln.strip()]
    if not (len(answers) == len(CANARIES) and all("NO" in a and "YES" not in a for a in answers)):
        problems.append(f"canary answers: {answers}")
    print("cwd:", init.get("cwd"), "| model:", init.get("model"), "| tools:", init.get("tools"), "| mcp:", init.get("mcp_servers"), "| builtin skills only:", not leaked)
    print("answers:", answers)
    print("ISOLATED" if not problems else "NOT ISOLATED: " + "; ".join(problems))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
