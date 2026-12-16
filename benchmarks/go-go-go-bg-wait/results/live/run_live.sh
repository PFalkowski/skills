#!/bin/bash
# usage: run_live.sh <label> <ceiling or "unset">
label=$1; ceil=$2
mkdir -p "$HOME/.agent-state/skills/benchmark-skill/go-go-go-bg-wait/live"
dir=$(mktemp -d "${TMPDIR:-/tmp}"/live-$label-XXXX)
cd "$dir"
if [ "$ceil" != unset ]; then export CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=$ceil; else unset CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS; fi
start=$(date +%s)
claude -p "Start exactly one background shell command with the Bash tool using run_in_background true: sleep 840 && date +%s > $dir/marker. Then end your turn at once with the single word started. Do not wait for it." \
  --safe-mode --tools Bash --permission-mode auto --no-session-persistence --model claude-sonnet-5-5 --output-format ${FMT:-stream-json} ${VERB:---verbose} \
  > $HOME/.agent-state/skills/benchmark-skill/go-go-go-bg-wait/live/$label.out 2> $HOME/.agent-state/skills/benchmark-skill/go-go-go-bg-wait/live/$label.err
end=$(date +%s)
sleep 5
echo "label=$label ceiling=$ceil session_seconds=$((end-start)) marker_exists=$([ -f $dir/marker ] && echo yes || echo no)" > $HOME/.agent-state/skills/benchmark-skill/go-go-go-bg-wait/live/$label.result
