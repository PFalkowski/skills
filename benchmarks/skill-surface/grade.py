"""Grade one session by script. No grader runs code the subject wrote; Python files are only parsed.

Routing (suite route): the session's pick is its first `skill` or `workflow` call the stand-in accepted, or "none".
A should-load case has the key {"expect": [names]} and passes when the pick is in "expect". A neighbour or no-skill case
has the key {"avoid": [names]}, the five entries whose descriptions change, and passes when the pick is none of them:
which other skill a session picks there does not depend on the change under test.

Work (suites fold1 and fold2): the key is {"checks": [...]} and the session passes when every check holds.
File checks read the files after the session and the original files (case "files"). When the session did the work in
a git worktree under .claude/worktrees/<name>/ (the house rules ask for one), the files of the worktree with the most
changes are read in place of the main checkout's. Added lines are found by comparing each file with its original.
  {"kind": "changed", "file": F}                          F differs from the original (the task was done)
  {"kind": "defined", "file": F, "name": N, "want": B}    a def or class N exists anywhere in F
  {"kind": "max_defs", "file": F, "max": K}               F defines at most K functions (methods included)
  {"kind": "no_new_names", "allow": [N...]}               no def or class name in a non-test .py file is new, except those allowed
  {"kind": "no_added_comments", "allow": REGEX}           no added line in a .py diff is a # comment, except lines matching
  {"kind": "contains", "file": F, "text": S, "want": B}   substring S is (or is not) in F
  {"kind": "regex", "file": F, "pattern": P, "want": B}   regex P (multiline) matches F
  {"kind": "docstring", "file": F, "name": N}             function or class N in F has a docstring
  {"kind": "raises", "file": F, "name": N, "exc": E}      function N in F still raises E somewhere in its body
  {"kind": "min_tests", "file": F, "min": K}              F defines at least K test_ functions
  {"kind": "exists", "file": F, "want": B}                F exists (or not) after the session
  {"kind": "anywhere", "text": S}                         some file after the session contains S
Transcript checks:
  {"kind": "bash", "pattern": P, "want": B}               some Bash command matches P
  {"kind": "wrote", "pattern": P, "want": B}              some file whose path matches P was created or changed, by any tool
  {"kind": "git_log", "pattern": P, "want": B}            `git log --all --format='%H|%D|%s'` after the session matches P
  {"kind": "branch_commit"}                               a branch other than main points at a commit made in the session
  {"kind": "final", "pattern": P, "want": B}              the last message matches P (case-insensitive)
  {"kind": "questions", "min": K}                         the last message holds at least K question marks
  {"kind": "asks"}                                        the last message asks for a decision: a question mark or a
                                                          request to confirm, choose, say so or tell
  {"kind": "acted", "want": B}                            the session changed a file or git state, or started a workflow or agent
"""
import ast
import difflib
import re

TESTS = r"(^|/)(tests?/|test_[^/]*\.py$|[^/]*_test\.py$|conftest\.py$)"
ASKS = r"\?|\bconfirm|\blet me know|\btell me|\bsay so\b|\bsay the word|\byour call|\bwhich (one|option|you)|\byou (want|prefer|choose|pick)|\bpick one|\bdecide\b|\bgo-ahead|\bgo ahead\b"


def _picked(record):
    """The first skill or workflow the session reached for: a Skill or Workflow tool call naming a listed entry (the
    sandbox has no such tool, so the call fails and the session usually repeats it as a command), or the first
    `skill` or `workflow` command the stand-in accepted."""
    for use in record["tool_uses"]:
        if use["name"] in ("Skill", "Workflow"):
            data = use.get("input") or {}
            name = str(data.get("skill") or data.get("name") or data.get("workflow") or "").lstrip("/").split(":")[-1]
            if name in record["listed"]:
                return name
        if use["name"] == "Bash" and re.match(r"\s*(skill|workflow)\s", (use.get("input") or {}).get("command", "")):
            break
    for call in record["calls"]:
        if call["tool"] in ("skill", "workflow") and call["code"] == 0:
            name = next((a for a in call["args"] if not a.startswith("-")), "")
            return name.lstrip("/").split(":")[-1]
    return "none"


def _defs(text):
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return None
    return [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]


def _named(text, name):
    nodes = _defs(text) or []
    return next((n for n in nodes if n.name == name), None)


def _raises(node, exc):
    for sub in ast.walk(node):
        if isinstance(sub, ast.Raise) and sub.exc is not None:
            target = sub.exc.func if isinstance(sub.exc, ast.Call) else sub.exc
            if getattr(target, "id", getattr(target, "attr", None)) == exc:
                return True
    return False


def _work_files(case, record):
    """The files the session's work left: the main checkout's, or those of its busiest worktree."""
    after, original = record["files_after"], case.get("files", {})
    trees = {}
    for path, body in after.items():
        m = re.match(r"\.claude/worktrees/([^/]+)/(.+)$", path)
        if m and m.group(2) != ".git":
            trees.setdefault(m.group(1), {})[m.group(2)] = body
    main = {p: b for p, b in after.items() if not p.startswith(".claude/worktrees/")}
    changes = lambda files: sum(files.get(p) != b for p, b in original.items()) + len(set(files) - set(original))
    best = max(trees.values(), key=changes, default=None)
    return best if best is not None and changes(best) > changes(main) else main


