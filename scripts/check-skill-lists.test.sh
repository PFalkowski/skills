#!/usr/bin/env bash
# Exercises check-skill-lists.sh against fixtures: matching lists pass; a skill missing from or extra in plugin.json or the README table fails.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CHECK="$ROOT/scripts/check-skill-lists.sh"

fail=0
expect_status() {
  local desc="$1" expected="$2" dir="$3" out status
  out=$(CHECK_SKILLS_ROOT="$dir" bash "$CHECK" 2>&1); status=$?
  if [ "$status" -ne "$expected" ]; then
    echo "FAIL: $desc -- expected exit $expected, got $status"
    echo "$out"
    fail=$((fail + 1))
  fi
}

TMP=$(mktemp -d)
trap 'rm -rf "${TMP:?}"' EXIT

make_tree() {
  local d="$1"
  mkdir -p "$d/.claude-plugin" "$d/alpha" "$d/beta"
  touch "$d/alpha/SKILL.md" "$d/beta/SKILL.md"
  printf '{\n  "skills": [\n    "./alpha",\n    "./beta"\n  ]\n}\n' > "$d/.claude-plugin/plugin.json"
  printf '| Skill | What |\n|---|---|\n| [alpha](alpha/SKILL.md) | a |\n| [beta](beta/SKILL.md) | b |\n' > "$d/README.md"
}

make_tree "$TMP/ok"
expect_status "matching lists" 0 "$TMP/ok"

make_tree "$TMP/no-manifest"
printf '{\n  "skills": [\n    "./alpha"\n  ]\n}\n' > "$TMP/no-manifest/.claude-plugin/plugin.json"
expect_status "skill missing from plugin.json" 1 "$TMP/no-manifest"

make_tree "$TMP/no-readme"
printf '| [alpha](alpha/SKILL.md) | a |\n' > "$TMP/no-readme/README.md"
expect_status "skill missing from README table" 1 "$TMP/no-readme"

make_tree "$TMP/extra-manifest"
printf '{\n  "skills": [\n    "./alpha",\n    "./beta",\n    "./gone"\n  ]\n}\n' > "$TMP/extra-manifest/.claude-plugin/plugin.json"
expect_status "plugin.json lists a folder with no SKILL.md" 1 "$TMP/extra-manifest"

make_tree "$TMP/extra-readme"
printf '| [alpha](alpha/SKILL.md) | a |\n| [beta](beta/SKILL.md) | b |\n| [gone](gone/SKILL.md) | g |\n' > "$TMP/extra-readme/README.md"
expect_status "README table lists a folder with no SKILL.md" 1 "$TMP/extra-readme"

[ "$fail" -eq 0 ] && echo "check-skill-lists: all cases pass"
exit "$fail"
