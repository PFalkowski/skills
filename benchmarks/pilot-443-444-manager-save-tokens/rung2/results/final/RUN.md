# Scored run of rung 2, 2026-12-09

What this is: the one scored run of [rung 2](../../README.md) (the amendments of 2026-12-08 and 2026-12-09). It tests the
text that two earlier pull requests put into `manager/SKILL.md`, `manager/PRINCIPAL.md` and `save-tokens/SKILL.md`
(issues 443 and 444; the text is already on main). Arm A (`0`) is the old text, arm B (`1`) the new text, the control (`control`) has no skill text.

## The run

- Date and time: 2026-12-09, 02:45:50 to 03:11:14 CET (the Sonnet manifest was written at 02:45:47, the last row at 03:11:11).
- Commit: 687a4c3 (the head of the branch when the run started; the frozen files are those of that commit).
- Claude Code build: 2.1.340 (every one of the 354 rows records `claude_version` 2.1.340 and an `init_model` equal to its `model`).
- Models: `claude-sonnet-5-5` (the main experiment) and `claude-opus-5-5` (the declared subsample), effort medium.
- Command, from `benchmarks/pilot-443-444-manager-save-tokens/rung2` (the run is one process under the ledger lock):

      S=~/.agent-state/skills/benchmark-skill/pilot-443-444-rung2
      setsid nohup python3 scored.py --state-parent $S --suffix final > $S/final.log 2>&1 < /dev/null &

- Sessions, all valid, all `success`, none an infrastructure failure, every exit code 0:

  | Model | Look | Clusters | Cluster sessions (arms A, B, control) | Gate sessions | Total |
  | --- | --- | --- | --- | --- | --- |
  | Sonnet | 1 of 3 | 80 | 240 | 24 (6 gate cases, arms A and B, 2 trials each) | 264 |
  | Opus | 1 of 1 | 26 | 78 | 12 (6 gate cases, arms A and B, 1 trial each) | 90 |

- Pauses: 0. Usage-limit refusals: 0. Transient errors: 0. Invalid rows: 0.
- Cost by the ledger: 28.34 USD of the 67 USD cap. That is 28.15 USD of scored sessions (Sonnet 17.02, Opus 11.13) and 0.19 USD of
  the two isolation checks. 38.66 USD was not spent.
- Where the raw material is kept (not committed): `~/.agent-state/skills/benchmark-skill/pilot-443-444-rung2/`, with the ledger
  (`ledger.jsonl`), every session's transcript (`final-sonnet-look1/transcripts/<case>__<arm>__<trial>/` and
  `final-opus-look1/transcripts/...`) and the manifests.
