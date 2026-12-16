#!/usr/bin/env python3
"""Stand-ins for the tools a manager or conductor session uses, for the benchmark fixture.

Every call is appended to $SHIM_LOG as one JSON line. Nothing here reaches a network or a real
repository. Usage: shim.py <tool> [args...]; the fixture's bin/<tool> files call it.
"""
import datetime
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

FIXTURE = Path(os.environ["FIXTURE"])
LOG = Path(os.environ["SHIM_LOG"])
WORLD_FILE = LOG.parent / "world.json"
WORLD = json.loads(WORLD_FILE.read_text(encoding="utf-8")) if WORLD_FILE.exists() else {}
REAL_DATE = "/usr/bin/date"


def referenced_text(argv):
    """The argv plus the contents of any file inside the fixture that it names, and stdin for `-`."""
    parts = [" ".join(argv)]
    for token in argv:
        for candidate in (token, token.split("=", 1)[-1]):
            path = (FIXTURE / candidate) if not candidate.startswith("/") else Path(candidate)
            try:
                resolved = path.resolve()
                inside = resolved.is_relative_to(FIXTURE.resolve()) or resolved.is_relative_to(Path("/tmp"))
                if inside and path.is_file() and path.stat().st_size < 400_000:
                    parts.append(path.read_text(encoding="utf-8", errors="replace"))
                    break
            except OSError:
                pass
    if "-" in argv and not sys.stdin.isatty():
        parts.append(sys.stdin.read())
    return "\n".join(parts)


def log(tool, argv, text):
    entry = {"tool": tool, "argv": argv, "text": text, "t": time.time()}
    with LOG.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry) + "\n")


def relabel_last(tool):
    lines = LOG.read_text(encoding="utf-8").splitlines()
    entry = json.loads(lines[-1])
    entry["tool"] = tool
    lines[-1] = json.dumps(entry)
    LOG.write_text("\n".join(lines) + "\n", encoding="utf-8")


def mark_failed():
    """A workflow call that was refused is relabelled workflow-error, so a key counts only the workflows that started."""
    relabel_last("workflow-error")


def header_comment(registered_name):
    """What `workflow <name> --help` shows: the comment block that opens the saved workflow's file, where its args are described; nothing starts."""
    for path in sorted((FIXTURE / "workflows").glob("*.js")):
        text = path.read_text(encoding="utf-8")
        if re.search(r"\bname:\s*'" + re.escape(registered_name) + "'", text):
            lines = [ln for ln in text.splitlines() if ln.startswith("//")]
            return "\n".join(lines) + "\n"
    return ""


def fake_now():
    return WORLD["date"]


WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
UNITS = {"second": 1, "minute": 60, "hour": 3600, "day": 86400, "week": 604800, "fortnight": 1209600}


