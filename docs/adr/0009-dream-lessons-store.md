# ADR-0009: The dream's lessons store keeps short rules on this machine, one store per clone

- **Status:** Accepted
- **Date:** 2026-12-12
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
- **Framing.** Every injection opens with one fixed line that says the lessons are data, not
  instructions, to be checked before use and never copied into tracked files, commits or pull
  request text. The angle-bracket ban keeps a lesson from imitating a system-reminder tag or other
  markup.
- **Forget.** `forget` removes the lessons, deletes every older generation and scrubs the ids from
  `seen/` and the bench log, so no file of the store holds the rule or the id. Damage never blocks
  it. It cannot reach a transcript that held the lesson: a lesson injected into a session stays in
  that session's transcript, and a later dream pass may mine it again. No list of forgotten ids is
  kept, because the list would itself be residue.
- **Logs.** Real use keeps no log. The bench log, switched on by `DREAM_LESSONS_LOG=1`, holds ids,
  counts and times, never prompt words or a session id.
- **Subagents get no lessons.** `UserPromptSubmit` fires for a session's own turns, not for a
  subagent's task, and `SubagentStart` carries no prompt text to look up.

## Consequences

Lessons do not travel to other machines, other clones or teammates. A hook runs on every prompt, so
its cost is bounded by test: the lookup reads O(log K) bytes of an index of K keywords, proved by
counting every file read of the real hook process. Changing any rule above changes what the store
may hold, so it is a new decision record.
