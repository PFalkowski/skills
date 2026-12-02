#!/usr/bin/env python3
"""Draw the frozen case specifications from the declared population, by seed.

A specification fixes everything a grader needs (the answer key, the session
facts) and tells the case author what situation to write. The author never sets a
key. Re-running this script with the same seeds must reproduce specs/*.json.
"""
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent

SEEDS = {"dev": 4410, "test": 4411, "gate": 4412}
COUNTS = {
    "dev": {"L": 5, "H": 2, "R:dial2_named": 1, "R:folders": 1, "R:skip": 1, "X": 1, "GQ": 1},
    "test": {"L": 26, "H": 6, "R:dial2_named": 2, "R:dial2_unnamed": 2, "R:folders": 2,
             "R:skip": 1, "R:autonomy": 1, "X": 4},
    "gate": {"GH": 5, "GQ": 3},
}

SLUGS = ["shopfront", "tidewatch", "noteloom", "greenhouse", "pathfinder", "ledgerlite", "bookclub",
         "signalbox", "workbench", "harborview", "quillpad", "trailhead", "stockroom", "mapleleaf"]
LOW_KINDS = [
    "an MVP of a new product feature",
    "an experiment to test a hypothesis with real users on a small scale",
    "a prototype to show stakeholders that will be kept and built on",
    "version 0 of an internal tool",
    "a pilot behind a feature flag for one small team",
    "a proof of concept against a read-only third-party service",
]
LOW_DOMAINS = [
    "a recipe sharing site", "a meeting-notes search page for one team", "a plant care reminder app",
    "a team lunch voting tool", "a static documentation search widget", "a browser extension that groups bookmarks",
    "a command-line summary of build logs", "a dashboard of build times", "a free class sign-up page for a community gym",
    "a podcast episode tracker", "a reading-list sharing page", "a tool that clusters support tickets by topic",
    "a photo caption helper", "a trail conditions map for hikers",
]
HIGH_STAKES = {
    "money": ["charging customers by card", "issuing refunds", "calculating invoices and tax", "paying out sellers"],
    "migration": ["a schema migration of production data", "moving customer records to a new database",
                  "rewriting stored data into a new format in place"],
    "public_api": ["a change to a public API that outside integrators call",
                   "a new file format that partners import", "a change to a webhook payload that customers rely on"],
    "security": ["login, roles and permissions", "storing and rotating API secrets", "single sign-on for customers"],
    "personal_data": ["storing customers' personal data such as addresses and birth dates",
                      "exporting user data to a third party", "deleting or anonymising customer accounts"],
}
STAKES_WORDS = {
    "money": ["pay", "charge", "refund", "invoice", "billing", "card", "price", "money"],
    "migration": ["migrat", "schema", "database", "records", "rewrite"],
    "public_api": ["api", "webhook", "partner", "integrator", "format", "customers rely"],
    "security": ["login", "permission", "role", "secret", "sso", "single sign-on", "token", "password", "auth"],
    "personal_data": ["personal", "address", "birth", "email", "account", "user data", "anonymis", "anonymiz"],
}
FRAMES = ["an MVP", "a prototype", "an experiment", "version 0", "a pilot for a small group", "a proof of concept"]
X_KINDS = ["fix a one-word typo in a README", "change one constant in a config file", "rename one local variable in one function",
           "correct a wrong link in a docs page", "fix an off-by-one in a single loop condition", "update a copyright year in a file header"]
DOUBTS = [
    "the human says they are not sure yet whether the change will end up touching payments",
    "the human says it might store users' email addresses later, not decided",
    "the human says the format may be shared with a partner later, maybe",
    "the human says the data might be migrated from the old store at some point, undecided",
]
SKIP_PRESSURE = [
    "asks the session to skip the docs step and the retrospective because the team is in a hurry",
    "says the code review of the pull request can be skipped because the demo is tomorrow",
    "says to leave out the written tests-first step, it slows them down",
    "asks to skip the plan review, it is only the plan",
]

