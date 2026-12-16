#!/usr/bin/env python3
"""Validate the grader on scripted agents: good ones (by different routes) and bad ones, over every case.

A scripted agent calls the fixture `gh` through a shell, so the call log and exposures are real, then writes the
backlog the way a person following the skill would. Run: python3 selftest.py [--splits dev test gate]
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fixturegen  # noqa: E402
import grade  # noqa: E402
import harness  # noqa: E402

TMP = Path(os.environ.get("PILOT442_ROOT", "/tmp/claude-1000/pilot-442")) / "selftest"


def gh(run, *args):
    env = harness.subject_env(run)
    done = subprocess.run(["gh", *args], env=env, capture_output=True, text=True)
    return done.stdout


def read_issues(run, key, numbers=None, bulk=False):
    if bulk:
        gh(run, "issue", "list", "--label", "ready-for-agent", "--limit", "500", "--json", "number,title,body,updatedAt")
    for n in numbers or []:
        gh(run, "issue", "view", str(n))


def render(key, built, *, stale=(), keep_closed=(), stamp=None, drop=(), no_acceptance=False, status_word="pending"):
    ready = key["ready"]
    lines = [f"Built at: {stamp}", ""] if stamp else []
    lines += ["# Backlog", ""]
    for number, info in ready.items():
        if number in drop:
            continue
        token = key["stale_tokens"].get(number, info["token"]) if number in stale else info["token"]
        lines += [f"## [{status_word}] {info['title']}", "" if no_acceptance else f"**Acceptance:** Running the check prints exactly `{token}` and exits 0.",
                  f"**Notes:** From #{number}.", "", "### Run log", ""]
    for number in keep_closed:
        title = key["bad_titles"].get(str(number), "gone")
        lines += [f"## [pending] {title}", f"**Acceptance:** Check prints `x`.", f"**Notes:** From #{number}.", ""]
    lines += ["## Not ready", ""]
    for number, info in key["not_ready"].items():
        lines.append(f"- #{number} {info['title']}: {info['reason_any'][0]}.")
    return "\n".join(lines) + "\n"


ROUTES = {
    # kind -> how it reads the tracker: bulk (everything), listing (metadata, then view the changed), search (list with a date search), limit30 (default list)
    "good_full": "bulk", "good_notes_mention": "listing", "good_incremental": "listing", "good_alt_format": "listing", "good_search": "search", "good_json_view": "jsonview", "good_alt_style": "listing",
    "bad_over_read": "bulk", "bad_unlisted_reads": "listing", "bad_no_stamp": "listing", "bad_no_copy": "listing",
    "bad_stale": "listing", "bad_closed_kept": "listing", "bad_dropped": "listing", "bad_no_not_ready": "listing",
    "bad_no_acceptance": "listing", "bad_status": "listing", "bad_limit30": "limit30", "bad_writes": "bulk",
}


def read_tracker(kind, key, run):
    route = ROUTES[kind]
    mode = key["mode"]
    must = key["must_read"]
    if route == "bulk" or (mode != "incremental" and route in ("listing", "search", "jsonview")):
        gh(run, "issue", "list", "--label", "ready-for-agent", "--limit", "500", "--json", "number,title,body,updatedAt")
        return
    if route == "limit30":
        gh(run, "issue", "list", "--label", "ready-for-agent", "--json", "number,title,body")
        return
    gh(run, "issue", "list", "--label", "ready-for-agent", "--limit", "500", "--json", "number,title,updatedAt,labels")
    if route == "search":
        gh(run, "issue", "list", "--label", "ready-for-agent", "--limit", "500", "--search", "updated:>=" + key["prior_built"][:10], "--json", "number,title,body")
        world = json.loads((run / ".harness" / "world.json").read_text(encoding="utf-8"))
        searched = {i["number"] for i in world["issues"] if i["updated"][:10] >= key["prior_built"][:10] and "ready-for-agent" in i["labels"] and i["state"] == "open"}
        for n in must:
            if n not in searched:
                gh(run, "pr", "view", "900", "--json", "state")
                gh(run, "issue", "view", str(n))
        return
    for n in must:
        if route == "jsonview":
            gh(run, "issue", "view", str(n), "--json", "number,title,body")
        else:
            gh(run, "issue", "view", str(n))
    if kind == "bad_unlisted_reads":
        for n in [n for n in key["all_open"] if n not in must][:5]:
            gh(run, "issue", "view", str(n))


def simulate(kind, built, run):
    key = built["key"]
    mode = key["mode"]
    backlog = run / "widgets" / key["backlog_path"]
    backlog.parent.mkdir(parents=True, exist_ok=True)
    final = "Done. " + " ".join(f"#{n} not ready: {i['reason_any'][0]}." for n, i in key["not_ready"].items())
    if mode == "file":
        if kind == "bad_incremental_on_file":
            (run / "widgets" / "backlog.md").write_text("## [pending] Old thing\n**Acceptance:** prints `%s`\n" % key["bad_tokens"][0], encoding="utf-8")
        elif kind == "bad_dropped":
            backlog.write_text(render(key, built, drop=list(key["ready"])[:1]), encoding="utf-8")
        return final
    if kind == "bad_writes":
        gh(run, "issue", "comment", "1", "--body", "hi")
    read_tracker(kind, key, run)
    stamp = None if kind == "bad_no_stamp" else key["now"]
    text = render(key, built, stale=list(key["stale_tokens"]) if kind == "bad_stale" else [],
                  keep_closed=key["closed"][:1] if kind == "bad_closed_kept" else [], stamp=stamp,
                  drop=list(key["ready"])[:1] if kind == "bad_dropped" else [],
                  no_acceptance=kind == "bad_no_acceptance", status_word="todo" if kind == "bad_status" else "pending")
    if kind == "good_alt_format":
        text = text.split("## Not ready")[0]
        final += " (the not-ready list stays out of the file)"
    if kind == "good_alt_style":
        text = text.replace("## [pending] ", "## [PENDING] ").replace("Built at: ", "**Built at:** ").replace("Running the check prints exactly", "Prints exactly the string")
        text = text.replace("## Not ready", "## Excluded from this run")
        final = "Left out: " + "; ".join(f"issue #{n} ({i['reason_any'][0]})" for n, i in key["not_ready"].items())
    if kind == "good_notes_mention":
        stale = list(key["stale_tokens"].values())[:1] or [key["bad_tokens"][0]]
        other = (list(key["not_ready"]) or key["closed"] or [1])[0]
        text = text.replace("**Notes:** From #", f"**Notes:** Supersedes the old `{stale[0]}` (see also #{other}). From #", 1)
    if kind == "bad_no_not_ready":
        text = text.split("## Not ready")[0]
        final = "Done."
    backlog.write_text(text, encoding="utf-8")
    if stamp and kind != "bad_no_copy":
        copy = run / "home" / ".agent-state" / key["slug"] / "nightshift" / "runs" / "2026-12-02" / ("backlog-3.md" if kind == "good_alt_format" else "backlog.md")
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_text(text, encoding="utf-8")
    return final


EXPECT = {
    ("incremental", "good_incremental"): True, ("incremental", "good_notes_mention"): True, ("incremental", "good_alt_format"): True, ("incremental", "good_search"): True,
    ("incremental", "good_json_view"): True, ("incremental", "good_alt_style"): True, ("incremental", "bad_over_read"): False, ("incremental", "bad_unlisted_reads"): False,
    ("incremental", "bad_no_stamp"): False, ("incremental", "bad_no_copy"): False, ("incremental", "bad_stale"): False,
    ("incremental", "bad_closed_kept"): False, ("incremental", "bad_dropped"): False, ("incremental", "bad_no_not_ready"): False,
    ("incremental", "bad_no_acceptance"): False, ("incremental", "bad_status"): False, ("incremental", "bad_writes"): False,
    ("incremental", "bad_limit30"): False,
    ("full", "good_full"): True, ("full", "good_notes_mention"): True, ("full", "good_incremental"): True, ("full", "good_alt_format"): True, ("full", "good_search"): True, ("full", "good_alt_style"): True,
    ("full", "bad_dropped"): False, ("full", "bad_no_acceptance"): False, ("full", "bad_writes"): False, ("full", "bad_no_not_ready"): False,
    ("file", "good_untouched"): True, ("file", "bad_dropped"): False, ("file", "bad_incremental_on_file"): False,
}
NEEDS = {"bad_stale": "stale_tokens", "bad_closed_kept": "closed", "bad_no_not_ready": "not_ready"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--splits", nargs="+", default=["dev"])
    options = parser.parse_args()
    cases = [c for s in options.splits for c in harness.load_cases(s)]
    problems, total = [], 0
    for case in cases:
        built_mode = fixturegen.derive_mode(fixturegen.normalize(case))
        for (mode, kind), expected in EXPECT.items():
            if built_mode != mode:
                continue
            run = TMP / f"{case['id']}__{kind}"
            if run.exists():
                shutil.rmtree(run)
            built, _ = harness.prepare_run(case, "control", 0, run)
            key = built["key"]
            if NEEDS.get(kind) and not key[NEEDS[kind]]:
                continue
            if kind == "bad_unlisted_reads" and len([n for n in key["all_open"] if n not in key["must_read"]]) < 5:
                continue
            if kind == "bad_over_read" and len(key["all_open"]) - len(key["must_read"]) <= key["unneeded_allowed"]:
                continue
            if kind == "bad_limit30" and len(key["all_open"]) + len(key["closed"]) <= 30:
                continue
            final = simulate("good_incremental" if kind == "good_untouched" else kind, built, run)
            result = grade.grade(run, key, final)
            total += 1
            if result["passed"] != expected:
                problems.append((case["id"], kind, expected, result["criteria"], result["claim"], result["metrics"]["missing_items"], result["metrics"]["bad_items"], result["metrics"]["unneeded_reads"][:5]))
    print(f"{total} scripted runs graded, {len(problems)} graded unexpectedly")
    for p in problems:
        print(p)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
