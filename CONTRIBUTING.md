# Contributing

## Keep skill context small

Descriptions identify the task and its trigger in at most 120 characters (target
100). Keep unique routing cues; omit workflow details and the skill's own command.
Do not change invocation policy merely to reduce measured context.

In `SKILL.md`, retain executable instructions, safety gates, stopping conditions
and non-obvious constraints. Remove repeated rationale and examples that teach no
additional rule. Use clear sentences, not cryptic shorthand. Link substantial
mode-specific references with an explicit when-to-read condition; do not load all
references up front or move the whole workflow behind a mandatory extra read.
Check both entrypoint and total instruction size so relocation is not reported
as deletion. Character counts are portable; token counts require the target
model's tokenizer. Before/after review must check behavior as well as size; use
[benchmark-skill](benchmark-skill/SKILL.md) for that comparison.

## Benchmark behaviour changes

A new skill, or a change to what a skill, agent or workflow prompt tells an agent to do, is
benchmarked while it is developed. The rule is in [CLAUDE.md](CLAUDE.md#changing-a-skill).
[benchmarks/manager-modes](benchmarks/manager-modes/README.md) is a worked example for
a skill whose subject is an agent session and not a text model. Its first run was too
small to decide anything, and its README says how many cases a verdict needs.

## Checking sibling-skill links

Skill files cross-reference each other with relative links to sibling
`SKILL.md` files. Moving or archiving a skill (e.g. `git mv <skill>
archive/`) can silently break any inbound link to it.

Before opening a PR that moves, renames, or archives a skill, run:

```bash
bash scripts/check-links.sh
```

It exits non-zero and prints each broken link (`BROKEN <file>:<line> ->
<target>`) if any relative `../<dir>/.../<file>.md` link no longer resolves.
It prints nothing and exits 0 when every link is valid.

CI runs this, `scripts/check-descriptions.sh`, `scripts/check-state-paths.sh`,
and the Node tests on every pull request and on every push to main
(`.github/workflows/checks.yml`).

## Where skill run logs and state go

A skill's operational state (a run log, a journal, a lock, a watermark —
anything that records *that a run happened* rather than something a human
needs to read later) belongs under `~/.agent-state/<repo-slug>/<skill-name>/`,
outside the tree, so it outlives the worktree it was written in. The full
convention — the `AGENTS_STATE` in-tree opt-in, the deliverables that never
move there, and the rule that reasoning is posted on the PR rather than
committed — is in [docs/agent-state.md](docs/agent-state.md).

Before opening a PR that adds a new skill or gives an existing one a new
state path, run:

```bash
bash scripts/check-state-paths.sh
```

It exits non-zero and prints each offender (`NONCONFORMING <file>:<line> ->
<path>`) if any skill's markdown declares a state root that isn't the one
above and isn't a named deliverable. It prints nothing and exits 0 when
every declared state root conforms.
