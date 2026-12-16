#!/usr/bin/env bash
# Runs the pinned Claude Code binary with the model and the per-session budget named in the environment.
# harness.py hard-codes the model and a 6 USD per-session budget; CLAUDE_BIN points at this wrapper to override both.
# Needs PILOT442_REAL_CLAUDE, PILOT442_MODEL and PILOT442_SESSION_BUDGET_USD. Refuses (exit 97) any binary whose version is
# not the claude_version in arms.json, checked before every session. DISABLE_AUTOUPDATER=1 is Claude Code's own switch for
# its updater, set for this process tree only.
set -eu
here="$(dirname "$0")"
pinned="$(sed -n 's/.*"claude_version": *"\([^"]*\)".*/\1/p' "$here/arms.json")"
export DISABLE_AUTOUPDATER=1
actual="$("${PILOT442_REAL_CLAUDE:?}" --version | cut -d' ' -f1)"
if [ "$actual" != "$pinned" ]; then
  echo "Claude Code is $actual, the pin is $pinned" >&2
  exit 97
fi
args=()
while [ "$#" -gt 0 ]; do
  case "$1" in
    --model) args+=("$1" "${PILOT442_MODEL:?}"); shift 2 ;;
    --max-budget-usd) args+=("$1" "${PILOT442_SESSION_BUDGET_USD:?}"); shift 2 ;;
    *) args+=("$1"); shift ;;
  esac
done
exec "${PILOT442_REAL_CLAUDE}" "${args[@]}"
