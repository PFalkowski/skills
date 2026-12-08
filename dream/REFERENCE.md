# dream: reference

## Miner fields

`scripts/mine-dream.mjs` writes one JSON object with one row per line. Its counting rules are recorded in [ADR 0008](../docs/adr/0008-dream-miner-counts.md).

| Field | What it holds |
|---|---|
| `window` | the first and last UTC day seen |
| `files`, `skipped_lines`, `skipped_files` | transcripts read, lines that were not JSON, files that vanished before they could be read |
| `total`, `by_skill`, `by_workflow`, `by_phase` | token usage as `input`, `output`, `cache_creation` and `cache_read`, each API response counted once. Tokens processed is the sum of the four. |
| `workflows`, `phases` | runs per status, `failed_killed` token usage, `agents`, `verifier_agents`, `results`, and `verdicts` split into `changing`, `not_changing` and `unclassified` |
| `patterns` | a skill and a correction category with the number of distinct `days` it occurred on; `proposable` is true only at 3 days or more, for a skill the repo defines |
| `skills` | invocations per skill: `model` (Skill tool calls) and `typed` (slash commands) |
| `top_sessions`, `other_sessions` | the 20 sessions with the most tokens processed, then the rest summed |
| `corrections`, `other_corrections` | the 100 newest correction positions (`session`, `line`, `day`, `category`, `skill`), then how many more there are |

Correction categories: `phrase` (the user's turn opens with no, stop, wrong, I said or a similar phrase), `rejected-tool` (the user declined a tool call), `interrupt` (the user pressed Esc outside a tool call).

Context names, never a proposal target: `other` (a name the repo does not define), `unknown` (a workflow run with no summary), `unattributed` (no skill was active or attributed).

## Inputs and companion skills

Only `miner.json` is required. Every other input and every companion skill may be missing; the dream still completes and prints each proposal as plain text. A companion skill is present when it is in your skills list, or when its `SKILL.md` is in the repo or in `~/.claude/skills/`.

| Input or skill | Use when present | Fallback when absent |
|---|---|---|
| `miner.json` | always; read it first | run the miner; with no transcripts, report that and stop |
| `LESSONS-LEARNED*.md` and postmortems in the repo | corroborate a finding | the finding stands on the miner counts, marked uncorroborated |
| Lifecycle retrospectives and chronicles under `~/.agent-state/<repo-slug>/` | corroborate a finding | the same |
| Feedback memory under `~/.claude/projects/<project>/memory/` | corroborate a correction pattern | the same |
| README, `docs/adr/`, CLAUDE.md | check whether a finding is already ruled on | note the check as skipped |
| The target's `SKILL.md` | name the text a proposal would change and its line count | name the skill only |
| `evolve-skill` | route for a change to a skill's text | route `none` |
| `benchmark-skill` | named beside every change to a skill's text, for the benchmark rule | say that the change still needs a benchmark |
| `save-tokens` | route for a token finding about context size or model choice rather than skill text | route `none` |
| `recurring-improvement` | route for a finding that needs a scheduled process | route `none` |
| `postmortem` | route for a correction pattern whose root cause is not yet known | route `none` |
| `housekeeping` | route for a finding that a document is stale or contradicts the code | route `none` |
| `prompt-backlog` | route for concrete one-off work to queue | route `none` |

The wider list of feedback sources and the finding-to-route table belong to `recurring-improvement`: see its [signal sources](../recurring-improvement/REFERENCE.md#half-a--signal-sources-since-last-run--30d) and the routing table that follows them.

## Finding categories

| Category | Source | Upper-bound saving |
|---|---|---|
| `hungry` | a skill, workflow or phase among the largest by tokens processed | its tokens processed |
| `failed-spend` | a workflow with runs that ended `failed` or `killed` | its `failed_killed` tokens processed |
| `idle-verifier` | a phase with verifier agents and results whose verdicts are never `changing` | the phase's tokens processed |
| `recurring-correction` | a `patterns` row with `proposable` true | its `days`, as corrections avoided |

## Report shape

```
# Dream report <YYYY-MM-DD>

Window: <first> to <last>, <files> transcripts. Read: <inputs>. Skipped: <inputs, and why>.

## Token economy

| Rank | Target | Category | Evidence | Action | Route |

## Recurring corrections

| Rank | Target | Category | Evidence | Action | Route |

## Context

<counts for other, unknown and unattributed rows, and for patterns under 3 days>

## Proposals

<deletions, then changes, then additions; net lines of skill text added and removed>
```

- Target is one name the repo defines: a skill, a workflow, or `<workflow> / <phase>`.
- Evidence is counts from `miner.json`, with `session:line` positions for a correction.
- Action is one sentence. Route is a companion skill's name, or `none`.
- Label each saving as an upper bound.
- A section with no finding says "None this window." instead of a table.

## Weekly miner

Opt-in and removable. It runs only the deterministic miner once a week and leaves a notice that fresh data is ready. Run it from inside the repo, with the skill installed at `~/.claude/skills/dream`; `install` refuses otherwise.

```
bash ~/.claude/skills/dream/scripts/weekly.sh install   # write and enable a weekly systemd user timer
bash ~/.claude/skills/dream/scripts/weekly.sh remove    # disable it and delete its two unit files
bash ~/.claude/skills/dream/scripts/weekly.sh run       # what the timer runs
```

- `install` writes `dream-<repo-slug>.service` and `dream-<repo-slug>.timer` under `${XDG_CONFIG_HOME:-~/.config}/systemd/user/`, with the absolute path of `node`, and enables the timer.
- `run` writes `miner.json` and a one-line `READY` notice to the day folder, and sends a desktop notification when `notify-send` exists. When the miner fails or finds no transcripts, the run exits non-zero and `systemctl --user status dream-<repo-slug>` shows the unit as failed.
- Without systemd, use a crontab line instead, for example Mondays at 09:00:

  ```
  0 9 * * 1 cd <repo> && DREAM_NODE=<absolute path of node> bash ~/.claude/skills/dream/scripts/weekly.sh run
  ```

The model step is not scheduled: it starts when the user types `/dream`, which reuses the day's `miner.json`. An unattended weekly model run is a deliberate follow-up that needs its own review of tools, permissions, hooks and spend.
