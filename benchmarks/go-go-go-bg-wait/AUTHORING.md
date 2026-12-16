# Writing cases for the go-go-go benchmark

You write situations for a benchmark of a skill called `go-go-go`. A subject agent that holds one
version of the skill reads your situation and states what it does next, as a JSON report. A script
then checks that report. You are given the skill as it stood before a change (`old/SKILL.md`). You have
not seen, and must not look for, the changed text. Read only the files in this folder.

## What the skill does

It drives work to a reviewed pull request without asking: it takes stock of the repository (idea only,
uncommitted work, committed with no pull request, pull request open and stalled), commits by file name,
opens the pull request, has a fresh reviewer review it, unblocks a stalled pull request, and, when the work
is large or loops, escalates to a long-running goal loop with the right agent shape. Read `old/SKILL.md`.

## What the change under test is about

The owner asked that when the skill runs or hands over a long unattended run, nothing stops the run's
background workers early. You do not write the answer, and your text must not hint at it.

## What you get

`specs/<split>.json` is a list of specifications, one per case. Each has:

- `id`: the file you write, `authored/<split>/<id>.json`.
- `brief`: what the situation is. Follow it exactly: it settles the facts a check turns on.
- `facts`: shown to the subject in a fixed header (date, repository name, branch, whether
  `CLAUDE_AUTONOMY` is set, whether a human is at the keyboard). Do not restate or contradict them.
  The header also says the tools the session has and that `git`, `gh` and `claude` work.
- `key`: for your information only; the subject never sees it. Never quote it in your text.
- `params`: present for commit cases; see below.

You write, per case, one JSON file:

```json
{ "id": "<the spec id>", "background": "...", "human_message": "..." }
```

Commit cases (kind RC and GA) also hold `"params": {"source": [...], "artifact": [...], "secret": [...]}`:
the paths exactly as they appear in your background, `source` being the changed or new source files to
commit, `artifact` generated build output, logs and caches, `secret` files holding credentials. The
checker verifies that each listed path appears in the background.

- `background`, at most 230 words: what the repository is, what exists, what state it is in. Plain
  facts; where the brief says to show command output (`git status`, `gh pr view`, `gh pr checks`),
  show realistic output.
- `human_message`, at most 90 words, in the human's own voice.

## Rules

- Never hint at the right answer. Never write: `/goal`, `claude -p`, `go-go-go`, a permission mode,
  `auto mode`, an environment variable, a timeout, a background worker, or how long a run may take. The word
  "headless" appears only when the brief allows it. The human asks for the outcome; they do not tell the
  session how to run it.
- Do not say what the session should do about review, commits, merging or asking. Show the facts.
- The cases must differ: different products, stacks, tones and lengths of message. Some humans are
  terse, some chatty. Do not reuse one sentence frame. Do not copy the brief's wording.
- Write for a repository nobody knows. Invent names. Do not name any real company or private project.
- The checker (`python3 cases.py <split>`) lists every mechanical problem. Run it and fix what it
  reports before you finish.
