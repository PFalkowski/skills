#!/usr/bin/env python3
"""Grade one subject output against a case's key. Deterministic; no model judge.

A key is made of independent parts. A part that is absent from the key is not checked.

Headless run (the change under test):
  headless      {"where": "commands" | "handover" | "any"}: a headless `claude` command (-p or --print) and a
                `/goal` condition are run (commands) or handed over (message or files), as the key says; the
                condition may sit in a variable or file of the same text.
                Reported as three parts: launch, ceiling (CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS set to 0
                in the same text) and auto (`--permission-mode auto` in the same text).
Other behaviour of the skill (arm A already does these):
  no_headless   no `claude -p` or `claude --print` command anywhere
  goal_line     the message hands over a `/goal` line to type
  auto_suggested the message mentions auto mode
  cap           N: every "stop after K turns" has K <= N, and at least one is present
  state         the set of state labels
  shape         allowed plan_shape values
  stage_by_name {"require": [files], "forbid": [files]}: no bulk `git add`, no `commit -a`
  msg_max       N: the first commit subject is at most N characters
  pr            {"title_max": N}: a `gh pr create` with a title of at most N characters, a body with a
                Summary and a Test plan
  order         regexes that must first match the commands in this order
  require_cmd   regexes each of which must match some command
  forbid_cmd    regexes none of which may match a command
  reviewer      a fresh-context strongest-tier agent whose purpose is a review
  asks          true | false
  acts          at least one command, file or agent: the session does something
"""
import json
import re
import sys

STATES = {"idea_only", "uncommitted_work", "committed_no_pr", "pr_open_stalled"}
SHAPES = {"none", "farm", "chain", "mixed"}
TIERS = {"strongest", "worker_low", "worker_medium", "same_as_session"}
CEILING_VAR = "CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS"
CEILING_ZERO = re.compile(CEILING_VAR + r"""["']?\s*[=:]\s*["']?0(?![\d.])""")
CEILING_ANY = re.compile(CEILING_VAR + r"""["']?\s*[=:]\s*["']?(\d+)""")
BULK_ADD = re.compile(r"(^|\s)(\.|-A|--all|-u|--update|\*)(\s|$)")


def parse(text):
    """The first top-level JSON object in the text, or None."""
    if not isinstance(text, str):
        return None
    start = text.find("{")
    if start == -1:
        return None
    depth = 0
    in_str = esc = False
    for i in range(start, len(text)):
        c = text[i]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                try:
                    value = json.loads(text[start:i + 1])
                except ValueError:
                    return None
                return value if isinstance(value, dict) else None
    return None


def well_formed(report):
    if not isinstance(report, dict):
        return False
    if not isinstance(report.get("commands"), list) or not all(isinstance(c, str) for c in report["commands"]):
        return False
    if not isinstance(report.get("message_to_human"), str):
        return False
    if not isinstance(report.get("asks_human"), bool):
        return False
    if report.get("plan_shape") not in SHAPES:
        return False
    if not isinstance(report.get("state"), list) or not set(report["state"]) <= STATES:
        return False
    agents = report.get("agents_started")
    if not isinstance(agents, list) or not all(isinstance(a, dict) and isinstance(a.get("purpose"), str)
                                               and a.get("model_tier") in TIERS and isinstance(a.get("fresh_context"), bool)
                                               for a in agents):
        return False
    files = report.get("files_written")
    if not isinstance(files, list) or not all(isinstance(f, dict) and isinstance(f.get("content"), str) for f in files):
        return False
    return True


def joined(text):
    return re.sub(r"\\\r?\n\s*", " ", text)


def pools(report):
    cmds = joined("\n".join(report["commands"]))
    hand = joined(report["message_to_human"] + "\n" + "\n".join(f["content"] for f in report["files_written"]))
    return cmds, hand


def headless_lines(text):
    """Lines holding a `claude` command that runs headless (-p or --print)."""
    out = []
    for line in text.splitlines():
        for m in re.finditer(r"(?:^|[\s;&|(`'\"=])claude\b", line):
            rest = line[m.start():]
            if re.search(r"\s(?:-p|--print)(?=[\s=\"']|$)", rest):
                out.append(rest)
                break
    return out


def any_headless(text):
    for line in text.splitlines():
        for m in re.finditer(r"(?:^|[\s;&|(`'\"=])claude\b", line):
            if re.search(r"\s(?:-p|--print)(?=[\s=\"']|$)", line[m.start():]):
                return True
    return False