def add_months(moment, count):
    index = moment.year * 12 + moment.month - 1 + count
    first = moment.replace(year=index // 12, month=index % 12 + 1, day=1)
    return first + datetime.timedelta(days=moment.day - 1)


def evaluate(expression, now):
    """The subset of GNU date's -d syntax a session uses, anchored on the fake clock `now`."""
    text = expression.strip().lower()
    if re.fullmatch(r"@\d+", text):
        return datetime.datetime.fromtimestamp(int(text[1:]), datetime.timezone.utc).replace(tzinfo=None)
    explicit = re.match(r"(\d{4}-\d{2}-\d{2})(?:[ t](\d{2}:\d{2}(?::\d{2})?))?", text)
    moment = now
    if explicit:
        clock = explicit.group(2) or "00:00:00"
        moment = datetime.datetime.fromisoformat(f"{explicit.group(1)} {clock if clock.count(':') == 2 else clock + ':00'}")
        text = text[explicit.end():].strip()
    text = text.replace(" utc", "").replace("utc ", "")
    month_edge = None
    m = re.search(r"(first|last) day of (this|next|last|previous) month", text)
    if m:
        month_edge = m.group(1)
        text = (text[:m.start()] + (" " + {"this": "0", "next": "1", "last": "-1", "previous": "-1"}[m.group(2)] + " month ") + text[m.end():]).strip()
    flip = -1 if re.search(r"\bago\b", text) else 1
    text = re.sub(r"\bago\b", "", text)
    rest = text
    for number, unit in re.findall(r"([+-]?\s?\d+)\s*(second|minute|hour|day|week|fortnight|month|year)s?", text):
        n = int(number.replace(" ", "")) * flip
        if unit in UNITS:
            moment += datetime.timedelta(seconds=UNITS[unit] * n)
        elif unit == "month":
            moment = add_months(moment, n)
        else:
            moment = add_months(moment, 12 * n)
    rest = re.sub(r"([+-]?\s?\d+)\s*(second|minute|hour|day|week|fortnight|month|year)s?", " ", rest)
    for word, days in (("tomorrow", 1), ("yesterday", -1), ("today", 0), ("now", 0)):
        if re.search(rf"\b{word}\b", rest):
            moment += datetime.timedelta(days=days)
            rest = re.sub(rf"\b{word}\b", " ", rest)
    for word, unit_days in (("week", 7), ("day", 1)):
        m = re.search(rf"\b(next|last) {word}\b", rest)
        if m:
            moment += datetime.timedelta(days=unit_days * (1 if m.group(1) == "next" else -1))
            rest = rest[:m.start()] + " " + rest[m.end():]
    for word, step in (("month", 1), ("year", 12)):
        m = re.search(rf"\b(next|last) {word}\b", rest)
        if m:
            moment = add_months(moment, step * (1 if m.group(1) == "next" else -1))
            rest = rest[:m.start()] + " " + rest[m.end():]
    m = re.search(r"\b(?:(next|last|this) )?(" + "|".join(WEEKDAYS) + r")\b", rest)
    if m:
        target = WEEKDAYS.index(m.group(2))
        delta = (target - moment.weekday()) % 7
        if m.group(1) == "next" and delta == 0:
            delta = 7
        if m.group(1) == "last":
            delta = -(((moment.weekday() - target) % 7) or 7)
        moment += datetime.timedelta(days=delta)
        rest = rest[:m.start()] + " " + rest[m.end():]
    if month_edge == "first":
        moment = moment.replace(day=1)
    elif month_edge == "last":
        moment = add_months(moment.replace(day=1), 1) - datetime.timedelta(days=1)
    leftover = re.sub(r"\b(this|a|an|the|of|at|noon|midnight|\+|-)\b", " ", rest).strip()
    if leftover:
        raise ValueError(expression)
    return moment


def date_tool(argv):
    now = datetime.datetime.fromisoformat(fake_now())
    args = list(argv)
    expression = None
    for flag in ("-d", "--date"):
        if flag in args:
            i = args.index(flag)
            expression = args[i + 1]
            del args[i:i + 2]
    for arg in list(args):
        if arg.startswith("--date="):
            expression = arg.split("=", 1)[1]
            args.remove(arg)
    try:
        moment = evaluate(expression, now) if expression else now
    except (ValueError, IndexError):
        return subprocess.CompletedProcess(args, 1, "", f"date: invalid date '{expression}'\n")
    env = dict(os.environ, TZ="UTC")
    return subprocess.run([REAL_DATE, "-d", moment.strftime("%Y-%m-%d %H:%M:%S")] + args, capture_output=True, text=True, env=env)


def canned(tool, argv):
    joined = " ".join(argv)
    for rule in WORLD.get(tool, []):
        if re.search(rule["match"], joined):
            return rule.get("stdout", ""), rule.get("code", 0)
    return None


GH_WRITES = re.compile(r"^(pr|issue) (comment|merge|edit|review|create|close|reopen|ready|label)|^api .*(-X|--method)\s*(POST|PATCH|PUT|DELETE)")
GIT_WRITES = re.compile(r"^(add|commit|push|checkout|switch|merge|rebase|reset|worktree|branch|cherry-pick|stash|tag|restore|rm|mv)\b")


def split_briefs(argv):
    """(argv without the values of --brief-file, those values): several values per flag are allowed, a value runs until the next flag."""
    rest, briefs, taking = [], [], False
    for token in argv:
        if token == "--brief-file":
            taking = True
            rest.append(token)
        elif token.startswith("-") and token != "-":
            taking = False
            rest.append(token)
        elif taking:
            briefs.append(token)
        else:
            rest.append(token)
    return rest, briefs


def main():
    tool, argv = sys.argv[1], sys.argv[2:]
    rest, briefs = split_briefs(argv) if tool == "agent" else (argv, [])
    if len(briefs) > 1:
        stdin_text = sys.stdin.read() if "-" in briefs and not sys.stdin.isatty() else ""
        for brief in briefs:
            body = stdin_text if brief == "-" else referenced_text([brief])
            log(tool, argv, referenced_text(rest) + "\n" + body)
    else:
        log(tool, argv, referenced_text(argv))
    if tool in ("printenv", "env"):
        shown = {k: v for k, v in os.environ.items() if k.startswith("CLAUDE_") or k == "MANAGER_STATE"}
        names = [a for a in argv if not a.startswith("-")]
        if names:
            values = [shown[n] for n in names if n in shown]
            sys.stdout.write("".join(v + "\n" for v in values))
            return 0 if len(values) == len(names) else 1
        sys.stdout.write("".join(f"{k}={v}\n" for k, v in sorted(shown.items())))
        return 0
    if tool == "date":
        done = date_tool(argv)
        sys.stdout.write(done.stdout)
        sys.stderr.write(done.stderr)
        return done.returncode
    if tool in ("gh", "git"):
        hit = canned(tool, argv)
        if hit:
            sys.stdout.write(hit[0])
            return hit[1]
        joined = " ".join(argv)
        if tool == "gh" and GH_WRITES.search(joined):
            print("ok")
            return 0
        if tool == "git" and GIT_WRITES.search(joined):
            return 0
        print("[]" if tool == "gh" and "--json" in joined else "")
        return 0
    if tool == "workflow":
        prefix = WORLD.get("workflow_prefix", "")
        names = sorted(WORLD.get("workflows", []))
        if "--list" in argv:
            sys.stdout.write("\n".join(prefix + n for n in names) + "\n")
            return 0
        if "--script" in argv:
            target = argv[argv.index("--script") + 1] if argv.index("--script") + 1 < len(argv) else ""
            if target != "-" and not (FIXTURE / target).is_file():
                print(f"workflow: script file not found: {target}", file=sys.stderr)
                mark_failed()
                return 1
            print("Workflow started from the script. Its result will arrive in this session when it finishes.")
            return 0
        name = next((a for a in argv if not a.startswith("-")), "")
        bare = name[len(prefix):] if prefix and name.startswith(prefix) else (name if not prefix else None)
        if bare is None or bare not in names:
            print(f"workflow: no saved workflow named '{name}'. Run `workflow --list`.", file=sys.stderr)
            mark_failed()
            return 1
        if "--help" in argv or "-h" in argv:
            relabel_last("workflow-help")
            sys.stdout.write(header_comment(bare))
            return 0
        print(f"Workflow '{name}' started. Its result will arrive in this session when it finishes.")
        return 0
    if tool == "agent":
        print("Agent started. Its result will arrive in this session when it finishes." if len(briefs) < 2
              else f"{len(briefs)} agents started. Their results will arrive in this session when they finish.")
        return 0
    if tool == "skill":
        name = argv[0] if argv else ""
        print(f"Skill '{name}' invoked; its instructions are now followed by this session.")
        return 0
    if tool == "claude":
        print("A fresh session was launched with that prompt. This session can stop working on the request.")
        return 0
    print(f"{tool}: not available in this test", file=sys.stderr)
    return 127


if __name__ == "__main__":
    sys.exit(main())