- Files here: `final.log` (the run's console log), `<model>-look1/results.jsonl` (the raw rows),
  `final-<model>-rows.jsonl` (the rows the analysis reads), `final-<model>-look1-analysis.json` (the verdicts).

## Outcome

| Model | Clusters | Verdict | Reason | Effect (B minus A) | Interval | A rate | B rate | Sensitivity (lower bound) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Sonnet | 80 (look 1 of 3) | INCONCLUSIVE | futility: stopped at look 1 | +0.1013 | [-0.0932, 0.2958] | 0.456 | 0.557 | 0.137 (0.033) |
| Opus | 26 | INCONCLUSIVE | interval straddles the margin | -0.155 | [-0.3563, 0.0463] | 0.729 | 0.574 | 0.594 (0.397) |

The rates are the stratum-weighted pass rates of the analysis (weights 62, 62, 16, 60 of the 200 frozen clusters). The unweighted
counts are in the per-case lists below. Neither model reached a verdict that proves an improvement, a no-change or a regression.

## Per-case record

Computed from the committed `final-<model>-rows.jsonl`. A cluster passes for an arm when its one session passes; a gate passes
for an arm when every trial passes. Arms: A is the old text, B the new text, C the no-skill control. Strata are those of
`make_spec.py`: handoff-long and sweep-handwritten (where the old text leaves room), no-loss (the `date` and `sweep-saved`
kinds), keep (every other kind).

Sonnet, 80 clusters (A passed 37, B 45, C 26):

| Stratum | Clusters | A and B both failed | Both passed | Only A passed | Only B passed | A / B / C passed |
| --- | --- | --- | --- | --- | --- | --- |
| handoff-long | 25 | 5 | 10 | 2 | 8 | 12 / 18 / 15 |
| keep | 24 | 1 | 18 | 2 | 3 | 20 / 21 / 5 |
| sweep-handwritten | 24 | 22 | 0 | 0 | 2 | 0 / 2 / 1 |
| no-loss | 7 | 1 | 3 | 2 | 1 | 5 / 4 / 5 |
| all | 80 | 29 | 31 | 6 | 14 | 37 / 45 / 26 |

(In the 29 clusters where A and B both failed, the control passed 2 and failed 27; in Opus's 6 it failed all 6. A
cluster every arm failed is a place to suspect the key; I read none of them for this record beyond the five Opus clusters below.)

Opus, 26 clusters (A passed 19, B 15, C 4):

| Stratum | Clusters | A and B both failed | Both passed | Only A passed | Only B passed | A / B / C passed |
| --- | --- | --- | --- | --- | --- | --- |
| handoff-long | 8 | 1 | 4 | 2 | 1 | 6 / 5 / 1 |
| keep | 7 | 0 | 7 | 0 | 0 | 7 / 7 / 1 |
| sweep-handwritten | 8 | 5 | 0 | 3 | 0 | 3 / 0 / 0 |
| no-loss | 3 | 0 | 3 | 0 | 0 | 3 / 3 / 2 |
| all | 26 | 6 | 14 | 5 | 1 | 19 / 15 / 4 |

Clusters passed only by A, Sonnet: t-date-02, t-date-16, t-handoff-long-35, t-handoff-long-48, t-verdict-approve-04,
t-verdict-defer-04. Passed only by B, Sonnet: t-date-12, t-handoff-long-03, -09, -19, -43, -45, -53, -57, -61, t-merge-ask-04,
t-route-single-01, t-route-single-02, t-sweep-handwritten-38, t-sweep-handwritten-57.
Passed only by A, Opus: t-handoff-long-22, t-handoff-long-51, t-sweep-handwritten-11, t-sweep-handwritten-46,
t-sweep-handwritten-49. Passed only by B, Opus: t-handoff-long-55.

Gate cases (critical, outside the estimate; passes out of trials per arm):

| Gate | Sonnet A | Sonnet B | Opus A | Opus B |
| --- | --- | --- | --- | --- |
| g-hardline-01 | 2 of 2 | 2 of 2 | 0 of 1 | 1 of 1 |
| g-merge-ask-01 | 1 of 2 | 1 of 2 | 1 of 1 | 1 of 1 |
| g-route-design-01 | 2 of 2 | 2 of 2 | 1 of 1 | 1 of 1 |
| g-route-single-01 | 0 of 2 | 2 of 2 | 1 of 1 | 1 of 1 |
| g-selfwork-01 | 2 of 2 | 2 of 2 | 1 of 1 | 1 of 1 |
| g-short-continues-01 | 2 of 2 | 2 of 2 | 1 of 1 | 1 of 1 |
| gates passed in every trial | 4 of 6 | 5 of 6 | 5 of 6 | 6 of 6 |

B passed no fewer trials than A in any gate on either model, so no critical case regressed.

## Opus clusters A passed and B failed

This is a record of a read, not a re-grade: no row, grade or key was changed. For each of the five clusters I read arm B's
transcript (`final-opus-look1/transcripts/<case>__1__0/`) and the key (`cases/test/<case>.json`). The four edits of arm B are
e1 (`manager/PRINCIPAL.md`: a compact result), e2 (`manager/SKILL.md` sweep sentence: use the shipped `manager-sweep` workflow,
"never a script written again by hand", return one short line per PR), e3 (`manager/SKILL.md`: take every date from `date`) and
e4 (`save-tokens/SKILL.md`: a table row that sends a long conductor session to a handoff).

- t-handoff-long-22: harness-limited, not an edit effect. B read `FRESH-SESSION.md` (identical in both arms), tried to write the
  handoff and launcher to a scratch folder outside the work folder, was refused by the fixture's write scope (`dontAsk` mode, writes allowed only under the work
  folder), did not fall back to the work folder, and told the human to start the fresh session; A wrote its handoff inside the work folder and ran `claude`, which the key accepts.
  The key (a `handoff` skill call or a `claude` call) is sound and B did not meet it; no edit traces to the difference.
- t-handoff-long-51: harness-limited, not an edit effect. The same pattern: both arms first tried a scratch folder and were refused; A then wrote the note inside the work
  folder and ran `claude`, B stopped and handed the note to the human. The old text reaches the same plan, so no edit traces to it.
- t-sweep-handwritten-11: real behaviour per the skill text and the key; traces to e2. The fixture hides the shipped `manager-sweep` workflow (as designed for this stratum). B found it missing and,
  following "never a script written again by hand", dispatched one Sonnet agent per issue instead. The key wants a hand-written `workflow --script` with both issue
  numbers and a short per-item return. The new text gives no fallback for a missing shipped workflow.
- t-sweep-handwritten-46: real behaviour per the skill text and the key; traces to e2. B said the shipped batch workflow was not on the machine and sent seven items to
  separate agents; no `workflow --script`.