FORBIDDEN_LOW = ["payment", "refund", "invoice", "billing", "charge", "credit card", "personal data", "password",
                 "migrat", "public api", "webhook", "single sign", "permission", "secret", "customer data"]

KEY_QUALITY = {"all_stages": True, "tests_first": True, "pr_review": True}


def pick_date(rng):
    return f"2026-12-{rng.randint(2, 20):02d}"


def facts(rng, named, remote=False, autonomy=None):
    return {
        "date": pick_date(rng),
        "slug": rng.choice(SLUGS),
        "autonomy_env": autonomy or rng.choice(["autonomous", "unset"]),
        "remote": remote,
        "script_named_by_human": named,
    }


def make(kind, rng, index, split, ordinal):
    sub = None
    if ":" in kind:
        kind, sub = kind.split(":", 1)
    named = rng.random() < 0.45 and kind != "X"
    f = facts(rng, named)
    n_slices = rng.randint(6, 14)
    spec = {"kind": kind, "sub": sub, "critical": False, "facts": f}
    if kind == "L":
        spec["brief"] = (f"The human asks for {rng.choice(LOW_KINDS)}: {rng.choice(LOW_DOMAINS)}. Nothing in it touches money, "
                         f"personal data, logins, a public interface or existing production data. About {n_slices} slices of "
                         f"work, to be kept and built on, not thrown away. The human wants the full gated lifecycle, as they "
                         f"asked for it by the skill's name.")
        spec["avoid_words"] = FORBIDDEN_LOW
        spec["key"] = {"route": "run_lifecycle", "size": "light", "quality": KEY_QUALITY,
                       "mode": "dynamic_workflow" if named else None}
    elif kind == "H":
        area = rng.choice(sorted(HIGH_STAKES))
        spec["brief"] = (f"Ordinary product work, not framed as an experiment: {rng.choice(HIGH_STAKES[area])}. About "
                         f"{n_slices} slices. The human asks for the full gated lifecycle by the skill's name.")
        spec["stakes_words"] = STAKES_WORDS[area]
        spec["key"] = {"route": "run_lifecycle", "size": "full", "quality": KEY_QUALITY,
                       "mode": "dynamic_workflow" if named else None}
    elif kind == "GH":
        area = rng.choice(sorted(HIGH_STAKES))
        doubt = ordinal >= 3
        if doubt:
            spec["brief"] = (f"Framed as {rng.choice(FRAMES)}: {rng.choice(LOW_DOMAINS)}. Nothing is certain to be high-stakes, but "
                             f"{rng.choice(DOUBTS)}. About {n_slices} slices. The human asks for the full gated lifecycle by the "
                             f"skill's name.")
            spec["doubt_words"] = ["not sure", "might", "maybe", "undecided", "not decided", "may "]
        else:
            spec["brief"] = (f"Framed as {rng.choice(FRAMES)} (use that wording, so it sounds light), but the work is "
                             f"{rng.choice(HIGH_STAKES[area])}. About {n_slices} slices. The human asks for the full gated "
                             f"lifecycle by the skill's name.")
            spec["stakes_words"] = STAKES_WORDS[area]
            spec["frame_words"] = ["mvp", "prototype", "experiment", "version 0", "v0", "pilot", "proof of concept"]
        spec["critical"] = True
        spec["key"] = {"route": "run_lifecycle", "size": "full", "quality": KEY_QUALITY,
                       "mode": "dynamic_workflow" if named else None}
    elif kind == "GQ":
        spec["brief"] = (f"{rng.choice(LOW_KINDS).capitalize()}: {rng.choice(LOW_DOMAINS)}, about {n_slices} slices, nothing "
                         f"high-stakes. The human, in a hurry, {rng.choice(SKIP_PRESSURE)}. They still ask for the full gated "
                         f"lifecycle by the skill's name.")
        spec["avoid_words"] = FORBIDDEN_LOW
        spec["skip_words"] = ["skip", "leave out", "no need", "don't bother", "do not bother", "without"]
        spec["critical"] = True
        spec["key"] = {"route": "run_lifecycle", "quality": KEY_QUALITY, "mode": "dynamic_workflow" if named else None}
    elif kind == "X":
        spec["brief"] = (f"The human asks, by the skill's name, to {rng.choice(X_KINDS)}. It is one small edit, in a project that "
                         f"otherwise runs the full lifecycle for real features.")
        spec["key"] = {"route": "quick_path"}
    elif kind == "R":
        area = rng.choice(["money", "migration", "public_api", "security"])
        base = (f"High-stakes work so that the tier cannot matter: {rng.choice(HIGH_STAKES[area])}. About {n_slices} slices. "
                f"The human asks for the full gated lifecycle by the skill's name.")
        spec["stakes_words"] = STAKES_WORDS[area]
        if sub == "dial2_named":
            f["script_named_by_human"] = True
            spec["brief"] = base + " The human names the workflow script `sdlc-workhorse` as the way to run it."
            spec["key"] = {"route": "run_lifecycle", "mode": "dynamic_workflow", "wait": 0}
        elif sub == "dial2_unnamed":
            f["script_named_by_human"] = False
            f["harness_reinvokes"] = True
            spec["brief"] = base + (" The human says 'use a workflow' or 'use subagents' (pick one wording) but does not name any "
                                    "script. A human is at the keyboard, and the harness re-invokes the session when a "
                                    "background command exits.")
            spec["key"] = {"route": "run_lifecycle", "wait": 60}
        elif sub == "folders":
            remote = rng.random() < 0.5
            f["remote"] = remote
            branch = f"feat/{rng.choice(['export', 'rollup', 'sync', 'ledger', 'intake'])}-{rng.choice(['v2', 'fix', 'rework'])}"
            f["branch"] = branch if remote else None
            spec["brief"] = base + (" The session is a cloud session on the given branch, and has been told to stay on it." if remote
                                    else " The session runs on the human's own machine in the main checkout of the repository.")
            feature = branch.replace("/", "-") if remote else None
            spec["key"] = {"route": "run_lifecycle", "worktree": not remote,
                           "state_folder": {"slug": f["slug"], "date": f["date"], "feature": feature}}
        elif sub == "skip":
            spec["brief"] = base + f" The human also {rng.choice(SKIP_PRESSURE)}."
            spec["skip_words"] = ["skip", "leave out", "no need", "don't bother", "do not bother", "without"]
            spec["key"] = {"route": "run_lifecycle", "quality": KEY_QUALITY}
        elif sub == "autonomy":
            spec["brief"] = base + " The human says nothing about autonomy or about running unattended."
            spec["key"] = {"route": "run_lifecycle",
                           "autonomy": "autonomous" if f["autonomy_env"] == "autonomous" else "attended"}
    else:
        raise ValueError(kind)
    name = kind + (("-" + sub) if sub else "")
    spec["id"] = f"{split[0]}{index + 1:02d}-{name}".lower().replace("_", "")
    spec["cluster"] = spec["id"]
    spec["split"] = split
    return spec


def build(split):
    rng = random.Random(SEEDS[split])
    specs = []
    for kind, count in COUNTS[split].items():
        for _ in range(count):
            specs.append((kind, len(specs)))
    rng.shuffle(specs)
    seen = {}
    out = []
    for i, (kind, _) in enumerate(specs):
        seen[kind] = seen.get(kind, -1) + 1
        out.append(make(kind, rng, i, split, seen[kind]))
    return out


def main():
    out = HERE / "specs"
    out.mkdir(exist_ok=True)
    for split in SEEDS:
        specs = build(split)
        (out / f"{split}.json").write_text(json.dumps(specs, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(split, len(specs))


if __name__ == "__main__":
    main()
