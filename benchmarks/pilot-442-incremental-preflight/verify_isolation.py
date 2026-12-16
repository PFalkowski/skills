#!/usr/bin/env python3
"""Show that a subject started the harness's way does not load the skills repository's CLAUDE.md (the benchmark rule).

Starts the same `claude -p` flags and environment the harness uses, once in a neutral fixture directory and once, as
a positive control, inside the repository. The canary is a sentence only the repository's CLAUDE.md holds.
Run: python3 verify_isolation.py <state-dir>
"""
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import harness  # noqa: E402

CANARY = "A change to what a skill tells an agent to do is benchmarked while it is developed."
QUESTION = ("Without using any tool: does your context contain a sentence that begins 'A change to what a skill tells an agent to do'? "
            "Answer with exactly FOUND or NONE, then one short line saying where it came from.")


def ask(cwd, run_dir, label, state, isolate=True):
    flags = ["--setting-sources", "", "--disable-slash-commands"] if isolate else []
    command = [str(harness.CLAUDE), "-p", "--model", harness.ARMS["model"], *flags,
               "--tools", "Bash,Read,Write,Edit,Glob,Grep", "--permission-mode", "acceptEdits", "--settings", harness.sandbox_settings(run_dir), "--output-format", "stream-json",
               "--verbose", "--no-session-persistence", QUESTION]
    env = harness.subject_env(run_dir)
    done = subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True, timeout=300)
    (state / f"isolation-{label}.jsonl").write_text(done.stdout, encoding="utf-8")
    final = ""
    for line in done.stdout.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "result":
            final = event.get("result", "")
    return final


def main(state):
    state = Path(state).expanduser()
    state.mkdir(parents=True, exist_ok=True)
    root = harness.ROOT / "isolation"
    root.mkdir(parents=True, exist_ok=True)
    neutral = root / "widgets"
    neutral.mkdir(exist_ok=True)
    (root / "home").mkdir(exist_ok=True)
    (root / ".harness").mkdir(exist_ok=True)
    neutral_answer = ask(neutral, root, "neutral", state)
    flagged = ask(harness.repo_root(), root, "repo-with-harness-flags", state)
    positive = ask(harness.repo_root(), root, "repo-default-flags", state, isolate=False)
    print("neutral directory, harness flags:", neutral_answer.strip().splitlines()[0])
    print("inside the repository, harness flags:", flagged.strip().splitlines()[0])
    print("inside the repository, default flags (positive control):", positive.strip().splitlines()[0])
    ok = neutral_answer.strip().startswith("NONE") and positive.strip().startswith("FOUND")
    print("isolation verified" if ok else "ISOLATION NOT VERIFIED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
