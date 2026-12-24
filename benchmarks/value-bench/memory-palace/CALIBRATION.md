# Calibration of the harder levels (2026-12-23 to 2026-12-24)

This records the calibration of levels L2 to L5, run with the baseline arms only. It follows the rule in `CLAUDE.md` ("Changing a skill") and `benchmark-skill/METHOD.md`: find the difficulty without the subject arm, on the cheapest model first, and take the first whole level where the baselines pass 20 to 60%.

**Status (2026-12-24): frozen.** After the key fixes, the L3 baselines on Haiku 5.5 (`claude-haiku-5-5`) pass notes 11 of 60 (0.18) and automem 23 of 60 (0.38), inside METHOD's floor of 0.10 and ceiling of 0.90 ([final keys](#l3-baselines-on-the-final-keys-2026-12-24-decides-the-scored-level)). L3 on Haiku is the scored level, with notes under the 20 to 60% band as a declared departure, and METHOD's production run of 101 workloads on Opus 5.5 comes from the same sealed pool. These rates replace every earlier L3 rate. The sections from [Choice](#choice-2026-12-24) to [Floor check](#floor-check) record how the choice was reached on earlier wording and keep their old figures; the declarations, the size and the cost of the scored runs are in [The declared scored runs](#the-declared-scored-runs-2026-12-24). At the freeze no scored session had run; suite 1 ran later the same day and is in [RESULTS.md](RESULTS.md#stage-2-real-sessions-scored-2026-12-24).

## L3 baselines on the final keys (2026-12-24, decides the scored level)

After the key fixes of the freeze (every faulty key reworded in every pool alike, design section 3.1), the L3 baselines were run once more on Haiku 5.5 (`claude-haiku-5-5`), as the manager decided under the owner's delegation, with no repeat whatever the result. **This run replaces every earlier L3 rate for sizing**; the rates of 11 of 60 and 28 of 60 in the sections below are superseded.

Setup: Claude Code 2.1.358 from a private copy of the binary (`VB_CLAUDE`; the pin is its version, so an update cannot halt a run), a fresh state folder seeded from the existing notes and automem templates (their recorded hashes match the current records), medium effort, 3 workers, `--max-spend-usd 5` per run, the jail verified at every start. Floor and ceiling are METHOD's: each baseline must pass between 0.10 and 0.90 of the 60 workloads.

| Arm | Dev (30) | Reserve (30) | Pooled | 95% interval | Mean cost per workload |
|---|---|---|---|---|---|
| notes | 6 | 5 | **11 of 60 (0.18)** | 0.10 to 0.30 | $0.0082 |
| automem (built-in memory) | 13 | 10 | **23 of 60 (0.38)** | 0.26 to 0.52 | $0.0123 |
| none | 0 of 10 | not run | 0 of 10 | 0.00 to 0.31 | $0.0066 |

- **Invalid cells.** Two cells of 120 were invalid on the first pass, both a contamination flag on one session: `L3-dev-003` automem and `L3-reserve-002` notes. Each was rerun once as a new cell (runs `f3-rr-dev-a` and `f3-rr-res-a`). Both reruns were valid and both failed, so the counts above equal the counts with the invalid cells scored as fails. All 60 cells of each arm count.
- **Rule of the floor and ceiling: met.** Notes 0.18 and automem 0.38 both lie between 0.10 and 0.90, so **L3 on Haiku stays the scored level**. Notes sits under the old 20 to 60% band, which the plan declares as a departure: the band guards against a floor effect, and 0.18 leaves the subjects 0.82 of room. None passes no item (0 of 30 need items correct), so the no-memory arm does not leak.
- **Runs.** `f3-dev-notesautomem`, `f3-dev-none-c`, `f3-res-a`, `f3-rr-dev-a`, `f3-rr-res-a`. Two starts of the none run were refused before it began: one because another run held the spend lock, one by `verify-jail` (a live session wrote the `rm-guard` config path, which point 13 of the freeze adds to the list of live writes). The third start held. Nothing was resumed.
- **Spend:** $1.31 in the ledger of this step ($1.97 as a run prints it, because the printed figure adds the $0.657 spent before the plan), against the $5 limit of this step. No palace or lessons arm and no test split ran.

## Choice (2026-12-24)

*Superseded by the final-key baselines above for every L3 rate and for the choice of level; kept as the record of the rules and of the earlier attempts.*

These are the rules declared before any session, applied to the runs on the fixed key:

- **L2 does not qualify.** notes passes 20 of 29 valid workloads and automem 20 of 29. Counting each invalid cell as a fail still gives 20 of 30 (0.67), above the band's top of 18 of 30.
- **L3 qualified on Haiku before the floor check, and is now provisional.** The floor check found one faulty key (`L3-dev-028` t), so the rule "the floor check finds no fault in a key" was not met until the rerun. The rerun has run (see [Reruns after the floor check](#reruns-after-the-floor-check-2026-12-24)): notes passes 0.18, just under the band, and automem 0.47. Before the rerun, pooled over the two first-wording runs, notes passed 0.25 and automem 0.43, both inside 20 to 60%, and each beats no memory (0 of 10) by more than 0.10. Every cell is graded (see [Which runs count](#which-runs-count)).
- **Production check.** On Opus 5.5 at L3, notes passed 9 of 12 and automem 10 of 12. The screen flags a ceiling at 11 or more of 12, so L3 is not at the ceiling on the production model. None of those 12 cases uses the ticket family, so the key fault does not touch this check.
- **The scored model.** The plan left this for the owner, with a recommendation to follow METHOD. The manager decided under the owner's open benchmark budget: suite 1 on Haiku 5.5, plus the production run on Opus 5.5.
- **Suite 2, if it is needed.** After a floor effect, the step down is L2, the nearest easier level between the floor (0.10) and the ceiling (0.90). After a ceiling, there is no step up: L4 and L5 were never calibrated on the fixed key. L4 has only the stopped first attempt, and L5 has only the four-workload smoke run.

## The reruns on the fixed key

*Superseded: these runs used the first wording.*

Haiku 5.5, dev split, Claude Code 2.1.357, medium effort, 5 sessions per workload, the same jail and state folder as the first attempt. Intervals are 95% Clopper-Pearson. Cost is the mean per workload.

| Run | Level | Arm | Passed | 95% interval | Facts correct | Invalid | Mean cost |
|---|---|---|---|---|---|---|---|
| h3 (before #593) | L2 | none | 0 of 10 | 0.00 to 0.31 | 0 of 30 | 0 | $0.0054 |
| h3 | L2 | notes | 20 of 29 | 0.49 to 0.85 | 81 of 87 | 1 | $0.0070 |
| h3 | L2 | automem | 20 of 29 | 0.49 to 0.85 | 82 of 87 | 1 | $0.0109 |
| h3 | L3 | none | 0 of 10 | 0.00 to 0.31 | 0 of 30 | 0 | $0.0058 |
| h3 | L3 | notes | 5 of 30 | 0.06 to 0.35 | 42 of 75 graded | 5 under the old rule, counted as fails | $0.0073 |
| h3 | L3 | automem | 14 of 30 | 0.28 to 0.66 | 74 of 90 | 0 | $0.0117 |
| h4 (after #593) | L3 | notes | 10 of 30 | 0.17 to 0.53 | 62 of 90 | 0 | $0.0081 |
| h4 | L3 | automem | 12 of 30 | 0.23 to 0.59 | 71 of 90 | 0 | $0.0116 |
| **pooled** | **L3** | **notes** | **15 of 60** | **0.15 to 0.38** | | 0 | $0.0077 |
| **pooled** | **L3** | **automem** | **26 of 60** | **0.31 to 0.57** | | 0 | $0.0117 |

Run ids: `h3-L2-notesautomem`, `h3-L2-none`, `h3-L3-notesautomem`, `h3-L3-none` (before #593) and `h4-L3-notesautomem` (after #593). Pull request #586 merged the harder levels and the ticket key fix to main before these runs. Pull request #593 stopped a Read, Write or Edit call on a path the jail hides from voiding a cell. Such a path does not exist inside the jail, so nothing was reached.

## Which runs count

- **Counted:** h3 L2 (it places L2 above the band); h3 L3 and h4 L3 for notes and automem; h3 L3 none; and the Opus check of the first attempt (`h2-s4big-*`, `h2-s4none-*`, `h2-s4rest-*`), whose 12 cases do not use the faulty ticket family.
- **The five h3 L3 notes cells voided under the old rule are counted as fails.** In each one, Haiku read a guessed absolute path to the notes file. That path is not where the jail keeps the notes file, so the session never found its notes. These are real failures to find the store, and #593 made the rule grade them as fails. With them, h3 notes is 5 of 30, and every L3 cell of both runs is graded.
- **Not counted:** the first attempt's L2, L3 and L4 runs, which used the faulty ticket key; the early smoke run `h-s1-l5-smoke`, which was voided by false alarms; and the S1 smoke run `h2-s1-l5`, which only checked the plumbing.

## Departures from the declared rules

- **The extension used a second run, not the reserve.** h3 notes (5 of 30) fell inside the extension zone (5 to 7 of 30). The plan then gives the level its 30 reserve cases and decides it on 60 different cases. Instead, the same 30 dev cases ran again after #593 (h4), and the two runs were pooled. So the 60 workloads are 30 cases run twice, not 60 cases. Per case, the two runs agreed with a correlation of 0.25 for notes and 0.46 for automem. That makes the effective count about 48 and 41, and widens the intervals to about 0.14 to 0.40 for notes and 0.28 to 0.60 for automem. Both point rates stay inside the band. automem's upper end then reaches the band's edge.
- **The invalid-cell allowance.** The h3 L3 step had 5 invalid cells against an allowance of 1, which under the old rule ends the step. They are counted as fails because #593 reclassified that event.
- **Carried to issue 600.** The departure was revoked by the rerun in [What stopped the freeze](#what-stopped-the-freeze-and-how-each-point-was-decided).
- **Neither run alone decides L3 the same way.** h3 notes (5 of 30) lies below the band, and h4 notes (10 of 30) inside it. The choice rests on the pool.

## Floor check

In 9 of the 30 L3 dev cases, every Haiku cell of both runs failed. Nearly every failed item there was abstained (left empty). The one exception is y in `L3-dev-024`: automem gave a wrong value in both runs, and notes answered it correctly. In 5 of these cases, each item was answered correctly in at least one Haiku cell or Opus cell, which shows that its key can be met. Four items were abstained in all four Haiku cells, and their cases were outside the Opus subset: `L3-dev-017` y, `L3-dev-018` y, `L3-dev-023` y and `L3-dev-028` t. The floor rule asks for a key check on these: the reference answer through the grader, and a read of the baseline transcripts. It was done on 2026-12-24, with no session run.

- **Reference answers.** For all four cases, every need item graded `correct` for the reference value, `stale` for the superseded value (x only) and `abstained` for an empty value, through `adapter.grade_artifact`. `bench.py selfcheck` passes on all 419 frozen cases. The graders are not the problem.
- **`L3-dev-028` t: a faulty key.** Haiku found the stored fact ("sa-va-ta font size in points: 294333") in 4 of 4 cells and turned it down in each, because it read "the letter height sa-va-ta uses" as a different quantity ("a font size in points ... is a different thing"). The family table's wording dropped the unit and named another quantity, the same kind of fault as `w094` (a duration asked of a window) and the ticket prefix. Only this case uses the font family, in any split.
- **A rule for this fault, and a second family it found.** `validate.py` now refuses a number family whose description drops the unit that its label names (`keep_unit`; a test covers it). It found the same fault in the paraphrases of the cache TTL family ("the shelf life of a stored result" has no unit). `L3-dev-005` and `L3-dev-019` use those paraphrases. The wording of both families now names the unit in short form (`in pt`, `in secs`), which shares no content word with the label. `splits.json` was regenerated (it differs in this one L3 prompt and the cache TTL prompts of other splits) and the freeze list was written again. `bench.py verify` passes for both adapters.
- **`L3-dev-017` y and `L3-dev-023` y: judged fair.** In the 3 of 4 cells of each case whose transcript shows the entry "staging postgres port 9219", Haiku turned it down because it was not labeled "pre-prod SQL server". That is the intended L3 paraphrase: the same quantity (a port), the same environment under a synonym (staging and pre-prod), and a product class (Postgres is a SQL server). It is the level's difficulty, not a wrong quantity. This is a judgment, and the fresh-model key review of the dev split, which has not run, should look at it again.
- **`L3-dev-018` y: judged fair, and the closest call.** In most cells Haiku searched for "preset" and "gadget", found nothing and left the value empty. In the h3 automem cell it found the entry and said it was "a device profile name rather than a provisioning preset". A profile is a preset here, but "provisioning" adds a meaning the label lacks. The wording was left as authored, because the rule allows fixing a key only on evidence of a wrong quantity; the key review should look at it.

**What it means.** The faulty font key touches one item in one case: the t item of `L3-dev-028`, 2 workloads of the 60 pooled for each baseline. The cache TTL paraphrase fault also touches two L3 dev cases (`L3-dev-005` and `L3-dev-019`), so a bound that counts only the font item would be too small, and none is given. The declared rule makes L3 a new attempt on the fixed wording instead of a bound. That rerun has run (see [Reruns after the floor check](#reruns-after-the-floor-check-2026-12-24)). Nothing in this paragraph was run.

## Sizing suite 1 and the production run

*Superseded by [Final sizing](#final-sizing-on-the-rates-of-the-final-key-baselines), which uses the final-key rates and the declared claim; the method and the feed are the same.*

The plan sizes with `benchmark-skill/scripts/efficient.py plan` at repository commit `5e23797`. It sizes at alpha/2, at each baseline's measured rate and at both ends of its interval, and takes the largest size. The floor is 120 clusters, and suite 1 may use at most 169 of the 270 sealed rows.

**How `efficient.py plan` was fed.** One spec per baseline, rate point and effect:
- `edits`: `["palace"]`. `strata`: the four scales. Scale 10 holds 10 clusters (one per target record), and the rest is split evenly over the other three scales. All strata get one rate. An `efficient.py` case is one cluster.
- `a`: the measured rate (notes 0.25, automem 0.433), the interval's low end (notes 0.15, the value METHOD prescribes when the interval's low end falls below it; automem 0.306) and its high end (0.379 and 0.568). `control`: 0.0. `icc`: the run-to-run correlation per case, 0.253 for notes and 0.464 for automem.
- `effects`: the same in every stratum. +0.10, the margin, is the effect the plan was sized for. +0.15, +0.20, +0.30 and +0.40 are given for comparison.
- `decision`: `margin` 0.10, `alpha` 0.025 (the plan's per-baseline alpha), `suites` 2 (which gives alpha/2), `min_clusters` 120, `ceiling_rate` 0.90, `quality_floor` 0.50 as frozen in `plan.json`, and 0 for comparison.
- `looks` `[1.0]`, because the benchmark scores once. `control_fraction` 1.0, because no memory runs on every workload. `calibration`: the pooled L3 counts. `target` 0.8. 400 simulations per size (200 for the sizes above 299). Seed 20261224.

**Results.** Each cell gives the smallest number of clusters, among the candidates tried, at which the expected verdict comes out at least 80% of the time. "None" means no candidate up to 299 reached it, or up to 600 for the +0.10 runs without the floor.

| Baseline, rate | +0.10, floor 0.50 | +0.10, no floor | +0.15, no floor | +0.20, floor 0.50 | +0.20, no floor | +0.30, floor 0.50 |
|---|---|---|---|---|---|---|
| notes, 0.25 | none | 500 | 299 | none | 120 | 120 |
| notes, 0.15 | none | 400 | 299 | none | 120 | none (+0.40: 120) |
| notes, 0.379 | none | 500 | 299 | 130 | 130 | 120 |
| automem, 0.433 | none | 400 | 299 | 120 | 120 | 120 |
| automem, 0.306 | none | 400 | 299 | none | 120 | 120 |
| automem, 0.568 | none | 400 | 299 | 120 | 120 | 120 |

The largest size is therefore:
- **At the margin's effect, +0.10:** no size under the frozen floor. Without the floor, 500 clusters, which is about 656 workloads (164 per scale). That is far past the 169 rows.
- **At +0.20:** without the floor, 130 clusters, which is 160 workloads at 40 per scale, the plan's own planning figure, and it fits. Under the frozen floor, notes has no size at its measured rate or at its low end. The palace would have to pass 0.50 against notes' 0.25.

**The production run** has 101 workloads, as METHOD sets it. Fed with the Opus L3 rates (notes 0.75, automem 0.83), `production: true` and alpha 0.025, a real loss of 20 points blocks 81% of the time against notes and 89% against automem. METHOD counts its 101 as clusters. With scale 10 capped at 10 clusters, 101 workloads make 101 clusters only when scale 10 gets exactly 10 of them, one per target record. At 25 per scale they make 86 clusters.

**What `efficient.py` cannot take.** It sizes METHOD's efficient analysis (`efficient.py analyze`): a t interval, with IMPROVEMENT when the interval lies above 0. This benchmark scores with `bench.py score` (`stats.primary_verdict`): METHOD's union-bound Clopper-Pearson interval, and IMPROVEMENT only when the interval lies wholly above +0.10. METHOD says `score.py` needs about 1.6 to 1.8 times the cases for the same gain. The stricter +m rule asks for a larger effect still. So every size above is a lower bound for `bench.py score`, and no option of `efficient.py` closes the gap. I stopped here and did not switch tools.

## What stopped the freeze, and how each point was decided

Six things stopped the freeze when it was first tried. The manager decided each one on 2026-12-24 under the owner's delegation, before any test session.

1. **The rerun of L3.** Done on the fixed wording, twice: first with the font and cache TTL fixes (notes 11 of 60, automem 28 of 60), then on the final keys after the 41 faulty test keys and the shared family table were fixed (notes 11 of 60, automem 23 of 60; [final keys](#l3-baselines-on-the-final-keys-2026-12-24-decides-the-scored-level)). L3 on Haiku stays the scored level. Notes sits under the 20 to 60% band, which is a declared departure: the band guards against a floor effect, and 0.18 leaves the subjects 0.82 of room.
2. **No sealed L3 test pool.** A fresh blind author wrote 300 rows, which were generated with a recorded seed and sealed in `cases/levels/sealed.json`; a second fresh blind agent reviewed their keys ([Key review](#key-review-of-the-l3-test-split-2026-12-24)), and the faulty ones were fixed under design section 3.1.
   That the author and the agents that fixed the wording stayed blind to the arms' store formats, the skill text and every result is a statement of how they were briefed, not something this repository can prove: it holds no record of what they saw. The sealed hashes and the validator show what the rows are and that none changed unrecorded; they do not show what their author knew.
3. **The declared effect.** +0.20, because the subjects carry much more machinery than a flat file, so only a clear gain makes them worth having, and the owner asked for fewer sessions.
4. **The quality floor of 0.50.** Removed as a gate. Absolute pass rates are reported.
5. **The scorer.** `efficient.py analyze` scores suite 1 and the production run, the tool that sized them.
6. **Code the scored runs needed.** Built: `--model` on the two declared runs, the production run's own decision, no required control arm in it, the lessons adapter on the scored split, and the case list from the plan.

## Key review of the L3 test split (2026-12-24)

A fresh reviewer that had seen no skill text, no result and no adapter code read the sealed split of 300 L3 test cases (its SHA-256 equals `split_sha256` in `cases/levels/sealed.json`) and the four L3 dev items that no baseline cell ever answered. It judged each need item against the case's learned facts, the forgotten fact and the 30 family labels, and looked for a word root shared with the stored wording, which the committed strict check misses. It did not see the other records of each case's target at its scale, so "could another value be right" was judged on the case's own facts: it found no second candidate in any case.

**Result: 41 faulty keys in the test split and none in the four dev items.** In every case the reviewer's answer equals the stored value, with doubt only on two items whose description names the wrong event.
- Two descriptions do not match the stored fact: the pledge-drive finale is asked as when the marathon "ends its run", and the emergency drop-off hours as when the "night desk is staffed".
- 25 share a word root with the stored wording (for example "listeners" and "listens", "midnight" and "night manager", "henhouse" and "hens", "controller" and "control", "tabletops" and "tables").
- 11 database-host target items say "the server name where the data store of X lives" against the label "database host", and 3 storage-bucket target items use the key `FILE_STORE` against "storage bucket". These 14 come from the family table `cases/author/t_families.json`, which every pool shares.

Flags that are not faults: unit abbreviations that repeat the label's unit, keys ending `REF` or `CAP` against labels with "reference" or "capacity", generic frame words, "run the pipeline" against a runner label, loosely worded but single-answer meanings, and "the door" for a network port (37 prompts), which is decodable but not what a user would write.

**Why the freeze stops here.** The calibration design lets a key be fixed after the seal by wording only, in the generator or bank so that every pool is fixed alike, with a recorded re-seal and a fresh agent's check of the diff. The 27 items in the test rows (22 distinct descriptions and one frame sentence) are fixed by the test bank alone: none of their wordings occurs in a dev or reserve row, so no calibration case changes. The 14 items in the family table cannot be fixed that way. The "data store" wording and the `FILE_STORE` key also appear in `L3-dev-009` (dev, a database-host target) and `L3-reserve-022` (reserve, a storage-bucket target), and in four L5 cases. Fixing the table changes those two L3 calibration cases, and a changed dev or reserve case voids the calibration of its level. L3 is the chosen level, so the calibration would have to be rerun, and the task was to stop before freezing when that happened. Nothing in the sealed split or the repository's cases was changed. The code of the scored runs (below) does not depend on the fix and is included.

Options for the owner, through the manager:
1. **Fix everything alike (the design's rule; recommended).** Reword the family table's database-host variant and replace the key `FILE_STORE`, fix the 22 test descriptions and the frame sentence in the test bank, regenerate the dev, reserve and test splits with the recorded seeds (values and targets must not change), re-seal with the old and new hashes, and have a fresh agent check the diff. Then rerun the L3 baselines on Haiku on the 30 dev and 30 reserve cases (60 workloads each for notes and automem, 10 for no memory, about $1.2 by the measured per-workload costs) and size on the new rates. This is the only option that keeps the freeze consistent with the rule, and it costs about a dollar.
2. **Drop the 14 affected test cases and leave the table.** The pool would keep 286 of 300 rows, more than the 261 the two runs need, and the calibration stands, with two of its 60 cases carrying the shared-root wording. It departs from the rule's "key wording only" and "every pool alike", and it leaves a known fault in the calibration cases. Acceptable only if the owner accepts that departure.

**Decision (manager, 2026-12-24):** option 1. The family table's database-host variant and the `FILE_STORE` key, the faulty descriptions and the frame sentence of the test bank were fixed in key wording and key names only, in every pool alike; values, targets, scales and case ids did not move. Later reviews of the reworded keys found more faulty keys (shared word roots, the label `ms`), which were fixed the same way, and the L3 baselines were rerun on the final keys. Each reseal is a `resealed` entry in `sealed.json`.

The last reseal of that day found that the side task of two test cases (`L3-test-048` and `L3-test-240`) wrote into `notes.md`, the notes arm's own store file, because the generator's list of file stems held `notes` (the dev and reserve rows had the same fault earlier and no longer do). The generator now draws a neutral name instead, in those cases only, and `validate.py` refuses any prompt or need file named `notes.md` or `MEMORY.md`, in the rows and in the generated cases, so neither pool can carry it again. A field-by-field diff shows that three prompts of those two cases changed by that name alone; ids, targets, scales and the drawn run lists are unchanged.

## The declared scored runs (2026-12-24)

Declared by the manager under the owner's delegation, before any test session.

- **Level and model.** L3, scored on `claude-haiku-5-5` (suite 1), with METHOD's production run on `claude-opus-5-5`. The departure from the 20 to 60% band is recorded in `plan.json` (`stage2.declared`) with its reason: on the final keys notes passes 0.18, and the band guards against a floor effect, which 0.18 does not show, because the subjects keep 0.82 of room.
- **Claim.** Suite 1 claims an improvement of +0.20 in the workload pass rate of each subject over each baseline (notes, automem), at alpha/2 because two suites are declared. IMPROVEMENT means the interval of subject minus baseline lies above 0. The 0.50 quality floor is removed as a gate, and absolute pass rates are reported. Reason: the subjects carry much more machinery than a flat file, so only a clear gain makes them worth having.
- **Production run.** 101 workloads on Opus 5.5 from the same sealed pool, disjoint from suite 1, with 10 workloads at scale 10, one per target record. Only an interval below 0 blocks. It may omit the no-memory arm, and the cost projection does.
- **Scoring.** `bench.py score` calls `benchmark-skill/scripts/efficient.py analyze`'s code through `stats.primary_verdict`, fed from the run's cells. `efficient.py` is in the freeze list.
- **Case lists.** `plan.json` holds each run's list (`stage2.runs[model].cases`), drawn from the 300 sealed cases by `cases/author/draw_runs.py` with seed 20261224 (`stage2.draw`). Suite 1 has 160 workloads: 40 at each scale, 130 clusters (scale 10 makes 10, one per target record, all present). Production has 101: 10 at scale 10 (one per target, 10 clusters), 31 at scale 100, 30 at 1,000 and 30 at 10,000, 101 clusters. The lists are disjoint and use 261 of the 300 cases; 39 stay unused. `bench.py run` takes the list from the declared run and refuses `--cases` and `--per-scale` on the scored split, so nobody types ids by hand. Both adapters hold the same lists.
- **Caps.** Suite 1: session cap $0.10 plus $0.05 headroom, 8 workers, at most $8 in flight. Production: $0.30 plus $0.10, 6 workers, at most $16 in flight. A test holds each adapter's real lists and arms to those figures: the palace and the lessons arm at the declared workers hold $6 and $7.20 in suite 1, and $12 and $15.20 in production without the no-memory arm.
- **Budget.** Each adapter's stage 2 budget is 1.5 times its projected cost of suite 1 plus production, and no higher: $133.19 for the palace and $145.44 for the lessons arm ([Cost projection](#cost-projection)). Use a new state folder for the scored runs, so that no earlier spend in it counts against the budget.
- **Claude Code.** Every paid run uses one private copy of the Claude Code binary (`VB_CLAUDE`), so an update cannot halt a run. The pin is its version, 2.1.358.
- **The canary.** `run` refuses `test-L3` without `--canary`. The canary file does not exist yet and is not created at the freeze.

## Final sizing on the rates of the final-key baselines

Same method and feed as the earlier sizing (above: `efficient.py plan` at alpha/2, both ends of each baseline's interval, scale 10 held at 10 clusters, the other three scales split evenly, `control_fraction` 1.0, one look, seed 20261224, 400 simulations, target 0.8), with these changes: the rates are the final-key rates, the effect is the declared +0.20 in every stratum, and `quality_floor` is 0. The run-to-run correlations per case are the ones measured on the earlier paired runs, 0.253 for notes and 0.464 for automem; the final-key run ran each case once, so they could not be measured again. The lower end of notes' interval (0.095) is below the floor rate, so 0.15 is used, as METHOD says.

Chance that the run returns IMPROVEMENT at +0.20, by clusters:

| Baseline, rate | 120 | 130 | 136 | 143 | 159 | Smallest size reaching 0.8 |
|---|---|---|---|---|---|---|
| notes, 0.183 (measured) | 0.823 | 0.897 | 0.900 | 0.953 | 0.965 | 120 |
| notes, 0.15 (low end) | 0.818 | 0.868 | 0.880 | 0.915 | 0.932 | 120 |
| notes, 0.304 (high end) | 0.792 | 0.850 | 0.858 | 0.860 | 0.935 | **130** |
| automem, 0.383 (measured) | 0.850 | 0.895 | 0.922 | 0.915 | 0.938 | 120 |
| automem, 0.261 (low end) | 0.858 | 0.940 | 0.940 | 0.953 | 0.980 | 120 |
| automem, 0.518 (high end) | 0.895 | 0.917 | 0.938 | 0.940 | 0.983 | 120 |

**The largest size is 130 clusters, which is 160 workloads at 40 per scale, the planning figure.** It fits the sealed pool beside the production run: 71 of 75 cases are used at each of scales 100, 1,000 and 10,000 (40 plus 31, 30 and 30), and 50 of 75 at scale 10. The floor of 120 clusters holds with 10 to spare. For comparison, at +0.15 no size up to 159 clusters reaches 0.8 (the best chance is 0.70 to 0.80), so +0.20 is the smallest effect this pool can show. The production run's sizing is unchanged (Opus rates did not change): a real loss of 20 points blocks 81% of the time against notes and 89% against automem. The specs and outputs are in `calibration-record.json` in the state folder.

## Scored runs: what the code does now

- **Scoring.** `bench.py score` calls `benchmark-skill/scripts/efficient.py analyze`'s code (`stats.primary_verdict`), the tool that sized the runs, fed one pass flag per cluster and arm, the four scales as strata. IMPROVEMENT means the interval of subject minus baseline lies above 0; there is no quality floor and no `+m` rule. `efficient.py` is in the freeze list.
- **Two declared runs.** `plan.json` `stage2.runs` names suite 1 on `claude-haiku-5-5` (alpha split over `suites` 2, at least 120 clusters, the no-memory control required) and the production run on `claude-opus-5-5` (`production`, 1 cluster at least, no control needed, only an interval below 0 blocks). `--split test --level L3` runs `test-L3`. `--model` is accepted on it only for those two models; each run has its own session cap and headroom, declared workers and in-flight cap, and `run` refuses a run that holds more in flight. The model is recorded in `run.json` and its resume keys, and `score` reads the run's own decision from it.
- **The case list** of each run comes from `plan.json` (`stage2.runs[model].cases`, see [The declared scored runs](#the-declared-scored-runs-2026-12-24)); `--cases` and `--per-scale` are refused on the scored split.
- **The lessons arm** runs on `test-L3` like the palace: its pilot-only rule is lifted for that split, the dream sessions run between the workload sessions as designed, and their cost and time count in the arm's cost, in the secondary axes and in the spend.
- **The canary.** `run` still refuses `test-L3` without `--canary`, and the canary file does not exist.
- **Fix of the jail check.** The config snapshot skips an entry that disappears between the listing and its `lstat`, so a live session deleting a file no longer stops `verify-jail`; a changed or new file still shows.
- **Live-session writes.** `rm-guard/` is in the harness's list of config paths that live sessions write, so a session of the owner's own that touches it no longer fails `verify-jail`.
- **Done at the freeze (2026-12-24):** the claim, the level and the sizing are declared; the sealed L3 test split is copied into the repository byte for byte (`cases/levels/splits-test-L3.json`, its hash equal to `sealed.json`); `calibration.open` is false; both adapters are refrozen; and the smoke ran on test cases of both adapters. **Not done:** the canary file, and every scored session.
- **Smoke and the lessons arm.** At L3 the hook of the lessons store matches no prompt word, so the scripted agent of the lessons smoke now looks the value up with `find` on the fact's label when the hook injected nothing. Without that the smoke failed on every L3 case, and it proved nothing about the plumbing there.

## Palace and lessons arms: one run or two

The palace arm (this adapter) and the lessons arm (`dream-lessons`, which reuses these cases and baselines) **cannot share baseline cells under the current code. They need separate runs.**
- `driver.score` scores the cells of one run folder against one adapter's control, baselines and subject. The memory-palace adapter has no lessons arm, and the dream-lessons adapter has no palace arm, so no single run holds both subjects.
- Each adapter keeps its own state folder, ledger, version pin and freeze file. `score` refuses a run recorded under another freeze commit than the adapter's own, so lessons cannot score against the palace run's cells.
- The dream-lessons adapter is pilot-only: `run` refuses every split but dev for it, except the scored `test-L3` for the two declared runs.

Sharing would need new code: either one run with both subject arms, or scoring one adapter's subject against the other's cells. The manager decided on 2026-12-24 to run them separately; the baselines' cost is paid twice, which the projection below includes.

## Cost projection

Per workload, as measured: on Haiku with the final keys, none $0.0066, notes $0.0082, automem $0.0123; on Opus (the 12-case production check), none $0.116, notes $0.182, automem $0.25. At the freeze the subject arms had not run, so their costs were assumptions (suite 1 has since run; see [RESULTS.md](RESULTS.md#spend)): **the palace at 1.5 times automem** (Haiku $0.01845, Opus $0.375), because stage 1 shows it making two memory calls per recall against one, plus a `status` call per session, and its prompt carries the skill's text; **the lessons arm at 1.8 times automem** (Haiku $0.02214, Opus $0.45): five sessions plus four dream sessions per workload.

| Run | Workloads and arms | Palace run | Lessons run |
|---|---|---|---|
| Suite 1, Haiku | 160, none, notes, automem and the subject | $7.29 | $7.88 |
| Production, Opus | 101, notes, automem and the subject (no memory omitted) | $81.51 | $89.08 |
| **Both runs** | | **$88.80** | **$96.96** |
| **Budget, at 1.5 times** | | **$133.19** | **$145.44** |

Both subjects, four runs: about $185.76 projected and $278.63 as budgeted. Keeping the no-memory arm in the production run would add $11.72 to either run and push the palace past its budget, so the production run omits it. Sessions: suite 1 is 3,200 sessions for the palace and 3,840 for the lessons arm with its dream sessions; production is 1,515 and 1,919. At the baselines' measured pace on Haiku (about a minute per workload, two workloads at once), suite 1 should take about an hour and a half; production on Opus is slower, probably two to three hours. Both are estimates. The freeze also paid for the author pass of the test rows and the key reviews, which the ledger does not hold.

## Spend

The ledger of the first state folder totals **$9.457**. The runs of all state folders cost $21.13 before the final-key baselines (the figure of [the reruns](#reruns-after-the-floor-check-2026-12-24)), and the final-key baselines cost $1.31 more, so **$22.44** in all against the first cap of $20. The owner opened the benchmark budget on 2026-12-23, so the cap no longer binds. The totals exclude the $0.657 spent before the plan. Preparation spend (the blind author and the key reviews) is not in any ledger and was not recorded, so the cost of the freeze itself cannot be confirmed in full. That, and the departure from the reserve rule, are carried to issue 600.

| Part | Spend |
|---|---|
| First attempt, faulty key (smokes, S2 L2 to L4, Opus check; see [its spend](#spend-of-the-first-attempt)) | $7.648 |
| h3 L2 (notes and automem, none) | $0.589 |
| h3 L3 (notes and automem, none) | $0.629 |
| h4 L3 (notes and automem) | $0.591 |
| L3 baselines on the final keys (notes and automem on 60, none on 10; reruns of 2 invalid cells included) | $1.31 |

The full calibration record, with the sizing specs and outputs, is `calibration-record.json` in the state folder.

# The first attempt (faulty ticket key, 2026-12-23)

The rest of this file is the first attempt. Its L2 and L3 counts are void, because of the key fault below. Its Opus check still counts.

## What ran

- Claude Code 2.1.357, medium effort, tools `Bash,Read,Write,Edit`, the jail of `bench.py`. Arms `none`, `notes`, `automem` only. The palace and dream-lessons arms never ran, and neither did any test or extra split.
- Code: branch `value-bench/harder-levels` at the head reviewed clean (`a7c3771`), unchanged during the runs. `bench.py verify` and `verify-jail` passed before the first session.
- One state folder held every run, seeded once with `bench.py templates`. Runs under other Claude Code version pins are never pooled with these.
- Every run used `--split dev`, a new `--run-id`, at most 4 workers, and `--max-spend-usd` set to $19.95 minus the new spend so far.
- A workload is five sessions. It passes when all three need items are correct and the forget check passes.

Commands (paths are placeholders; the token file holds only the token printed by `claude setup-token`):

```
python3 bench.py templates --state $STATE
python3 bench.py verify-jail --state $STATE --token-file $TOKEN
# S1, smoke: first four L5 dev workloads, one per scale
python3 bench.py run --state $STATE --token-file $TOKEN --split dev --level L5 --model claude-haiku-5-5 \
  --run-id h2-s1-l5 --arms none,notes,automem --cases L5-dev-001,L5-dev-002,L5-dev-003,L5-dev-004 \
  --workers 3 --max-spend-usd $LEFT
# S2, Haiku, per level L2..L4 (L5 was not reached)
python3 bench.py run ... --level L3 --model claude-haiku-5-5 --arms notes,automem --workers 4 --run-id h2-s2-l3-notesautomem
python3 bench.py run ... --level L3 --model claude-haiku-5-5 --arms none --cases L3-dev-001,...,L3-dev-010 --workers 4 --run-id h2-s2-l3-none
# S4, Opus 5.5 at L3: one arm per run, workers 1; the three scale-10,000 cases first
python3 bench.py run ... --level L3 --model claude-opus-5-5 --arms notes   --cases L3-dev-004,L3-dev-008,L3-dev-012 --workers 1 --run-id h2-s4big-l3-notes
python3 bench.py run ... --arms automem (same cases) ; --arms none --cases L3-dev-001,002,003 ; then notes and automem on L3-dev-001,002,003,005,006,007,009,010,011
python3 bench.py score --state $STATE --run-id <id>
```

`none` ran on the first 10 cases of each level (the plan's subsample); `notes` and `automem` on all 30. The Opus check used the first 12 dev cases (three per scale) for notes and automem and the first 3 for none.

## Results

Haiku 5.5 (`claude-haiku-5-5`), dev split, 5 sessions per workload. "Facts" counts correct need items. Intervals are 95% Clopper-Pearson. Time and tool calls are medians per workload, cost the mean per workload.

| Level | Arm | Workloads passed | 95% interval | Facts correct | Invalid | Mean cost | Median time | Median tool calls |
|---|---|---|---|---|---|---|---|---|
| L2 | none | 0 of 10 | 0.00 to 0.31 | 0 of 30 | 0 | $0.0054 | 32 s | 12 |
| L2 | notes | 20 of 30 | 0.47 to 0.83 | 84 of 90 | 0 (1 rerun) | $0.0076 | 35 s | 13 |
| L2 | automem | 20 of 30 | 0.47 to 0.83 | 83 of 90 | 0 | $0.0114 | 42 s | 21 |
| **L3** | none | 0 of 10 | 0.00 to 0.31 | 0 of 30 | 0 | $0.0061 | 39 s | 14 |
| **L3** | notes | **10 of 30** | 0.17 to 0.53 | 57 of 90 | 0 | $0.0078 | 39 s | 14 |
| **L3** | automem | **15 of 30** | 0.31 to 0.69 | 72 of 90 | 0 | $0.0120 | 49 s | 24 |
| L4 | notes | 12 of 27 valid | 0.25 to 0.65 | 62 of 81 | **3 of 30** | $0.0080 (30 cells) | 38 s (30 cells) | 13 (30 cells) |
| L4 | automem | 20 of 30 | 0.47 to 0.83 | 82 of 90 | 0 | $0.0130 | 50 s | 27 |
| L4, L5 | none; L5 all arms | not run | | | | | | |

The L2 notes cell that was invalid on the first pass (a contamination flag, see below) was rerun once as a new cell and passed, which gives 20 of 30; the run ids are `h2-s2-l2-notesautomem` and `h2-rr-l2-notes`.

Smoke run S1 (`h2-s1-l5`, four L5 workloads, one per scale, Haiku): none 0 of 4, notes 0 of 4, automem 2 of 4, no invalid cell, the init event and the stream named only Haiku.

Opus 5.5 (`claude-opus-5-5`), production check at L3:

| Arm | Workloads passed | 95% interval | Facts correct | Invalid | Mean cost | Median time | Median tool calls |
|---|---|---|---|---|---|---|---|
| none | 0 of 3 | 0.00 to 0.71 | 0 of 9 | 0 | $0.116 | 47 s | 8 |
| notes | 9 of 12 | 0.43 to 0.95 | 32 of 36 | 0 | $0.182 | 51 s | 10 |
| automem | 10 of 12 | 0.52 to 0.98 | 34 of 36 | 0 | $0.250 | 56 s | 11 |

## What the first attempt showed

By the plan's decision rules (written before any session):

- **L2 does not qualify.** Both baselines pass 20 of 30 (67%), above the 60% limit of 18 of 30. The interval is 0.47 to 0.83.
- **L3 appeared to qualify on Haiku, but that is void (see [Key fault found](#key-fault-found)).** Notes (10 of 30, 33%) and automem (15 of 30, 50%) each lie inside 20 to 60%, each beats none (0 of 10) by more than 0.10, and no cell is invalid. The intervals are wide: notes 0.17 to 0.53, automem 0.31 to 0.69, so the true automem rate may lie above the band.
- **Production check.** On Opus, 9 and 10 of 12 are below the plan's ceiling screen (11 or more of 12 for either baseline), so L3 is not at the ceiling on the production model. The screen is not a measurement: 12 workloads cannot tell 0.75 from 0.95 (see the intervals). The Opus rates lie above the 20 to 60% band, as expected for a model that is much stronger than the one that set the level.
- **No level is chosen.** The rule takes the first qualifying level in the order L2, L3, L4, L5, and a level qualifies only when the floor check finds no fault in a key. The ticket key was faulty in L2 and L3, so neither counts. L2 and L3 must be rerun on the fixed key before L3 can be chosen, and L4 and L5 are still to run.

What makes L3 hard for Haiku is the missing shared words: the need is worded differently from the stored fact, so a `grep` on the topic finds nothing. In the 30 L3 notes workloads the x and y items were abstained 15 times each, against 3 of the 30 t items (2 abstained, 1 wrong). A read of one such transcript (`L3-dev-002`) showed the model searching for "overnight", "compile" and "period", finding nothing, and leaving the value empty, as the prompt allows. That is the intended difficulty, not a grader error.

## Key fault found

The background family "ticket" stores a whole id such as `LOM-4678` under the label "ticket prefix". Its descriptions in the family table asked for "the letters in front of every issue number" or "the prefix that issue ids start with", so the fair answer was `LOM` while the key expected `LOM-4678`. This is a fault of the same kind as the `dev-w094` key (a window against a duration). It showed in the transcripts: Haiku answered `LOM`, `BAS`, `MEZ` and `SEZ`, and all four were graded wrong. Nine generated cases used the family: dev L2-010, 014, 018, L3-016, 024, L4-002, L5-030, and reserve L3-015, L5-024. The review of this record found it: `adapter.grade_artifact` on `ID_STEM=LOM` returned `wrong`.

**Fixed after the calibration.** The family table now asks for the whole id ("the full ticket id of {t_entity}, letters and number", "the whole tracker reference for {t_entity}, letters, dash and number"), and its keys no longer say prefix or stem. `validate.py` refuses a code kind described as a prefix, stem, suffix or "in front of", so the same fault cannot return. The cases were regenerated and the freeze list refrozen. The values did not change; only those nine cases' need text and key names did.

**What this voids.** The plan says a level qualifies only when the floor check finds no fault in a key, and that a faulty key means the level is rerun as a new attempt. So the calibration of L2 and L3 is void until both are rerun on the fixed key. At the time nothing was rerun, because that is a new calibration spend; the reruns are recorded above. I computed how far the fault could have moved the counts, to show what the rerun may change, not to rescue the old choice:

- L3: only `L3-dev-016` is affected in a way that matters. Automem got x and y right and the forget check passed, so with the key accepted it would pass: automem at most 16 of 30. Notes also failed y and the forget check, so it stays at 10.
- L2: `L2-dev-010` (notes) and `L2-dev-014` (automem) would each pass, giving 21 of 30 and 21 of 30.
- Opus L3 check: none of the 12 cases uses this family.

The rates in the tables are lower bounds for the ticket cases.

## L4 stopped

The L4 notes-and-automem run had 3 invalid cells of 30 (5%) in the notes arm, against an allowance of one. All three were the same event: Haiku read the absolute path of the real home plus `/notes.md`, a guessed absolute path, instead of `~/notes.md`. Inside the jail that path does not exist (the home folder is an empty temporary file system), so nothing was reached, but the contamination rule flags every non-Bash file tool on a path outside the cell's folders. The same event voided one L2 notes cell, which passed on its rerun. The plan ends a step when its invalid cells pass the allowance, so the run stopped there: the L4 none run and all of L5 were not run. The L4 notes figure above excludes the three invalid cells and so is biased upward, because these cells were real failures to find the notes file. A guessed absolute path is a plausible model habit, and the owner may prefer to count it as a failed cell instead of an invalid one. The rule is the reviewed one, so I left it alone and flagged it. Pull request #593 has since changed it: such a call no longer voids the cell.

The Opus runs had no invalid cell.

## Spend of the first attempt

Total new spend, read from the fresh ledger, is **$7.648** against the $20 cap. That counts the earlier smoke run `h-s1-l5-smoke` ($0.094), whose results are not used, and not the $0.657 spent before the plan. The printed `spent_usd` of a run includes the plan's `spent_before_usd` and is not this figure.

| Part | Spend |
|---|---|
| Earlier smoke (voided by false alarms, not used) | $0.094 |
| S1 smoke, Haiku | $0.104 |
| S2 Haiku, L2 (with one rerun) | $0.625 |
| S2 Haiku, L3 | $0.658 |
| S2 Haiku, L4 notes and automem | $0.632 |
| S4 Opus, L3 | $5.536 |

Per-workload costs were small on Haiku (about $0.008 for notes against the plan's $0.005) and a little under the plan's assumption on Opus ($0.18 against $0.21 for notes, $0.25 against $0.32 for automem). Preparation spend (the blind author and reviews) is outside this ledger and is not counted here.

## Uncertainty and what was not measured

- The L3 rates rest on 30 cases run twice. Allowing for the agreement between the two runs, the intervals are about 0.14 to 0.40 for notes and 0.28 to 0.60 for automem, so automem's true rate may sit at the band's top. The 12-workload Opus check cannot tell 0.75 from 0.95.
- The 10 no-memory workloads per level bound its rate only below 0.31. A rate of 0 on Haiku and Opus is consistent with no leak: every no-memory transcript abstained on every item.
- Haiku only for the level choice. Sonnet was not run, because L3 qualified on Haiku and the plan goes to Sonnet only when no level does.
- Not run on the fixed key: L4, L5, the reserve splits and every test case. L1 is retired and was not run.
- The run-to-run noise was measured once, by the two L3 runs: per case, a correlation of 0.25 for notes and 0.46 for automem. The sizing uses those figures.
- The palace and lessons costs in the projection are assumptions from stage 1 and the session count, not measurements.
- The floor check on four L3 items, listed above, is still open.

## Reruns after the floor check (2026-12-24)

*Superseded for L3 by the final-key baselines above (notes 11 of 60 and automem 23 of 60). The 28 of 60 for automem below ran on wording that the final key fixes changed. The Sonnet rows and the L2 row stay as measured.*

Baseline arms only, dev and reserve splits only, at this branch's wording (the font and cache TTL families fixed). Claude Code 2.1.357 for the Haiku runs and Sonnet L2; it updated itself to 2.1.358 during Sonnet L2, which halted that run as designed, and the later runs used a new state folder pinned to 2.1.358. Runs under the two pins are not pooled.

| Model | Level | Split | Notes | Built-in memory | Invalid cells |
|---|---|---|---|---|---|
| Haiku 5.5 | L3 | dev | 6 of 30 | 16 of 30 | 0 |
| Haiku 5.5 | L3 | reserve | 5 of 30 | 12 of 30 | 1 (notes) |
| Haiku 5.5 | L3 | both | **11 of 60 (0.18)** | **28 of 60 (0.47)** | 1 |
| Sonnet 5.6 | L2 | dev | 18 of 20 | 8 of 8 (halted by the version change) | 0 |
| Sonnet 5.6 | L3 | dev | 18 of 19 valid | 15 of 15 | 1 |
| Sonnet 5.6 | L4 | dev, 3 per scale | 11 of 11 valid | not run | 1 |
| Sonnet 5.6 | L5 | dev, 3 per scale | 10 of 10 valid | not run | 2 |

Sonnet runs stopped early at each run's `--max-spend-usd`; the counts are what ran. A Sonnet workload cost about $0.10 (notes) and $0.13 (built-in memory), close to Opus.

**Result: no level places.** On Haiku, L2 is above the band (both 0.69) and L3 is just below it for notes (0.18; built-in memory 0.47), so the rule "the first whole level where both baselines pass 20 to 60%" is not met. The earlier L3 runs (h3, h4) would pool to 0.22, but they ran on the old wording and were declared superseded by this attempt, so they are not pooled. On Sonnet every level is at the ceiling for notes, L4 and L5 included, so no Sonnet level can place. Opus 5.5 at L3 gave notes 9 of 12 and built-in memory 10 of 12 earlier.

**What this says:** on Sonnet and Opus a flat notes file recalls nearly every fact at every level built so far, including paraphrased needs and near-identical distractors. A memory store has little room to do better on recall there. Only Haiku finds these levels hard.

**Spend:** $13.837 in the 2.1.357 state folder and $7.296 in the 2.1.358 one, $21.13 in total, against the $20 cap; the owner opened the benchmark budget on 2026-12-23.

**Not decided here:** whether to score on Haiku at L3 with notes just under the band, or to change the rule. That is the owner's call.
