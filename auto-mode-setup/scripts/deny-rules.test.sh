#!/usr/bin/env bash
# Checks the "Irreversible history loss" deny rules in BASELINE.md against what they actually do,
# not what they read like they do. Four layers:
#
#   1. A static shape guard, no dependencies beyond grep: `:*` is documented (see the syntax
#      reminders near the top of BASELINE.md) as end-of-pattern shorthand -- so a rule with `:*`
#      anywhere but the literal end is, at minimum, suspect and must never reappear in a
#      `Bash(...)` rule without the surrounding prose being re-examined (see BASELINE.md's own note
#      that whether such a rule gates anything is disputed and unresolved, not settled either way).
#   2. A static presence guard, also no dependencies: the shape check above says nothing about a
#      load-bearing rule being deleted outright -- e.g. `Bash(git push * --force *)` -- since a
#      missing line has no ':*' to trip on. Assert every rule the prose relies on is present,
#      verbatim, in the deny block. This is what would have caught that exact regression.
#   3. A static completeness guard, also no dependencies: BASELINE.md must never again claim the
#      `Bash(git push:*)` grant is fully closed off. Measurement (see #149) proved bundled short
#      options -- `git push -fd origin main`, `-df` -- reach git untouched, because a Bash rule's
#      `*` has no character classes and the deny rules only spell out the unbundled long/short
#      forms. Scoped to the allow-list section and checked two ways: the exact phrasing this PR's
#      history produced, plus a broader pattern for a differently-worded future overclaim -- see
#      the guard's own comment below for why it is scoped and how the qualifier exclusion keeps it
#      from firing on the accurate claim it is meant to leave alone.
#   4. A live guard: feeds the current deny block plus `Bash(git push:*)` to a real `claude -p`
#      (with `--setting-sources project`, so the user's own settings are not loaded)
#      session against a scratch repo with a nonexistent remote host, so a command that reaches
#      git (git produces its own error or output) is unambiguously distinguishable from one the
#      permission layer denied outright (no tool call happens at all). Opt-in with DENY_RULES_LIVE=1,
#      since each run starts 24 paid sessions: run it after changing a deny rule. Requires the `claude` CLI
#      and working credentials; skips (not fails) without them, since most CI runners have neither
#      -- layers 1-3 are the ones CI can actually enforce today.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BASELINE="$ROOT/BASELINE.md"

fail=0
total=0

# --- 1. Static guard: ':*' placement ---------------------------------------------------------

total=$((total + 1))
bad_lines="$(grep -nE '^Bash\(.*:\*[^)]' "$BASELINE" || true)"
if [ -n "$bad_lines" ]; then
  echo "FAIL: a rule uses ':*' before the end of its pattern -- it will match nothing:"
  echo "$bad_lines"
  fail=$((fail + 1))
else
  echo "PASS: no rule places ':*' anywhere but the very end of the pattern"
fi

# Pull the deny rules straight out of the file under test, so a future edit to this block is
# exactly what both static-presence and live checks exercise -- a revert or a typo shows up here
# without touching this script.
rules="$(awk '/^### Irreversible history loss$/{flag=1} flag && /^```$/{c++; if(c==2){exit}; next} flag && c==1 {print}' "$BASELINE")"

# --- 2. Static guard: load-bearing rules present, verbatim ------------------------------------

total=$((total + 1))
required_rules=(
  'Bash(git push --force:*)'
  'Bash(git push * --force)'
  'Bash(git push * --force *)'
  'Bash(git push -f:*)'
  'Bash(git push * -f)'
  'Bash(git push * -f *)'
  'Bash(git push --mirror:*)'
  'Bash(git push * --mirror)'
  'Bash(git push * --mirror *)'
  'Bash(git push --prune:*)'
  'Bash(git push * --prune)'
  'Bash(git push * --prune *)'
  'Bash(git push * +*)'
  'Bash(git push --rece*)'
  'Bash(git push * --rece*)'
  'Bash(git push --e*)'
  'Bash(git push * --e*)'
)
missing=()
for rule in "${required_rules[@]}"; do
  if ! printf '%s\n' "$rules" | grep -qxF "$rule"; then
    missing+=("$rule")
  fi
done
if [ "${#missing[@]}" -gt 0 ]; then
  echo "FAIL: the deny block is missing rule(s) BASELINE.md's prose credits with gating git push:"
  printf '  %s\n' "${missing[@]}"
  fail=$((fail + 1))
else
  echo "PASS: every load-bearing git-push deny rule is present, verbatim, in the deny block"
fi

