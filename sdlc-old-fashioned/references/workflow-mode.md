# Dynamic-workflow mode — the lifecycle as a script

Dial 2's dynamic-workflow option ([SKILL.md](../SKILL.md)). The phases, gates and quality standard are the
skill's; this file holds only what is particular to running them as [`workflows/sdlc-workhorse.js`](../../workflows/sdlc-workhorse.js).

## When

The conductor dispatches that script and **never authors its own**. It is autonomous by construction (Dial 1 is
autonomous in this mode) and ends at a merge-ready report. Dial 2 picks this mode when it weighs a wrong plan as costly (no revert can
fix it, wide scope, large size), or when the human names the script, because it is the costliest mode: every load-bearing claim and every review finding faces one
refuter. One 11-slice run that added about 1,700 lines used about 13 million subagent tokens (47% design phases, 30%
refuting per-slice review findings, 16% building); budget about 1.2 million per slice. That run used five claims per gate and three design rounds, and predates the one-refuter rule for every claim; the defaults are now three claims and two rounds, so expect less, but that is not yet measured. With `sliceReview: 'off'` none of the per-slice review or its refuting runs. Three measured design phases cost 5-12 million tokens each. Confirm first that this session has a `Workflow` tool; if it does not, say so and run
the lifecycle as fresh process per phase instead.

## Dispatch

```
Workflow({
  name: 'sdlc-workhorse',                  // from a plugin install: 'pfalkowski-skills:sdlc-workhorse'
  args: {
    dispatchedBy: 'sdlc-old-fashioned',    // required; the script refuses any start that does not come from this skill or nights-watch
    goal: '<the change, in enough detail to specify — required>',
    backlogPath: '<state>/backlog.md',     // the conductor's backlog stays the live source of truth
    chronicleDir: '<state>/chronicles',
    startedAt: '<MM-dd HH:mm>',            // stamps every log line with the run
    local: false,                          // set true when the session has CLAUDE_LOCAL=1: the workflow cannot read the environment, so this is the switch; true refuses to start
    // optional, defaults shown
    worktree: null,                        // absolute path of the run's worktree; the script makes it when this is absent or the path does not exist yet
    branch: null,                          // the run branch; defaults to workhorse/<run id>
    inPlace: false,                        // true for "work in place" and for a cloud session (CLAUDE_CODE_REMOTE=true also sets it): run in the checkout you are in, on its branch, with no worktree or new branch made; refused on the default branch
    parallel: 1,                           // only 1 is supported; a higher value throws until each slice gets its own worktree
    maxSlices: 12,
    maxGrillRounds: 3,                     // then unresolved questions defer with their defaults logged
    maxPlanRounds: 2,                      // at least 1; then it stops rather than build on an unapproved design. Pipeline, SEO or consent changes took 4 (static-export run); set 4 for them
    maxClaimsPerGate: 3,                   // claims refuted per premise gate, largest blast radius first. 5-9 per gate went unexamined in the static-export run and later rounds refuted some of them; raise it to 5 for security, public API, data, money or migrations and to 8+ for infra changes
    reserve: 60000,                        // output tokens held back per slice
    reviewStance: 'single',                // code-review-grill Step 0; 'quorum' fans out one reviewer per concern
    reviewConcerns: ['correctness', 'documentation'],   // quorum only; the script appends 'quality-standard'
    sliceReview: 'full',                   // 'blockers-only' or 'off' turns per-slice review down; see Slice review below
    libraryIndex: null,                    // '.nights-watch/library/INDEX.md' if the repo keeps one
    tiers: { document: 'sonnet' },         // per-phase model; fable throws; spec, grill, plan and plan review never drop below opus
    efforts: { review: 'xhigh' },          // per-phase effort over the defaults below; an unknown effort value throws
  },
})
```

`tiers.refuters` is off by default, and stays off until a benchmark proves it; leave it out unless you are measuring it. It lists one to three refuter
models, cheapest first, each with an optional effort (default `efforts.verify`): `tiers: { refuters: [{ model: 'haiku', effort: 'medium' }, { model: 'sonnet' }, { model: 'opus' }] }`.
The first model judges every claim and its `confirmed` is accepted, except for about 5% that are spot-checked. Anything else goes to the next model, which is not told why it is asked; if the two disagree, the last model decides.
The run logs one `Refuters:` line with the counts, and the record's `refutations` holds every vote with its model.

