#!/usr/bin/env bash
# Exercises check-hidden-unicode.py on throwaway git repos: each hidden or bidirectional-control
# character fails, ordinary text, emoji with U+FE0F and the BOM of whats-next/WhatsNext.sln pass.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CHECK="$ROOT/scripts/check-hidden-unicode.py"

fail=0
TMP=$(mktemp -d)
trap 'rm -rf "${TMP:?}"' EXIT

expect() {
  local desc="$1" expected="$2" name="$3" content="$4" rel="${5:-file.md}" dir="$TMP/$3" out status
  mkdir -p "$dir/whats-next"
  git -C "$dir" init -q
  printf '%b' "$content" > "$dir/$rel"
  git -C "$dir" add -A
  out=$(CHECK_UNICODE_ROOT="$dir" python3 "$CHECK" 2>&1); status=$?
  if [ "$status" -ne "$expected" ]; then
    echo "FAIL: $desc -- expected exit $expected, got $status"
    echo "$out"
    fail=$((fail + 1))
  fi
}

expect "plain text passes" 0 plain 'hello\n'
expect "emoji with U+FE0F passes" 0 emoji 'ok \xe2\x9c\x85 \xe2\x9d\xa4\xef\xb8\x8f\n'
expect "zero-width space fails" 1 zwsp 'a\xe2\x80\x8bb\n'
expect "word joiner fails" 1 wj 'a\xe2\x81\xa0b\n'
expect "byte order mark in a markdown file fails" 1 bom '\xef\xbb\xbfhello\n'
expect "right-to-left override fails" 1 rlo 'a\xe2\x80\xaeb\n'
expect "isolate control fails" 1 iso 'a\xe2\x81\xa6b\n'
expect "mongolian vowel separator fails" 1 mvs 'a\xe1\xa0\x8eb\n'
expect "tag character fails" 1 tag 'a\xf3\xa0\x80\x81b\n'
expect "leading BOM in WhatsNext.sln passes" 0 slnbom '\xef\xbb\xbfMicrosoft\n' whats-next/WhatsNext.sln
expect "second BOM in WhatsNext.sln fails" 1 slnbom2 '\xef\xbb\xbfMicro\xef\xbb\xbfsoft\n' whats-next/WhatsNext.sln
expect "mid-file BOM in WhatsNext.sln fails" 1 slnmid 'Micro\xef\xbb\xbfsoft\n' whats-next/WhatsNext.sln
expect "binary file is skipped" 0 binary '\x00\xff\xfe\xe2\x80\x8b\n' blob.bin
expect "hidden character in a file with a Latin-1 byte fails" 1 latin1 'a\xe2\x80\x8bb\nCaf\xe9\n'
expect "Latin-1 byte alone passes" 0 latin1ok 'Caf\xe9\n'
filler=$(printf 'filler\\n%.0s' $(seq 1200))
expect "hidden character in a file with a NUL after byte 8000 fails" 1 latenul "a\\xe2\\x80\\x8bb\\n${filler}\\x00\\n"
expect "NUL inside the first 8000 bytes is binary and skipped" 0 earlynul "\\x00a\\xe2\\x80\\x8bb\\n${filler}"

own="$TMP/own"
mkdir -p "$own/scripts"
git -C "$own" init -q
cp "$CHECK" "$own/scripts/"
git -C "$own" add -A
out=$(CHECK_UNICODE_ROOT="$own" python3 "$CHECK" 2>&1) || { echo "FAIL: the check script holds a hidden character itself"; echo "$out"; fail=$((fail + 1)); }

[ "$fail" -eq 0 ] && echo "ok"
exit "$fail"
