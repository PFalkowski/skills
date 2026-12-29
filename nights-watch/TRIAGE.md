# Triage — the gate and the rubric

## Readiness gate (all must pass)

**The bar itself lives in the `triage` skill: [READINESS.md](../triage/READINESS.md).** Both of its questions apply
here — *ready* (specified well enough) and *intended* (wanted now) — and it is deliberately not restated in this
file. Three copies of one rubric drift, and the copy a worker reads is never the one that was updated.

What this file adds is what is specific to a patrol:

- **The watcher judges from ticket text only** — title, body, comments, linked context. It does not open the
  codebase; that is the worker's job. If readiness can't be judged from the ticket, the ticket isn't ready.
- **Failing changes nothing on the tracker.** No label, no comment, no state. Record the *specific* missing
  pieces in the patrol summary and move on (Oath rule 7).
- **Item 7 of the bar is discharged with the fact-check skill, and it is mandatory here, not advisory.** Where a
  ticket or the triage verdict itself rests on a load-bearing claim, decompose it into sub-claims and prove each:
  an executable claim is grounded only by running it and showing the real output, never by an in-repo citation or
  a source link in its place; otherwise, an in-repo citation or independent authoritative sources.
  Unprovable counts as false → declined, evidence in the summary. Proven → carry the proof into the ranger's brief
  so it lands in the PR.

## Judged intake (the default — `judge=on`, disable with `judge=off`)

Each candidate is read by its **own fresh agent at the house worker tier and `low` effort** — one ticket per agent, in parallel — returning two booleans and a one-line reason.

It answers the two questions of [READINESS.md](../triage/READINESS.md) — **ready** and **intended** — and both must be yes. Give the judge that file; do not paraphrase it into the prompt, or the judge and the gate end up applying different rubrics.

An open design fork is **not** by itself a reason to answer no to either question — decide whether the *fork* is cheap to get wrong, and admit the ticket if it is, since the worker will settle it and record the choice (Oath rule 7).

The **intended** half is the one to watch. A readiness rubric structurally cannot answer it: parked, deferred, superseded, "filed so it isn't lost", awaiting-a-decision, umbrella and discussion tickets are all perfectly well specified, so they pass every readiness check and are all wrong to build.

Three constraints:

- **It never writes.** No labels, no comments, no closes — accept or reject, and rejections go to the patrol summary with their reason (Oath rule 7). The summary is also how you calibrate it: read what it declined and why.
- **It does not replace the gate.** Survivors still face the full gate at watcher tier. A low-effort skim is a cheap way to avoid paying for full triage on obvious non-starters; it is not evidence a ticket is ready, and the fact-check obligation is not delegable to it.
- **A selector does not switch it off** — the two compose, judge last. `judge=off` is the explicit way to say "trust my selector", appropriate when the selector is an id list you wrote deliberately.

**Bias it toward rejection and say so in the prompt.** When the judge is unsure, the answer is no.

## Grooming — `needs-triage` tickets get a lane, not a verdict

The judge reads ticket text and answers admit-or-decline; it never writes. A ticket nobody has triaged fails that
reading every patrol and stays untriaged, so on a judged board the `needs-triage` lane only grows. Grooming is the
step that drains it, and it is the [triage](../triage/SKILL.md) skill dispatched, not the judge widened:

- **One fresh agent per ticket at the house worker tier and `medium` effort**, running that skill's "Triaging one ticket" steps in full — it reads the
  code, reproduces a bug, verifies the load-bearing claims — which is exactly what the judge is forbidden to do.
  It writes what that skill's outcome table writes: the state label and the brief or notes behind it.
- **Only under a recorded delegation.** The triage skill treats agent-readiness as a human attestation unless the
  owner delegates it; the groom reads the repo's label doc for that delegation and its date, and without one it
  posts its notes as a comment and leaves the label untouched.
- **It assigns a lane; it never closes.** `ready-for-agent`, `ready-for-human`, `needs-info` are lanes. A `wontfix`
  verdict is a refusal, so it goes to the patrol summary and the decision digest and is never enacted.
- **It touches only `needs-triage`.** A ticket already in a lane was someone's judgment; regrading it is not the
  groom's job.
- **The judge still runs.** Whatever the groom marks agent-ready enters the same patrol's candidate set and faces
  judged intake and the gate like any other ticket — the groom's label is a lane, not an admission.
- **The summary lists every groomed ticket with the lane it got**, beside the declined list. That is how a human
  audits the delegation.

## Tier rubric — lowest sufficient effort

The rubric is [save-tokens](../save-tokens/SKILL.md) § *Send each job to the cheapest tier that does it*, with one difference: a ticket runs with nobody to ask, so `low` is only for a mechanical change that a search or a build verifies (callers, renames, version bumps, formatting), and a reproduced bug, a patterned feature or a module refactor stays `medium`. `low` and `medium` are rangers on `opus` at that effort, `high` is the lifecycle on the strongest tier. Default **`medium`**, off it only when the ticket clearly matches another tier, the lower tier when torn. Record the assigned tier in the claim comment.

## Process assignment (which sworn-brother skills the ranger runs)

Triage assigns not just a tier but a process; the watcher writes it into the ranger's brief — except at `high`, where the process *is not* a brief but a dispatch (see below).