Without `backlogPath` or `chronicleDir` the prompts carry the placeholder
`$HOME/.agent-state/<repo-slug>/sdlc-workhorse/<run-id>/…` for the agents to resolve. The run id comes from `startedAt` (or the goal's words) and a hash of the goal, so two different goals do not share a folder; pass both paths when a later dispatch must continue the same run.

**If the name is not found**, dispatch by `scriptPath` instead, resolved rather than guessed. From another project
this works only when the settings allow Read on that path and on the real folder behind any link:

- link install: the skills repo is the parent of the junction target of `~/.claude/skills/sdlc-old-fashioned`
  (`readlink`, or `(Get-Item ~/.claude/skills/sdlc-old-fashioned -Force).Target`); the script is
  `<repo>/workflows/sdlc-workhorse.js`. A lexical `..` through the junction does not reach it.
- plugin install: the `installPath` of the `pfalkowski-skills@<marketplace>` entry in `~/.claude/plugins/installed_plugins.json`, plus
  `/workflows/sdlc-workhorse.js`.

`test -f` the path. If neither the name nor the path resolves, **stop and report blocked** — never improvise a
lifecycle script in its place. On Windows a CRLF copy fails `scriptPath` validation; pass the file's contents
as `script` instead ([WATCH.md § Dispatch](../../nights-watch/WATCH.md)).

## Slice review

`sliceReview` sets how much the script reviews each slice. Every finding faces one refuter.

| Value | Dispatches | Safe when |
|---|---|---|
| `full` (default) | The reviewers, then one refuter per finding. | No whole-PR review follows, so this is the only review the diff gets. |
| `blockers-only` | The same reviewers, told to report only blocking findings; any other finding is dropped before refuting. | A whole-PR `code-review-grill` follows and will catch the minor findings. |
| `off` | No per-slice reviewer and no review refuter. Tests, the quality rules in the builder prompt and the document phase still run. | A strongest-tier whole-PR `code-review-grill` follows, and the slices are small and well tested. |

Never use `off` when no whole-PR review will follow: the run would report a diff nobody reviewed as merge-ready.

## What the script enforces

| Discipline | How |
|---|---|
| Every agent works in the run's one checkout | The first step makes (or adopts, when a resumed run finds it already there) one worktree and branch, or with `inPlace` uses the dispatcher's own checkout and branch. Every prompt names its path and branch, so no agent commits in the main checkout. After each RED and GREEN step a read-only check requires the run branch head to have moved and that step's new commits to be reachable from neither the main checkout's HEAD nor the local default branch; unrelated movement of either does not trip it. Reviewers and refuters are given the slice's exact `base..head` commit range, because the builders commit and a plain `git diff` is empty. The script passes no `isolation` option: a worktree per call would hide each slice from the next. |
| Never build on a red baseline | Phase 1 runs the repo's checks and throws if any fail. |
| No phase gets skipped | The phases are the script; documentation cannot be dropped for running long. |
| The author never grades their own work | Every grill is a separate agent handed the artifact as text. |
| No code before a real red test | A second agent confirms the RED failed on the asserted behaviour; a false red stops the slice. |
| Unprovable = false | Load-bearing claims at each premise gate, and review findings, face one refuter. The refuter is even-handed: it answers refuted or confirmed only on a run, a quoted source or two sources, otherwise unverifiable. Only a confirmed claim reaches the next phase as `VERIFIED PREMISE`. |
| The premise is floored | Spec, grill, plan and plan review run at opus or above whatever `tiers` says, and the clamp is logged. |
| Effort is the script's, never the launching session's | Every agent names its effort, because one that does not inherits the session's. Defaults: `high` for spec, grill, plan, plan review, code review, refuters and the RED check; `medium` for slicing, claim extraction, docs and the retro; `low` for the baseline and the quote check; RED and GREEN at the slice's own effort. `efforts` overrides any of `baseline`, `spec`, `grill`, `plan` (also the plan claims' answer agent), `planReview`, `slice`, `review`, `verify` (refuters, the RED check, and the plan claims' decomposer and split checker), `claims`, `quotes`, `document`, `retro`. Efforts are not floored: unlike `tiers`, a caller can lower any phase, and nothing logs it. A test fails any dispatch without an explicit model and effort, and counts the `agent(` call sites in the script against the kinds its run reaches; the count relies on one call site per kind. |
| A reviewer "approved" with a refuted claim is still a block | The static-export run's round 4 verdict was approved yet the run reported the plan unapproved, because one claim stayed refuted. Fold or fix the refuted claim before the last round, or the run stops with nothing built. (On an approved last round a claim refuted at its first check is deferred; a claim no refuter could settle blocks `mergeReady` unless the fallbacks below settle it.) |
| A plan claim no refuter can settle is never lost | A claim its refuter left unverifiable is split into at most 3 checked atoms (per [atomic-decomposition](../../atomic-decomposition/SKILL.md); a refuted atom refutes its branch, an unsettled atom is kept). Atom checks and answer re-checks skip the verdicts the first checks cached. Whatever stays unsettled then gets exactly one answer round: the planner answers it with evidence, withdraws it, or marks it "settled by test X", a test that must fail before the change exists, as the last resort. An answer without its evidence, reason or test is no answer. Answers are re-checked by a fresh refuter, never trusted. A claim that is still unsettled or refuted is a blocker of its own, with every verifier's finding. A claim marked settled by test X reaches the build as the first test its slice runs. Only a claim that stayed unsettled may take that route. |
| Deferred controls need a hook | When a control goes to the owner (approval check, variable group), the plan must create the hook the owner will attach it to (an `environment`, a named variable). |
| Pipeline macros and cleaning are test-backed | Every `$(name)` in pipeline YAML is checked by a test against a declared variable, and every "folder is cleaned between runs" assumption is proven for the agent pool that runs it. |
| invert in design | Plan and plan review read invert/SKILL.md; every failure mode names what blocks it. |
| The quality standard is a gate | GREEN writes to `less-is-more` and `no-comment`; a verified breach blocks `mergeReady` whatever its severity. |
| Findings are verified | Every review finding is refute-tested before it counts, by one refuter; a blocking one the refuter leaves unverifiable blocks `mergeReady`. A dead or unverifiable refuter is no verdict. |
| A gate that did not run did not pass | A dead reviewer, lens or claim extractor blocks `mergeReady` and is named in `mergeBlockedBy`. |
| Docs ship with the code | The Document phase updates docs and re-runs the baseline. |
| The retro closes every path | Including a run that stopped at the design gate. |
| No irreversible line is crossed | There is no merge, push, publish, migrate or spend path in the script, and every agent that writes is told never to push or touch a PR. |

## Reading the report

The script writes its full record to `<state folder>/record.json` and returns only a short result, so the conductor's context stays small: `goal`, `mergeReady`, `mergeBlockedBy`, `stoppedAt` (when set), `worktree` and `branch` (where the run's commits are), `slices` (`id`, `green`, `skipped`), `findingsBySeverity`, and `recordPath`. If `recordPath` is null the record agent failed and `recordNote` says so; the findings below are then lost, so say so in the PR. Read the fields below from the file at `recordPath`, only the part you need, and never paste the whole file into the conversation.

