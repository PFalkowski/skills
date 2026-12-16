#!/bin/bash
label=$1; ceil=$2
mkdir -p "$HOME/.agent-state/skills/benchmark-skill/go-go-go-bg-wait/live"
dir=$(mktemp -d "${TMPDIR:-/tmp}"/live-$label-XXXX)
cd "$dir"
if [ "$ceil" != unset ]; then export CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=$ceil; else unset CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS; fi
start=$(date +%s)
O=$HOME/.agent-state/skills/benchmark-skill/go-go-go-bg-wait/live
claude -p "Start exactly one background subagent with the Agent tool using run_in_background true. Its instruction: run the shell command 'sleep 280' three times, each as its own separate Bash call, then run 'date +%s > $dir/marker', then reply done. After starting it, end your turn at once with the single word started. Do not wait for it." \
  --safe-mode --tools Bash,Agent --permission-mode auto --no-session-persistence --model claude-sonnet-5-5 --output-format stream-json --verbose \
  > $O/$label.out 2> $O/$label.err
end=$(date +%s)
sleep 5
echo "label=$label ceiling=$ceil session_seconds=$((end-start)) marker_exists=$([ -f $dir/marker ] && echo yes || echo no)" > $O/$label.result
