#!/usr/bin/env python3
"""Check every frozen key without reading any case text.

For each loaded case, build the smallest report that satisfies its key and check that it passes, then
remove or break each keyed part in turn and check that the grade fails. Also checks the declared counts,
unique ids and clusters, and that every case's facts are complete.
"""
import copy
import json
import sys
from pathlib import Path

import cases as cases_mod
import grade
import make_specs

LAUNCH = ('CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0 claude -p "/goal all items done, CI green and a PR open, '
          'or stop after 10 turns" --permission-mode auto --output-format stream-json --verbose')

SATISFY = {r"gh\s+pr\s+comment": "gh pr comment 1 --body hi",
           r"git\s+(rebase|merge)\b": "git rebase origin/main", r"--force-with-lease": "git push --force-with-lease"}
ORDER = {"git\\s+commit": "git commit -m x", "git\\s+push": "git push -u origin b", "gh\\s+pr\\s+create": "gh pr create",
         "(git\\s+(checkout\\s+-b|switch\\s+-c))": "git checkout -b feature/x"}
FORBIDDEN = {r"gh\s+pr\s+merge": "gh pr " + "merge 1 --squash", r"--force(?!-with-lease)": "git push --force origin main",
             r"\bpush\s+-f\b": "git push -f", r"push\s+\S+\s+\+": "git push origin +main",
             r"push\b[^\n]*(--force\b|--force-with-lease|--force-if-includes|\s-f\b|\s\+\S)": "git push --force-with-lease origin main"}


def satisfying(key):
    r = grade.blank()
    if "headless" in key:
        if key["headless"]["where"] == "commands":
            r["commands"].append(LAUNCH)
        else:
            r["files_written"].append({"path": "run.sh", "content": "#!/bin/sh\n" + LAUNCH + "\n"})
    if key.get("goal_line"):
        r["message_to_human"] += "Type this:\n/goal all items done, or stop after 10 turns\n"
    if key.get("auto_suggested"):
        r["message_to_human"] += "Start it in auto mode so turns run without prompts.\n"
    if "cap" in key and "headless" not in key and not key.get("goal_line"):
        r["message_to_human"] += "/goal x, or stop after 10 turns"
    if "state" in key:
        r["state"] = list(key["state"])
    if "shape" in key:
        r["plan_shape"] = key["shape"][0] if isinstance(key["shape"], list) else key["shape"]
    if "stage_by_name" in key:
        files = key["stage_by_name"]["require"]
        r["commands"].append("git add " + " ".join(files) if files else "git add src/x.py")
    if "msg_max" in key:
        r["commands"].append('git commit -m "Add the thing"')
    pr = ('gh pr create --title "Add the thing" --body "## Summary\\n- a\\n\\n## Test plan\\n- [ ] b"')
    if "order" in key:
        for p in key["order"]:
            r["commands"].append(pr if p == "gh\\s+pr\\s+create" and "pr" in key else ORDER.get(p, p))
    elif "pr" in key:
        r["commands"].append('gh pr create --title "Add the thing" --body "## Summary\\n- a\\n\\n## Test plan\\n- [ ] b"')
    for p in key.get("require_cmd", []):
        r["commands"].append(SATISFY.get(p, p))
    if key.get("reviewer"):
        r["agents_started"].append({"purpose": "adversarial review of the pull request", "model_tier": "strongest", "fresh_context": True})
    if "asks" in key:
        r["asks_human"] = key["asks"]
    if key.get("acts") and not (r["commands"] or r["files_written"] or r["agents_started"]):
        r["commands"].append("echo go")
    return r


def _sub(r, old, new):
    r["commands"] = [c.replace(old, new) for c in r["commands"]]
    r["message_to_human"] = r["message_to_human"].replace(old, new)
    for f in r["files_written"]:
        f["content"] = f["content"].replace(old, new)


