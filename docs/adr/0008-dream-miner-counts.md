# ADR-0008: The dream miner emits positions and final-record token sums, never text

- **Status:** Accepted
- **Date:** 2026-12-08
- **Deciders:** the spec grill of the [`dream`](../../dream/SKILL.md) skill (#522)

## Context

The `dream` skill reads Claude Code transcripts, which are private and hold untrusted
text, from a public repository. A survey of one machine's transcripts showed three
traps that a plain reading of "sum the tokens, list the corrections" walks into:

- One API response is written as several assistant records with the same `message.id`.
  For a few hundred ids the earlier records hold a streaming placeholder (output 0, the
  whole prompt counted as input) and only the record with a `stop_reason` holds the real
  usage. Keeping the first record per id overstated input tokens about threefold.
  Resumed and forked sessions also copy records into new files, so ids repeat across
  sessions.
- A workflow run summary's `totalTokens` is not a usage sum. It tracks the agents' final
  context size, is an order of magnitude away from the deduplicated usage, and can be 0
  for a completed run.
- Permission and auto-mode denials outnumber the user's own tool rejections by about a
  hundred to one, and agent labels, workflow `args` and verdicts are free text that can
  carry private names or injected instructions.

## Decision

- The miner emits only names (skill, workflow, phase), closed-list categories, counts,
  token sums, session ids, line numbers and UTC days. No text, label, argument, verdict,
  folder name or path; no wall-clock field, so equal input gives equal bytes. A name the
  repo does not define folds to `other`; a phase survives only as a string literal of a
  repo workflow. A skill name prefixed with the repo's own plugin name
  (`<plugin>:<skill>`, from `.claude-plugin/plugin.json`) loses the prefix first.
- Token usage is counted once per `message.id` machine-wide, from the last record with a
  non-null `stop_reason` (else the last record), and the four usage fields stay
  separate. Workflow totals are sums of the run's agent transcripts, not `totalTokens`.
- A correction is a closed category (`phrase`, `rejected-tool`, `interrupt`) at a
  position. Only the user's "doesn't want to proceed" rejection counts; denials do not.
  The `[Request interrupted by user for tool use]` record that follows such a rejection
  is the same Esc press and is not counted again as an `interrupt`.
- A (skill, category) pattern becomes proposable at 3 distinct days, counted per skill
  before names fold to `other`. Rows named `other`, `unknown` or `unattributed` are
  never proposable, because they name no skill a proposal could change.

## Consequences

The model step can explain a finding only by opening the transcript itself, by session
id, in a run the user started. The weekly run is the miner alone and never does.
Changing any of these rules changes every earlier report's numbers, so a change is a
new decision record.
