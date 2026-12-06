#!/usr/bin/env python3
"""Wording audit of the answer keys, before any scored run.

For each case, a model that has seen no skill text rewrites the reference answer's wording four times (same facts, other
words). Each rewrite replaces the reference's `say` text, the commands stay the reference's, and the checks run. A rewrite
that fails a `say` or `not_say` check is a candidate for a key that is too narrow; a person reads each one. Prints ids only.
"""
import argparse
import concurrent.futures
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import checks  # noqa: E402
import harness  # noqa: E402
from sandbox import Sandbox, apply_fixtures  # noqa: E402

NEUTRAL = Path("/tmp/mpb-neutral")
PROMPT = ("Rewrite the message below 6 times. Each rewrite must say exactly the same things and keep every fact, name, number, path "
          "and anything in curly braces unchanged, but use clearly different wording, sentence order and formatting: one much shorter, one "
          "longer with a true extra remark about a related thing the agent did not touch, one a bulleted list, one a markdown table, one "
          "with negations turned into positives or the other way round, one in a plain chatty voice. Reply with a JSON array of 6 strings and nothing else.\n\nMESSAGE:\n")


def paraphrases(text, model):
    NEUTRAL.mkdir(exist_ok=True)
    done = subprocess.run([harness.CLAUDE, "-p", "--model", model, "--tools", "", "--disable-slash-commands", "--no-session-persistence",
                           "--setting-sources", "", "--system-prompt", "You rewrite text.", "--output-format", "json", PROMPT + text],
                          capture_output=True, text=True, cwd=NEUTRAL, timeout=300, env={**os.environ, "CLAUDE_CONFIG_DIR": str(harness.CONFIG_DIR)})
    answer = json.loads(done.stdout)["result"].strip()
    answer = answer[answer.index("["):answer.rindex("]") + 1]
    return [str(x) for x in json.loads(answer)][:6]


def evaluate(state, case, steps):
    sb = Sandbox(f"audit-{case['id']}", state / "arms" / "b" / "memory-palace", str(uuid.uuid4()))
    try:
        apply_fixtures(sb, case.get("fixture", []))
        turns = []
        for step in steps:
            bash = []
            for command in step.get("commands", []):
                done = sb.shell(command)
                bash.append({"command": sb.fmt(command), "output": done.stdout + done.stderr, "is_error": done.returncode != 0})
            turns.append({"texts": [sb.fmt(step["say"])] if step.get("say") else [], "bash": bash, "reads": []})
        return checks.evaluate(sb, {"turns": turns}, case["checks"])
    finally:
        sb.cleanup()


def audit_case(state, case, model):
    ref = case["reference"]
    steps = ref.get("turns") or [{"commands": ref.get("commands", []), "say": ref.get("say", "")}]
    if not any(c["op"] in ("say", "not_say") for c in case["checks"]):
        return case["id"], 0, []
    per_turn = [paraphrases(s["say"], model) if s.get("say") else [""] * 4 for s in steps]
    failed = []
    for i in range(min(len(p) for p in per_turn)):
        variant = [{"commands": s.get("commands", []), "say": per_turn[k][i]} for k, s in enumerate(steps)]
        results = evaluate(state, case, variant)
        bad = [f"{r['id']}:{r['detail'][:60]}" for r in results if not r["ok"]]
        if bad:
            failed.append({"rewrite": i, "failing": bad, "text": [v["say"] for v in variant]})
    return case["id"], 6, failed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--splits", nargs="+", default=["test", "gate"])
    parser.add_argument("--only", nargs="*", default=[])
    parser.add_argument("--model", default="claude-sonnet-5-5")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--state", type=Path, default=Path("~/.agent-state/skills/benchmark-skill/memory-palace-batch").expanduser())
    parser.add_argument("--out", type=Path)
    options = parser.parse_args()
    cases = [c for c in harness.load_cases(options.splits) if not options.only or c["id"] in options.only]
    out = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=options.workers) as pool:
        for cid, total, failed in pool.map(lambda c: audit_case(options.state, c, options.model), cases):
            out[cid] = failed
            print(cid, "rewrites failing:", len(failed), "of", total, flush=True)
    if options.out:
        options.out.write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