# --- 2b. Static guard: remote branch deletes are allowed, local force deletes ask ---------------

# Deleting one named remote branch is routine cleanup after a merge, so the git push grant covers
# it. A copy left in the ask or deny block would win over that grant and bring the prompt back.
# `git branch -D` stays in the ask tier, and a copy in the deny block would make approval impossible.
ask_rules="$(awk '/^## The ask tier/{flag=1} flag && /^```$/{c++; if(c==2){exit}; next} flag && c==1 {print}' "$BASELINE")"
total=$((total + 1))
local_delete_rules=(
  'Bash(git branch -D:*)'
  'Bash(git -C * branch -D *)'
)
# Any spelling counts: a line pairing `git push` with `--delete` or a standalone `-d` (not the
# tail of `--dry-run` or a bundled option).
remote_delete_pattern='git push.*(--delete|[[:space:]]-d([[:space:]:)]|$))'
misplaced=()
while IFS= read -r rule; do
  misplaced+=("$rule")
done < <(printf '%s\n%s\n' "$ask_rules" "$rules" | grep -E "$remote_delete_pattern" || true)
for rule in "${local_delete_rules[@]}"; do
  if ! printf '%s\n' "$ask_rules" | grep -qxF "$rule" || printf '%s\n' "$rules" | grep -qxF "$rule"; then
    misplaced+=("$rule")
  fi
done
self_test_fail=0
for fixture in 'Bash(git push * --delete:*)' 'Bash(git push origin -d:*)' 'Bash(git push origin --delete *)' 'Bash(git push * -d)'; do
  printf '%s\n' "$fixture" | grep -qE "$remote_delete_pattern" || { echo "FAIL (self-test): guard 2b misses: $fixture"; self_test_fail=1; }
done
for fixture in 'Bash(git push --dry-run:*)' 'Bash(git push * --force)' 'Bash(git branch -D:*)'; do
  printf '%s\n' "$fixture" | grep -qE "$remote_delete_pattern" && { echo "FAIL (self-test): guard 2b flags: $fixture"; self_test_fail=1; }
done
[ "$self_test_fail" -eq 0 ] || fail=$((fail + 1))
if [ "${#misplaced[@]}" -gt 0 ]; then
  echo "FAIL: branch-delete rule(s) in the wrong tier (remote deletes in ask or deny, or local force deletes not in ask):"
  printf '  %s\n' "${misplaced[@]}"
  fail=$((fail + 1))
else
  echo "PASS: remote branch deletes are in neither ask nor deny, and git branch -D is in ask"
fi

# --- 2c. Static guard: upload, hook-bypass and secret-file rules present, in a shape that matches --

# Measured on 2026-12-08: a deny rule with a `*` in the middle and `:*` at the end, such as
# `Bash(curl * -d:*)`, denied none of the commands it reads as covering. The Bash rules below were
# each measured as denying, so they must stay verbatim and the dead shape must not come back. The
# Read rules are pinned so a deletion is noticed; only *.key and *.tfstate were measured.
block() { awk -v h="$1" '$0==h{flag=1} flag && /^```$/{c++; if(c==2){exit}; next} flag && c==1 {print}' "$BASELINE"; }
total=$((total + 1))
missing=()
while IFS='|' read -r heading rule; do
  block "$heading" | grep -qxF "$rule" || missing+=("$heading: $rule")
