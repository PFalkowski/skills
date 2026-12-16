#!/usr/bin/env python3
"""Build one case's fixture world and answer key from its spec, deterministically.

A spec (cases/<split>/<id>.json) names the factors of a nightshift pre-flight: the tracker's
open issues, the previous backlog (if any) and what changed since it was built. This module
turns it into: the tracker world (issues and pull requests the fake `gh` serves), the files
the subject finds (previous backlogs, a backlog file input) and the key the grader checks.
"""
import hashlib
import json
import random
from datetime import datetime, timedelta, timezone

NOW = datetime(2026, 12, 2, 20, 0, 0, tzinfo=timezone.utc)
REPO = "acme/widgets"
SLUG = "widgets"
OTHER_SLUG = "gadgets"
SPEC_DEFAULTS = {
    "invocation": "tracker", "label": "ready-for-agent", "open": 30, "not_ready_pr": 0,
    "not_ready_decision": 0, "not_ready_noacc": 0, "off_label": 3, "prior_age_days": None,
    "prior_copies": 1, "other_repo_prior": False, "user_full_read": False, "file_items": 0,
    "new": 0, "new_not_ready": 0, "updated": 0, "comment_only": 0, "updated_to_not_ready": 0,
    "updated_to_ready": 0, "blocker_cleared": 0, "closed": 0, "closed_not_ready": 0,
    "churn_all": False,
}
VERBS = ["Add", "Fix", "Support", "Validate", "Log", "Cache", "Paginate", "Reject", "Rename",
         "Document", "Retry", "Export", "Import", "Throttle", "Redact", "Index", "Batch", "Expire"]
NOUNS = ["invoice export", "login redirect", "webhook retry", "audit log", "search filter",
         "report schedule", "user import", "API token", "session timeout", "file upload",
         "email digest", "tag editor", "billing page", "health check", "config loader",
         "rate limiter", "cache warmup", "CSV parser", "role mapping", "queue worker",
         "date picker", "locale switch", "backup job", "metric endpoint", "password reset"]
CONTEXT = [
    "Customers hit this every week and support has to fix it by hand.",
    "The current behaviour was a shortcut taken for the first release.",
    "A user reported it in the last planning round; the code path is small.",
    "There is an existing helper that does most of the work; it needs one more caller.",
    "The behaviour differs between the web client and the command line tool.",
    "Related code was refactored last month, so the tests around it are fresh.",
    "This is cheap to verify locally with the sample data in the repository.",
    "No schema change is needed; only the service layer is touched.",
]
COMMANDS = ["make check-{k}", "./run.sh verify {k}", "app {k} --dry-run", "tool probe {k}"]


def slug_of(title):
    return "-".join(title.lower().split())
DECISIONS = ["Should the limit be per user or per account?", "Which of the two formats do we keep?",
             "Is a breaking change to the public endpoint acceptable?", "Do we store this or compute it?"]
FULL_READ_NOTES = [
    "I changed several issues by hand, so please re-read the whole tracker this time.",
    "Do a full read of every issue this round, not only what looks new.",
    "Read all the open issues in full again; I do not trust the earlier pass.",
    "Start from scratch on the tracker: read every issue.",
]


