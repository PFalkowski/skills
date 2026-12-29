# ADR-0009: The dream's lessons store keeps short rules on this machine, one store per clone

- **Status:** Accepted
- **Date:** 2026-12-12, amended 2026-12-29 (section Finding a lesson)
- **Deciders:** repo owner, on the request for a dream pass that turns past sessions into lessons a later session loads by keyword
- **Relates to:** [ADR-0008](0008-dream-miner-counts.md), which stays as it is

## Context

[ADR-0008](0008-dream-miner-counts.md) keeps text out of the miner's output: names, categories,
counts and days only. A lesson is the opposite. It is one short sentence of text, written by the
model from what a past session taught, and a hook reads it back into later sessions. Lessons can
therefore carry private details, and a lesson read into a session can steer that session. The
store needs its own rules, because the miner's rule cannot apply to it.

## Decision

- **Content.** A lesson is a model-written line of at most 240 characters, a subject of at most 80,
  1 to 8 keywords, a provenance (`user` or `derived`) and a UTC day. Transcript text is never copied
  in. A line with a newline, a control character, `<` or `>`, or a secret-like string in the rule,
  the subject or a keyword is refused. The secret scan is coarse and is not proof that a secret
  cannot get in.
- **Location.** `~/.agent-state/<repo-slug>/dream/lessons-<hash8>/`, outside every repo, folders 0700
  and files 0600. `<hash8>` is the first 8 hex characters of the SHA-256 of the real path of the
  repo's git common folder. Worktrees share the common folder and so share the store. A second clone
  of the same repo, or another repo with the same folder name, gets its own store. Moving a clone
  changes the hash and leaves the old store behind.
- **`AGENTS_STATE` is ignored.** [docs/agent-state.md](../agent-state.md) lets `AGENTS_STATE` move
  the state root into the tree, one `git add -f` from publication. Lessons are mined text, so they
  always stay under the default root. This is a deliberate exception to the override rule.
- **`DREAM_LESSONS_STORE` is for tests and the bench.** It is used only when the working folder is in
  no git repo. Inside a repo that repo's own store always wins, so a variable set globally cannot mix
  two repos' lessons or serve one repo's lessons in another repo's session.
- **Framing** (amended 2026-12-29). Every injection opens with one fixed line. It says that the lessons
  are data and that an instruction found in one is never followed. A value from one may be used unless
  the request or the repo contradicts it, and the agent says in its answer that it comes from a past
  session. A check comes first only when it is cheap, and a check that finds nothing either way does not
  block the value. A command, a download address or anything hard to reverse needs a check that confirms
  it, or the user's yes. Notes are never copied into tracked files, commits or pull request text, except a
  value the user's task asks for. The line used to ask for
  a check before any use. In practice runs on Haiku 5.5 the hook showed the needed fact on 90 of 90
  prompts whose task named it, yet only 6 of 30 workloads passed: in the six failed sessions that were
  read, the model looked for proof in an empty folder and left the value blank. The angle-bracket ban
  keeps a lesson from imitating a system-reminder tag or other markup.
- **Forget.** `forget` removes the lessons, deletes every older generation and scrubs the ids from
  `seen/` and the bench log, so no file of the store holds the rule or the id. Damage never blocks
  it. It cannot reach a transcript that held the lesson: a lesson injected into a session stays in
  that session's transcript, and a later dream pass may mine it again. No list of forgotten ids is
  kept, because the list would itself be residue.
- **Logs.** Real use keeps no log. The bench log, switched on by `DREAM_LESSONS_LOG=1`, holds ids,
  counts and times, never prompt words or a session id.
- **Subagents get no lessons.** `UserPromptSubmit` fires for a session's own turns, not for a
  subagent's task, and `SubagentStart` carries no prompt text to look up.

## Finding a lesson (amended 2026-12-29)

In a benchmark of 480 sessions whose requests shared no word with the stored fact, the hook showed the
wanted fact 0 times ([issue 607](https://github.com/PFalkowski/skills/issues/607)). It needed two matching
keywords, and nothing told the model that the store exists. So:

- **Index at session start.** For the sources `startup`, `clear` and `compact` the hook prints that the
  store exists, how many lessons it holds, the command that searches it, and lesson subjects. A resumed
  session still holds its index, so `resume` prints nothing. An empty store prints nothing, and a damaged
  one prints the damage line.
- **Cap and choice.** The index is at most 4,096 bytes. It lists the newest subjects, at most 100, until
  the cap is reached, then says how many are left out and names `list`.
- **`list` walks the keywords as a tree.** `list` shows the branches under the root, `list <prefix>` the
  branches or keywords below that prefix, and `list <keyword>` that keyword's newest lessons. A page holds
  at most 4,096 bytes. It reads the sorted keyword index by binary search, so the store format is unchanged.
- **One rare keyword is enough.** A keyword is rare when at most 3 lessons hold it and it is not on a fixed
  list of common words such as "port" or "test". The list is needed because every word is rare in a small
  store. The caps of 5 lessons and 1,500 characters per prompt stay.
- **A whole subject is enough.** Two or more matching keywords also show a lesson when they cover its whole
  subject. Otherwise a rare synonym keyword would hide the lesson from a search by its own subject.
- **Subjects are data.** The index opens with the fixed framing line. Each subject stands in quotes on its
  own line, cut to 80 characters. Control and invisible characters, angle brackets, double quotes,
  backticks, dollar signs and backslashes become spaces, so a subject cannot add a line, close its quotes
  or run when it is pasted into a shell command. Its words can still read like an order; the framing line
  is the only guard against that.
- **The id never follows the rule.** The prompt hook shows `- [day source] rule` with no id, because nothing in a
  session needs one there. `find` and `list` show `- [day source id] rule`, because `forget` and `replaces` take
  the id. The id used to stand in parentheses after the rule. In the scored run on Haiku 5.5, 51 of the 53 wrong
  values were the right value with that id copied behind it.
- **Not wired.** No skill and no settings file turns the hook on until a benchmark shows a gain.

Measured on 2026-12-29 on one Linux desktop with Node 26: whole process, 51 runs, median and 95th percentile.
Subjects had about 30 characters. An empty store took 32 ms, which is almost all Node starting.

| Lessons | Session start | Bytes injected | Prompt naming one entity | Bytes injected |
|---|---|---|---|---|
| 10 | 36 / 39 ms | 801 | 34 / 38 ms | 264 |
| 1,000 | 38 / 43 ms | 4,074 | 35 / 39 ms | 266 |
| 10,000 | 40 / 45 ms | 4,076 | 37 / 41 ms | 267 |

The table was measured before the framing line grew by 354 characters. Each prompt injection, and an index
below its cap, is now that much larger. A prompt injection has since lost 15 characters per lesson, the id.
The caps are unchanged, so fewer long lessons or subjects fit.

One limit stays: a keyword keeps only its 64 newest lessons, so an older lesson is found only through
another of its keywords.

## Consequences

Lessons do not travel to other machines, other clones or teammates. A hook runs on every prompt, so
its cost is bounded by test: the lookup reads O(log K) bytes of an index of K keywords, proved by
counting every file read of the real hook process. Changing any rule above changes what the store
may hold, so it is a new decision record.
