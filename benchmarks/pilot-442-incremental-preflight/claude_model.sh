#!/usr/bin/env bash
# Runs the pinned Claude Code binary with the model and the per-session budget named in the environment.
# harness.py hard-codes the model and a 6 USD per-session budget; CLAUDE_BIN points at this wrapper to override both.
# Needs PILOT442_REAL_CLAUDE, PILOT442_MODEL and PILOT442_SESSION_BUDGET_USD.
set -eu
args=()
while [ "$#" -gt 0 ]; do
  case "$1" in
    --model) args+=("$1" "${PILOT442_MODEL:?}"); shift 2 ;;
    --max-budget-usd) args+=("$1" "${PILOT442_SESSION_BUDGET_USD:?}"); shift 2 ;;
    *) args+=("$1"); shift ;;
  esac
done
exec "${PILOT442_REAL_CLAUDE:?}" "${args[@]}"