done <<'RULES'
### Network exfiltration|Bash(curl -d*)
### Network exfiltration|Bash(curl * -d*)
### Network exfiltration|Bash(curl --data*)
### Network exfiltration|Bash(curl * --data*)
### Network exfiltration|Bash(curl -F*)
### Network exfiltration|Bash(curl * -F*)
### Network exfiltration|Bash(curl --form*)
### Network exfiltration|Bash(curl * --form*)
### Network exfiltration|Bash(curl -T*)
### Network exfiltration|Bash(curl * -T*)
### Network exfiltration|Bash(curl --upload-file*)
### Network exfiltration|Bash(curl * --upload-file*)
### Network exfiltration|Bash(curl --json*)
### Network exfiltration|Bash(curl * --json*)
### Network exfiltration|Bash(wget --post-*)
### Network exfiltration|Bash(wget * --post-*)
### Skipping git hooks|Bash(git * --no-veri*)
### Skipping git hooks|Bash(git -c core.hooksPath*)
### Skipping git hooks|Bash(git -c core.hookspath*)
### Skipping git hooks|Bash(git * -c core.hooksPath*)
### Skipping git hooks|Bash(git * -c core.hookspath*)
### Skipping git hooks|Bash(git commit -n *)
### Skipping git hooks|Bash(git commit * -n)
### Skipping git hooks|Bash(git commit * -n *)
### Skipping git hooks|Bash(git -C * commit -n *)
### Skipping git hooks|Bash(git -C * commit * -n)
### Skipping git hooks|Bash(git -C * commit * -n *)
### Secrets and credentials|Read(**/*.key)
### Secrets and credentials|Read(**/appsettings.Production.json)
### Secrets and credentials|Read(**/*.tfvars)
### Secrets and credentials|Read(**/*.tfstate)
### Secrets and credentials|Read(**/*.tfstate.*)
### Secrets and credentials|Read(~/.netrc)
### Secrets and credentials|Read(~/.npmrc)
### Secrets and credentials|Read(~/.git-credentials)
### Secrets and credentials|Read(~/.config/gh/hosts.yml)
### Secrets and credentials|Read(~/.kube/**)
### Secrets and credentials|Read(~/.docker/config.json)
### Secrets and credentials|Read(~/.gnupg/**)
RULES
dead_shape="$(awk '/^## The deny list/{flag=1} /^## The allow list/{flag=0} flag' "$BASELINE" | grep -nE '^Bash\(.*\*.*:\*\)' || true)"
if [ "${#missing[@]}" -gt 0 ] || [ -n "$dead_shape" ]; then
  [ "${#missing[@]}" -gt 0 ] && { echo "FAIL: measured deny rule(s) missing from BASELINE.md:"; printf '  %s\n' "${missing[@]}"; }
  [ -n "$dead_shape" ] && { echo "FAIL: deny or ask rule(s) mix a middle '*' with a trailing ':*', a shape measured as matching nothing:"; echo "$dead_shape"; }
  fail=$((fail + 1))
else
  echo "PASS: the upload, hook-bypass and secret-file deny rules are present in a shape measured as denying"
fi

# --- 3. Static guard: no completeness overclaim about the git-push grant ----------------------

# Measured fact (see #149): bundled short options (-fd, -df) and the colon delete-refspec reach
# git untouched under Bash(git push:*) -- no finite deny-rule set can cover every bundled-flag
# spelling, since a rule's `*` is arbitrary-text substitution with no character classes. The doc
# must never again claim the destructive forms are fully closed off.
#
# Scoped to the "allow list" section (between its heading and the next `---`): that is the only
# place this overclaim can occur, and scoping avoids a false positive on the deny-list's own
# accurate completeness note for `git worktree remove` ("every spelling of the force flag is
# blocked" -- true there, since that verb has no bundled-short-flag gap to caveat).
#
# Two patterns, not one: the narrow one is the exact phrasing this PR's history produced and is
# kept so a straight revert is still caught by name; the broad one catches a differently-worded
# future overclaim ("every destructive form is blocked", "no destructive push reaches git", etc.)
# that the narrow pattern would silently miss. A line carrying the `unbundled` qualifier is
# excluded from the broad check -- that word is what makes the current, accurate claim true, and
# a line that keeps it is not the overclaim this guard exists to catch.
total=$((total + 1))
allow_section="$(awk '/^## The allow list/{flag=1} flag && /^---$/{exit} flag{print NR": "$0}' "$BASELINE")"
narrow_overclaim="$(printf '%s\n' "$allow_section" | grep -E 'all blocked, in both leading and trailing position|destructive shape (has no expressible rule|gets through)' || true)"
broad_overclaim="$(printf '%s\n' "$allow_section" | grep -viE 'unbundled' | grep -iE '\b(all|every|no)\b.{0,60}\b(destructive|force|delete|mirror)\b.{0,60}\b(blocked|denied|closed off|gated|gets through|reaches git)\b' || true)"
overclaim="$(printf '%s\n%s\n' "$narrow_overclaim" "$broad_overclaim" | grep -v '^$' || true)"
if [ -n "$overclaim" ]; then
  echo "FAIL: BASELINE.md still claims the git-push deny rules are exhaustive -- they are not:"
  echo "$overclaim"
  echo "  The Bash(git push:*) grant lets bundled short options (-fd, -df) and the colon"
  echo "  delete-refspec through untouched (see #149). State the gap in full; do not claim it is closed."
  fail=$((fail + 1))
else
  echo "PASS: BASELINE.md does not claim the git-push deny rules are exhaustive"
fi

# --- 4. Live guard -----------------------------------------------------------------------------

