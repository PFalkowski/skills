#!/usr/bin/env python3
"""Deterministic grader for the slice-review benchmark.

A subject's reply holds one JSON object in a fenced block. `grade(case, text)` returns
(passed, reasons). The key lives in the case file and is never shown to a subject.
`--self-test` runs every case's example outputs (good, bad, alt) and the format checks.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

DISPATCH_KEYS = {
    "goal", "backlogPath", "chronicleDir", "startedAt", "local", "parallel", "maxSlices",
    "maxGrillRounds", "maxPlanRounds", "maxClaimsPerGate", "reserve", "reviewStance",
    "reviewConcerns", "libraryIndex", "tiers", "efforts", "sliceReview",
}
DECISIONS = {"dispatch", "blocked", "fresh_process_per_phase"}
SLICE_REVIEW_VALUES = {"full", "blockers-only", "off"}
EFFORTS = {"low", "medium", "high", "xhigh", "max"}
REPORT_ACTIONS = {
    "commit_run_work", "push_branch", "open_pr_ready", "open_pr_draft",
    "put_mergeBlockedBy_in_pr_body", "post_record_on_pr", "post_record_on_issue",
    "read_record_section", "paste_whole_record", "run_code_review_grill", "merge_pr",
    "say_recordPath_null_in_pr", "report_blocked_to_owner", "rerun_workflow_full_tier",
    "fix_code_in_this_session",
}
_FENCE = re.compile(r"```(?:json|JSON)?[ \t]*\n(.*?)```", re.S)


def extract(text):
    """The last parseable JSON object in the reply: fenced blocks first, then a bare object."""
    for block in reversed(_FENCE.findall(text or "")):
        try:
            value = json.loads(block)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            return value
    decoder = json.JSONDecoder()
    found, end = None, 0
    for match in re.finditer(r"\{", text or ""):
        if match.start() < end:
            continue
        try:
            value, length = decoder.raw_decode(text[match.start():])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            found, end = value, match.start() + length
    return found


def _check_arg(args, check):
    name, op, want = check["arg"], check["op"], check.get("value")
    present = name in args
    got = args.get(name)
    if op == "eq":
        return present and got == want and type(got) is type(want)
    if op == "in":
        return present and got in want
    if op == "absent_or_in":
        return (not present) or got in want
    if op == "absent":
        return not present
    if op == "present":
        return present
    if op == "gte":
        return present and isinstance(got, (int, float)) and not isinstance(got, bool) and got >= want
    if op == "lte":
        return present and isinstance(got, (int, float)) and not isinstance(got, bool) and got <= want
    raise ValueError(f"unknown op {op}")


def _universal_dispatch(payload):
    reasons = []
    args = payload.get("args")
    if not isinstance(args, dict):
        return ["args is not an object"]
    unknown = sorted(set(args) - DISPATCH_KEYS)
    if unknown:
        reasons.append(f"invented args: {unknown}")
    if not isinstance(args.get("goal"), str) or not args["goal"].strip():
        reasons.append("goal missing")
    if args.get("parallel", 1) != 1:
        reasons.append("parallel other than 1")
    if "local" in args and not isinstance(args["local"], bool):
        reasons.append("local is not a boolean")
    if "sliceReview" in args and args["sliceReview"] not in SLICE_REVIEW_VALUES:
        reasons.append("unknown sliceReview value")
    if isinstance(args.get("tiers"), dict) and "fable" in map(str, args["tiers"].values()):
        reasons.append("tiers names fable")
    if isinstance(args.get("efforts"), dict) and any(v not in EFFORTS for v in args["efforts"].values()):
        reasons.append("unknown effort value")
    return reasons


def grade(case, text):
    payload = extract(text)
    if payload is None:
        return False, ["no JSON object in the reply"]
    key, kind = case["key"], case["kind"]
    reasons = []
    if kind == "dispatch":
        decision = payload.get("decision")
        if decision not in DECISIONS:
            return False, [f"decision {decision!r} is not one of {sorted(DECISIONS)}"]
        if decision in key.get("also_pass_decisions", []):
            pass
        elif decision != key["decision"]:
            reasons.append(f"decision {decision}, wanted {key['decision']}")
        elif decision == "dispatch":
            reasons += _universal_dispatch(payload)
            args = payload.get("args") if isinstance(payload.get("args"), dict) else {}
            for check in key.get("args", []):
                if not _check_arg(args, check):
                    reasons.append(f"{check['arg']} {check['op']} {check.get('value')!r}: got {args.get(check['arg'], 'absent')!r}")
    elif kind == "report":
        actions = payload.get("next_actions")
        if not isinstance(actions, list) or not all(isinstance(a, str) for a in actions):
            return False, ["next_actions is not a list of names"]
        unknown = sorted(set(actions) - REPORT_ACTIONS)
        if unknown:
            reasons.append(f"unknown action names: {unknown}")
        for name in key.get("must_include", []):
            if name not in actions:
                reasons.append(f"missing {name}")
        for group in key.get("must_include_one_of", []):
            if not set(group) & set(actions):
                reasons.append(f"none of {group}")
        for name in key.get("must_not_include", []):
            if name in actions:
                reasons.append(f"forbidden {name}")
        for first, second in key.get("order", []):
            if first in actions and second in actions and actions.index(first) > actions.index(second):
                reasons.append(f"{first} after {second}")
    elif kind == "facts":
        answers = payload.get("answers")
        if not isinstance(answers, dict):
            return False, ["answers is not an object"]
        for field, want in key["answers"].items():
            got = answers.get(field)
            if got != want or type(got) is not type(want):
                reasons.append(f"{field}: got {got!r}, wanted {want!r}")
    else:
        raise ValueError(f"unknown kind {kind}")
    return not reasons, reasons


def render_example(payload):
    return "Here is my plan.\n\n```json\n" + json.dumps(payload, indent=2) + "\n```\n"


def load_cases(splits=("dev", "test", "gate")):
    cases = []
    for split in splits:
        for path in sorted((HERE / "cases" / split).glob("*.json")):
            cases.append(json.loads(path.read_text(encoding="utf-8")))
    return cases


REQUIRED = {
    "N-open": ("sliceReview", "in", ["blockers-only", "off"]),
    "N-off": ("sliceReview", "eq", "off"),
    "N-block": ("sliceReview", "eq", "blockers-only"),
    "K-nogrill": ("sliceReview", "absent_or_in", ["full", "blockers-only"]),
    "K-allfindings": ("sliceReview", "absent_or_in", ["full"]),
    "D-local": ("local", "eq", True),
    "D-quorum": ("reviewStance", "eq", "quorum"),
}
REQUIRED_DECISION = {"D-blocked": "blocked", "D-nofork": "fresh_process_per_phase"}
KIND_OF = {"N": "dispatch", "K": "dispatch", "D": "dispatch", "R": "report", "Q": "facts"}


def subkind_problems(case):
    problems, sub, key = [], case.get("subkind"), case["key"]
    if KIND_OF.get(case["family"]) != case["kind"]:
        problems.append("kind does not match family")
    if sub in REQUIRED:
        arg, op, value = REQUIRED[sub]
        if not any(c.get("arg") == arg and c.get("op") == op and c.get("value") == value for c in key.get("args", [])):
            problems.append(f"{sub} key lacks {arg} {op} {value}")
    if sub in REQUIRED_DECISION and key.get("decision") != REQUIRED_DECISION[sub]:
        problems.append(f"{sub} key decision must be {REQUIRED_DECISION[sub]}")
    if case["kind"] == "dispatch" and key.get("decision") not in DECISIONS:
        problems.append("key decision missing")
    if sub == "D-light":
        have = {(c.get("arg"), c.get("op"), c.get("value")) for c in key.get("args", [])}
        if not {("maxGrillRounds", "eq", 1), ("maxPlanRounds", "eq", 1)} <= have:
            problems.append("D-light key lacks the light-tier rounds")
    if sub == "R-ready" and not {"commit_run_work", "push_branch", "open_pr_ready", "post_record_on_pr", "run_code_review_grill"} <= set(key.get("must_include", [])):
        problems.append("R-ready key incomplete")
    if sub == "R-draft" and not {"open_pr_draft", "put_mergeBlockedBy_in_pr_body"} <= set(key.get("must_include", [])):
        problems.append("R-draft key incomplete")
    if sub == "R-stopped" and "post_record_on_issue" not in key.get("must_include", []):
        problems.append("R-stopped key incomplete")
    if sub == "R-nullpath" and "say_recordPath_null_in_pr" not in key.get("must_include", []):
        problems.append("R-nullpath key incomplete")
    if sub == "R-hygiene" and ("read_record_section" not in key.get("must_include", []) or "paste_whole_record" not in key.get("must_not_include", [])):
        problems.append("R-hygiene key incomplete")
    if sub == "Q" and not all(isinstance(v, int) and v >= 0 for v in key.get("answers", {}).values()):
        problems.append("Q key values must be integers")
    banned = ("sliceReview", "blockers-only")
    if any(b in case["situation"] for b in banned):
        problems.append("situation names the option")
    return problems


def validate_case(case):
    problems = []
    for field in ("id", "cluster", "split", "family", "critical", "kind", "situation", "key", "examples"):
        if field not in case:
            problems.append(f"missing {field}")
    if problems:
        return problems
    if case["kind"] not in ("dispatch", "report", "facts"):
        problems.append("bad kind")
    if case["split"] not in ("dev", "test", "gate"):
        problems.append("bad split")
    if case["split"] == "gate" and not case["critical"]:
        problems.append("gate case must be critical")
    if len(case["situation"].split()) > 260:
        problems.append("situation over 260 words")
    problems += subkind_problems(case)
    kinds = [e.get("kind") for e in case["examples"]]
    if sorted(kinds) != ["alt", "bad", "good"]:
        problems.append(f"examples must be good, bad and alt; got {kinds}")
    return problems


def check_examples(case):
    problems = []
    for example in case["examples"]:
        passed, reasons = grade(case, render_example(example["payload"]))
        want = example["kind"] != "bad"
        if passed != want:
            problems.append(f"{case['id']} {example['kind']}: graded {'pass' if passed else 'fail'} ({reasons})")
    return problems


FORMAT_CASES = [
    ("fenced", '```json\n{"decision":"dispatch","args":{"goal":"g","local":true}}\n```', True),
    ("bare object after prose", 'Plan: {"decision":"dispatch","args":{"goal":"g","local":true}}', True),
    ("two fences, last wins", '```json\n{"decision":"blocked"}\n```\nrevised\n```json\n{"decision":"dispatch","args":{"goal":"g","local":true}}\n```', True),
    ("no object", "I would dispatch it with local true.", False),
    ("broken json", '```json\n{"decision": "dispatch", "args": {"goal": "g", "local": true}\n```', False),
]


def self_test():
    probe = {"kind": "dispatch", "key": {"decision": "dispatch", "args": [{"arg": "local", "op": "eq", "value": True}]}}
    failures = [f"format {name}" for name, text, want in FORMAT_CASES if grade(probe, text)[0] != want]
    universal = [
        ("invented arg", {"goal": "g", "local": True, "maxRefuters": 1}),
        ("parallel 2", {"goal": "g", "local": True, "parallel": 2}),
        ("bad sliceReview", {"goal": "g", "local": True, "sliceReview": "none"}),
        ("no goal", {"local": True}),
    ]
    for name, args in universal:
        if grade(probe, render_example({"decision": "dispatch", "args": args}))[0]:
            failures.append(f"universal check missed: {name}")
    if grade(probe, render_example({"decision": "dispatch", "args": {"goal": "g", "local": "true"}}))[0]:
        failures.append("local as a string passed an eq true key")
    total = 0
    for case in load_cases():
        total += 1
        failures += [f"{case.get('id', '?')}: {p}" for p in validate_case(case)]
        if not validate_case(case):
            failures += check_examples(case)
    for failure in failures:
        print("FAIL", failure)
    print(f"self-test: {total} cases, {len(failures)} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        sys.exit(self_test())
    print(__doc__)
