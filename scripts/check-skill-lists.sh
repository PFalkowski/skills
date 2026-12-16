#!/usr/bin/env bash
# Fails when .claude-plugin/plugin.json or the README skill table lists a different set of skills than the top-level */SKILL.md folders.
set -u
cd "${CHECK_SKILLS_ROOT:-$(dirname "$0")/..}"
dirs=$(for f in */SKILL.md; do [ -e "$f" ] && echo "${f%/SKILL.md}"; done | sort)
manifest=$(grep -oE '"\./[a-z0-9-]+"' .claude-plugin/plugin.json | tr -d '"' | sed 's,^\./,,' | sort)
readme=$(grep -oE '^\| \[[a-z0-9-]+\]\([a-z0-9-]+/SKILL\.md\)' README.md | sed -E 's/^\| \[([^]]+)\].*/\1/' | sort)
status=0
compare() {
  local label="$1" listed="$2" name
  for name in $(comm -23 <(echo "$dirs") <(echo "$listed")); do echo "FAIL $label: missing $name"; status=1; done
  for name in $(comm -13 <(echo "$dirs") <(echo "$listed")); do echo "FAIL $label: lists $name, which has no SKILL.md"; status=1; done
}
compare .claude-plugin/plugin.json "$manifest"
compare "README.md skill table" "$readme"
[ "$status" -eq 0 ] && echo "skill lists: plugin.json and README match the skill folders"
exit $status
