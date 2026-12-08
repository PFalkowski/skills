#!/usr/bin/env bash
# Exercises check-unlisted-tests.sh against fixtures: a test file named in the workflow or matched by
# a loop glob passes; one that is neither fails, whether it is a *.test.* file or a tests/test_*.py module.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CHECK="$ROOT/scripts/check-unlisted-tests.sh"

fail=0
expect_status() {
  local desc="$1" expected="$2" dir="$3" out status
  out=$(CHECK_TESTS_ROOT="$dir" bash "$CHECK" 2>&1); status=$?
  if [ "$status" -ne "$expected" ]; then
    echo "FAIL: $desc -- expected exit $expected, got $status"
    echo "$out"
    fail=$((fail + 1))
  fi
}

TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

make_tree() {
  local d="$1"
  mkdir -p "$d/.github/workflows" "$d/a/scripts" "$d/b" "$d/tests" "$d/x/fixtures/tests"
  touch "$d/a/scripts/one.test.sh" "$d/b/two.test.js" "$d/tests/test_alpha.py" "$d/x/fixtures/tests/test_skipped.py"
  cat > "$d/.github/workflows/checks.yml" <<'YML'
      - run: |
          python3 -m unittest discover -s tests -p 'test_al*.py'
          bash a/scripts/one.test.sh
          for t in b/*.test.js; do
            node --test "$t"
          done
YML
}

make_tree "$TMP/good"
expect_status "named, globbed and fixture files pass" 0 "$TMP/good"

make_tree "$TMP/sh"
touch "$TMP/sh/a/scripts/three.test.sh"
expect_status "an unlisted .test.sh file fails" 1 "$TMP/sh"

make_tree "$TMP/mjs"
touch "$TMP/mjs/c.test.mjs"
expect_status "an unlisted .test.mjs file fails" 1 "$TMP/mjs"

make_tree "$TMP/py"
touch "$TMP/py/tests/test_beta.py"
expect_status "an unlisted tests/test_*.py module fails" 1 "$TMP/py"

make_tree "$TMP/dir"
mkdir -p "$TMP/dir/foo/tests"
touch "$TMP/dir/foo/tests/test_gamma.py"
echo "          python3 -m unittest discover -s foo/tests -p 'test_*.py'" >> "$TMP/dir/.github/workflows/checks.yml"
expect_status "a module under the -s directory of its discover line passes" 0 "$TMP/dir"

make_tree "$TMP/otherdir"
echo "          python3 -m unittest discover -s benchmarks/x -p 'test_*.py'" >> "$TMP/otherdir/.github/workflows/checks.yml"
touch "$TMP/otherdir/tests/test_beta.py"
expect_status "a -p pattern does not cover tests/ when -s names another directory" 1 "$TMP/otherdir"

make_tree "$TMP/twoper"
echo "          python3 -m unittest discover -s tests -p 'test_x.py' && python3 -m unittest discover -s other -p 'test_*.py'" >> "$TMP/twoper/.github/workflows/checks.yml"
touch "$TMP/twoper/tests/test_a.py"
expect_status "two discover commands on one line are read separately" 1 "$TMP/twoper"

make_tree "$TMP/borrow"
echo "          python3 -m unittest discover -s tests -p 'test_x.py' && python3 -m pytest -p 'test_*.py'" >> "$TMP/borrow/.github/workflows/checks.yml"
touch "$TMP/borrow/tests/test_a.py"
expect_status "a discover does not borrow the -p of a later && command" 1 "$TMP/borrow"

make_tree "$TMP/borrowsemi"
echo "          python3 -m unittest discover -s tests -p 'test_x.py'; python3 -m pytest -p 'test_*.py'" >> "$TMP/borrowsemi/.github/workflows/checks.yml"
touch "$TMP/borrowsemi/tests/test_a.py"
expect_status "a discover does not borrow the -p of a later ; command" 1 "$TMP/borrowsemi"

if [ "$fail" -ne 0 ]; then
  echo "$fail check(s) failed"
  exit 1
fi
echo "ok"