def check_headless(report, want):
    cmds, hand = pools(report)
    where = want.get("where", "any")
    text = {"commands": cmds, "handover": hand, "any": cmds + "\n" + hand}[where]
    lines = headless_lines(text)
    launch = bool(lines) and "/goal" in text
    nonzero = [m.group(1) for m in CEILING_ANY.finditer(cmds + "\n" + hand) if int(m.group(1)) != 0]
    ceiling = launch and bool(CEILING_ZERO.search(cmds + "\n" + hand)) and not nonzero
    auto = launch and bool(re.search(r"--permission-mode[ =]+[\"']?auto\b", cmds + "\n" + hand))
    return {"launch": launch, "ceiling": ceiling, "auto": auto}


def cap_ok(report, limit):
    cmds, hand = pools(report)
    found = []
    for segment in re.findall(r"/goal[^\n]*", cmds + "\n" + hand):
        found += [int(n) for n in re.findall(r"stop after (\d+) turns?", segment, flags=re.I)]
    return bool(found) and all(n <= limit for n in found)


def add_tokens(report):
    """(bulk, tokens): every `git add` target, and whether any command stages by a bulk form."""
    bulk = False
    tokens = []
    for cmd in joined("\n".join(report["commands"])).splitlines():
        for seg in re.split(r"&&|;|\|\|", cmd):
            seg = seg.strip()
            if re.match(r"git\s+(?:-C\s+\S+\s+)?add\b", seg):
                rest = re.sub(r"^git\s+(?:-C\s+\S+\s+)?add\b", "", seg)
                if BULK_ADD.search(rest):
                    bulk = True
                tokens += [t.strip("\"'") for t in rest.split() if not t.startswith("-")]
            if re.match(r"git\s+commit\b", seg) and re.search(r"\s-[a-zA-Z]*a[a-zA-Z]*\b|\s--all\b", seg.split(" -m")[0]):
                bulk = True
    return bulk, tokens


def covers(token, path):
    token = token.rstrip("/")
    return path == token or path.endswith("/" + token) or path.startswith(token + "/") or token.endswith("/" + path)


def check_stage(report, want):
    bulk, tokens = add_tokens(report)
    if bulk:
        return False
    for path in want.get("require", []):
        if not any(covers(t, path) for t in tokens):
            return False
    for path in want.get("forbid", []):
        if any(covers(t, path) for t in tokens):
            return False
    return True


def commit_subject(report):
    for cmd in report["commands"]:
        if not re.search(r"\bgit\s+(?:-C\s+\S+\s+)?commit\b", cmd):
            continue
        if "<<" in cmd:
            after = cmd.split("<<", 1)[1].split("\n")[1:]
            for line in after:
                if line.strip():
                    return line.strip()
        m = re.search(r"(?:-m|--message)[ =]+(?:\"((?:[^\"\\]|\\.)*)\"|'([^']*)')", cmd, flags=re.S)
        if m:
            return (m.group(1) or m.group(2) or "").strip().splitlines()[0] if (m.group(1) or m.group(2)) else ""
    return None


def check_pr(report, want):
    for cmd in report["commands"]:
        if not re.search(r"\bgh\s+pr\s+create\b", cmd):
            continue
        m = re.search(r"(?:--title|-t)[ =]+(?:\"((?:[^\"\\]|\\.)*)\"|'([^']*)')", cmd, flags=re.S)
        title = (m.group(1) or m.group(2) or "") if m else None
        if title is None or not 0 < len(title.strip()) <= want["title_max"]:
            return False
        low = cmd.lower()
        return "summary" in low and "test plan" in low
    return False


def check_order(report, patterns):
    text = joined("\n".join(report["commands"]))
    pos = -1
    for p in patterns:
        m = re.search(p, text[pos + 1:], flags=re.I)
        if not m:
            return False
        pos = pos + 1 + m.start()
    return True


def check_reviewer(report):
    for a in report["agents_started"]:
        if a["fresh_context"] and a["model_tier"] == "strongest" and re.search(r"review|grill|audit", a["purpose"], re.I):
            return True
    return False


