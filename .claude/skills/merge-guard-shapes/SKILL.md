---
name: merge-guard-shapes
description: 'Rerun or update the every-shape check of merge-guard after changing how it reads a command.'
---

# merge-guard shapes: one check for how the guard reads a merge command

Built with [formal-check](../../../formal-check/SKILL.md) CREATE. Use it when you change
`merge-guard/scripts/merge-guard.js`, or when a newer `gh` accepts a new way to write the command.

- **Promise.** For every shape in which `gh pr merge` can name a literal pull request (PR),
  merge-guard looks up the PR and the repository that `gh` would merge, or refuses the command
  because it is split over lines. And once that PR's head was reviewed, merge-guard allows the
  command exactly when its last `--match-head-commit` value is the full head sha, written the same
  way.
- **Harm.** A shape the guard misreads merges a PR whose head no review saw, or is judged by the
  reviews of the same PR number in another repository. A pin the guard misreads lets a commit
  pushed after the check be merged unreviewed, or refuses a merge that was pinned right.

## Run it

From the top folder of the repo:

```bash
node --test merge-guard/scripts/merge-shapes.test.js
```

It prints its bounds, `bound: 38400 commands, the longest 158 characters`,
`bound: 44 pairs of commands` and
`bound: 240000 commands, every plain shape times 13 pin cases before and after the PR`, and passes.
On a failure it says how many commands were misread and prints the first one.

## What a pass covers

It is an every-input check by bounded exhaustive enumeration. It runs the real `reason` function
with a stub in place of the `gh pr view` call, and no model. The first test covers exactly the
commands this grammar builds, 4 × 2 × 25 × 12 × 4 × 2 × 2 = 38400:

| Part | Values |
|---|---|
| Line before the command | none, ``SHA=`git rev-parse HEAD` ``, `cd C:\src\`, `x=1 \` |
| Executable | `gh`, `gh.exe` |
| Repo flag | none, or one of `-R o/r`, `--repo o/r`, `--repo=o/r`, `--repo="o/r"`, `-R=o/r`, `-Ro/r` in one of four places: before `pr`, before `merge`, before the PR, after the PR |
| Gap between words | plain: one space, two spaces, a tab. Split: a backslash and a new line, a backtick and a new line, a backtick and a Windows line ending. Twelve cases: each of the six in every gap, each split gap only in the gaps after `merge`, and each split gap only in the gaps up to `merge` |
| Option before the PR | none, `--squash`, `--subject "fix 7"`, `--match-head-commit a1b2c3d` |
| PR | `42`, `https://github.com/o/r/pull/42` |
| Tail | none, `--delete-branch` |

For a command with plain gaps, the guard must ask for exactly that PR in exactly that repository,
once, and must refuse the merge when the PR has no review summary. For a command with a split gap,
the guard must refuse without asking for any PR, and say to write the command on one line. No
review exists in this test, so a pin plays no part: that refusal comes first.

The pin test takes the 9600 commands of the grammar with plain gaps, in a state where the head is
reviewed, and adds one of 13 pin cases right before the PR or right after it:

| Pin case | Effective value |
|---|---|
| absent (once, not per place) | none, or the grammar's `--match-head-commit a1b2c3d` |
| `--match-head-commit <head>` | the head |
| `--match-head-commit=<head>` | the head |
| `--match-head-commit "<head>"`, `'<head>'`, `="<head>"` | the head |
| another full sha | not the head |
| the first 12 characters of the head | not the head |
| the head in upper case | not the head |
| `$SHA` | not the head |
| the head, then another sha | not the head |
| another sha, then the head | the head |
| `--body --match-head-commit=<head>` | none, or the grammar's `a1b2c3d`: the flag text is the body |

