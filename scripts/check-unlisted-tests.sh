#!/usr/bin/env bash
# A test file that checks.yml neither names nor globs is never run by CI.
# Fixture trees under any fixtures/ folder are sample projects, not tests of this repository.
set -euo pipefail
cd "${CHECK_TESTS_ROOT:-$(dirname "$0")/..}"

workflow=.github/workflows/checks.yml
shopt -s nullglob globstar

declare -A covered
set -f
words=$(tr -d "'\";" < "$workflow")
for word in $words; do
  set +f
  case "$word" in
    *.test.*) for f in $word; do covered[$f]=1; done ;;
    test_*.py) for f in tests/$word; do covered[$f]=1; done ;;
  esac
  set -f
done
set +f

status=0
while IFS= read -r f; do
  f=${f#./}
  [ -n "${covered[$f]:-}" ] || { echo "FAIL $f: not run by $workflow"; status=1; }
done < <(find . \( -name .git -o -name node_modules -o -name .claude -o -name fixtures \) -prune -o \
  -type f \( -name '*.test.*' -o -path '*/tests/test_*.py' -o -path './tests/test_*.py' \) -print)

exit "$status"