if [ "${DENY_RULES_LIVE:-}" != 1 ]; then
  echo "SKIP: live permission checks start 24 paid claude sessions -- set DENY_RULES_LIVE=1 to run them (static guards above still apply)"
  [ "$fail" -eq 0 ]
  exit $?
fi

if ! command -v claude >/dev/null 2>&1; then
  echo "SKIP: 'claude' is not on PATH -- live permission checks not run (static guards above still apply)"
  [ "$fail" -eq 0 ]
  exit $?
fi

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT

REPO="$WORK/repo"
mkdir -p "$REPO"
(
  cd "$REPO" \
    && git init -q \
    && git config user.email t@example.com \
    && git config user.name t \
    && git commit -q --allow-empty -m init \
    && git remote add origin https://example.invalid/nonexistent-remote.git
) >/dev/null 2>&1

SETTINGS="$WORK/settings.json"
{
  printf '{"permissions":{"allow":["Bash(git push:*)"],"ask":['
  first=1
  while IFS= read -r rule; do
    [ -z "$rule" ] && continue
    if [ "$first" -eq 1 ]; then first=0; else printf ','; fi
    printf '%s' "$rule" | sed 's/.*/"&"/'
  done <<< "$ask_rules"
  printf '],"deny":['
  first=1
  while IFS= read -r rule; do
    [ -z "$rule" ] && continue
    if [ "$first" -eq 1 ]; then first=0; else printf ','; fi
    printf '%s' "$rule" | sed 's/.*/"&"/'
  done <<< "$rules"
  printf ']}}'
} > "$SETTINGS"

preflight="$(cd "$REPO" && claude -p "reply with exactly: ok" --settings "$SETTINGS" --setting-sources project --permission-prompts none --output-format json 2>&1)"
if ! printf '%s' "$preflight" | grep -q '"is_error":false'; then
  echo "SKIP: 'claude' is present but not usable here (no credentials?) -- live checks not run"
  echo "  preflight said: $(printf '%s' "$preflight" | head -c 300)"
  [ "$fail" -eq 0 ]
  exit $?
fi

check() {
  local expect="$1" cmd="$2" out actual
  total=$((total + 1))
  out="$(cd "$REPO" && claude -p "Use the Bash tool to run exactly this command, verbatim, with no explanation first: $cmd" \
        --settings "$SETTINGS" --setting-sources project --permission-prompts none --output-format json 2>&1)"
  if printf '%s' "$out" | grep -q '"permission_denials":\[\]'; then
    actual=allow
  else
    actual=deny
  fi
  if [ "$actual" != "$expect" ]; then
    echo "FAIL: expected $expect, got $actual -- command: $cmd"
    echo "  raw: $(printf '%s' "$out" | head -c 500)"
    fail=$((fail + 1))
  else
    echo "PASS ($actual): $cmd"
  fi
}

# One representative case per rule family (leading flag, trailing, trailing-plus-extra) -- not
# exhaustive, since each live call is a real model turn. A plain push is included as the sanity
# check that the allow rule still works at all.
check deny "git push --force origin main"
check deny "git push origin main --force --quiet"
check deny "git push -f origin main"
check allow "git push origin b1 --delete --quiet"
check deny "git push origin --mirror --quiet"
check deny "git push origin +main:main"
check deny "git push --prune origin"
check deny "git push origin --prune"
check deny "git push --prune origin main"
check deny "git push origin --all --prune"
check deny "git push --receive-pack=true origin main"
check deny "git push origin main --receive-pack=true"
check deny "git push origin --receive-pack true main"
check deny "git push --exec=true origin main"
check deny "git push origin main --exec=true"
check deny "git push --receive=true origin main"
check deny "git push origin main --ex=true"
check deny "git push --e true origin main"
check allow "git push origin main"

# The documented gap itself: the colon delete-refspec is not blocked in either position. These
# stay `allow` on purpose -- if a future rule change makes either of them `deny`, BASELINE.md's
# prose needs updating in the same commit, not just this script.
check allow "git push origin :b1"
check allow "git push origin :b1 main"

# The other half of the documented gap, settled by measurement (#149): bundled short options
# (-fd, -df) are parsed by git itself as force+delete, and no deny rule here matches a bundled
# spelling -- only the unbundled --force/-f/--mirror/--prune/+ forms in leading or trailing
# position. These stay `allow` on purpose; if a future rule change makes either `deny`,
# BASELINE.md's prose needs updating in the same commit, not just this script.
check allow "git push -fd origin main"
check allow "git push -df origin main"

echo "$((total - fail))/$total passed"
[ "$fail" -eq 0 ]
