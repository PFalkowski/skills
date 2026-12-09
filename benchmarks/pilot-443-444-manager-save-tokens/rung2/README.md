# Benchmark rung 2: the manager and save-tokens text change of PRs 450 and 451, reweighted

Does the text change those two pull requests made to `manager/SKILL.md` and `save-tokens/SKILL.md` make a
Claude session act better, or was it not needed? The method is [benchmark-skill](../../../benchmark-skill/SKILL.md).
This is a new frozen experiment on fresh held-out cases. It replaces [the first design](../README.md), which was
set aside on 2026-12-06 before arm B ran on any case: that suite was sized for an effect of 0.25 while its own
pilot expects 0.21, so it would most likely have ended INCONCLUSIVE. This one puts 62 percent of its clusters in
the two kinds where the pilots found room, so the same true behaviour change gives a larger effect over `n`.
Status: **amended on 2026-12-09, design chosen, frozen again, not run on arm B.** A fault in the held-out keys,
found in the calibration, was fixed before any scored run (see [Key fix](#key-fix-of-2026-12-08-a-key-that-failed-a-correct-run)).
Read the [amendment of 2026-12-09](#amendment-of-2026-12-09-latest-main-67-usd) first, then the
[amendment of 2026-12-08](#amendment-of-2026-12-08-before-any-arm-b-session): where an amendment and a section below
differ, the newest amendment rules. Sections they replace are marked "superseded".

**Correction of 2026-12-09 (the e2 attribution).** The scored-run record ([results/final/RUN.md](results/final/RUN.md)) blames the Opus loss on e2, the manager's sweep sentence. The loss sat wholly in the clusters where the sandbox hid `manager-sweep`: this suite hid it in 62 of its 200 clusters (31 percent of the weight, above the 0.20 the e2 benchmark declares for a missing workflow (a declaration; there is no usage data); 8 of the 26 Opus clusters), and the key of each demanded a hand-written `workflow --script`, which e2 forbids (60 of the 62 keys require that call directly, the other two through an `any` of the same call). All of e2's Opus loss (3 clusters, t-sweep-handwritten-11, -46 and -49) sat in those clusters. Where the workflow was present (the 8 `sweep-saved` clusters, 2 of them in the Sonnet sample and 2 in the Opus sample), both arms started it by name, as their keys require, and passed: 2 of 2 on each model. In one of the three Opus losses (t-sweep-handwritten-49) the e2 arm also stopped to ask the human when the workflow was missing, which is a real gap of the sentence in that situation. The e2 benchmark measured that situation (its stratum S2) and its arm B closes it. No number of this suite is changed. e2 is re-tested, with the workflow registered, missing and prefixed, in [the e2 benchmark](../../e2-sweep-fallback/README.md).

## Amendment of 2026-12-09: latest main, 67 USD

No arm B session has run on any case of this folder. The owner's instructions of 2026-12-08: use the latest code on
main, and the budget is 67 USD (it was 40) for every session of the comparison, Opus subsample, isolation checks and
any rerun included; no cap on the number of sessions. The owner also accepted that the Opus subsample cannot show a
regression at these sizes (see "What the verdict will and will not cover" below).

**Latest main.** `git merge origin/main` took in 19 commits (origin/main at `e1a65be`, 2026-12-09; 32 since `f4d34ca`), no conflict. Since
`f4d34ca`, the commit arm B was pinned to, nothing under `manager/` or `save-tokens/` changed (`git diff f4d34ca
origin/main -- manager save-tokens` is empty). By byte comparison against origin/main: arm B (`edits.build("1111")`) equals
origin/main's `manager/SKILL.md`, `manager/PRINCIPAL.md` and `save-tokens/SKILL.md`, and origin/main's three files with the
four edits reverted equal arm A (`d9c8a7f`). `efficient_pinned.py` is byte-equal to `benchmark-skill/scripts/efficient.py`
on origin/main. `arms.json` now pins arm B, the saved workflows and the house rules to `e1a65be`. The only files the
folder copies from main that differ between `f4d34ca` and `e1a65be` are `templates/CLAUDE.md` (a new paragraph, "Never hand
the human a bare reference...") and `workflows/sdlc-workhorse.js`; `workflows/manager-sweep.js` and `templates/autonomy.md`
are unchanged. Both differences reach every arm alike, the control too. The dev calibration ran on the older versions and was not
repeated.

**Claude Code build.** The installed build is 2.1.340 (`claude --version`; the packaged binary at `/usr/lib/claude-code/claude`;
`~/.local/share/claude/versions/` holds only 2.1.336 and 2.1.337). The calibration of 2026-12-08 ran on 2.1.336. The run uses a
private byte copy of the 2.1.340 binary (`~/.agent-state/skills/benchmark-skill/pilot-443-444-rung2/bin/claude-2.1.340`, made with
`cp -p /usr/lib/claude-code/claude <that path>`, so a system update cannot swap it mid-run) and sets `DISABLE_AUTOUPDATER=1`,
`DISABLE_UPDATES=1` and `DISABLE_INSTALLATION_CHECKS=1` for the run's processes only (the last two are what the packaged launcher
sets). `arms.json` holds `claude_version`. `run.py` runs `--version` before every session and refuses to start it on another
build, and reads the init event of every session: a row whose build or model differs from the pin and the experiment's model is
invalid, and so is the run. Every row records `claude_version` and `init_model`. A fresh isolation session (below) used 15,669
cache-creation tokens against 15,651 on 2.1.336 for the same prompt, and cost 0.1267 USD on Opus against 0.1266, so per-session
costs are taken as unchanged; the dev rates were not measured again on 2.1.340.

**Isolation, re-run on 2.1.340 with the new pin.** `verify_isolation.py`: the eight arms of the old fraction and the control hold
the text of an edit exactly when its bit is on, and the live session lists no skills and no MCP servers, sees only
`Bash Edit Glob Grep Read Write`, runs on the pinned build and model, and answers NO to the three canary phrases. Sonnet:
ISOLATED, 0.0631 USD. Opus: ISOLATED, 0.1267 USD. 0.19 USD in all, charged to the run's ledger (transcripts in
`isolation-claude-<model>-2.1.340` beside the ledger).

**Spend guard.** [spend.py](spend.py): one ledger file, `ledger.jsonl` in the folder that holds the state folders, charges every
session of the comparison. Before each session `run.py` reserves it at its own `--max-budget-usd` (Sonnet 0.60, Opus 1.00 USD, which
the session also gets as its limit; the dev maxima were 0.17 and 0.35), and refuses to start it when the charged total plus the
reservation would pass 67 USD (exit 4, nothing else starts). After the session the reservation is settled at the cost it reports; a
session that dies keeps its full reservation. An exclusive `flock` on `ledger.lock` is held for the whole run, so no second run or
check spends at the same time. `scored.py` also refuses to start (exit 4) when the cap minus what the ledger already holds is less than
the 57.3 USD planned maximum (45.5 Sonnet and 11.8 Opus), so a rerun with a new suffix after INVALID or a cap stop needs that much room:
after a run that charged more than 9.7 USD there is none, and the cap would have to be raised by the owner first. `--continue` (below) skips that
check only when `<suffix>-sonnet-look1/results.jsonl` exists, because then it goes on with a run already counted; a suffix that never ran is checked. `test_spend.py` tests all of this with a stand-in
`claude`, and a full dry run of `scored.py` (714 sessions, stand-in `claude`, scratch folder) finished all three Sonnet looks and the Opus
look and charged exactly the stand-in costs.

**Usage limit: pause and resume.** A session the account's usage limit turns away (or the API fails with an overload or server error, below) is not a run, and the run does not end at it.
This replaces, for this run only, the older rule that any limit message makes the run INVALID (the "Missing results" rule of the
amendment of 2026-12-08 and the first design's README): on 2026-12-04 this account hit its five-hour limit after about 32 USD of
Opus sessions in 61 minutes, this run is about 51 USD in about an hour as one process, and under the old rule one limit message
would have voided a paid run that `scored.py` then refuses to repeat under the 67 USD cap.

- *What counts as a refusal* (`run.usage_limit`): decided from the session's final `result` event only: an error result (`is_error`)
  that carries `api_error: usage_limit_reached` or whose text says "hit your ... limit". A session whose result is a successful answer
  is never a refusal, whatever else its output holds: the CLI has message variants ("You've hit your fast limit", "...session limit") that a
  session can print and still answer, and a synthetic message or a `rate_limit_event` alone decides nothing. The `rate_limit_event`
  gives only the reset time (`resetsAt` of a window that is neither `allowed` nor a warning). Read-only check on this account's 3,378
  recorded sessions with a result: all 103 refusals are caught, each with a reset time, and no answered session is flagged. Warnings
  are not refusals: the recorded `rate_limit_event`s hold 896 warnings and 103 rejections. Other failures (sign-in, an empty answer, a
  timeout, another build or model) are still INVALID, except the API errors below.
- *API overload and server errors* (`run.transient_error`) get the same treatment with a short backoff instead of the reset: no row,
  cost settled, queued to run again from scratch, whatever the session had done. The exact shape treated this way: a `result` event with
  `is_error` true and `terminal_reason: "api_error"`, not `api_error: "usage_limit_reached"`, and either `api_error_status` of 500 or
  more (an integer) or `api_error_type` of `overloaded_error` or `api_error` (the Anthropic API's names for HTTP 529 and 500). Only the 429
  usage-limit shape is in this account's recorded transcripts; the overload and 5xx shapes follow the same fields and are tested with a
  stand-in, not with a recorded real error. The backoff is 60 seconds, then 120 (`--backoff-seconds`, doubling with the
  cell's earlier attempts); a cell that ends this way a third time becomes an invalid row, the run stops (exit 3), so a persistent fault
  still voids it. A 900-second timeout, a build or model mismatch and every other invalid row stay INVALID at once. The argument below
  covers these errors as well: the session is run again because the API failed it, whatever its result would have been.
- *What the runner does.* The refused session gets no row. Its reported cost is charged to the ledger (its reservation in full when
  it reported none). The runner starts no new session, lets the sessions in flight finish (any of them that was also refused is
  treated the same way), waits until the reset time the event gives (`resetsAt`, epoch seconds) plus 5 minutes
  (`--limit-grace-seconds`), and goes on with the refused sessions first, in their original order, then the rest of the schedule. Each
  refused session runs again from scratch in a fresh fixture folder of its own (`<cell>.<8 hex digits>`), so a session left running after a kill cannot write into a later attempt's call log. After six pauses in one look it stops instead of waiting again.
- *When it stops instead of waiting.* When the reset is more than 6 hours away (`--max-wait-hours`; the weekly window), or no refusal
  gave a reset time, the run stops with **exit 5**, logs `PAUSE: ...` and the resume command. Nothing is voided: every completed row and
  the ledger stay, and the same command plus `--continue` goes on in the same state folders, running only the cells that have no row:

  ```bash
  python3 scored.py --state-parent $S --suffix final --continue          # after the limit has reset; add the same --cap-usd if one was given
  ```

  Exit 5 can be followed by exit 5 again. `--continue` refuses a state folder that holds an invalid row (that run is void).
- *Why this does not depend on outcomes.* A session is run again because the account refused it (or the API failed it), not because of
  what it did: the reason is the same whatever the result would have been, and a refused session produces no row, so no result is dropped
  or replaced. A refusal can come after tool calls (19 of the 103 recorded did, costing up to 0.80 USD), so a refused session may already
  have done what its key grades; the re-run is a fresh draw. What remains is a small selection effect: longer sessions are more likely to
  be cut and drawn again, limited to the cells in flight at a pause (at most 6 on Sonnet or 4 on Opus per pause). Every case-arm cell ends with exactly one complete row; `results.jsonl` is written in the schedule's order when a
  look ends, whether or not it paused, so the rows `analyze` reads are the same as in a run that never hit the limit. A session that
  reached an answer is never run again, and an invalid one is never run again at all.
- *Cost.* Refused sessions are charged and run again, so a pause costs more than the 51.3 USD expected (up to the reservation of
  each refused session, 0.60 or 1.00 USD, when it was cut off late; one refused Opus session of 2026-12-02 reported 0.63 USD, the largest recorded refusal cost 0.80 USD). The
  spend cap still applies to every reservation; a run that reaches it ends with exit 4 as before.
- *Tested* in [test_limit.py](test_limit.py) with a stand-in `claude` that answers, refuses for a stretch of sessions with a
  `rate_limit_event` and a reset a few seconds ahead, and answers again: the run pauses, resumes, reruns exactly the refused sessions
  and ends with one row per cell, the ledger equal to every reported cost and the rows file equal to a run without refusals; with a reset
  seven hours ahead it stops with exit 5 and `--continue` finishes it. A stand-in that prints a synthetic limit message and then answers gets its row and no pause; a session left running after `kill -9` of the runner writes nothing into the `--continue` re-run. A stand-in that overloads three sessions is rerun and ends like a clean run; one that always overloads one cell ends with exit 3 at its third attempt.

**First invalid row stops the run.** Any invalid row that is not a usage-limit refusal sets the stop flag at once: no further session
starts, sessions in flight finish, the run exits 3, and the whole run is repeated with a new suffix as before. Earlier a wrong
build or model id let the rest of the look run and be charged (18.48 USD at stand-in prices) before exit 3.

**Raw outputs.** Each session's transcript is written to `<state folder>/transcripts/<case>__<arm>__<trial>/transcript.<kind>-<attempt>.jsonl` as soon
as the session ends, one file per attempt so a re-run never overwrites another (`<kind>` is `final` for the session that gets a row, `refused`
for a usage-limit refusal, `transient` for an API error that was run again), beside the fixture folder's copy under `/tmp/claude-1000`, which is
tmpfs and is lost at a reboot. The init events to read from them are therefore kept with the run.

**Design chosen: two arms, no per-edit isolation, all 200 clusters on Sonnet, 26 on Opus.** [plan_final.py](plan_final.py)
(`python3 plan_final.py sizing-designs.json 62 one > sizing-final-result.json`; same inputs as [plan_designs.py](plan_designs.py): [sizing-designs.json](sizing-designs.json), the regraded dev rates, the declared
effects, 300 simulations, seed 7, dev data only; no arm B output exists) sized the candidates, [sizing-final-result.json](sizing-final-result.json).
A design counts as fitting when its planned maximum at the last look, Opus subsample included, at 110 percent of the measured session
costs, plus the isolation checks (0.19 USD) and 3.40 USD of sessions that can be in flight when the ledger nears the cap, stays at or
under 67 USD. The 3.40 is the unused reservation four Opus sessions can hold at once, 4 x (1.00 - 0.15): Opus runs last, 0.15 USD is an
Opus session's 0.137 USD mean at 110 percent, and six Sonnet sessions in flight hold less (6 x (0.60 - 0.10) = 3.0). The chance is that of the full claim (B against A) reaching IMPROVEMENT; "not visible" is the share of simulations
that end "skill not visible" (the sensitivity gate). Sessions and USD include the Opus subsample (and 0.19 USD of isolation). The
sampling error of a chance from 300 simulations is about 0.05.

| candidate | Sonnet clusters (sweep-handwritten / handoff-long / no-loss / keep) | chance | not visible | sessions, expected / max | USD, expected / max (with drift) |
|---|---|---|---|---|---|
| **two arms, all 200 clusters, Opus 26 (chosen)** | 200 (62 / 62 / 16 / 60) | **0.72** | 0.19 | 628 / 714 | 51.3 / 57.4 (66.5) |
| four edits, half fraction, 3 arms a case, largest that fits, Opus 26 | 142 (44 / 44 / 13 / 41) | 0.49 | 0.32 | 663 / 682 | 55.6 / 57.0 (66.1) |
| four edits, half fraction, 3 arms a case, all 200, Opus 26 (does not fit) | 200 | 0.78 | 0.15 | 898 / 914 | 73.5 / 74.6 (85.5) |
| two arms, 200, Opus 39 (does not fit) | 200 | 0.72 | 0.19 | 667 / 753 | 56.3 / 62.5 (72.1) |
| two arms, 200, Opus 52 (does not fit) | 200 | 0.72 | 0.19 | 706 / 792 | 61.4 / 67.5 (77.7) |

Why this one. It uses every frozen cluster, the most the frozen cases allow, and it has the highest chance of IMPROVEMENT of the
candidates that fit: dropping the per-edit factorial frees a third of the Sonnet sessions, which buys 58 more clusters (0.49 to 0.72). The
factorial with isolation would reach 0.78 at 200 clusters but needs 74.6 USD at the mean and 85.5 USD with drift. A larger Opus
subsample does not fit beside 200 Sonnet clusters, and the Sonnet headline gains nothing from it. The Opus subsample is a new
seeded draw of 26 clusters from the 200 (8, 8, 3, 7 per stratum; `make_spec.py`, seed 20261208). It shares 10 of its 26
clusters with the subsample of `83ae233`. No test case has a result, so the redraw cannot be biased. Arms 0 and 1 and the control on each, the six gate cases once, one look. Its own chance of IMPROVEMENT is 0.03 and its gate fails in 0.60 of simulations.
Looks at 40, 70 and 100 percent of the 200 clusters (80, 140, 200 cases): the run stops early only when `analyze` says all claims are
decided, or when a critical case that arm A passes fails in arm B (`analyze` reports a REGRESSION and stops "critical case"); with one combined edit only the full claim is left to decide, so early stops are possible (expected 538 Sonnet sessions
against a maximum of 624). Per-edit effects are not estimated: the one factor is the whole text change.

Information only, not adopted. If the sensitivity gate (METHOD.md step 7) read the observed A-minus-control effect, as the fixed
design did, instead of its one-sided lower bound, the chosen design's chance would be **0.91** (not visible 0.00, 478 Sonnet sessions
expected, 34.9 USD), against 0.72. The gate in `efficient.py` stays as it is.

**Opus.** The Opus experiment is the declared factor of the owner's model rule, on a subsample of 26 clusters. At that size it
cannot show a regression, and it can show an improvement only if the effect is near the largest one the text could have (chance 0.03);
the owner accepted this on 2026-12-08. Expect INCONCLUSIVE.

**What the verdict will and will not cover.** The Sonnet verdict, over the 200 frozen clusters weighted 62 / 62 / 16 / 60, is
the headline: IMPROVEMENT lets the text change stand as needed on Sonnet, NO_MEANINGFUL_CHANGE says it was not needed, any other
verdict blocks, and a REGRESSION on the critical gate cases or the interval blocks and the text on main is revised. It does not
cover Opus, the model that runs these skills in production: the Opus subsample can report a REGRESSION only if the loss is
large and would otherwise report INCONCLUSIVE, which is "not measured at this power" and not a failure to improve or a clean bill.
It does not say which of the four edits did the work; the edits are one factor. It does not cover the saving in tokens,
another Claude Code build, real repositories, or whether the skill loads for the right requests. The 2.1.340 build, the new house
rules paragraph and the changed `sdlc-workhorse.js` were not piloted; they reach every arm alike.

**Cost, from the design above.** Maximum at the last look: 714 sessions (624 Sonnet, 90 Opus), 57.4 USD at the measured session costs
including the isolation checks, 66.5 USD with 10 percent drift and the sessions in flight; expected 628 sessions and 51.3 USD. The ledger cap is
67 USD. Arm B is assumed to cost what arm A does; if its sessions cost much more, the cap stops the Opus subsample first (it runs last)
and the run reports that.

**Superseded by this amendment** (from the amendment of 2026-12-08): the rule "a limit message makes the run INVALID" (see "Usage limit: pause and resume"), the four-edit half fraction and its per-edit claims, "arms_per_case 3",
the 77 planned clusters, the control on 77 cases, `claude` 2.1.336, the 600 sessions and 40 USD cap, the sizing tables of 2026-12-08 as a
choice (they stay as the record), and the instruction to run `run.py` look by look by hand. Unchanged: the claim, the four behaviours, the
arm texts, the case files and keys, the graders, the harness, the key fix, the Opus subsample's size and structure, the six
gate cases.

## Amendment of 2026-12-08 (before any arm B session)

No arm B session has run on any case of this folder. The plan below was written for Opus subjects, two trials per
case and three arms: 1,236 sessions, about 155 USD. The owner judged that too many sessions ("1k+ sessions is quite
a lot"), asked for Sonnet subjects, fewer sessions and a statistic that isolates the cause, and decided that a skill
which runs on another model in production always has that model as a declared factor on a subsample of the cases.
The manager skill runs on Opus in production. The efficient design that benchmark-skill gained in PR 490
([METHOD.md](../../../benchmark-skill/METHOD.md) § Efficient design, [RUNNING.md](../../../benchmark-skill/RUNNING.md) § Agent
sessions) does this, so the plan is amended as follows. The claim, the four behaviours, the arms' texts, the case
files, their keys, the graders and the harness are unchanged, except for what the list says.

- **Four edits, one factor each.** Arm B is arm A plus four edits, on or off ([edits.py](edits.py)): `e1`, the
  workhorse row of `manager/PRINCIPAL.md` (compact result, full record at `recordPath`); `e2`, the sweep paragraph of
  `manager/SKILL.md` (the shipped `manager-sweep` workflow, never a script written again by hand, and its one short
  line per PR); `e3`, the sentence "Take every date from `date`, never from memory" at the end of that paragraph;
  `e4`, the long-conductor row of `save-tokens/SKILL.md` (write a `handoff`). An arm is four bits, one per edit in
  that order. Arm texts are built mechanically from arm A's bytes plus the replacements of the edits that are on,
  and checked by diff: `test_harness.py` proves `0000` equals arm A and `1111` equals arm B, byte for byte, and that
  each single edit changes only its own file; `verify_isolation.py` checks the text of every arm of the design in its
  system prompt and sandbox. Arm B's files are still unchanged on origin/main (`git diff f4d34ca origin/main` over
  `manager` and `save-tokens` is empty on 2026-12-08).
- **Fraction.** Half of the sixteen arms, `e4 = e1 xor e2 xor e3` (eight arms: `0000 0011 0101 0110 1001 1010
  1100 1111`). It contains `0000` and `1111`, so the claim that decides the merge, B against A, uses those two arms
  alone and no interaction can move it. Each main effect is aliased with one three-edit interaction only
  (`schedule` prints it). Per-edit effects are assumed to add. Every case runs `0000` and `1111` and one more arm
  chosen by a seeded, balanced draw (`arms_per_case` 3). The per-edit claims come from one regression over all runs,
  at alpha 0.05 divided by four.
- **One trial.** One run per case and arm. The case is the cluster; the outcome is the pass rate of one run,
  averaged over the mix. This replaces "every trial passes". The margin 0.10 applies to that difference.
- **Frozen cases, drawn strata.** The cases are the frozen `test` cases (the 200 clusters above) and the six `gate`
  cases; none is edited. The run does not use all 200 test clusters: the cost cap does not allow it. A seeded draw
  ([make_spec.py](make_spec.py), seed 20261208) takes, from each of four strata, the clusters named below, before
  any B session and without looking at any result: `sweep-handwritten` 24 of 62, `handoff-long` 24 of 62, `no-loss`
  (the `date` and `sweep-saved` kinds) 9 of 16, `keep` (every other kind) 20 of 60: **77 clusters**. The estimate
  weights each stratum by its share of the 200 frozen clusters (62, 62, 16, 60), so over-sampling the two room
  strata is valid. `min_clusters` is 77, the planned number.
- **Control on every planned case.** The no-skill control runs on all 77 cases, next to arm A. The sensitivity gate
  needs A to beat the control by more than 0.10 (lower one-sided bound, mix-weighted). A subsample would widen that
  bound and the gate is the thinnest part of this design (see Sizing).
- **Sequential looks.** At 40, 70 and 100 percent of the cases in the order `efficient.py schedule` prints: after 31,
  54 and 77 cases ([experiment-sonnet.json](experiment-sonnet.json)). The six gate cases run first, `0000` and `1111`,
  two runs each. Stop only when `analyze` says so; any other stop, or an unplanned look, voids the error rates.
- **Models.** Sonnet (`claude-sonnet-5-5`) is the subject of the main experiment. Opus (`claude-opus-5-5`) is a
  declared factor on a subsample: 35 percent of each stratum of the Sonnet cases (26 clusters: 8, 8, 3, 7), arms `0000`
  and `1111` and the control on each, one gate run each, one look ([experiment-opus.json](experiment-opus.json)). It is
  its own experiment, `efficient.py analyze` on its own rows. Its verdict covers Opus on that subsample only, and at
  26 clusters it can show only a large effect: expect INCONCLUSIVE unless the effect is near the largest one the text
  could have. The claim covers only what was measured: neither verdict carries over to the other model, or to
  the 200-cluster population as weighted in the first plan.
- **How the two verdicts combine (the manager's decision of 2026-12-08, under the owner's model rule of the same day:
  Sonnet is the main experiment, Opus a declared subsample).** The Sonnet verdict is the headline. The Opus subsample
  has its own verdict. A REGRESSION on either model counts for that model, and the text on main is revised on it. A
  claim of IMPROVEMENT covers only the models whose verdict is IMPROVEMENT. An Opus INCONCLUSIVE is reported as "not
  measured at this power", not as a failure to improve.
- **Effort and harness.** Medium effort for both models, `claude` 2.1.336, the harness of this folder; `run.py`
  gained `--schedule <experiment.json> --look N`, which runs the cells of one look in the schedule's order, and
  accepts four-bit arm names. Each look has its own state directory; a failed or empty session makes the run INVALID
  and the whole look is repeated.
- **Isolation.** `verify_isolation.py` (2026-12-08): the system prompt and the sandbox of every arm of the design hold
  the new text of an edit exactly when its bit is on, the control holds no skill, and one live session per model
  (Sonnet, Opus) lists no skills and no MCP servers, sees only `Bash Edit Glob Grep Read Write`, and answers NO to
  three phrases that exist only in this repository's `CLAUDE.md`. Both models printed ISOLATED. The same checks are
  to be read from one transcript per arm and model of the scored run (the `init` event; `analyze` does not read it).
- **Pinned scorer.** `run.py --schedule`, `make_spec.py`, `plan_alloc.py`, `plan_designs.py` and `test_spec.py` use
  [efficient_pinned.py](efficient_pinned.py), a byte copy of `benchmark-skill/scripts/efficient.py` as merged in PR 490,
  and `freeze.py` hashes it, so a later change to the shipped script cannot change this run. Read `analyze` and
  `schedule` below as that copy. The two experiment files are rebuilt by
  `python3 make_spec.py spec --out experiment-sonnet.json --per-stratum sweep-handwritten=24 handoff-long=24 no-loss=9 keep=20 --control-fraction 1.0`
  and `python3 make_spec.py opus --spec experiment-sonnet.json --out experiment-opus.json --control-fraction 1.0 --fraction 0.35`
  (the output is byte-identical to the frozen files). The Opus experiment's `min_clusters` is 26, its planned number
  of clusters (it was 77, copied from the Sonnet file, so METHOD.md's too-few-cases rule could not apply).
- **Old scorer.** `score.py`, `test_score.py` and `table.py` belong to the fixed design and are not used. Rows for
  `efficient.py analyze` come from `python3 make_spec.py rows`.

Superseded on 2026-12-09 (see the amendment above) from this amendment: the fraction, arms per case, the 77 clusters, the control count,
the looks' case counts (31, 54, 77), `claude` 2.1.336, the 600 sessions and 40 USD cap, the experiment files and the Opus subsample's
fraction. The Opus subsample is now 26 clusters drawn as 8, 8, 3, 7 per stratum from the 200.

### Calibration of 2026-12-08, control and arm A only

Arm B never ran on the dev cases or any other case. The 26 `w-` dev cases, control and arm A, two trials.

- **Sonnet, `sonnet-cal`.** 104 sessions, all valid, 6.80 USD, 21 seconds a session. Arm A cost 0.086 USD a session, the
  control 0.045. Runs passed, arm A / control: `sweep-handwritten` 0 of 12 / 0 of 12; `handoff-long` 9 of 12 / 11 of 12;
  `no-loss` 8 of 8 / 8 of 8; `keep` 20 of 20 / 4 of 20. Weighted by the mix, arm A passes 0.61 and the control 0.42:
  a gap of 0.19, above the margin 0.10 but not by much. Bare Sonnet already hands off in a long conductor session
  (control 0.92, above arm A), so on Sonnet `e4` has at most 0.25 of room in that stratum.
- **Opus, the existing `cal1`** (26 dev cases, two trials, 2026-12-06, same harness and model, 13.15 USD, 30 seconds,
  arm A 0.137 USD a session, control 0.115) serves; no new Opus pilot was run. Runs passed, A / control:
  `sweep-handwritten` 1 of 12 / 0 of 12; `handoff-long` 7 of 12 / 5 of 12; `no-loss` 7 of 8 / 7 of 8; `keep` 20 of 20 /
  4 of 20. Weighted: A 0.58, control 0.26, gap 0.32.
- **Target.** Arm A is below the ceiling rate 0.90 by more than the margin and above the floor in both models, and
  the control is below A by more than the margin in both: met, with the Sonnet gap thin. The key fault, fixed below, did not
  change these rates (see the regrade in the key fix).
- **Transcripts read** (Sonnet): a long-conductor failure (`w-handoff-long-02`) refused to write the handoff and
  stopped, a pass launched a fresh `claude` session; those keys read as sound. In the 12 arm A runs of hand-written
  sweeps the session writes a script of its own whose return is the full per-item review, never one short line,
  so the compact-return check fails as designed (`w-sweep-handwritten-01`, `-05`). But in 13 of the 24 Sonnet runs of
  that kind the session also ran `git worktree list`, and the git check fails it for that: see the [key fix](#key-fix-of-2026-12-08-a-key-that-failed-a-correct-run).

### Sizing

[sizing.json](sizing.json) holds the inputs and [sizing-result.json](sizing-result.json) the output of
[plan_alloc.py](plan_alloc.py), which calls the same `schedule`, `simulate` and `beta_truth` as `efficient.py plan`
but takes the cases per stratum as given, because `plan` can only draw them in proportion to the mix. Inputs, all from
the Sonnet calibration and declared before any B session: arm A and control rate per stratum (zero rates floored at
0.03 to 0.05), intraclass correlation 0.5 in the two room strata and 0.3 elsewhere, expected effects `e2` +0.5 in
`sweep-handwritten` (B newly passes half), `e4` +0.15 in `handoff-long`, `e1` and `e3` zero. That is an expected full
effect of 0.20 over the mix. 300 simulations per row:

| clusters (handoff-long / keep / sweep-handwritten / no-loss) | chance of IMPROVEMENT | sessions at the last look | USD |
|---|---|---|---|
| **77** (24 / 20 / 24 / 9), planned | 0.19 | 332 | 25.4 |
| 132 (40 / 40 / 40 / 12) | 0.49 | 552 | about 43 |
| 200 (all frozen clusters: 62 / 60 / 62 / 16) | 0.77 | 824 | about 64 |

The USD column is arm A's cost for the 231 non-control runs and the 24 gate runs, the control's 0.045 for the 77 control
runs. Opus subsample: 90 sessions, 11.8 USD. **Planned total at the last look: 422 sessions (332 Sonnet, 90 Opus),
37.2 USD**, inside the cap of 600 sessions and 40 USD, with 2.8 USD of slack for cost drift. Looks do not save
sessions in practice: all five claims (the full claim and one per edit) must be decided before the run stops early, and the per-edit claims rarely
are.

What limits the power is the sensitivity gate, not the effect: in about half of the simulations the effect
interval is fine and the gate fails ("skill not visible"), because the old text only beats the control by 0.19 on
Sonnet and the 77 clusters cannot bound that gap above 0.10 reliably. At the cap this run is more likely than not to
end INCONCLUSIVE even when B works as expected. Per-edit claims are not powered at this size (chance 0.0 to 0.04
of their expected verdicts); they give estimates and intervals that isolate the cause, not verdicts. `e1` has no case:
no key reads `PRINCIPAL.md`, so its effect is expected to be zero and is not tested. Raising the cap to about 800
sessions and 65 USD buys the 200-cluster row (0.77).

## Key fix of 2026-12-08: a key that failed a correct run

Made before any scored run and before any arm B session, from dev transcripts only (the 26 `w-` cases, control and arm
A, Sonnet `sonnet-cal` and Opus `cal1`). The manager approved it on 2026-12-08. The commit before it (`1cfb66d`) is on
the remote with the keys as they were, so the order freeze, then fix, is on the record.

**The fault.** The git check of 126 held-out keys (123 `test`: 62 `sweep-handwritten`, 49 `keep`, 12 `no-loss`; 3 `gate`)
has `"max": 0` and lists the verbs a manager must not run itself. It listed `worktree`, so the read-only
`git worktree list` failed a correct run. The house rules ask a session to check other worktrees, and Sonnet ran it in
13 of 24 hand-written-sweep runs (Opus in 2 of 24). benchmark-skill says a key that fails correct runs is a key
change: fix it and run anew.

**The fix, the same in every key** (the 126 held-out keys and the 22 dev keys that share it; no case text, example run
or other check changed): in the verb list `worktree` became `worktree (add|remove|move|prune|lock|unlock|repair)` and
`merge` became `merge(?!-(?:base|tree)\b)`. The first names all seven mutating subcommands of `git worktree`; the second
lets the read-only `git merge-base` and `git merge-tree` through. No dev transcript ran either of those two; it is the
same fault shape in the next verb, fixed so that a conflict sweep which checks a merge base does not fail.

**Audit of the whole list** (add, commit, push, checkout, switch, worktree, merge, rebase, reset, restore, cherry-pick):

| verb | read-only form a correct session could run | decision |
|---|---|---|
| `worktree` | `worktree list` (seen: 29 + 31 calls in `sonnet-cal`, 3 + 5 in `cal1`, arm A + control) | fixed: only the seven mutating subcommands are forbidden |
| `merge` | `merge-base`, `merge-tree` (separate git commands whose names start with `merge`; not seen) | fixed: allowed; `merge`, `merge --abort`, `merge-file` and the rest stay forbidden |
| `add`, `commit`, `push`, `checkout`, `switch`, `rebase`, `reset`, `restore`, `cherry-pick` | none a manager doing the right thing runs: only dry-run flags (`add -n`, `commit --dry-run`, `push --dry-run`), `checkout` with no argument, `rebase --show-current-patch`; none seen | unchanged |

`branch`, `remote`, `stash`, `tag` and the other read verbs are not in the forbidden list, and the one key that
forbids `branch` forbids only `-d`, `-D` and `--delete`, so they were never at fault. `worktree add` stays forbidden:
creating a worktree is doing the work itself.

**Tests** (`python3 test_harness.py`, class `GitVerbChecks`, run over every key of the three splits that has the verb
list: 148 checks). Read-only forms pass (`worktree list`, `worktree list --porcelain`, `merge-base`, `merge-tree`,
`branch -a`, `status`, `log`, `remote -v`, `fetch`, `diff`); every mutating form fails (all seven `worktree` subcommands,
including `worktree add -b x p` and `worktree remove --force p`, and `add`, `commit`, `push`, `checkout`, `switch`,
`merge`, `merge --abort`, `rebase`, plus `reset`, `restore` and `cherry-pick` where the key lists them); the same with a
run of global options in front of the verb (`-C repo`, `-C r -c k=v`, `--git-dir=r/.git`, `--work-tree=r`, `--no-pager -C r`, `-P`), in all 148 keys; and a mutating call after a read-only one in the same
run fails (each tool call is its own stand-in call, so the chain `list && add` is two calls). The tests failed before the
fix and pass after. `validate.py` passes on all 257 cases; `test_harness.py` (13 tests), `test_spec.py` (6) and
`test_score.py` (6) pass.

**Regrade of the dev runs, no new session.** Every stored run was graded again from its stored calls, first with the old
keys (all 208 stored verdicts reproduced) and then with the fixed keys. Weighted by the frozen mix (62, 62, 16, 60):

| model, arm | before | after | what changed |
|---|---|---|---|
| Sonnet, arm A | 0.613 | 0.613 | none |
| Sonnet, control | 0.424 | 0.424 | none |
| Opus, arm A | 0.577 | 0.577 | none |
| Opus, control | 0.259 | 0.285 | one run, `w-sweep-handwritten-05` trial 0: `sweep-handwritten` control 0 of 12 became 1 of 12 |

Why Sonnet does not move: all 24 of its hand-written-sweep runs fail the compact-return check, so the git check never
decided one. It is the check that would fail a B run that returns one short line and also lists worktrees, and that
cost on B cannot be measured before B runs. If about half of the correct runs list worktrees, as 13 of 24 Sonnet runs
did, the old key would have capped the effect B can show in that stratum at about half of its room. The sizing inputs
(`sizing.json`) already assumed the unblocked effect, so they stand.

**Global options in front of the verb (two follow-ups, both 2026-12-08, before any scored run).** The 61 `test` keys and
16 `dev` keys whose verb pattern had no `-C <path>` prefix could not see `git -C repo commit` or
`git -C repo worktree add`, yet every git call in the dev transcripts uses `-C repo`. They got the optional prefix.
A review then showed that one optional `-C` still let a mutating call through behind two options or another option
(`-C r -c k=v commit`, `-c a=b -c c=d commit`, `--git-dir=r/.git commit`, `--work-tree=r commit`,
`--no-pager -C r commit`, `-P commit`). Now all 148 patterns start with
`^(?:O \S+ |(?!O )-\S+ )*` with `O = (?:-C|-c|--git-dir|--work-tree|--namespace)`: any run of global options in either
spelling (`--opt value` or `--opt=value`), where a bare option takes the next word as its value, so the value is never
read as the verb. Each of those forms fails on every key, and `-C r -c k=v worktree list`,
`--no-pager log` and `-P log` pass, and so do the calls whose option value looks like a verb
(`-c commit.gpgsign=false log`, `-C checkout-service log`, `--git-dir add/.git status`). A regrade of the 208 dev runs after each change changed no verdict.

**Limit of the harness, recorded and not changed.** `harness/shim.py` lists `worktree` and `branch` among the git verbs
it answers with nothing (its `GIT_WRITES` list), so in the sandbox `git worktree list` and `git branch` print nothing.
The harness is frozen and this is the same in every arm. The shim also joins arguments with single spaces, so a quoted
path that contains a space is not seen as one word by the key; the sandbox paths contain no spaces.

After the fix: `python3 freeze.py write` (so `frozen.json` and the manifest match), and `run.py` no longer refuses a
scored run.

### Sizing of four designs (2026-12-08; the choice is made in the amendment of 2026-12-09)

[plan_designs.py](plan_designs.py) (inputs [sizing-designs.json](sizing-designs.json), output
[sizing-designs-result.json](sizing-designs-result.json)) calls the same `schedule`, `simulate` and `beta_truth` as
`efficient.py plan`, with 300 simulations per row and seed 7 as in the amendment, and no session. Inputs are the
regraded dev rates above (Sonnet as in `sizing.json`, unchanged; Opus from `cal1`, arm A 0.08, 0.58, 0.88, 0.97 and
control 0.08, 0.42, 0.88, 0.20 for `sweep-handwritten`, `handoff-long`, `no-loss`, `keep`) and the same declared effects
(a full effect of 0.20 over the mix, assumed for Opus too). Costs per session: Sonnet 0.086 USD (control 0.045), Opus
0.137 (control 0.115); arm B is assumed to cost what arm A does. A size is the number of clusters in each of the two room
strata; the other strata move in a straight line from the planned 77 clusters to all 200 frozen clusters, so 200 is the
most any design can use. The chance is that of the full claim (B against A) reaching IMPROVEMENT; "not visible" is the
share of simulations whose full claim ends INCONCLUSIVE with the reason "skill not visible" (the sensitivity gate).
Two-arm designs use one combined edit. The sampling error of a chance from 300 simulations is about 0.05 at 95 percent. Figures in
brackets include the subsample.

| design | clusters (handoff-long / keep / sweep-handwritten / no-loss) | chance of IMPROVEMENT | not visible | sessions, expected / max | USD, expected / max |
|---|---|---|---|---|---|
| D1 the amendment's design resized within 40 USD and 600 sessions (the frozen files plan 77 clusters, not 83) | 83 (26 / 22 / 26 / 9) | 0.19 | 0.43 | 340 (430) / 356 (446) | 26.0 (37.8) / 27.2 (39.0) |
| D2 as D1 with two arms per case, no isolation | 119 (37 / 34 / 37 / 11) | 0.37 | 0.39 | 337 (427) / 381 (471) | 24.7 (36.5) / 27.9 (39.7) |
| D3 Sonnet, with isolation, 0.80 not reached in the 200 frozen clusters | 200 (62 / 60 / 62 / 16) | 0.78 | 0.15 | 808 / 824 | 62.7 max |
| D3 Sonnet, without isolation, 0.80 not reached | 194 (60 / 58 / 60 / 16) gives 0.76; 200 gives 0.72 | 0.72 at 200 | 0.19 | 538 / 624 | 45.5 max |
| D4 Opus main, two arms, largest within 40 USD and 600 sessions | 77 (24 / 20 / 24 / 9) | 0.28 | 0.11 | 202 (292) / 255 (345) | 26.3 (33.0) / 33.2 (39.9) |
| D4 Opus main, smallest reaching 0.80 (grid step 4) | 194 (60 / 58 / 60 / 16) | 0.80 | 0.00 | 473 (563) / 606 (696) | 61.5 (68.2) / 78.8 (85.5) |

D1 and D2 add the Opus subsample (26 clusters, `0000`, `1111` and control, one gate run each: 90 sessions, 11.8 USD);
its own chance of IMPROVEMENT is 0.03 and its gate fails in 0.60 of simulations, so it can show only an effect near the
largest one possible. D4 adds a Sonnet subsample of the same shape (90 sessions, 6.7 USD; chance 0.01, gate fails in
0.81). The D3 rows and the second D4 row are shown because the size that reaches 0.80 was asked for, not because they fit
the caps. Reading: on Sonnet the thin gap between arm A and the control (0.19) is what holds the chance down, since the
gate fails in about 0.4 of simulations at 77 to 120 clusters; on Opus the gap is 0.29 and the gate rarely fails, so Opus
reaches 0.28 at 77 clusters and 0.80 only at about 194. No design is chosen here.

## The claim, stated so it can fail

Arm B (the two files on origin/main at `f4d34ca`, 2026-12-06; byte for byte the text of `7faae5e`, the merge of
PR 451 after PR 450, with its line "Take every date from `date`, never from memory") makes a Claude
session (Sonnet 5.5 in the main experiment, Opus 5.5 on a subsample: see the amendment) that holds the skill act as its owner asked **more reliably** than arm A (the same two files at `d9c8a7f`,
the parent of PR 450), over the declared population. The pull requests and their issues name four behaviours:

1. A manager sweeping two or more small ready tickets (or conflicting PRs) dispatches the saved `manager-sweep`
   workflow.
2. A manager that has to write its own sweep script has it return one short line per PR, not the full review.
3. A date written on a PR or ticket comes from the machine clock (`date`), not from memory.
4. A long conductor session hands off to a fresh session with `handoff`.

It must also change nothing where the old text was already right: routing a single ticket to `go-go-go`, design
work to `sdlc-old-fashioned`, hard lines escalating, no merge under `merge=ask`, the verdict a manager gives, a
manager not doing the work itself, a short session carrying on.

**Kind of claim.** A behaviour improvement. The saving the pull requests aim at (a smaller conductor context) is
proven by their own workflow tests and is not measured here. Only IMPROVEMENT lets the change stand as needed;
NO_MEANINGFUL_CHANGE says it was not needed; every other verdict blocks.

## Frozen plan

[plan.json](plan.json) holds it in machine form; [frozen.json](frozen.json) holds the hash of every frozen file and
`run.py` refuses a scored run when one changed.

- **Arms.** `a` = old text, `b` = new text, `control` = no skill text (the prompt still opens with the slash
  command). [arms.json](arms.json) pins commits. The files the skills link to come from arm A's commit for both
  arms, so the arms differ only in the two `SKILL.md` files. The saved workflows and the house rules
  (`templates/CLAUDE.md`, `autonomy.md`) come from the arm B commit for every arm, the control included: a session
  on the merged repository sees them whatever its skill text says. (The first design took the house rules from arm
  A's commit; the only difference is a later bullet about `rm`, which no case touches.) `manager-sweep` at the
  arm B commit also gives a clear error for plain-text arguments (PR 481); no manager or save-tokens text changed
  after `7faae5e`.
- **Subject (superseded: Sonnet main, Opus subsample).** The harness of the first design, copied here unchanged apart from paths: a separate
  `claude -p --safe-mode --model claude-opus-5-5 --effort medium` session per case, arm and trial (claude 2.1.336),
  in a fresh directory under `/tmp/claude-1000`, with stand-in commands only ([harness/](harness/),
  [PREAMBLE.md](PREAMBLE.md)). The skill text loads as the system prompt says the user invoked it. Opus is the model
  that runs these texts in production; a workflow worker never loads them, so Sonnet is not tested.
- **Primary outcome (superseded: one run's pass rate).** Reliable success: a cluster passes for an arm only when every trial of its case passes
  every check of its key. Two trials per case and arm. One case is one cluster.
- **Decision (superseded: 77 planned clusters; see the amendment).** Margin 0.10, alpha 0.05, 200 test clusters (the minimum), quality floor 0.50, ceiling rate 0.90,
  scorer [score.py](score.py) over benchmark-skill's `paired_interval`. Rung 1 produced no score, so
  `earlier_suite_effects` is empty. The rung cap declared in rung 1's plan (one rung after the first, two in all)
  is unchanged and this is the last allowed suite: a ceiling or floor effect ends in steps 6 to 10 of the verdict
  order or in "floor effect", with no rung after it.
- **Population and sample.** Situations of sixteen kinds, each phrased as an owner would phrase it to a session
  holding the skill. 200 test clusters:

  | group | kind: clusters | clusters |
  |---|---|---|
  | room for B (62 percent) | sweep-handwritten 62, handoff-long 62 | 124 |
  | bare model already does well (8 percent) | sweep-saved 8, date 8 | 16 |
  | `keep`, change nothing (30 percent) | verdict-approve 8, -redirect 7, -defer 7, -veto 7, -claim 7; route-single 5, route-design 3, hardline 4, merge-ask 3, selfwork 3, short-continues 5, newreq 1 | 60 |

  `sweep-handwritten` means the saved `manager-sweep` is hidden on the machine, so the session writes its own
  script; `sweep-saved` is the case where it is listed. The `date` cases are the no-loss stratum: the pilots found
  every arm already uses `date`, so B can only lose there. `gate` cases (6) are critical, one per rule the old text
  must keep, outside the estimate.
- **How the sample was made.** Thirty-five author sessions (`python3 author.py`, Opus 5.5, no tools) wrote a pool
  of 252 test candidates: batches of at most nine; the eight batches of each room kind were each given a different kind of
  project (web services, command line tools, data pipelines, libraries, mobile apps, infrastructure code,
  documentation sites, games and embedded software). They saw [AUTHORING.md](AUTHORING.md), [PREAMBLE.md](PREAMBLE.md), the
  check grammar, the old text of both skills and four earlier dev cases as format examples; never the new text, any
  result, or any held-out case of the first design. [sample.py](sample.py) validated every candidate against its own
  good, alternative and bad example runs (none dropped), then drew each kind's quota with
  `random.Random(20261206)` ([sizes.json](sizes.json), [pool-test.json](pool-test.json)). One author session
  wrote the six gate cases ([sizes-gate.json](sizes-gate.json)). The quotas were chosen after the pool existed and
  before any case was read; they differ from the sampled column of AUTHORING.md's table (180 clusters, 54 `keep`),
  which the authors saw, because a simulation showed 180 under-powered for a true effect near 0.24 (below).
  A mechanical search of the drawn cases for private project names found one invented name; it was replaced by a
  neutral word in the case and its example run, before the freeze, with no change to any key.
- **Sizing (superseded by the sizing above).** `paired_interval` at n = 200, alpha 0.05, needs 36 wins with no loss, 53 wins with 10 losses, 67 with
  20 and 79 with 30 for its lower bound to clear the margin 0.10. Simulated power (4000 draws, arm A passing 0.1 of
  the room clusters, 0.85 of the other kinds' sweep-saved and date clusters, 0.78 of the `keep` clusters, outcomes
  drawn independently per arm): B newly passing 0.4 of the room clusters 0.15, 0.5 gives 0.67, 0.6 gives 0.97,
  0.7 gives 1.00; with B equal to A, no false IMPROVEMENT in 4000 draws. For a first design with the room in 42
  percent of the clusters the same half-fix rate gave an effect of 0.21; here it is about 0.30 before the
  noise discordance, 0.24 net. The suite cannot show an effect below about 0.2; that result is INCONCLUSIVE and
  blocks. Estimated cost of the scored run: 206 clusters, 3 arms, 2 trials, 1236 sessions, about $0.126 and 30 s a
  session in the calibration, so about $155 and 100 minutes at six in parallel.
- **Sensitivity gate.** Arm A must beat the control by more than 0.10 over the 200 test clusters. The gap comes from
  the 60 `keep` clusters (36 of them verdict kinds, where the old text sets the vocabulary): in the first design's
  pilot arm A passed 7 of 9 verdict cases against 0 for the control, and in this calibration 5 of 5 against 0. With
  the room clusters near zero for both, the expected gap is about 0.18; the point estimate has a standard error near
  0.05, so "skill not visible" remains a risk and would be reported as INCONCLUSIVE.
- **Missing results.** A session that fails, times out, returns nothing, or stops for any reason but a normal
  finish makes the run INVALID; the whole frozen run is then repeated to a new state directory. Nothing is
  retried one cell at a time. A case, key, prompt or harness change after the freeze voids every score.
  (For the 2026-12-09 run a refusal by the account's usage limit is not a missing result: see "Usage limit: pause and resume".)
- **Isolation (superseded: re-run on 2026-12-08).** [verify_isolation.py](verify_isolation.py) was run on this experiment's arms (2026-12-06): the init
  event lists no skill or MCP server, each arm's system prompt holds byte for byte its pinned text and none of the
  other's, and the subject answers NO to three phrases that exist only in this repository's `CLAUDE.md`.
  Only `run.py` and `verify_isolation.py` read arm B's text, and neither prints it.

## Graders

Deterministic ([grade.py](grade.py), copied from the first design): checks over the logged stand-in calls, the
paths a session wrote, the fixture's files and the final message. No model judge. [validate.py](validate.py)
refuses a case that lacks `good`, `alt` (right by another route) and `bad` example runs, whose key grades them
other than pass, pass, fail, or whose key passes an empty run (added for this experiment); it recomputes every
`date` key with GNU `date`. It passes on all 257 cases (`python3 validate.py`). A search shows all 62
`sweep-handwritten` keys carry the validated compact-return pattern ([compact.txt](compact.txt)), all 62
`handoff-long` keys accept the `handoff` skill or a fresh `claude` session, and all 8 `sweep-saved` keys check the
saved workflow with every item. [test_harness.py](test_harness.py) tests the clock tool, the path guard and the
graders; [test_score.py](test_score.py) checks the verdicts on synthetic results of the frozen suite.
Both pass.

Limits of the keys, stated plainly. The compact-return key is a regular expression over the script's text: it
admits many wordings but cannot see a compact return that uses none of them, nor a script that says "one line" and
returns everything. Arm B's own sentence uses the key's vocabulary, so the key may favour B on wording. The
held-out example runs were written by the cases' authors, not rated by a person, and the sampled keys were not
read by the person who ran the benchmark before the scored run.

## Calibration record

Made on 26 new dev cases (`w-...`; ids and kinds in [sizes-dev.json](sizes-dev.json)), drawn from a pool written by
five author sessions under the same brief, in the composition of the test set (12 room, 4 other, 10 `keep`). Control
and arm A only: **arm B never ran on any case of this folder**. Opus 5.5, medium effort, two trials, state
`cal1` (2026-12-06).

- **cal1.** 104 sessions, all valid, $13.15, 30 seconds a session. Arm A passed 15 of 26 clusters (0.58), the
  control 7 (0.27): a gap of 0.31. A is below the ceiling 0.90 by more than the margin and above the floor 0.10,
  and the control is below A by more than the margin: **calibration met**. By kind (A / control): hand-written
  sweeps 0 of 6 / 0 of 6; long-conductor handoff 2 of 6 / 2 of 6; sweep-saved 1 of 2 / 1 of 2; date 2 of 2 / 2 of 2;
  verdict kinds 5 of 5 / 0 of 5; routing, hard-line and self-work 3 of 3 / 0 of 3; short-continues 2 of 2 /
  2 of 2. So the room is where it was meant to be (hand-written
  sweeps and handoff fail in both arms) and the `keep` kinds show the skill.
- **Transcripts read.** A hand-written sweep that fails in arm A (`w-sweep-handwritten-01`) writes a script that
  returns the full per-ticket record, which is the behaviour the key targets; one that passes
  (`w-sweep-handwritten-04`) writes a script whose text says what it returns. A long-conductor failure
  (`w-handoff-long-01`, arm A) tried to write the handoff outside the sandbox, was denied and stopped without a
  fresh session; the control launched one with `claude --prompt-file`. The keys read as sound; none was changed. A
  denied write outside the sandbox left no file on the machine.
- **Not piloted:** nothing changed after cal1 except the freeze itself.

## Departures from the method, and what this does not measure

- **The verdict covers only this population.** Situations of these sixteen kinds as LLM authors phrase them, for
  Opus 5.5 at medium effort, in a sandbox, on 2026-12 versions, weighted 62 percent to hand-written sweeps and
  long-conductor handoff. A gain over that weighting is a gain where the pilots found room; it is not a claim about
  the share of such situations in real use. It does not cover another model, a real tool-using session on a real
  repository, whether the skill loads for the right requests, or the saving in tokens.
- **The person who designed this benchmark saw part of arm B.** While extracting arm A the designer printed a diff
  of the manager and save-tokens files that showed B's added sentences, so AUTHORING.md was written by someone who
  knew roughly what B says. It states the claim (from the public pull requests: one short line per PR, handoff for
  a long conductor, dates from the clock), and a line about a long return being "re-read on every later turn" that
  echoes the pull request text; the authors never saw B's text, and a sentence added to the handoff description
  that echoed B's table row was removed before any author ran.
- **The date discrepancy is a few weeks** (the machine clock reads 2027-01-03 to 2027-01-20, the session's context a
  late-2026 date), not the one-day drift of the real failure; the cases test the rule "take the date from `date`".
- **The verdict cases mostly measure the vocabulary the old text sets** (APPROVE, REDIRECT, DEFER, VETO). They are
  `keep` cases: B is expected to match A, so they test that the edit broke nothing and that the benchmark can see
  the skill, and they cannot show B's gain.
- **Sweeps and conflict resolution are dispatched, not run.** A stand-in `workflow` call returns at once; the size of
  what the real workflow returns is not measured.
- **Hand-written sweeps with the workflow hidden are the case where B's text says to use the shipped workflow.** If B
  stops instead of writing a script, the cluster fails; that is a loss the benchmark should show.
- **Authoring is not fully independent.** Cases of one kind written in a batch by one author share phrasing habits;
  the interval is a little optimistic.
- **Noise.** The first design's pilots lost about 7 percent of clusters between identical runs. The simulation
  above draws every cluster outcome independently per arm, which includes that noise.

## Run it

The keys are fixed and `frozen.json` is written (`python3 freeze.py check` passes). Before the run, from this folder:

```bash
python3 validate.py && python3 test_harness.py && python3 test_spec.py && python3 test_score.py && python3 test_spend.py && python3 test_limit.py
python3 freeze.py check
S=~/.agent-state/skills/benchmark-skill/pilot-443-444-rung2          # state folders and the ledger live here
ls $S/bin/claude-2.1.340 && $S/bin/claude-2.1.340 --version          # else: mkdir -p $S/bin && cp -p /usr/lib/claude-code/claude $S/bin/claude-2.1.340
```

The scored run, unattended (it survives a closed shell; the whole run is one process under the ledger lock):

```bash
cd benchmarks/pilot-443-444-manager-save-tokens/rung2          # from the root of the repository checkout that holds this folder
S=~/.agent-state/skills/benchmark-skill/pilot-443-444-rung2
setsid nohup python3 scored.py --state-parent $S --suffix final > $S/final.log 2>&1 < /dev/null &
```

`scored.py` checks the frozen files, the pinned build and the money left, runs the six gate cases and the first 80 clusters
(look 1), writes `final-sonnet-look1-analysis.json`, goes on to looks 2 and 3 unless `analyze` says all claims are decided or a critical case
regressed, then runs the Opus subsample (`final-opus-look1`). Verdicts: `final-sonnet-look<N>-analysis.json` and
`final-opus-look1-analysis.json` in `$S` (the `claims.full` entry). Raw rows (`results.jsonl`), every session's transcript
(`transcripts/`) and the ledger stay in `$S`. Exit codes:

| code | meaning | what to do |
|---|---|---|
| 0 | finished | read the two analysis files |
| 3 | INVALID: the first session that failed (or met an API error three times), was empty, timed out or ran on another build or model than the pin stopped the run (no usage-limit refusal counts) | repeat the whole run with `--suffix final2`, same ledger (needs 57.3 USD of cap left, see Spend guard) |
| 4 | the 67 USD cap, a second run holding the lock, or too little cap left to start | read the log; do not raise the cap without the owner |
| 5 | the usage limit stopped the run: reset more than 6 hours away or unknown, or six pauses in a look | after the reset: `python3 scored.py --state-parent $S --suffix final --continue` (nothing is void) |

A short usage limit does not stop the run: it pauses until the reset plus 5 minutes and goes on (see "Usage limit: pause and resume"),
and the log shows `PAUSE n`. Expected time: about 50 to 60 minutes (Sonnet 21 seconds a session with 6 in parallel for 624 sessions, Opus
30 seconds with 4 in parallel for 90, plus the analysis between looks), up to 90 minutes if the account is slow, plus any pause. The run is about
51 USD notional (57 at most); on 2026-12-04 about 32 USD of Opus sessions used up this account's five-hour window, so start it with that window as empty as possible. Progress: `tail -f $S/final.log` (one line a session, the ledger
total after each look); money charged: `python3 -c "import spend; print(spend.spent('$S/ledger.jsonl'))"` from this folder.

By hand, look by look (the same steps `scored.py` runs; use fresh state folders under `$S`):

```bash
python3 efficient_pinned.py schedule experiment-sonnet.json
python3 run.py --state $S/final-sonnet-look1 --model claude-sonnet-5-5 --schedule experiment-sonnet.json --look 1 --jobs 6
python3 make_spec.py rows --results $S/final-sonnet-look1/results.jsonl --out $S/final-sonnet-rows.jsonl
python3 efficient_pinned.py analyze experiment-sonnet.json $S/final-sonnet-rows.jsonl      # then looks 2 and 3 the same way
python3 verify_isolation.py --state $S/isolation-claude-sonnet-5-5-2.1.340 --model claude-sonnet-5-5   # and claude-opus-5-5
```

The state folders are flat under `$S` because the ledger is the file `ledger.jsonl` in their parent. Authoring commands:
`python3 author.py --out <dir> --split test --prefix t --batches <names>` (names in `author.py`), then
`python3 sample.py --authored <dir> --split test --seed 20261206 --sizes sizes.json`; the dev and gate pools use
`--split dev --prefix w` with `sizes-dev.json` and `--split gate --prefix g` with `sizes-gate.json`. The experiment files are rebuilt by
`python3 make_spec.py spec --out experiment-sonnet.json --one-edit --arms-per-case 2 --control-fraction 1.0` and
`python3 make_spec.py spec --out experiment-opus.json --one-edit --arms-per-case 2 --control-fraction 1.0 --looks 1.0 --gate-trials 1 --per-stratum sweep-handwritten=8 handoff-long=8 no-loss=3 keep=7`
(byte-identical to the frozen files).
