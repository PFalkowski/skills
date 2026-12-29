#!/usr/bin/env python3
"""Measure the prefix cost of each arm: the input tokens of one fixed one-turn prompt under each arm's system prompt.

The difference between two arms is what the change costs or saves per context, exact to the token, because the rest of
the prompt is identical. "route/a+<entry>" is arm A with only that entry's line changed to B's: its saving alone.
Runs in an empty folder under /tmp/claude-<uid> with no tools and safe mode.

  python3 measure.py --state <dir> [--model claude-opus-5-5]
"""
import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

import run
import surface

PAIRS = [("route", "a"), ("route", "b"), ("route", "control"), ("fold1", "a"), ("fold1", "b"), ("fold1", "c"),
         ("fold2", "a"), ("fold2", "b"), ("fold2", "c")]


def tokens(claude, model, system, work):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "ANTHROPIC", "MISE", "BASH_FUNC"))}
    env.update({"DISABLE_AUTOUPDATER": "1", "DISABLE_UPDATES": "1"})
    done = subprocess.run([str(claude), "-p", "--safe-mode", "--tools", "", "--model", model, "--no-session-persistence",
                           "--append-system-prompt-file", str(system), "--output-format", "json", "Reply with the single word ok."],
                          cwd=work, env=env, capture_output=True, text=True, timeout=300)
    out = json.loads(done.stdout)
    usage = out["usage"]
    return usage["input_tokens"] + usage.get("cache_creation_input_tokens", 0) + usage.get("cache_read_input_tokens", 0), out.get("total_cost_usd")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--state", required=True, type=Path)
    p.add_argument("--model", default="claude-opus-5-5")
    options = p.parse_args()
    options.state.mkdir(parents=True, exist_ok=True)
    claude = run.binary(options.state)
    root = Path(f"/tmp/claude-{os.getuid()}") / "skill-surface"
    root.mkdir(parents=True, exist_ok=True)
    result, spent = {}, 0.0
    with tempfile.TemporaryDirectory(prefix="measure-", dir=root) as tmp:
        work = Path(tmp)
        a, b = surface.system_prompt("route", "a", "\n"), surface.system_prompt("route", "b", "\n")
        changed = [(x, y) for x, y in zip(a.splitlines(), b.splitlines()) if x != y]
        singles = {f"a+{x[2:].split(':', 1)[0]}": a.replace(x, y) for x, y in changed}
        for suite, arm in PAIRS + [("route", name) for name in singles]:
            system = work / f"{suite}-{arm}.md"
            text = singles[arm] if arm in singles else surface.system_prompt(suite, arm, "\n")
            system.write_text(text, encoding="utf-8")
            count, cost = tokens(claude, options.model, system, work)
            result[f"{suite}/{arm}"] = count
            spent += cost or 0.0
            print(suite, arm, count, flush=True)
    result["spent_usd"] = round(spent, 4)
    (options.state / "prefix-tokens.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