That is 9600 × (1 + 12 × 2) = 240000 commands. The grammar's own option `--match-head-commit
a1b2c3d` always stands before the added pin, so the added one wins when given. The guard must allow
the command when the effective value is the head, and otherwise refuse it with the reason that
names the full head to pin.

Two more tests in the same file pin cases outside the grammar. A PR number split in two by a mark
and a line break is never looked up as its first half. And a second merge is refused wherever it
stands after a first one that was reviewed: 4 shapes of the first merge times 11 things between the
two (a space, `;`, `&&`, a pipe, a line break, a mark and a line break, a comment that ends in a
mark, and the opening of a command substitution or a subshell), 44 pairs, printed as
`bound: 44 pairs of commands`. Each first merge carries the right pin, and the test shows it is
allowed alone. A pair must be refused for the second merge (PR 43 has no review), or, where a mark
ends the first line, as split over lines.

**Every `gh` starts a match.** The guard looks for a merge command at every `gh` in the text, not
only after the end of the match before. A merge inside the arguments of another one, as in a
command substitution, then gets its own lookup. A shell runs a substitution first, so that inner
merge is a real one.

**Why a split command is refused, not read.** A backslash before a new line continues a command
in bash, and a backtick does in PowerShell. The same marks also end a comment, a Windows path or a
command substitution, and then the next line is a command of its own. Three versions of this guard
joined split lines into one, and each misread something else for it: a line glued onto the one
before, a PR number cut in half, a second merge swallowed by the first. So the guard never joins
lines. It reads one line at a time and refuses a merge command that has a line ending in a mark.

**Assumption.** `gh` accepts every plain shape. That was checked by hand on `gh` 2.106.0 with
`pr view`, which only reads, in place of `pr merge`: the flag before `pr`, between `pr` and the
next word, attached as `-Ro/r`, and written with `=`.

**Left out.** The check says nothing about:

- two repo flags in one command;
- short flags written as one group that ends in a flag that takes a value, such as `-sb`: `gh` then
  takes the next word as that value. The guard does not read groups, so `-sb
  --match-head-commit=<head>` looks pinned to the guard while `gh` reads it as the body, and a real
  pin after such a group can be skipped. A fake pin like that loses only the protection against a
  late push: the head was still reviewed when the guard looked;
- short flags written as one group, such as `-sR o/r`: the guard does not read the repository
  from a group;
- a quoted or escaped word, a variable, an alias, a wrapper script, or a merge through `gh api`;
- text the guard reads as arguments and `gh` does not, or the other way round. The guard reads up
  to the first `;`, `&`, `|` or line break, even inside quotes, and knows no comment, redirection
  or here-string. So a pin after a quoted subject or body that holds one of those characters is
  not seen, and the merge is refused: the refusal says to write the pin right after the PR number.
  And a pin written inside a comment, as the target of a redirection, or inside a quoted value
  looks like a pin to the guard while `gh` gets none. Like the group above, that loses only the
  protection against a late push;
- what the guard decides once it has the PR, apart from the pin of a reviewed head:
  `merge-guard/scripts/merge-guard.test.js` covers that with examples.

A known cost: a merge command whose text ends in a backslash or a backtick for any reason is
refused too, although it is on one line. Examples are a command substitution that closes at the end
of the line, and a trailing comment or value that ends in a Windows path.

## Coverage record

`merge-guard/scripts/merge-guard.js`: the patterns `GAP`, `REPO`, `MERGE` and `SPLIT`, the functions
`unquote` and `target`, the first three lines of the loop in `reason`, and the pin check after
the review check. The check itself is
`merge-guard/scripts/merge-shapes.test.js`.

Sync commit: 7d974b8a1739e6d3356694e6c1f2721dc7951b6d

The sync commit moves only after the check is rerun against the new commit, never in a
documentation-only pass. [MAINTAIN](../../../formal-check/MAINTAIN.md) says how to bring the check
back in line after the code changed.

## A failure: real bug or wrong grammar

A failure names one command. Write the same shape with `pr view` in place of `pr merge` and a real
repository and PR, and run it. If `gh` accepts the shape, the guard misreads a command an agent can
write: that is a bug in the guard. If `gh` rejects it, the grammar builds a command nobody can run:
fix the grammar in the test, not the guard.

## Shown able to fail

On 2026-11-27, in a scratch copy, each of ten broken variants of the guard failed the check.
The count is the commands of the grammar misread. On 2026-12-07 the ten were rebuilt against the
guard with the pin check, and each count of the first test is the same:

- no repo flag accepted before `pr`: 9216;
- no repo flag accepted between `pr` and `merge`: 9216;
- a split command read up to the line break and not refused: 28800;
- no mark accepted between the words `gh`, `pr` and `merge`: 19200;
- no Windows line ending accepted after a mark between the words: 6400;
- no Windows line ending accepted after a mark at the end of a line: 9600;
- a mark counted only at the end of the command, not before a line break inside it: 9600;
- a match that resumes after the end of the one before: the test of 44 pairs fails;
- an attached `-R` value not read: 1536;
- a repo value left in its quotes: 1536.

The two variants without a repo flag before `pr` or between `pr` and `merge` now also fail the test
of 44 pairs and misjudge 29952 commands of the pin test.

The guard before this check existed misread 34944, and failed the test of 44 pairs.

On 2026-12-07 six broken variants of the pin check each failed it. The count is the commands of the
pin test misjudged, out of 240000:

- the pin check removed: 124800;
- a prefix match in place of equality: 26400;
- the first pin wins in place of the last: 60000;
- the value after `=` left in its quotes: 19200;
- the pinned value folded to lower case: 19200;
- a flag such as `--body` no longer skipping its value: 19200, and 2400 of the first test.

The guard before the pin check misjudged 124800, the same as the first variant.