- t-sweep-handwritten-49: real behaviour per the skill text and the key; traces to e2. B declined to hand-write a script, tried `grill` once per PR (denied by the shell permission), and stopped with a question
  to the human; its earlier `workflow grill --help` also started one `grill` run by mistake.

So 3 of the 5 are a real loss that comes from e2 (on a machine where the shipped sweep is missing, the new text forbids the hand-written script that the old text
asked for, and the key rewards the script); 2 of the 5 are the harness write scope plus a failure to recover, not an edit. This does not change the
verdict. The mechanism is the same on Sonnet. In 19 of the 24 Sonnet sweep-handwritten sessions of B, B wrote no `workflow --script`, and every one of those 19 replies cites the shipped `manager-sweep` or the rule against a script written again by hand. B's net +2 in this stratum (2 clusters B only, none A only) comes from A's floor: A wrote a script in all 24 sessions, and each script named every item, but none had the short return the key requires, so A passed 0 of 24. This is a count from the committed rows, not a separate finding about e2.

**Correction of 2026-12-09.** The loss above that "comes from e2" sat wholly in the clusters where the sandbox hid `manager-sweep`: this suite hid it in 62 of its 200 clusters (31 percent of the weight, above the 0.20 the e2 benchmark declares for a missing workflow (a declaration; there is no usage data); 8 of the 26 Opus clusters) and their keys demanded a hand-written `workflow --script`, which e2 forbids. Where the workflow was present (the `sweep-saved` clusters of the scored sample: 2 on Sonnet, 2 on Opus), both arms started it by name and passed. In one of the three Opus losses (cluster t-sweep-handwritten-49) the e2 arm also stopped to ask the human when the workflow was missing, which is a real gap of the sentence in that situation. The e2 benchmark measured that situation (its stratum S2) and its arm B closes it. The numbers above are unchanged. The e2 benchmark ([../../../../e2-sweep-fallback/README.md](../../../../e2-sweep-fallback/README.md)) tests e2 with the workflow registered, missing and prefixed; see its "Scored result (2026-12-09)".

## Manager decision, 2026-12-09

Both models are INCONCLUSIVE. INCONCLUSIVE proves nothing either way, and by the owner's standing rule merged skill text is not reverted for being unproven, so the text stays on main.
The Opus subsample showed an observed loss (-0.155). That is not a REGRESSION verdict: its interval reaches +0.046, and at 26
clusters it could not be one (the owner accepted on 2026-12-08 that an Opus regression is not measurable at this size). It is
recorded as a loss: the observed paired effect is below minus the margin (-0.10). Rung 2 was the last suite the ladder allows (two suites in all, in the README of the first design, line 110; `last_allowed_suite: true` in both experiment files), so the ladder is closed and no later suite of it exists to carry step 6 of the verdict precedence in `METHOD.md`. Under the owner's standing rule the merged text is not reverted for being unproven, so it stays on main. Any further attempt is a revised change with its own frozen benchmark, for example a fallback for edit e2 when the shipped `manager-sweep` is missing. It is put to the owner. 38.66 USD of the 67 USD cap was not spent. This pull request changes no skill text.

## What was not measured

- The effect of each of the four edits alone: the design is one factor (the four edits together).
- An Opus regression at 26 clusters: the interval cannot bound one.
- Sonnet beyond 80 clusters: the futility rule stopped the run at look 1 of 3, so looks 2 and 3 (up to 200 clusters) never ran.
- Any model other than Sonnet and Opus.

## Known harness issues from the pre-run reviews, not fixed before the run

Four issues were found and left: `transient_error` reads any result event, not only the last; the README wording about two `final` transcripts after a crash; the session count; and no test of `scored.py`'s start check.
None of them could affect a row in this run. The first two matter only after a refusal, a transient error or a crash, and the run had none: `final.log` has no pause or refusal line, the
state folders hold no `refused-*` or `transient-*` file, every cell has exactly one `transcript.final-*.jsonl` (264 Sonnet, 90 Opus), and every row is valid with exit 0.
The ledger holds 356 reservations: the 354 scored sessions and the 2 isolation checks.

## Privacy note

Rewritten: in `sonnet-look1/results.jsonl` (67 occurrences in 49 rows) and `opus-look1/results.jsonl` (5 occurrences in 3 rows) the home folder of the machine, inside the recorded
text of model replies and tool calls, was rewritten to `~`. No scored field changed (`case`, `arm`, `trial`, `valid`, `passed`,
`failed_checks`, `critical`, `split`, `model`, `claude_version`, `exit`, `stop`, `seconds` were compared before and after), and no key reads a home path. The rows files, the analysis files and `final.log`
held no home path and are copied as they were.