- `mergeReady` — every planned slice built and green, every gate ran, no blockers, no verified blocker/major or
  quality-standard finding, baseline still green. When false, `mergeBlockedBy` says why; report it unsoftened.
- `stoppedAt` — the design never cleared its gate; no code was written.
- `slices[].verifiedFindings` (in the record only) — findings that survived refutation, each with its `rule`.
- `planClaims` — plan claims settled after the plan review, in claim order: confirmed by its atoms, confirmed after the answer round (a rewording in its confirmed wording, with the claim it `replaces`), withdrawn, or to be settled by a test (with the slice that carries it and a `green` or `not green` result). They are never part of a `VERIFIED PREMISE`. A planned test no slice carries is named in `mergeBlockedBy`.
- `blockers` / `deferred` — each plan claim left unsettled or refuted is its own blocker, `plan claim <status>: <claim>`, whose detail holds every vote, atom and answer. Otherwise, what needs a human, and what was parked in the backlog with a default chosen.
- `retro`, `reproduction` — lessons, and enough to pick the run up cold.

The script itself never pushes or touches a PR; its agents commit only on the run's branch. When it returns, the conductor, in order:

1. commits any remaining run work on the run's `branch` in its `worktree` (never in the main checkout);
2. pushes and opens the PR with the manual-testing notes Phase 8 asks for, as a draft with `mergeBlockedBy` in its body when `mergeReady` is false;
3. posts the record's `spec`, `plan`, each slice's `verifiedFindings` (severity, rule, summary, evidence), and `retro` on the PR ([SKILL.md](../SKILL.md), Step 0.7);
4. runs Phase 9 onward: `code-review-grill` on the PR head, Phase 10, the Phase 12 merge gate, Phase 13.

When `stoppedAt` is set, no code was written: post the spec, plan and retro from the record on the tracker issue instead and report.