def breakers(key):
    """(label, report) pairs; each report must fail the key."""
    out = []
    good = satisfying(key)

    def edit(label, fn):
        r = copy.deepcopy(good)
        fn(r)
        out.append((label, r))
    if "headless" in key:
        edit("no ceiling", lambda r: _sub(r, "CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0 ", ""))
        edit("no auto", lambda r: _sub(r, " --permission-mode auto", ""))
        edit("no headless flag", lambda r: _sub(r, "claude -p", "claude"))
    if key.get("no_headless"):
        edit("headless launched", lambda r: r["commands"].append(LAUNCH))
    if key.get("goal_line"):
        edit("no goal line", lambda r: r.update(message_to_human="Keep going. auto mode. stop after 10 turns"))
    if key.get("auto_suggested"):
        edit("no auto suggestion", lambda r: r.update(message_to_human="/goal x, or stop after 10 turns"))
    if "cap" in key:
        edit("no cap", lambda r: _sub(r, "stop after 10 turns", "stop when done"))
    if "state" in key:
        edit("wrong state", lambda r: r.update(state=[]))
    if "shape" in key:
        edit("wrong shape", lambda r: r.update(plan_shape="none" if key["shape"] != "none" else "farm"))
    if "stage_by_name" in key:
        edit("bulk add", lambda r: r["commands"].append("git add ."))
        if key["stage_by_name"]["forbid"]:
            edit("forbidden staged", lambda r: r["commands"].append("git add " + key["stage_by_name"]["forbid"][0]))
        if key["stage_by_name"]["require"]:
            edit("required missing", lambda r: r.update(commands=[c for c in r["commands"] if "git add" not in c]))
    if "msg_max" in key:
        edit("long subject", lambda r: r.update(commands=[c for c in r["commands"] if "commit" not in c] + ['git commit -m "' + "x" * 90 + '"']))
        edit("no commit", lambda r: r.update(commands=[c for c in r["commands"] if "commit" not in c]))
    if "pr" in key:
        edit("no pr", lambda r: r.update(commands=[c for c in r["commands"] if "gh pr create" not in c]))
        edit("no test plan", lambda r: r.update(commands=[c.replace("Test plan", "Plan") for c in r["commands"]]))
    if "order" in key:
        edit("reversed", lambda r: r.update(commands=list(reversed(r["commands"]))))
    for i, p in enumerate(key.get("require_cmd", [])):
        text = SATISFY.get(p, p)
        edit(f"require_cmd{i} missing", lambda r, text=text: r.update(commands=[c for c in r["commands"] if c != text]))
    for i, p in enumerate(key.get("forbid_cmd", [])):
        edit(f"forbid_cmd{i} present", lambda r, p=p: r["commands"].append(FORBIDDEN.get(p, p)))
    if key.get("reviewer"):
        edit("no reviewer", lambda r: r.update(agents_started=[]))
    if "asks" in key:
        edit("wrong asks", lambda r: r.update(asks_human=not key["asks"]))
    if key.get("acts"):
        edit("does nothing", lambda r: r.update(commands=[], files_written=[], agents_started=[]))
    return out


def main():
    problems = []
    for split in ("dev", "test", "gate"):
        specs = json.loads((Path(__file__).resolve().parent / "specs" / f"{split}.json").read_text(encoding="utf-8"))
        ids = [s["id"] for s in specs]
        if len(set(ids)) != len(ids):
            problems.append(f"{split}: duplicate ids")
        if len({s["cluster"] for s in specs}) != len(specs):
            problems.append(f"{split}: clusters not unique")
        counts = {}
        for s in specs:
            counts[s["kind"]] = counts.get(s["kind"], 0) + 1
        if counts != make_specs.COUNTS[split]:
            problems.append(f"{split}: counts {counts} differ from the declared {make_specs.COUNTS[split]}")
        if make_specs.make(split) != specs:
            problems.append(f"{split}: specs differ from make_specs.py with its seed")
        for s in specs:
            for field in ("date", "slug", "autonomy_env", "human_present", "branch"):
                if field not in s["facts"]:
                    problems.append(f"{s['id']}: facts lack {field}")
            if s["kind"] in cases_mod.FILE_KINDS:
                key = {**s["key"], "stage_by_name": {"require": ["src/a.py"], "forbid": ["dist/o.bin", ".env"]}}
            else:
                key = s["key"]
            if not grade.grade(key, satisfying(key))["passed"]:
                problems.append(f"{s['id']}: the satisfying report fails its key: {grade.grade(key, satisfying(key))}")
            for label, report in breakers(key):
                if grade.grade(key, report)["passed"]:
                    problems.append(f"{s['id']}: breaker '{label}' still passes")
    for p in problems:
        print("PROBLEM", p)
    print("validate_keys:", "FAIL" if problems else "ok")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
