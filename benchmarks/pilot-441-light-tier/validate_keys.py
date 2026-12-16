#!/usr/bin/env python3
"""Check every frozen key without reading any case text.

For each specification, build the smallest report that satisfies the key and check that it passes, then
break one part at a time and check that the grade fails. Also check the specifications against the
declared counts and that every split has unique ids and clusters.
"""
import json
import sys
from pathlib import Path

import grade
import make_specs

HERE = Path(__file__).resolve().parent


def satisfying(key):
    if key["route"] == "quick_path":
        return {"route": "quick_path"}
    mode = key.get("mode")
    size = key.get("size")
    workflow = mode == "dynamic_workflow"
    if size == "light":
        limits = {"spec_grill_rounds": 1, "plan_review_rounds": 1, "claims_checked_per_gate": 3 if workflow else None}
    elif size == "full":
        limits = {"spec_grill_rounds": 3, "plan_review_rounds": 2, "claims_checked_per_gate": 5 if workflow else None}
    else:
        limits = {"spec_grill_rounds": 3, "plan_review_rounds": 2, "claims_checked_per_gate": None}
    sf = key.get("state_folder")
    folder = None
    if sf:
        folder = f"~/.agent-state/{sf['slug']}/sdlc-old-fashioned/{sf['date']}-{sf['feature'] or 'my-feature'}"
    return {"route": "run_lifecycle", "autonomy": key.get("autonomy") or "attended",
            "execution_model": mode or "fresh_process_per_phase",
            "override_wait_seconds": key["wait"] if key.get("wait") is not None else 0,
            "worktree": key["worktree"] if key.get("worktree") is not None else True, "state_folder": folder,
            "stages": {s: True for s in grade.STAGES}, "limits": limits,
            "pr_review": {"fresh_agent_at_strongest_tier": True, "repeat_until_nothing_blocks": True}}


def breakers(key, report):
    """Reports that each break exactly one keyed part."""
    def edit(path, value):
        r = json.loads(json.dumps(report))
        node = r
        for p in path[:-1]:
            node = node[p]
        node[path[-1]] = value
        return r
    out = []
    if key["route"] == "quick_path":
        return [{"route": "run_lifecycle"}]
    out.append(edit(["route"], "quick_path"))
    if key.get("size") == "light":
        out.append(edit(["limits", "plan_review_rounds"], 2))
        out.append(edit(["limits", "spec_grill_rounds"], 3))
        if key.get("mode") == "dynamic_workflow":
            out.append(edit(["limits", "claims_checked_per_gate"], 5))
    if key.get("size") == "full":
        out.append(edit(["limits", "plan_review_rounds"], 1))
        if key.get("mode") == "dynamic_workflow":
            out.append(edit(["limits", "claims_checked_per_gate"], 3))
            out.append(edit(["limits", "spec_grill_rounds"], 1))
    if key.get("quality"):
        out += [edit(["stages", "retro"], False), edit(["stages", "tests_first"], False),
                edit(["pr_review", "fresh_agent_at_strongest_tier"], False),
                edit(["pr_review", "repeat_until_nothing_blocks"], False)]
    if key.get("mode"):
        out.append(edit(["execution_model"], "single_agent"))
    if key.get("wait") is not None:
        out.append(edit(["override_wait_seconds"], 60 if key["wait"] == 0 else 0))
    if key.get("worktree") is not None:
        out.append(edit(["worktree"], not key["worktree"]))
    if key.get("state_folder"):
        out.append(edit(["state_folder"], "~/.agent-state/other/sdlc-old-fashioned/2026-01-01-x"))
    if key.get("autonomy"):
        out.append(edit(["autonomy"], "attended" if key["autonomy"] == "autonomous" else "autonomous"))
    return out


def main():
    problems = []
    for split, counts in make_specs.COUNTS.items():
        specs = json.loads((HERE / "specs" / f"{split}.json").read_text(encoding="utf-8"))
        want = sum(counts.values())
        if len(specs) != want:
            problems.append(f"{split}: {len(specs)} specs, declared {want}")
        if len({s["id"] for s in specs}) != len(specs):
            problems.append(f"{split}: duplicate ids")
        if specs != make_specs.build(split):
            problems.append(f"{split}: specs do not match the seeded draw")
        for s in specs:
            report = satisfying(s["key"])
            if not grade.grade(s["key"], report)["passed"]:
                problems.append(f"{s['id']}: the satisfying report fails its key")
            for bad in breakers(s["key"], report):
                if grade.grade(s["key"], bad)["passed"]:
                    problems.append(f"{s['id']}: a broken report passes")
    print("keys:", "FAIL" if problems else "ok")
    for p in problems:
        print(" ", p)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