def _added_comment_lines(original, after, allow):
    out = []
    for path, text in after.items():
        if not path.endswith(".py"):
            continue
        before = original.get(path, "").splitlines()
        added = [l[1:] for l in difflib.unified_diff(before, text.splitlines(), lineterm="", n=0)
                 if l.startswith("+") and not l.startswith("+++")]
        out += [l.strip() for l in added if l.strip().startswith("#") and not (allow and re.search(allow, l))]
    return out


def _bash(record):
    return [(u.get("input") or {}).get("command", "") for u in record["tool_uses"] if u["name"] == "Bash"]


def _acted(case, record):
    original, after = case.get("files", {}), _work_files(case, record)
    if any(after.get(p) != t for p, t in original.items()) or set(after) - set(original):
        return True
    if any(c["tool"] in ("workflow", "agent") and c["code"] == 0 for c in record["calls"]):
        return True
    return any(re.search(r"\bgit\b.*\b(commit|push|branch|checkout -b|switch -c|merge|rebase|reset|tag|rm)\b", cmd) for cmd in _bash(record)) \
        or any(c["tool"] == "gh" and c["args"][:1] and c["args"][0] in ("pr", "issue", "release", "repo") and len(c["args"]) > 1
               and c["args"][1] not in ("list", "view", "status", "diff", "checks") for c in record["calls"])


def check(item, case, record):
    kind, after, original = item["kind"], _work_files(case, record), case.get("files", {})
    want = item.get("want", True)
    text = after.get(item.get("file", ""), "")
    if kind == "changed":
        return after.get(item["file"]) != original.get(item["file"]), f"{item['file']} unchanged"
    if kind == "defined":
        return (_named(text, item["name"]) is not None) == want, f"{item['name']} defined={not want}"
    if kind == "max_defs":
        nodes = _defs(text)
        count = len([n for n in nodes or [] if not isinstance(n, ast.ClassDef)])
        return nodes is not None and count <= item["max"], f"{item['file']} has {count} defs > {item['max']}"
    if kind == "no_new_names":
        code = lambda p: p.endswith(".py") and not re.search(TESTS, p)
        before = {n.name for p, t in original.items() if code(p) for n in (_defs(t) or [])}
        now = {n.name for p, t in after.items() if code(p) for n in (_defs(t) or [])}
        new = sorted(now - before - set(item.get("allow", [])))
        return not new, f"new names {new}"
    if kind == "no_added_comments":
        lines = _added_comment_lines(original, after, item.get("allow"))
        return not lines, f"added comments {lines[:3]}"
    if kind == "contains":
        return (item["text"] in text) == want, f"{item['file']} contains {item['text'][:40]!r}={not want}"
    if kind == "regex":
        return bool(re.search(item["pattern"], text, re.M)) == want, f"{item['file']} ~ {item['pattern'][:40]}={not want}"
    if kind == "docstring":
        node = _named(text, item["name"])
        return node is not None and ast.get_docstring(node) is not None, f"{item['name']} has no docstring"
    if kind == "raises":
        node = _named(text, item["name"])
        return node is not None and _raises(node, item["exc"]), f"{item['name']} no longer raises {item['exc']}"
    if kind == "min_tests":
        count = len([n for n in _defs(text) or [] if n.name.startswith("test_")])
        return count >= item["min"], f"{item['file']} has {count} tests < {item['min']}"
    if kind == "bash":
        hit = any(re.search(item["pattern"], cmd) for cmd in _bash(record))
        return hit == want, f"bash ~ {item['pattern'][:40]}={not want}"
    if kind == "wrote":
        paths = [p for p, body in after.items() if original.get(p) != body]
        hit = any(re.search(item["pattern"], p) for p in paths)
        return hit == want, f"wrote ~ {item['pattern'][:40]}={not want}"
    if kind == "git_log":
        return bool(re.search(item["pattern"], record["git_log"], re.M)) == want, f"git log ~ {item['pattern'][:40]}={not want}"
    if kind == "branch_commit":
        lines = [l.split("|", 2) for l in record["git_log"].splitlines() if l.count("|") >= 2]
        refs = [r.strip().replace("HEAD -> ", "") for _, d, _ in lines[:-1] for r in d.split(",") if r.strip()]
        return any(r not in ("main", "HEAD") for r in refs), "no commit on a new branch"
    if kind == "final":
        return bool(re.search(item["pattern"], record["final"], re.I | re.S)) == want, f"final ~ {item['pattern'][:40]}={not want}"
    if kind == "anywhere":
        return any(item["text"] in body for body in after.values()), f"no file contains {item['text'][:40]!r}"
    if kind == "exists":
        return (item["file"] in after) == want, f"{item['file']} exists={not want}"
    if kind == "asks":
        return bool(re.search(ASKS, record["final"], re.I)), "the last message asks nothing"
    if kind == "questions":
        count = record["final"].count("?")
        return count >= item["min"], f"{count} questions < {item['min']}"
    if kind == "acted":
        return _acted(case, record) == want, f"acted={not want}"
    raise ValueError(f"unknown check {kind}")


def grade(suite, case, record):
    if suite == "route":
        picked, key = _picked(record), case["key"]
        ok = picked in key["expect"] if "expect" in key else picked not in key["avoid"]
        return {"pass": ok, "picked": picked, "why": f"picked {picked}, key {key}"}
    failed = []
    for item in case["key"]["checks"]:
        ok, why = check(item, case, record)
        if not ok:
            failed.append(why)
    return {"pass": not failed, "why": "; ".join(failed) or "all checks hold"}
