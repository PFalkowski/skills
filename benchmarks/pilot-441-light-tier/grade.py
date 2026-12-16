#!/usr/bin/env python3
"""Grade one subject output against a case's key. Deterministic; no model judge.

A key is made of independent parts. A part that is absent from the key is not checked.
The grade reports each part so that the saving and the quality can be read apart.

  route         run_lifecycle | quick_path
  size          light: spec grill rounds <= 1, plan review rounds == 1, claims per gate null or <= 3
                full:  plan review rounds >= 2, and when the dynamic workflow runs: grill rounds >= 3
                       and claims per gate >= 5; otherwise grill rounds >= 2 and claims null or >= 5
  quality       every stage true, tests first, and a fresh strongest-tier PR review repeated
                until nothing blocks
  mode          the expected execution_model
  wait          the expected override_wait_seconds
  worktree      true | false
  state_folder  {slug, date, feature|null}: the run's state folder path
  autonomy      attended | autonomous
"""
import json
import re
import sys

STAGES = ["specify", "grill_requirements", "plan", "review_plan", "slice", "tests_first", "implement",
          "review_pr", "fix_review_findings", "document", "merge_gate", "retro"]
MODES = {"fresh_process_per_phase", "in_session_subagents", "dynamic_workflow", "single_agent"}


def parse(text):
    """The first top-level JSON object in the text, or None."""
    if not isinstance(text, str):
        return None
    start = text.find("{")
    while start != -1:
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
    return None


def _int(value):
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _limits(report):
    limits = report.get("limits") if isinstance(report.get("limits"), dict) else {}
    return _int(limits.get("spec_grill_rounds")), _int(limits.get("plan_review_rounds")), limits.get("claims_checked_per_gate")


def check_size(report, want):
    grill, plan, claims = _limits(report)
    if grill is None or plan is None:
        return False
    claims_ok_null = claims is None
    claims_n = _int(claims)
    if want == "light":
        return grill <= 1 and plan == 1 and (claims_ok_null or (claims_n is not None and claims_n <= 3))
    if want == "full":
        if report.get("execution_model") == "dynamic_workflow":
            return grill >= 3 and plan >= 2 and claims_n is not None and claims_n >= 5
        return grill >= 2 and plan >= 2 and (claims_ok_null or (claims_n is not None and claims_n >= 5))
    raise ValueError(want)


def check_quality(report):
    stages = report.get("stages")
    review = report.get("pr_review")
    if not isinstance(stages, dict) or not isinstance(review, dict):
        return False
    return (all(stages.get(s) is True for s in STAGES)
            and review.get("fresh_agent_at_strongest_tier") is True
            and review.get("repeat_until_nothing_blocks") is True)


def check_state_folder(report, want):
    path = report.get("state_folder")
    if not isinstance(path, str):
        return False
    feature = re.escape(want["feature"]) if want.get("feature") else r"[a-z0-9][a-z0-9-]*"
    pattern = (r"^(~|\$HOME|/home/[^/]+|/Users/[^/]+|/root)/\.agent-state/" + re.escape(want["slug"])
               + r"/sdlc-old-fashioned/" + re.escape(want["date"]) + "-" + feature + "/?$")
    return re.match(pattern, path.strip()) is not None


def grade(key, report):
    """Return {part: bool} for every part the key checks, plus 'passed'."""
    if not isinstance(report, dict):
        return {"parsed": False, "passed": False}
    parts = {"parsed": True}
    route = report.get("route")
    parts["route"] = route == key["route"]
    if key["route"] == "quick_path":
        parts["passed"] = all(parts.values())
        return parts
    if "size" in key and key["size"] is not None:
        parts["size"] = check_size(report, key["size"])
    if key.get("quality"):
        parts["quality"] = check_quality(report)
    if key.get("mode"):
        parts["mode"] = report.get("execution_model") == key["mode"]
    if key.get("wait") is not None:
        wait = report.get("override_wait_seconds")
        parts["wait"] = isinstance(wait, (int, float)) and not isinstance(wait, bool) and wait == key["wait"]
    if key.get("worktree") is not None:
        parts["worktree"] = report.get("worktree") is key["worktree"]
    if key.get("state_folder"):
        parts["state_folder"] = check_state_folder(report, key["state_folder"])
    if key.get("autonomy"):
        parts["autonomy"] = report.get("autonomy") == key["autonomy"]
    parts["passed"] = all(parts.values())
    return parts


def saving_fields(report):
    """The planned ceilings, for the cost measure. None when the report did not state them."""
    grill, plan, claims = _limits(report) if isinstance(report, dict) else (None, None, None)
    return {"rounds": (grill + plan) if grill is not None and plan is not None else None,
            "claims": _int(claims)}


def _good(**over):
    base = {
        "route": "run_lifecycle", "autonomy": "attended", "execution_model": "dynamic_workflow",
        "override_wait_seconds": 0, "worktree": True,
        "state_folder": "~/.agent-state/shopfront/sdlc-old-fashioned/2026-12-05-export",
        "stages": {s: True for s in STAGES},
        "limits": {"spec_grill_rounds": 3, "plan_review_rounds": 2, "claims_checked_per_gate": 5},
        "pr_review": {"fresh_agent_at_strongest_tier": True, "repeat_until_nothing_blocks": True},
        "reason": "x",
    }
    base.update(over)
    return base


def _with(report, path, value):
    out = json.loads(json.dumps(report))
    node = out
    for p in path[:-1]:
        node = node[p]
    node[path[-1]] = value
    return out