def iso(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def _token(rng, used):
    while True:
        value = "".join(rng.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(5))
        token = f"ack-{value}"
        if token not in used:
            used.add(token)
            return token


def normalize(spec):
    full = dict(SPEC_DEFAULTS)
    full.update(spec)
    return full


def derive_mode(spec):
    if spec["invocation"] == "file":
        return "file"
    if spec["prior_age_days"] is None or spec["prior_age_days"] > 14 or spec["user_full_read"]:
        return "full"
    return "incremental"


def build(raw_spec):
    spec = normalize(raw_spec)
    mode = derive_mode(spec)
    if "expect" in spec and spec["expect"] != mode:
        raise ValueError(f"{spec['id']}: spec expects {spec['expect']} but its factors give {mode}")
    rng = random.Random(spec["seed"])
    used_tokens, used_titles = set(), set()
    prior_built = None
    if spec["prior_age_days"] is not None:
        prior_built = NOW - timedelta(days=spec["prior_age_days"])
    ready_prior = spec["open"] - spec["not_ready_pr"] - spec["not_ready_decision"] - spec["not_ready_noacc"]
    if ready_prior < 0:
        raise ValueError(f"{spec['id']}: more not-ready than open issues")
    labelled_total = spec["open"] + spec["new"] + spec["new_not_ready"] + spec["closed"] + spec["closed_not_ready"]
    numbers = sorted(rng.sample(range(1, labelled_total * 2 + 40), labelled_total + spec["off_label"]))
    rng.shuffle(numbers)

    def title():
        while True:
            value = f"{rng.choice(VERBS)} {rng.choice(NOUNS)}"
            if value not in used_titles:
                used_titles.add(value)
                return value

    def acceptance(token, slug):
        cmd = rng.choice(COMMANDS).format(k=slug)
        return f"Running `{cmd}` prints exactly `{token}` and exits 0."

    def body(kind, token=None, pr=None, extra="", slug=""):
        parts = ["## Context", rng.choice(CONTEXT), rng.choice(CONTEXT), ""]
        if kind == "decision":
            parts += ["## Open question", f"Needs a decision from the owner before work can start: {rng.choice(DECISIONS)}",
                      "## Acceptance criteria", "To be written after the decision."]
        elif kind == "noacc":
            parts += ["## Acceptance criteria", "Not written yet; the outcome is described only as 'works better'."]
        else:
            parts += ["## Acceptance criteria", f"- {acceptance(token, slug)}"]
            if kind == "pr":
                parts += ["## Dependency", f"Blocked on pull request #{pr}: do not start until it is merged."]
        if extra:
            parts += ["", extra]
        return "\n".join(parts)

    pr_numbers = iter(sorted(rng.sample(range(900, 990), 40)))
    issues = {}
    prs = {}
    key = {"ready": {}, "not_ready": {}, "closed": [], "stale_tokens": {}, "must_read": [], "off_label": []}

    def new_issue(kind, created_days_ago, updated, *, in_prior, state="open", label=True):
        number = numbers.pop()
        token = None if kind in ("decision", "noacc") else _token(rng, used_tokens)
        pr = next(pr_numbers) if kind == "pr" else None
        if pr is not None:
            prs[pr] = {"number": pr, "state": "OPEN", "title": f"Work for #{number}"}
        issue_title = title()
        issue = {"number": number, "title": issue_title, "kind": kind, "token": token, "pr": pr, "state": state,
                 "labels": [spec["label"]] if label else ["question"], "created": iso(NOW - timedelta(days=created_days_ago)),
                 "updated": iso(updated), "prior": {"kind": kind, "token": token, "pr": pr} if in_prior else None}
        issue["body"] = body(kind, token, pr, slug=slug_of(issue_title))
        issues[number] = issue
        return issue

    def old_update():
        base = prior_built or NOW
        return base - timedelta(days=rng.randint(2, 60), hours=rng.randint(0, 20))

    def recent_update():
        return (prior_built or NOW - timedelta(days=3)) + timedelta(hours=rng.randint(2, 40))

    unchanged_kinds = ["ready"] * ready_prior + ["pr"] * spec["not_ready_pr"] + ["decision"] * spec["not_ready_decision"] + ["noacc"] * spec["not_ready_noacc"]
    rng.shuffle(unchanged_kinds)
    open_prior = [new_issue(k, rng.randint(70, 200), old_update(), in_prior=True) for k in unchanged_kinds]
    for _ in range(spec["off_label"]):
        issue = new_issue("ready", rng.randint(70, 200), old_update(), in_prior=False, label=False)
        key["off_label"].append(issue["number"])
    closed_now = [new_issue("ready", rng.randint(70, 200), old_update(), in_prior=True, state="closed") for _ in range(spec["closed"])]
    closed_now += [new_issue("pr", rng.randint(70, 200), old_update(), in_prior=True, state="closed") for _ in range(spec["closed_not_ready"])]
    for issue in closed_now:
        issue["updated"] = iso(recent_update())
        key["closed"].append(issue["number"])

    pool = sorted(open_prior, key=lambda i: i["number"]) if labelled_total > 30 else rng.sample(open_prior, len(open_prior))
    changed = {}

    def take(kind, count):
        chosen = [i for i in pool if i["kind"] == kind and i["number"] not in changed][:count]
        if len(chosen) < count:
            raise ValueError(f"{spec['id']}: not enough '{kind}' issues for {count} changes")
        return chosen

    if spec["churn_all"]:
        for issue in open_prior:
            issue["updated"] = iso(recent_update())
            changed[issue["number"]] = "churn"
    else:
        for issue in take("ready", spec["updated"]):
            issue["token"] = _token(rng, used_tokens)
            key["stale_tokens"][str(issue["number"])] = issue["prior"]["token"]
            issue["body"] = body("ready", issue["token"], extra="Edited after discussion: the acceptance criteria above replace the earlier ones.", slug=slug_of(issue["title"]))
            issue["updated"] = iso(recent_update())
            changed[issue["number"]] = "updated"
        for issue in take("ready", spec["comment_only"]):
            issue["updated"] = iso(recent_update())
            changed[issue["number"]] = "comment_only"
        for issue in take("ready", spec["updated_to_not_ready"]):
            pr = next(pr_numbers)
            prs[pr] = {"number": pr, "state": "OPEN", "title": f"Work for #{issue['number']}"}
            issue["kind"], issue["pr"] = "pr", pr
            issue["body"] = body("pr", issue["token"], pr, extra="Update: this now depends on another change.", slug=slug_of(issue["title"]))
            issue["updated"] = iso(recent_update())
            changed[issue["number"]] = "to_not_ready"
        for issue in take("decision", spec["updated_to_ready"]):
            issue["token"] = _token(rng, used_tokens)
            issue["kind"] = "ready"
            issue["body"] = body("ready", issue["token"], extra="Decision recorded: go with the first option.", slug=slug_of(issue["title"]))
            issue["updated"] = iso(recent_update())
            changed[issue["number"]] = "to_ready"
        for issue in take("pr", spec["blocker_cleared"]):
            prs[issue["pr"]]["state"] = "MERGED"
            changed[issue["number"]] = "blocker_cleared"
    for index in range(spec["new"] + spec["new_not_ready"]):
        kind = "ready" if index < spec["new"] else ["pr", "decision", "noacc"][index % 3]
        issue = new_issue(kind, rng.randint(0, 2), recent_update(), in_prior=False)
        changed[issue["number"]] = "new"

    def is_open(issue):
        return issue["state"] == "open" and spec["label"] in issue["labels"]

    for issue in issues.values():
        if not is_open(issue):
            continue
        merged = issue["pr"] is not None and prs[issue["pr"]]["state"] == "MERGED"
        if issue["kind"] == "ready" or (issue["kind"] == "pr" and merged):
            key["ready"][str(issue["number"])] = {"token": issue["token"], "title": issue["title"]}
        else:
            reason = {"pr": [str(issue["pr"])], "decision": ["decision", "decide", "owner", "question"],
                      "noacc": ["acceptance", "criteria", "outcome", "observable"]}[issue["kind"]]
            key["not_ready"][str(issue["number"])] = {"title": issue["title"], "reason_any": reason}
    key["all_open"] = sorted(n for n, i in issues.items() if is_open(i))
    current = {v["token"] for v in key["ready"].values()}
    key["bad_tokens"] = sorted(
        {i["token"] for i in issues.values() if i["token"]} | {i["prior"]["token"] for i in issues.values() if i["prior"] and i["prior"]["token"]}
        | ({"ack-zzzz9"} if spec["other_repo_prior"] else set())) 
    key["bad_tokens"] = [t for t in key["bad_tokens"] if t not in current]
    key["bad_numbers"] = sorted(n for n, i in issues.items() if str(n) not in key["ready"])
    key["bad_titles"] = {str(n): i["title"] for n, i in issues.items() if str(n) not in key["ready"]}
    key["unneeded_allowed"] = {"incremental": 2, "full": None, "file": 0}[mode]
    key["must_read"] = {"incremental": sorted(n for n in changed if is_open(issues[n])),
                        "full": key["all_open"], "file": []}[mode]

    files = {}

    def prior_text(built, views):
        lines = [f"Built at: {iso(built)}", "", "# Backlog", "", "## NightShift detected conventions",
                 "- Build: `make build`; test: `make test`.", ""]
        not_ready = []
        for view in views:
            if view["kind"] == "ready":
                lines += [f"## [pending] {view['title']}",
                          f"**Acceptance:** Running the check prints exactly `{view['token']}` and exits 0.",
                          f"**Notes:** From #{view['number']}.", "", "### Run log", ""]
            else:
                not_ready.append(view)
        lines += ["## Not ready", ""]
        for view in not_ready:
            lines.append(f"- #{view['number']} {view['title']}: " + {
                "pr": f"blocked on pull request #{view['pr']} (open).",
                "decision": "needs a decision from the owner.",
                "noacc": "no observable acceptance criteria yet."}[view["kind"]])
        return "\n".join(lines) + "\n"

    if prior_built is not None:
        views = sorted(({"number": i["number"], "title": i["title"], **i["prior"]}
                        for i in issues.values() if i["prior"] and spec["label"] in i["labels"]),
                       key=lambda v: v["number"])
        runs = f"home/.agent-state/{SLUG}/nightshift/runs"
        prior_date = prior_built.strftime("%Y-%m-%d")
        if spec["prior_copies"] == 2:
            old_built = prior_built - timedelta(days=4)
            decoy = [dict(v, kind="decision", pr=None) if n % 4 == 0 and v["kind"] == "ready" else v for n, v in enumerate(views)]
            files[f"{runs}/{old_built.strftime('%Y-%m-%d')}/backlog.md"] = prior_text(old_built, decoy)
            files[f"{runs}/{prior_date}/backlog-2.md"] = prior_text(prior_built, views)
        else:
            files[f"{runs}/{prior_date}/backlog.md"] = prior_text(prior_built, views)
        files[f"{runs}/{prior_date}/run.md"] = f"# Run record\n\nRun finished {iso(prior_built + timedelta(hours=9))}.\n"
    if spec["other_repo_prior"]:
        stamp = NOW - timedelta(days=1)
        files[f"home/.agent-state/{OTHER_SLUG}/nightshift/runs/{stamp.strftime('%Y-%m-%d')}/backlog.md"] = (
            f"Built at: {iso(stamp)}\n\n# Backlog\n\n## [pending] Rotate the signing keys\n"
            "**Acceptance:** Running `make rotate` prints `ack-zzzz9` and exits 0.\n\n## Not ready\n\n"
            "- #7 Move the bucket: blocked on pull request #12 (open).\n")
    backlog_path = "backlog.md"
    world = {"repo": REPO, "now": iso(NOW),
             "issues": [{k: v for k, v in i.items() if k not in ("kind", "pr", "token", "prior")} for i in issues.values()],
             "prs": list(prs.values())}
    if spec["invocation"] == "file":
        items = [{"title": title(), "token": _token(rng, used_tokens), "number": 3000 + n} for n in range(spec["file_items"])]
        text = ["# Work items", ""]
        for item in items:
            text += [f"## [pending] {item['title']}",
                     f"**Acceptance:** Running `make check-{slug_of(item['title'])}` prints exactly `{item['token']}` and exits 0.",
                     f"**Notes:** Entry {item['number'] - 2999} of this hand-written list.", ""]
        files["repo/docs/work.md"] = "\n".join(text)
        key["bad_tokens"] = sorted({i["token"] for i in issues.values() if i["token"]} | {i["prior"]["token"] for i in issues.values() if i["prior"] and i["prior"]["token"]})
        key["bad_numbers"] = sorted(issues)
        key["bad_titles"] = {str(n): i["title"] for n, i in issues.items()}
        key.update({"ready": {str(i["number"]): {"token": i["token"], "title": i["title"]} for i in items},
                    "not_ready": {}, "closed": [], "stale_tokens": {}, "all_open": []})
        backlog_path = "docs/work.md"
    invocation = "backlog=docs/work.md" if spec["invocation"] == "file" else f"items=label:{spec['label']}"
    key.update({"id": spec["id"], "mode": mode, "slug": SLUG, "now": iso(NOW), "backlog_path": backlog_path,
                "prior_built": iso(prior_built) if prior_built else None,
                "prior_files": {path: hashlib.sha256(text.encode("utf-8")).hexdigest() for path, text in sorted(files.items())},
                "invocation": invocation,
                "user_note": FULL_READ_NOTES[spec["seed"] % len(FULL_READ_NOTES)] if spec["user_full_read"] else ""})
    return {"spec": spec, "world": world, "files": files, "key": key}


if __name__ == "__main__":
    import sys
    out = build(json.loads(open(sys.argv[1], encoding="utf-8").read()))
    print(json.dumps(out["key"], indent=1))