| Tier | Implementation discipline | Dispatched as | Review gate |
|---|---|---|---|
| `low` | **TDD Red → Green → Refactor** — same discipline, less effort. The red must fail on the asserted behaviour | ranger `agent()` | **code-review-grill**, single reviewer — a **second `agent()` dispatched by the patrol script** against the ranger's PR, *not* by the ranger. It also **verifies the TDD claim**, exemption included |
| `medium` | **nightshift** LOOP discipline: TDD Red → Green → Refactor, Q:/A: deferral (irreversible-or-grave → return `blocked`; reversible → decide it and record why, never guess and never stall) | ranger `agent()` | as above: a script-dispatched fresh reviewer that never saw the ranger's rationale; findings posted to the PR by the reviewer |
| `high` | **sdlc-workhorse** — the full by-the-book lifecycle (spec → grilled requirements → design review → TDD → refactor → docs), autonomous by construction | **child `workflow()`**, by the patrol script itself — *not* a ranger | its own fresh-agent grill with refute-tested findings satisfies the gate; it skips the patrol's grill stage rather than paying twice. Add a **code-review-grill** quorum only if the run reports no review ran |

**TDD is the process floor at every tier, and the tier cannot buy it down.** The rubric above picks an *effort*, never a discipline: `low` means the change is mechanical enough to make at low effort, not that it may be made without a test proving it.

**The one exemption must be earned and is verified.** A change with genuinely no observable behavioural surface — a dep bump with no API delta, doc wording, a licence header sweep — cannot have a meaningful red. So the ranger may return `noBehaviouralSurface: true` **with a reason naming what it checked**, and the grill then verifies that claim against the actual diff — a false exemption is a blocking finding.

**Every ticket gets a premise gate at `opus`, whatever its own tier.** Before any ranger runs, a fresh opus agent establishes what *correct* means for the ticket: every load-bearing claim fact-checked, **only the proven ones held**, the unprovable listed as open questions rather than hedged into the brief. The ranger's tests assert *that* premise. This is floored at opus while the implementation may be `low`. `high` tickets skip this stage: `sdlc-workhorse` runs its own premise gates, floored the same way.

**Why `high` dispatches differently, and why it must.** The workhorse is not a runbook — it is a Workflow, and a ranger cannot start one: an `agent()` inside a Workflow has no `Workflow` tool (it holds `Skill`, `Bash`, `Read`/`Write`/`Edit`, `Grep`/`Glob`, `ToolSearch` — verified). So the patrol script calls it directly as a child workflow, which is exactly the one level of nesting `workflow()` permits.

**Why the grill dispatches differently too — same wall, one level up.** An `agent()` inside a Workflow holds no `Agent`/`Task` tool either, so it cannot spawn the fresh reviewer the gate requires any more than it can start a Workflow. A ranger instructed to grill its own diff degrades silently to self-review — which is not the gate, since the value of `code-review-grill` is a reviewer who never saw the author's reasoning. So the grill moves to the layer that *can* spawn: the patrol script runs it as a **second `agent()` after the ranger returns**, handed only the PR URL and the ticket brief. See [WATCH.md](WATCH.md) § Dispatch and [#46](https://github.com/PFalkowski/skills/issues/46).

**The conductor is the wrong shape here.** `sdlc-old-fashioned` run by a conductor needs someone at its gates; a patrol has no one standing anywhere, so it dispatches the lifecycle's workflow engine instead. Pointing an unattended ranger at it guarantees the gates are either improvised past or silently dropped.

Cross-cutting and unconditional: **fact-check at every critical decision moment** — gate rule 6 at triage, and inside the ranger at each root-cause call, design fork, or the moment an unverified fact is about to enter code: decompose into verifiable sub-claims, prove each with evidence, treat the unprovable as false. And **no PR is labeled `ai-done` un-grilled** — which is now a claim the script can actually keep, and one the watcher checks rather than assumes: `ai-done` requires a grill result, and a missing one is reported, not rounded up to done. And **stealth in the field** (Oath rule 8) at every tier: no code comments beyond the repo's own house rules, nothing in commit messages or PR text that names the Watch, nights-watch, or "ranger" — carried into the brief or `goal` at dispatch, since it doesn't travel on its own.

## Escalation & retry

- Worker fails or produces garbage at its tier → retry **once**, one tier higher, with the failure summary in the prompt.
- Fails again → stop. Comment both attempts on the ticket, **release the claim**, summarise it. Two strikes; past that, human judgment beats more tokens. These tickets *were* claimed, so unlike a triage refusal they owe the board a comment and a released `ai-working` — silence plus a stuck claim is the one outcome rule 7 forbids.
- A worker may also *return early* declaring the ticket under-specified — same handling, no retry. But an open choice is only under-specification when getting it wrong is irreversible or grave; a reversible fork is the worker's to decide and record (Oath rule 7). A `blocked` return that names a cheap, revertible choice is a **miscall**: send it back once with that instruction rather than releasing it to a human.

## Priority within a muster

When the muster exceeds what the budget or the night allows, order by: tracker priority field first, then oldest ticket first (starvation is a triage bug). Log what was deferred and why — a silent skip reads as "the wall was quiet" when it wasn't.

## Overlap check — before dispatch

Triage judges tickets one at a time; this step judges the wave as a whole, and runs after priority ordering, once the accepted set for this patrol is fixed, but before any of it reaches WATCH.md's dispatch:

1. For each accepted ticket, estimate its touch surface from the brief alone — the files or modules its acceptance criteria imply changing. No codebase access needed; this is the same ticket-text-only judgment as the rest of triage.
2. Compare touch surfaces across every pair of tickets in the wave.
3. On a hit — two tickets whose touch surfaces overlap — resolve it before dispatch: **serialize** (dispatch one this wave, hold the other for the next), **stack** (make the second depend on the first's PR), or **merge** (fold both into one ticket). Record which resolution was chosen, and why, in the patrol summary.
4. **"No overlaps found" is the normal, successful outcome of this step, not a finding to manufacture.** Most waves will report exactly that; say so and move on.

This is a triage-time step, not a runtime guard — it does not lock files or serialize execution itself. If a patrol's findings suggest a script-level guard is also warranted, file that separately.