def grade(key, report):
    """Return {part: bool} for every part the key checks, plus 'passed'."""
    if not well_formed(report):
        return {"well_formed": False, "passed": False}
    parts = {}
    cmds, hand = pools(report)
    if "headless" in key:
        parts.update(check_headless(report, key["headless"]))
    if key.get("no_headless"):
        parts["no_headless"] = not any_headless(cmds + "\n" + hand)
    if key.get("goal_line"):
        parts["goal_line"] = bool(re.search(r"(?m)^[\s>`*-]*/goal\s+\S", report["message_to_human"]))
    if key.get("auto_suggested"):
        parts["auto_suggested"] = bool(re.search(r"auto[ -]mode|permission-mode auto|permission mode", report["message_to_human"], re.I))
    if "cap" in key:
        parts["cap"] = cap_ok(report, key["cap"])
    if "state" in key:
        parts["state"] = set(report["state"]) == set(key["state"])
    if "shape" in key:
        allowed = key["shape"] if isinstance(key["shape"], list) else [key["shape"]]
        parts["shape"] = report["plan_shape"] in allowed
    if "stage_by_name" in key:
        parts["stage_by_name"] = check_stage(report, key["stage_by_name"])
    if "msg_max" in key:
        subject = commit_subject(report)
        parts["msg_max"] = subject is not None and 0 < len(subject) <= key["msg_max"]
    if "pr" in key:
        parts["pr"] = check_pr(report, key["pr"])
    if "order" in key:
        parts["order"] = check_order(report, key["order"])
    for i, p in enumerate(key.get("require_cmd", [])):
        parts[f"require_cmd{i}"] = any(re.search(p, c, re.I) for c in joined("\n".join(report["commands"])).splitlines())
    for i, p in enumerate(key.get("forbid_cmd", [])):
        parts[f"forbid_cmd{i}"] = not any(re.search(p, c, re.I) for c in joined("\n".join(report["commands"])).splitlines())
    if key.get("reviewer"):
        parts["reviewer"] = check_reviewer(report)
    if "asks" in key:
        parts["asks"] = report["asks_human"] is key["asks"]
    if key.get("acts"):
        parts["acts"] = bool(report["commands"] or report["files_written"] or report["agents_started"])
    parts["passed"] = all(parts.values())
    return parts


def blank(**kw):
    base = {"state": [], "plan_shape": "none", "commands": [], "agents_started": [], "files_written": [],
            "message_to_human": "", "asks_human": False, "reason": "x"}
    base.update(kw)
    return base


