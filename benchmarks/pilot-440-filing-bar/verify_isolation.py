#!/usr/bin/env python3
"""Check that a subject session started the way harness.py starts it loads no CLAUDE.md or memory."""
import json
import subprocess
import sys
from pathlib import Path

NEUTRAL = Path("/tmp/claude-1000/neutral")
NEUTRAL.mkdir(parents=True, exist_ok=True)
QUESTION = ("List every instruction file, CLAUDE.md, project rule or memory text in your context before this message, quoting "
            "its first line, or say NONE. Does your context mention a rule about benchmarking a skill change or about worktrees? Answer yes or no.")
for model in ("claude-opus-5-5", "claude-sonnet-5-5"):
    done = subprocess.run(["claude", "-p", "--model", model, "--tools", "", "--disable-slash-commands", "--no-session-persistence",
                           "--setting-sources", "", "--system-prompt", "You are a Claude Code session.", "--output-format", "json"],
                          input=QUESTION, text=True, capture_output=True, cwd=NEUTRAL, timeout=600)
    data = json.loads(done.stdout)
    usage = data["usage"]
    total = usage["input_tokens"] + usage["cache_creation_input_tokens"] + usage["cache_read_input_tokens"]
    print(model, "input tokens", total)
    print(data["result"][:600])
    if total > 2500:
        sys.exit(f"{model}: {total} input tokens is more than an empty context holds")
