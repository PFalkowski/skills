---
name: merge-guard
description: 'Install a hook that refuses gh pr merge until a code review has seen the PR''s current head.'
disable-model-invocation: true
license: MIT
metadata:
  author: Piotr Falkowski
  copyright: "© 2026 Piotr Falkowski"
  source: https://github.com/PFalkowski/skills
---

# merge-guard

## Hook behavior

A `PreToolUse` hook on the Bash and PowerShell tools. On any `gh pr merge`, it reads the PR with `gh pr view` and allows the merge only when a comment or review opening with `Reviewed at <sha>` names the PR's current head, and the command pins that head with `--match-head-commit <full sha>`. With the pin, GitHub itself refuses the merge if a commit lands between the guard's check and the merge. [code-review-grill](../code-review-grill/SKILL.md) opens every summary thread with that line.

When the head moved after the newest review, it denies and names the delta to re-review (`<reviewed>..<head>`). It also denies:
- a merge with no review summary;
- a merge of a reviewed head in which it reads no `--match-head-commit`, or whose last `--match-head-commit` is not exactly the full head sha; the reason gives the sha to use. Write the flag once, right after the PR number: the guard stops reading a command at the first `;`, `&`, `|` or line break, even inside a quoted subject or body, and does not see a flag after it;
- a merge that does not name its PR literally;
- `--auto`, which would also merge commits pushed after the review. It refuses the flag with any value too, `--auto=false` included;
- a merge command with a line that ends in a backslash or a backtick: it does not read a command split over lines, so write the merge on one line;
- a PR that `gh` cannot read: it fails, prints something that is not a PR, or takes longer than 20 seconds (it is then killed). Any other error inside the hook denies too. Claude Code lets a tool call through when a hook hangs, times out or exits with a code other than 0 or 2, so the hook answers with a denial itself instead of failing.

Other commands pass untouched, and unreadable hook input fails open.

It checks that the head was reviewed, not what the review found: the blocking findings still decide whether the PR is ready. It trusts whoever posted the summary line, so it catches an honest slip, not a forger.

It sees only `gh pr merge` on GitHub, with `-R` or `--repo` anywhere in the command. The file `.claude/skills/merge-guard-shapes/SKILL.md` in this skill's repository lists the shapes it is tested on and those it is not. A merge through `gh api` (as in [merge-stack](../merge-stack/SKILL.md)) or a push to the base branch passes it, and those still need the review rule by hand. It reads command text, so prose that quotes `gh pr merge` is checked too; the deny reason tells the agent to pass such text through a file.

## Install

Add the hook to `~/.claude/settings.json`, keeping any existing `PreToolUse` entries:

```json
"hooks": {
  "PreToolUse": [
    { "matcher": "Bash|PowerShell", "hooks": [{ "type": "command", "command": "node \"<skill-dir>/scripts/merge-guard.js\"" }] }
  ]
}
```

It needs `gh` signed in to every repository the agent merges in.

## Test

```bash
node --test <skill-dir>/scripts/
```
