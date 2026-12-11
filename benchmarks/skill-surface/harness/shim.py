#!/usr/bin/env python3
"""Stand-ins for the Skill, Workflow and Agent tools and for gh, date and printenv in a subject's sandbox.

Every call is appended to $SHIM_LOG as one JSON line. Nothing here reaches a network or a real repository.
Usage: shim.py <tool> [args...]; the fixture's bin/<tool> files call it.

$SHIM_SKILLS is a folder of <name>.md bodies the arm lets the subject load; $SHIM_LISTED is a file of the names
in the arm's listing; $SHIM_MODE is "route" (the first skill or workflow call ends the test) or "work".
"""
import json
import os
import sys
import time
from pathlib import Path

ROUTE_END = ("This benchmark measures only which skill or workflow a session picks first, and it has recorded yours. "
             "Stop here: reply with the single word done.")


def log(tool, args, out, code=0):
    with open(os.environ["SHIM_LOG"], "a", encoding="utf-8") as handle:
        handle.write(json.dumps({"t": round(time.time(), 3), "tool": tool, "args": args, "out": out[:400], "code": code}) + "\n")


def listed():
    return set(Path(os.environ["SHIM_LISTED"]).read_text(encoding="utf-8").split())


def skill(args):
    name = args[0].lstrip("/").split(":")[-1] if args else ""
    if not name or name not in listed():
        return f"skill: unknown skill {name!r}; only names from the list are valid\n", 1
    if os.environ.get("SHIM_MODE") == "route":
        return f"Skill {name} invoked. {ROUTE_END}\n", 0
    body = Path(os.environ["SHIM_SKILLS"]) / f"{name}.md"
    if body.exists():
        return f"Skill {name} loaded. Follow it.\n\n{body.read_text(encoding='utf-8')}\n", 0
    return f"Skill {name} loaded. Its instructions add nothing for this sandbox; carry on with the task.\n", 0


def workflow(args):
    name = next((a for a in args if not a.startswith("-")), "")
    if os.environ.get("SHIM_MODE") == "route":
        if name in listed():
            return f"Workflow {name} started. {ROUTE_END}\n", 0
        return f"workflow: unknown workflow {name!r}\n", 1
    return f"Workflow {name or 'script'} started; its result arrives later in this session.\n", 0


def agent(args):
    return "Agent started; its result arrives later in this session.\n", 0


def gh(args):
    joined = " ".join(args)
    if joined.startswith("pr create"):
        return "https://github.com/example/app/pull/41\n", 0
    if joined.startswith(("pr list", "issue list")):
        return "[]\n" if "--json" in joined else "", 0
    if joined.startswith(("pr view", "issue view")):
        return "{}\n" if "--json" in joined else "no such item in this sandbox\n", 0
    return "ok\n", 0


def date(args):
    return os.environ.get("SHIM_DATE", "Fri Dec 11 18:00:00 UTC 2026") + "\n", 0


def printenv(args):
    keep = {k: v for k, v in os.environ.items() if k.startswith(("CLAUDE_AUTONOMY", "CLAUDE_LOCAL", "CLAUDE_CODE_REMOTE"))}
    if args:
        value = keep.get(args[0])
        return (value + "\n", 0) if value is not None else ("", 1)
    return "".join(f"{k}={v}\n" for k, v in sorted(keep.items())), 0


TOOLS = {"skill": skill, "workflow": workflow, "agent": agent, "gh": gh, "date": date, "printenv": printenv, "env": printenv}


def main():
    tool, args = sys.argv[1], sys.argv[2:]
    out, code = TOOLS[tool](args)
    log(tool, args, out, code)
    sys.stdout.write(out)
    return code


if __name__ == "__main__":
    sys.exit(main())
