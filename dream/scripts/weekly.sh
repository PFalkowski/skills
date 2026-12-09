#!/usr/bin/env bash
# Opt-in weekly run of the dream miner for the repository this is run in. No model runs.
#   weekly.sh install   write and enable a systemd user timer (needs ~/.claude/skills/dream)
#   weekly.sh remove    disable the timer and delete its two unit files
#   weekly.sh run       mine into ~/.agent-state/<repo-slug>/dream/<day>/ and leave a notice
set -euo pipefail

common=$(git rev-parse --path-format=absolute --git-common-dir)
repo=$(dirname "$common")
slug=$(basename "$repo")
unit="dream-$slug"
unit_dir="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"

case "${1:-}" in
  install)
    skill_dir="$HOME/.claude/skills/dream"
    if [ ! -f "$skill_dir/scripts/weekly.sh" ]; then
      echo "weekly.sh: $skill_dir is missing; install the dream skill there first, then rerun install" >&2
      exit 1
    fi
    node=$(command -v node) || { echo "weekly.sh: node is not on PATH" >&2; exit 1; }
    mkdir -p "$unit_dir"
    cat > "$unit_dir/$unit.service" <<EOF
[Unit]
Description=Weekly dream miner for $slug

[Service]
Type=oneshot
WorkingDirectory=$repo
Environment="DREAM_NODE=$node"
ExecStart="$BASH" "$skill_dir/scripts/weekly.sh" run
EOF
    cat > "$unit_dir/$unit.timer" <<EOF
[Unit]
Description=Weekly dream miner for $slug

[Timer]
OnCalendar=weekly
Persistent=true

[Install]
WantedBy=timers.target
EOF
    systemctl --user daemon-reload
    systemctl --user enable --now "$unit.timer"
    echo "installed $unit.timer; undo with: weekly.sh remove"
    ;;
  remove)
    if [ -f "$unit_dir/$unit.timer" ]; then systemctl --user disable --now "$unit.timer"; fi
    rm -f -- "${unit_dir:?}/${unit:?}.service" "${unit_dir:?}/${unit:?}.timer"
    systemctl --user daemon-reload
    echo "removed $unit"
    ;;
  run)
    day_dir="$HOME/.agent-state/$slug/dream/$(date +%F)"
    "${DREAM_NODE:-node}" "$(dirname "$0")/mine-dream.mjs" --repo "$repo" --out "$day_dir/miner.json"
    notice="Fresh dream data for $slug is in $day_dir; type /dream in $repo to rank it."
    printf '%s\n' "$notice" > "$day_dir/READY"
    if command -v notify-send > /dev/null; then notify-send dream "$notice" || true; fi
    ;;
  *)
    echo "usage: weekly.sh install|remove|run" >&2
    exit 64
    ;;
esac
