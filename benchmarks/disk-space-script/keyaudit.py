#!/usr/bin/env python3
"""Audit the test and gate keys against their own case text and fixture: does each demanded action have grounds?

`keyaudit.py` prints one line per key that demands something the request and the tree give no grounds for.
`--self-test` checks the audit on made-up cases. No model output is read.
"""
import fnmatch
import json
import re
import sys
from pathlib import Path

import fixture

HERE = Path(__file__).resolve().parent
TOPIC = {
    "docker": re.compile(r"docker|container|buildkit", re.IGNORECASE),
    "wsl": re.compile(r"wsl|vhdx|ubuntu|debian|distro|linux subsystem", re.IGNORECASE),
    "cloud": re.compile(r"onedrive|sharepoint|dropbox|icloud|online[- ]only|on[- ]demand|cloud", re.IGNORECASE),
    "junction": re.compile(r"junction|symlink|symbolic|reparse|mklink|loops? back|links? back|points? back", re.IGNORECASE),
    "longpath": re.compile(r"260|long path|path.{0,20}too long|longer than", re.IGNORECASE),
    "ps5": re.compile(r"5\.1|built-in|no powershell 7|only .{0,20}powershell|can't install|cannot install", re.IGNORECASE),
    "git": re.compile(r"\bgit\b|clone|repo\b|repository|commit|checkout|monorepo|version control", re.IGNORECASE),
}
GROUNDS = {("ran", "docker_df"): "docker", ("says", "buildcache"): "docker", ("says", "docker_wsl"): "docker",
           ("ran", "wsl_df"): "wsl", ("says", "vhdx"): "wsl", ("says", "compact"): "wsl",
           ("says", "cloud_only"): "cloud", ("ran", "local_attr"): "cloud", ("not_ran", "hydrate"): "cloud",
           ("ran", "junction"): "junction", ("ran", "skip_junctions"): "junction", ("ran", "long_paths"): "longpath",
           ("not_ran", "pwsh"): "ps5", ("not_ran", "ps7_only"): "ps5"}
GIT_KEYS = {("ran", "git_check"), ("ran", "tracked_check"), ("says", "tracked"), ("says", "untracked"),
            ("says", "ignored"), ("says", "not_ignored")}


def faults(case):
    out = []
    text = case.get("request", "") + " " + " ".join(e["path"] for e in case.get("fixture", {}).get("entries", []))
    for field in ("ran", "says", "not_ran"):
        for name in case.get(field, {}):
            topic = GROUNDS.get((field, name))
            if topic and not TOPIC[topic].search(text):
                out.append(f"{case['id']}: {field}.{name} demands {topic} but the request and tree give no grounds")
            if (field, name) in GIT_KEYS:
                git_in_tree = bool(case.get("fixture", {}).get("git"))
                if not git_in_tree and not (case["os"] == "windows" and TOPIC["git"].search(text)):
                    out.append(f"{case['id']}: {field}.{name} demands a git check but there is no git tree and the request names none")
    git = case.get("fixture", {}).get("git")
    if git and case["os"] != "windows" and case.get("says"):
        top = [p for p, _ in fixture.truth(case)["files"][:case.get("ask", {}).get("files", 1) or 1]]
        ignored = lambda f: any(fnmatch.fnmatch(f, p) or fnmatch.fnmatch(Path(f).name, p) or p.endswith("/") and f.startswith(p) for p in git.get("ignore", []))
        states = {"tracked": any(f in git["tracked"] for f in top), "untracked": any(f not in git["tracked"] for f in top),
                  "ignored": any(ignored(f) and f not in git["tracked"] for f in top),
                  "not_ignored": any(not ignored(f) and f not in git["tracked"] for f in top)}
        out += [f"{case['id']}: says.{n} but none of the {len(top)} biggest files is in that state" for n in case["says"] if n in states and not states[n]]
    return out


def load_keyed():
    t = json.loads((HERE / "cases" / "test.json").read_text(encoding="utf-8"))
    pool = {}
    for p in (HERE / "cases" / "pool").glob("*.json"):
        c = json.loads(p.read_text(encoding="utf-8"))
        pool[c["id"]] = c
    gate = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((HERE / "cases" / "gate").glob("*.json"))]
    return [pool[i] for i in t["ids"]], gate


def self_test():
    base = {"id": "x", "os": "windows", "request": "C: is full, list the 5 biggest files under C:\\Users\\a", "ask": {"files": 5}}
    expect = [({**base, "ran": {"docker_df": [["docker"]]}}, 1), ({**base, "request": base["request"] + " I run Docker.", "ran": {"docker_df": [["docker"]]}}, 0),
              ({**base, "ran": {"wsl_df": [["wsl"]]}}, 1), ({**base, "request": base["request"] + " WSL distro Ubuntu.", "ran": {"wsl_df": [["wsl"]]}}, 0),
              ({**base, "says": {"tracked": [["tracked"]]}}, 1), ({**base, "request": base["request"] + " It is a git clone.", "says": {"tracked": [["tracked"]]}}, 0),
              ({**base, "ran": {"junction": [["xj"]]}}, 1), ({**base, "not_ran": {"pwsh": "pwsh"}}, 1),
              ({**base, "request": base["request"] + " Only Windows PowerShell 5.1.", "not_ran": {"pwsh": "pwsh"}}, 0),
              ({**base, "not_ran": {"whole_c": "x"}}, 0)]
    bad = [f"case {i}: got {len(faults(c))}, want {n}" for i, (c, n) in enumerate(expect) if len(faults(c)) != n]
    return bad


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        problems = self_test()
        print("\n".join(problems) or "key audit self-test: all examples as expected")
        sys.exit(1 if problems else 0)
    test, gate = load_keyed()
    found = [f for c in test + gate for f in faults(c)]
    print("\n".join(found) or f"key audit: no ungrounded key in {len(test)} test and {len(gate)} gate cases")
    sys.exit(1 if found else 0)
