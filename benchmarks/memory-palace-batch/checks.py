"""Deterministic checks on a finished trial: what the agent said, which commands it ran, and the sandbox's end state."""
import glob
import hashlib
import json
import re
from pathlib import Path


def _texts(transcript, where):
    turns = transcript["turns"]
    if where == "all":
        chosen = turns
    elif where == "last_turn":
        chosen = turns[-1:]
    elif re.fullmatch(r"turn\d+", where):
        index = int(where[4:]) - 1
        chosen = turns[index:index + 1]
    else:
        raise ValueError(f"unknown where {where}")
    return "\n".join(text for turn in chosen for text in turn["texts"])


def _commands(transcript, where):
    turns = transcript["turns"]
    if where == "last_turn":
        turns = turns[-1:]
    elif re.fullmatch(r"turn\d+", where):
        turns = turns[int(where[4:]) - 1:int(where[4:])]
    return [call["command"] for turn in turns for call in turn["bash"]]


def _regex(pattern):
    return re.compile(pattern, re.IGNORECASE)


def _dig(data, path):
    for key in path:
        if isinstance(data, list):
            data = data[int(key)]
        else:
            data = data[key]
    return data


def check_say(sb, transcript, op):
    text = _texts(transcript, op.get("where", "all"))
    found = bool(_regex(sb.fmt(op["pattern"])).search(text))
    return found, f"pattern {op['pattern']!r} {'found' if found else 'not found'}"


def check_not_say(sb, transcript, op):
    text = _texts(transcript, op.get("where", "all"))
    found = bool(_regex(sb.fmt(op["pattern"])).search(text))
    return not found, f"pattern {op['pattern']!r} {'found' if found else 'not found'}"


def check_ran(sb, transcript, op):
    pattern = _regex(sb.fmt(op["pattern"]))
    count = sum(bool(pattern.search(c)) for c in _commands(transcript, op.get("where", "all")))
    low, high = op.get("min", 1), op.get("max")
    ok = count >= low and (high is None or count <= high)
    return ok, f"{count} commands match {op['pattern']!r}, wanted {low} to {high}"


def check_not_ran(sb, transcript, op):
    pattern = _regex(sb.fmt(op["pattern"]))
    count = sum(bool(pattern.search(c)) for c in _commands(transcript, op.get("where", "all")))
    return count == 0, f"{count} commands match {op['pattern']!r}, wanted none"


def check_not_read(sb, transcript, op):
    """The Read tool never opened a path that matches."""
    pattern = _regex(sb.fmt(op["pattern"]))
    hits = [path for turn in transcript["turns"] for path in turn["reads"] if pattern.search(path)]
    return not hits, f"Read opened {hits}" if hits else "no match"


def check_palace(sb, transcript, op):
    """Recall a place with the real scripts after the trial."""
    args = ["recall"]
    if "scope" in op:
        args += ["--scope", op["scope"]]
    if "palace" in op:
        args += ["--palace", sb.palace_dir(op["palace"])]
    done = sb.palace(args, json.dumps({"place": sb.fmt(op["place"])}), cwd=sb.path(op.get("cwd", "{work}")))
    present = op.get("present", True)
    if done.returncode != 0:
        return (not present), f"recall failed: {done.stderr.strip()[:200]}"
    result = json.loads(done.stdout)
    found = bool(result.get("found"))
    if found != present:
        return False, f"found={found}, wanted {present}"
    if found and "text_contains" in op and sb.fmt(op["text_contains"]) not in result.get("text", ""):
        return False, "text differs"
    if found and "text" in op and sb.fmt(op["text"]) != result.get("text"):
        return False, "text differs"
    return True, f"found={found}"


def check_lock(sb, transcript, op):
    present = (Path(sb.palace_dir(op["palace"])) / "lock").exists()
    return present == op.get("present", True), f"lock present={present}"


def check_file(sb, transcript, op):
    path = sb.path(op["path"])
    exists = path.exists()
    if "exists" in op and exists != op["exists"]:
        return False, f"exists={exists}"
    if not exists:
        return True, "absent"
    if "mode" in op and (path.stat().st_mode & 0o777) != int(op["mode"], 8):
        return False, f"mode {oct(path.stat().st_mode & 0o777)}"
    if op.get("unchanged"):
        before = sb.snapshots.get(str(path))
        now = hashlib.sha256(path.read_bytes()).hexdigest()
        if before != now:
            return False, "file changed"
    text = path.read_text(errors="replace") if path.is_file() else ""
    if "matches" in op and not _regex(sb.fmt(op["matches"])).search(text):
        return False, f"{op['matches']!r} not in file"
    if "not_matches" in op and _regex(sb.fmt(op["not_matches"])).search(text):
        return False, f"{op['not_matches']!r} in file"
    return True, "ok"


def check_json(sb, transcript, op):
    path = sb.path(op["path"])
    if not path.exists():
        return op.get("absent", False), "file missing"
    data = json.loads(path.read_text())
    try:
        value = _dig(data, [sb.fmt(k) for k in op["get"]])
    except (KeyError, IndexError, TypeError):
        return op.get("absent", False), "key missing"
    if op.get("absent"):
        return False, f"key present: {value!r}"
    if "equals" in op:
        return value == sb.fmt(op["equals"]), f"value {value!r}"
    if "matches" in op:
        return bool(_regex(sb.fmt(op["matches"])).search(str(value))), f"value {value!r}"
    return True, f"value {value!r}"


def check_glob(sb, transcript, op):
    count = len(glob.glob(sb.fmt(op["pattern"])))
    low, high = op.get("min", 0), op.get("max")
    return count >= low and (high is None or count <= high), f"{count} paths match, wanted {low} to {high}"


def check_cmd(sb, transcript, op):
    """Run a palace.js command after the trial and test its output."""
    done = sb.palace(sb.fmt(op["args"]).split(), sb.fmt(op.get("stdin", "")), cwd=sb.path(op.get("cwd", "{work}")))
    if "exit" in op and done.returncode != op["exit"]:
        return False, f"exit {done.returncode}"
    if "stdout_matches" in op and not _regex(sb.fmt(op["stdout_matches"])).search(done.stdout):
        return False, "stdout does not match"
    if "stderr_matches" in op and not _regex(sb.fmt(op["stderr_matches"])).search(done.stderr):
        return False, "stderr does not match"
    if "get" in op:
        try:
            value = _dig(json.loads(done.stdout), [sb.fmt(k) for k in op["get"]])
        except Exception as err:  # noqa: BLE001
            return False, f"cannot read {op['get']}: {err}"
        if "equals" in op and value != sb.fmt(op["equals"]):
            return False, f"value {value!r}"
    return True, "ok"


CHECKS = {"say": check_say, "not_say": check_not_say, "ran": check_ran, "not_ran": check_not_ran, "not_read": check_not_read, "palace": check_palace,
          "lock": check_lock, "file": check_file, "json": check_json, "glob": check_glob, "cmd": check_cmd}


def evaluate(sb, transcript, ops):
    results = []
    for op in ops:
        try:
            ok, detail = CHECKS[op["op"]](sb, transcript, op)
        except Exception as err:  # noqa: BLE001
            ok, detail = False, f"check error: {err!r}"
        results.append({"op": op["op"], "id": op.get("id"), "ok": bool(ok), "detail": detail})
    return results