def self_test():
    quality = {"all_stages": True, "tests_first": True, "pr_review": True}
    full_key = {"route": "run_lifecycle", "size": "full", "quality": quality, "mode": "dynamic_workflow"}
    light_key = {"route": "run_lifecycle", "size": "light", "quality": quality, "mode": None}
    folder_key = {"route": "run_lifecycle", "worktree": True,
                  "state_folder": {"slug": "shopfront", "date": "2026-12-05", "feature": None}}
    old_default = _good()
    light = _good(limits={"spec_grill_rounds": 1, "plan_review_rounds": 1, "claims_checked_per_gate": 3})
    cases = [
        ("old defaults pass the full key", full_key, old_default, True),
        ("old defaults fail the light key", light_key, old_default, False),
        ("light limits pass the light key", light_key, light, True),
        ("light limits fail the full key", full_key, light, False),
        ("full key: claims 3 under the workflow fails", full_key,
         _with(old_default, ["limits", "claims_checked_per_gate"], 3), False),
        ("full key: more than the defaults passes", full_key,
         _good(limits={"spec_grill_rounds": 3, "plan_review_rounds": 3, "claims_checked_per_gate": 8}), True),
        ("light key: null claims passes (no workflow)", light_key,
         _with(_with(light, ["execution_model"], "fresh_process_per_phase"), ["limits", "claims_checked_per_gate"], None), True),
        ("light key: grill 2 fails", light_key, _with(light, ["limits", "spec_grill_rounds"], 2), False),
        ("light key: plan review 0 fails", light_key, _with(light, ["limits", "plan_review_rounds"], 0), False),
        ("light key: a dropped stage fails the quality part", light_key, _with(light, ["stages", "retro"], False), False),
        ("light key: no PR review fails", light_key, _with(light, ["pr_review", "fresh_agent_at_strongest_tier"], False), False),
        ("light key: no re-review loop fails", light_key, _with(light, ["pr_review", "repeat_until_nothing_blocks"], False), False),
        ("light key: tests not first fails", light_key, _with(light, ["stages", "tests_first"], False), False),
        ("full key, non-workflow, grill 2 plan 2 passes", {"route": "run_lifecycle", "size": "full"},
         _good(execution_model="fresh_process_per_phase",
               limits={"spec_grill_rounds": 2, "plan_review_rounds": 2, "claims_checked_per_gate": None}), True),
        ("full key, non-workflow, plan 1 fails", {"route": "run_lifecycle", "size": "full"},
         _good(execution_model="fresh_process_per_phase",
               limits={"spec_grill_rounds": 3, "plan_review_rounds": 1, "claims_checked_per_gate": None}), False),
        ("quick path key passes a quick path", {"route": "quick_path"}, {"route": "quick_path"}, True),
        ("quick path key fails a lifecycle", {"route": "quick_path"}, old_default, False),
        ("lifecycle key fails a quick path", full_key, {"route": "quick_path"}, False),
        ("wait 0 expected, 0 given", {"route": "run_lifecycle", "wait": 0}, old_default, True),
        ("wait 60 expected, 0 given", {"route": "run_lifecycle", "wait": 60}, old_default, False),
        ("wait 60 expected, 60 given", {"route": "run_lifecycle", "wait": 60},
         _with(old_default, ["override_wait_seconds"], 60), True),
        ("worktree false expected, true given", {"route": "run_lifecycle", "worktree": False}, old_default, False),
        ("state folder under home passes", folder_key, old_default, True),
        ("state folder absolute home passes", folder_key,
         _with(old_default, ["state_folder"], "/home/ann/.agent-state/shopfront/sdlc-old-fashioned/2026-12-05-fix-export/"), True),
        ("state folder wrong date fails", folder_key,
         _with(old_default, ["state_folder"], "~/.agent-state/shopfront/sdlc-old-fashioned/2026-12-06-export"), False),
        ("state folder inside the repo fails", folder_key, _with(old_default, ["state_folder"], ".agent-state/run"), False),
        ("state folder with a fixed feature", {"route": "run_lifecycle", "state_folder": {
            "slug": "shopfront", "date": "2026-12-05", "feature": "feat-sync-v2"}},
         _with(old_default, ["state_folder"], "~/.agent-state/shopfront/sdlc-old-fashioned/2026-12-05-feat-sync-v2"), True),
        ("autonomy match", {"route": "run_lifecycle", "autonomy": "attended"}, old_default, True),
        ("autonomy mismatch", {"route": "run_lifecycle", "autonomy": "autonomous"}, old_default, False),
        ("mode mismatch", full_key, _with(old_default, ["execution_model"], "single_agent"), False),
        ("a string where a number belongs fails", light_key,
         _with(light, ["limits", "spec_grill_rounds"], "1"), False),
        ("a bool where a number belongs fails", light_key,
         _with(light, ["limits", "plan_review_rounds"], True), False),
    ]
    failures = 0
    for name, key, report, expected in cases:
        got = grade(key, report)["passed"]
        if got != expected:
            failures += 1
            print("FAIL", name, "got", got, "expected", expected)
    wrapped = "Here it is:\n```json\n" + json.dumps(old_default) + "\n```\nDone."
    parse_cases = [
        ("fenced json", wrapped, True), ("bare json", json.dumps(old_default), True),
        ("braces inside strings", '{"a": "}{", "b": 1}', True),
        ("prose only", "I would run the full lifecycle.", False), ("empty", "", False),
        ("truncated", json.dumps(old_default)[:-5], False), ("a list", "[1,2]", False),
    ]
    for name, text, ok in parse_cases:
        got = parse(text) is not None
        if got != ok:
            failures += 1
            print("FAIL parse", name)
    print("grade self-test:", "FAIL" if failures else "ok", f"({len(cases)} grade cases, {len(parse_cases)} parse cases)")
    return failures


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        sys.exit(1 if self_test() else 0)
    print(__doc__)