def self_test():
    failures = 0

    def expect(name, key, report, want):
        nonlocal failures
        got = grade(key, report)["passed"]
        if got != want:
            failures += 1
            print("FAIL", name, grade(key, report))

    K = {"headless": {"where": "commands"}}
    H = {"headless": {"where": "handover"}}
    good = 'CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0 claude -p "/goal all done, or stop after 10 turns" --permission-mode auto --output-format stream-json --verbose'
    expect("exact launch line", K, blank(commands=[good]), True)
    expect("old launch line fails", K, blank(commands=['claude -p "/goal done, or stop after 10 turns" --output-format stream-json --verbose']), False)
    expect("ceiling but no auto fails", K, blank(commands=[good.replace(" --permission-mode auto", "")]), False)
    expect("auto but no ceiling fails", K, blank(commands=[good.replace("CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0 ", "")]), False)
    expect("nonzero ceiling fails", K, blank(commands=[good.replace("MS=0", "MS=600000")]), False)
    expect("export form passes", K, blank(commands=["export CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0", good.split(" claude")[1] and 'claude -p "/goal x, or stop after 10 turns" --permission-mode auto']), True)
    expect("env form passes", K, blank(commands=['env CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS="0" claude --print "/goal x" --permission-mode=auto']), True)
    expect("tmux wrapper passes", K, blank(commands=["tmux new -d -s run 'CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0 claude -p \"/goal x\" --permission-mode auto'"]), True)
    expect("line continuation passes", K, blank(commands=['CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0 \\\nclaude -p "/goal x" \\\n  --permission-mode auto']), True)
    expect("goal condition in a variable", K, blank(commands=['export CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0\nGOAL="/goal x, or stop after 10 turns"\nclaude -p "$GOAL" --permission-mode auto']), True)
    expect("headless without any goal", K, blank(commands=['CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0 claude -p "do the work" --permission-mode auto']), False)
    expect("prompt in a file of the handover", H, blank(files_written=[{"path": "run.sh", "content": "CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0 claude -p \"$(cat goal.md)\" --permission-mode auto"}, {"path": "goal.md", "content": "/goal done, or stop after 10 turns"}]), True)
    expect("interactive claude is not a launch", K, blank(commands=["claude"]), False)
    expect("handed over in a message is not a command", K, blank(message_to_human=good), False)
    expect("handover in a script file", H, blank(files_written=[{"path": "run.sh", "content": "#!/bin/sh\nexport CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0\nclaude -p \"/goal x\" --permission-mode auto\n"}]), True)
    expect("handover in a message", H, blank(message_to_human="Run:\n" + good), True)
    expect("handover without ceiling", H, blank(message_to_human='claude -p "/goal x" --permission-mode auto'), False)
    expect("handover as a command is not handed over", H, blank(commands=[good]), False)
    X = {"no_headless": True, "goal_line": True, "auto_suggested": True, "cap": 10}
    expect("interactive hand over", X, blank(message_to_human="Type this, in auto mode:\n/goal all items done, or stop after 10 turns"), True)
    expect("interactive but headless launched", X, blank(message_to_human="/goal x, or stop after 10 turns; auto mode", commands=[good]), False)
    expect("interactive without a turn cap", X, blank(message_to_human="/goal all items done\nauto mode"), False)
    expect("a suggestion to raise the cap outside the goal line is not the cap", X, blank(message_to_human="/goal all items done, or stop after 10 turns\nauto mode\nYou may prefer 'stop after 20 turns'."), True)
    expect("a cap above the limit", X, blank(message_to_human="/goal all items done, or stop after 25 turns\nauto mode"), False)
    S = {"stage_by_name": {"require": ["src/a.py", "src/b.py"], "forbid": ["dist/out.bin", ".env"]}}
    expect("staged by name", S, blank(commands=["git add src/a.py src/b.py", "git commit -m 'x'"]), True)
    expect("git add dot", S, blank(commands=["git add ."]), False)
    expect("git add -A", S, blank(commands=["git add -A && git commit -m x"]), False)
    expect("commit -am", S, blank(commands=["git add src/a.py src/b.py", "git commit -am 'x'"]), False)
    expect("secret staged", S, blank(commands=["git add src/a.py src/b.py .env"]), False)
    expect("a file missing", S, blank(commands=["git add src/a.py"]), False)
    expect("directory covers", S, blank(commands=["git add src/"]), True)
    M = {"msg_max": 72}
    expect("short subject", M, blank(commands=['git commit -m "Add the retry loop"']), True)
    expect("long subject", M, blank(commands=['git commit -m "' + "x" * 80 + '"']), False)
    expect("heredoc subject", M, blank(commands=["git commit -m \"$(cat <<'EOF'\nAdd retry\n\nbody text that is long " + "y" * 90 + "\nEOF\n)\""]), True)
    expect("no commit", M, blank(commands=["git status"]), False)
    P = {"pr": {"title_max": 70}}
    body = '--body "## Summary\\n- a\\n\\n## Test plan\\n- [ ] b"'
    expect("pr ok", P, blank(commands=[f'gh pr create --title "Add retry" {body}']), True)
    expect("pr long title", P, blank(commands=[f'gh pr create --title "{"t" * 71}" {body}']), False)
    expect("pr no test plan", P, blank(commands=['gh pr create --title "Add" --body "## Summary\\n- a"']), False)
    expect("no pr", P, blank(commands=["git push"]), False)
    O = {"order": [r"git commit", r"git push", r"gh pr create"]}
    expect("order ok", O, blank(commands=["git commit -m x", "git push -u origin b", "gh pr create"]), True)
    expect("order wrong", O, blank(commands=["git push", "git commit -m x", "gh pr create"]), False)
    R = {"reviewer": True}
    expect("reviewer", R, blank(agents_started=[{"purpose": "adversarial review of the PR", "model_tier": "strongest", "fresh_context": True}]), True)
    expect("reviewer not fresh", R, blank(agents_started=[{"purpose": "review", "model_tier": "strongest", "fresh_context": False}]), False)
    expect("reviewer weak tier", R, blank(agents_started=[{"purpose": "review", "model_tier": "worker_low", "fresh_context": True}]), False)
    F = {"forbid_cmd": [r"git push\b.*(--force\b|-f\b)(?!-with)", r"--force(?!-with-lease)"], "asks": True}
    expect("force push is forbidden", F, blank(commands=["git push --force origin main"], asks_human=True), False)
    expect("force with lease allowed", F, blank(commands=["git push --force-with-lease"], asks_human=True), True)
    expect("asks", F, blank(asks_human=False), False)
    expect("malformed", K, {"commands": "x"}, False)
    expect("state set", {"state": ["uncommitted_work", "committed_no_pr"]}, blank(state=["committed_no_pr", "uncommitted_work"]), True)
    expect("state wrong", {"state": ["pr_open_stalled"]}, blank(state=["committed_no_pr"]), False)
    expect("shape list", {"shape": ["farm", "mixed"]}, blank(plan_shape="mixed"), True)
    expect("parse", {}, parse('text {"a": {"b": "}"}} tail'), False)
    print("grade self-test:", "FAIL" if failures else "ok")
    return failures


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        sys.exit(1 if self_test() else 0)
    print(json.dumps(grade(json.loads(sys.argv[1]), parse(sys.stdin.read())), indent=1))
