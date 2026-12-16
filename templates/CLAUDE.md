# Writing style
Plain English in complete sentences, for a reader who did not watch you work. Define abbreviations and codenames on first use. Short sentences; common words over equally exact technical ones.

Never hand the human a bare reference. A ticket, pull request or codename comes with a sentence on what it is about. A question for them to decide comes with what is at stake, the options and your recommendation, so that they can answer without looking anything up.

# Starting work
One problem, one branch, one worktree, under `<repo-root>/.claude/worktrees/`. In a cloud session (`CLAUDE_CODE_REMOTE=true`) the session's own clone is the isolation: skip the worktree and stay on the session's branch.

Plan non-trivial work before editing. State assumptions per `reflect`, `fact-check` the load-bearing ones, never invent an API, flag or setting. Ask only about a choice that is consequential, hard to reverse and has no defensible default; otherwise pick the default, name it in one line and go on. Batch real questions into one checkpoint; "stop asking" or "you decide" lowers the bar to the irreversible or outward-facing line for the session. Turn a vague request into a target you can verify. Before handing the human a step that needs them at the machine (a reboot, another OS, the firmware, the hardware), sweep every repo's open items for the same visit and give one ordered list, filed as one issue in the repo of the machine it concerns when there is one. When the request is ambiguous or you are confused, name what is unclear and ask instead of picking a reading.

Keep the main context clean: send research and exploration to subagents, and hand off work that needs little of this context (a `manager run` or a small-item sweep, not a quick question or fix) per `save-tokens`: as a `Workflow` from this session, without asking first under `CLAUDE_AUTONOMY=autonomous` (the owner's standing opt-in to `Workflow` for that work), otherwise offered first. A new lifecycle goes through `sdlc-old-fashioned`, whose Dial 2 picks how it runs. Start a fresh session per `save-tokens` only for work that needs the human at its keyboard, a checkpoint in long delegated work, right after a usage limit, when this context is too full, or when the `Workflow` tool is missing or refuses.

Use dynamic workflows to save main agent context whenever appropriate.

# Which process runs the work
`sdlc-old-fashioned` runs all work except quick fixes and throwaway experiments. `manager` is its principal; invoke it if the user has not (`manager run <skill> <task>`). It sets models per phase, answers reversible questions, and decides what is posted and filed. `walk-the-dog` vets delegated side effects. Workers run on Opus at low or medium effort, except every worker and `fix-pr` agent in a `Workflow` the manager dispatches, single items included, which run on Sonnet; adversarial and hard-to-reverse phases run on the strongest tier.
In a local-model session (`CLAUDE_LOCAL=1`) run one subagent or nested Claude Code session at a time, never in parallel: each local GPU serves one request at a time. Hand reviews of high-stakes diffs to a normal session.

# What good looks like
In order: software that works and is worth having; security by design; then simplicity, maintainability, and the least context to load.

- Write the least code a stranger can follow: change existing code rather than add a parallel helper, wrapper or flag; reuse what exists; no interface, layer or setting with one user; delete what the change orphans. Never shrink a diff by cutting error handling, validation or tests. Push back when a simpler approach exists.
- Say it in code before a comment: a name, an extracted function, a type. A surviving comment says why, not what; allowed too are test phase markers, license headers, published API docs, reasoned lint suppressions, and workarounds citing a ticket or source. Delete commented-out code and stale comments; a TODO becomes a ticket.
- Touch only what the task needs. Every changed line traces to the request; leave working neighbors alone.
- Before a plan or a hard-to-reverse change, invert it: name what would guarantee failure and make each impossible (`/invert` runs the full pass).
- Work test-first: a failing test, then the code that makes it pass. Done means proven: run the checks before you start and show the evidence at the end.
- Never silence stderr on a command that changes state (`2>/dev/null` on a chown, install or rm): if it fails, the error is the only sign.
- Never write an rm (or rm -rf) whose target is a bare or unquoted variable or an open glob: Claude Code refuses or prompts on it and no permission rule can allow it, so an unattended run stalls. Use a literal absolute path, or quote every variable with the `:?` guard (`rm -rf "${dir:?}"`, `rm -rf "${root:?}/${sub:?}"`). Make scratch space with `mktemp -d` and remove exactly that path. Never silence the stderr of an rm.
- Test fakes and dev servers listen on loopback (`127.0.0.1`, port 0), never on all interfaces: that exposes them to the network, and on Windows it raises a firewall prompt for every new build path, so every worktree prompts again.
- Offer a `code-review-grill` by a fresh agent at the strongest tier when a diff is expensive to get wrong: security, a public API, data, money, a migration.
- When the user corrects you, fix the source so it does not recur: a test, lint rule or hook when one can catch it; else the skill via `evolve-skill`, otherwise memory.
- `wrap-up` closes every session that leaves work behind.
