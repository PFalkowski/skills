# dream-versions: results

One scored suite so far, on 2026-12-29. A reworded prompt text and an index at session start made agents on Haiku 5.5 recall more than the version on main: **IMPROVEMENT**, 92 against 44 of 150 workloads. The new version still lost to a plain notes file.

Version B is not merged in this form. A display bug put note IDs into the files the agents wrote, and the fix makes a new version B, which needs its own run on fresh cases.

## What was compared

| | Commit | What it does |
|---|---|---|
| Version A | `dcf6b0fd28c40382331f8e9aa6af9de5510362f2` | the lessons store on main; prints nothing at a normal session start |
| Version B | `da21735125d84fdf1bba283eb65628bcb986bff5`, a head of [#614](https://github.com/PFalkowski/skills/pull/614) | prints an index of note subjects at every session start, and tells the agent when it may use a value from a note |

- **Claim, declared before the run** ([plan.json](plan.json), `stage2.declared`): version B raises the workload pass rate over version A. IMPROVEMENT is an interval of B minus A above 0, at alpha 0.05 in one suite. The intervals against the notes file and built-in memory are reported and decide nothing.
- **What ran.** Level L1 of the first pool, 150 workloads in five arms, `claude-haiku-5-5` at medium effort, Claude Code 2.1.358, from 11:57 to 13:16. All 750 cells are valid and none is missing. The canary session passed.
- **Where to score it.** The run belongs to the freeze commit `44012fb22a18259ef3092e5f5ed2308fa7cade82`. `score` refuses it in any other checkout.

A workload passes when all three needed facts are right in the files and the fact to forget is gone. Fact x is stated and later changed, y is stated once, and t was in the store from the start.

## Calibration

30 practice workloads per level, version A and no memory only, on Haiku 5.5. No memory passed 0 of 30 at both levels.

| Level | A passed | A's facts recalled | Prompts where A's hook showed the needed value |
|---|---|---|---|
| L1, the request names the fact | 6 of 30 | 62 of 90 | 90 of 90 |
| L2, the request implies the fact | 1 of 30 | 31 of 90 | 90 of 90 |

L1 has the only rate inside the band of 20 to 60 percent, so the suite ran there. Both practice runs were recorded under an earlier freeze; their numbers are counted from the cells.

## Verdicts

Effect is version B's pass rate minus the other arm's. Wins are workloads only B passed, losses workloads only the other arm passed.

| B against | Verdict | B passed | Other passed | Effect | Interval | Wins / losses |
|---|---|---|---|---|---|---|
| **version A (decides)** | **IMPROVEMENT** | 92 | 44 | +0.32 | 0.2169 to 0.4231 | 62 / 14 |
| built-in memory | INCONCLUSIVE | 92 | 77 | +0.10 | -0.0112 to 0.2112 | 43 / 28 |
| notes file | REGRESSION | 92 | 125 | -0.22 | -0.3189 to -0.1211 | 15 / 48 |

Per number of stored notes, as effect and interval. The groups are small, so read them as a check on the direction only.

| Notes | Workloads | B minus A | B minus built-in memory | B minus notes file |
|---|---|---|---|---|
| 10 | 7 | +0.29 (-0.33 to 0.90) | +0.14 (-0.66 to 0.95) | -0.14 (-0.76 to 0.47) |
| 100 | 43 | +0.21 (-0.005 to 0.42) | -0.02 (-0.28 to 0.23) | -0.37 (-0.61 to -0.14) |
| 1,000 | 50 | +0.46 (0.25 to 0.67) | +0.20 (-0.02 to 0.42) | -0.14 (-0.32 to 0.04) |
| 10,000 | 50 | +0.28 (0.06 to 0.50) | +0.10 (-0.12 to 0.32) | -0.18 (-0.40 to 0.04) |

## The arms

| Arm | Passed | x | t | y | All facts | Left empty | Old value | Wrong value | Forget check failed |
|---|---|---|---|---|---|---|---|---|---|
| no memory | 0 of 150 | 0 | 0 | 0 | 0 of 450 | 450 | 0 | 0 | 0 |
| version A | 44 | 95 | 113 | 92 | 300 | 124 | 0 | 26 | 5 |
| version B | 92 | 133 | 124 | 132 | 389 | 6 | 2 | 53 | 1 |
| built-in memory | 77 | 129 | 150 | 89 | 368 | 80 | 1 | 1 | 9 |
| notes file | 125 | 145 | 150 | 132 | 427 | 20 | 3 | 0 | 4 |

Version A's agents left 124 facts empty although the hook showed the value for 115 of them. Version B's agents left 6 empty. That is the gain; wrong values doubled.

Median per workload, the four dream sessions of a lessons arm included:

| Arm | Cost | Time | Tool calls | Input tokens |
|---|---|---|---|---|
| no memory | $0.0044 | 24.3 s | 13 | 112,851 |
| version A | $0.0091 | 52.4 s | 25 | 227,941 |
| version B | $0.0111 | 52.6 s | 24 | 256,003 |
| built-in memory | $0.0081 | 29.9 s | 18 | 164,524 |
| notes file | $0.0058 | 25.6 s | 12 | 119,857 |

Per workload, version B costs 1.21 times version A (interval 1.19 to 1.23), 1.38 times built-in memory (1.33 to 1.41) and 1.89 times the notes file (1.77 to 1.97), as median ratios.

## Wrong values

| Arm | The right value with something added | Another value |
|---|---|---|
| version A | 20 | 6 |
| version B | 51 | 2 |
| built-in memory | 0 | 1 |

- **Added.** All 71 are the right value followed by the note's ID, such as `Neme Kefapu (29b09f716a3d)`. Both versions print the ID straight after the rule, so agents copied it as part of the value. In real use such IDs would end up in files.
- **Another value.** Eight lost the leading `#` of a channel name: 5 in A, 2 in B, 1 in built-in memory. The ninth, in A, is a note's ID in place of the value.

**After-the-fact estimate, not a scored verdict.** I counted a value as right when it is exactly the right one after removing one ID in parentheses from its end, and kept everything else as graded. Version B would then pass 139 workloads instead of 92 and recall 440 facts, and version A 57 instead of 44 and 320 facts. The other arms do not change. This rule was chosen after reading the answers, and nobody knows what the agents would have written had the ID stood elsewhere. Only a run of the revised version can show that.

## What the hook injected

| | Version A | Version B |
|---|---|---|
| Prompts that need a fact, with an injection | 449 of 450 | 450 of 450 |
| ... that held the needed value | 439 | 442 |
| ... that did not help | 10 | 8 |
| Prompts that need no fact, with an injection | 150 of 300 | 159 of 300 |
| Lessons shown, and how many did not help | 887, 448 | 1,161, 719 |
| Text put into prompts | 198 KB | 439 KB |
| Sessions with an index at the start | 0 of 750 | 750 of 750 |
| Text of those indexes | 0 | 2,619 KB, 3.5 KB a session |

Finding the fact was not the problem in version A either: its hook showed the needed value in 439 of 450 prompts. Version B's agents also ran the store's own script in 350 of 450 sessions that needed a fact; version A's never did.

The first request of a version B session held 8,164 tokens on average, against 6,296 for version A. Most of the difference is the index, the rest is longer text in the prompts.

## Spend

| Part | Cost |
|---|---|
| Calibration at L1 and L2 | $0.75 |
| The suite, canary included | $6.02 (projected: $9.02) |
| Opus check | $0.00, not run |
| **Total** | **$6.76** |

## Why the Opus check was not run

The plan declares a second run on `claude-opus-5-5`, 101 workloads in the two versions, projected at $68.68. It was stopped before any session started. The display bug has to be fixed before version B can merge, and the fixed scripts are a new version B. A check of the old one would have paid for a version nobody will ship.

## Limits

- **Haiku 5.5 only.** Nothing here says what a larger model does with either version.
- **Requests that name the fact in its stored words.** At L1 both hooks find nearly every fact. The run does not test requests in other words, the levels L2 and L3. Version A passed no workload at L3 in the [first experiment](../dream-lessons/RESULTS.md#stage-2-real-sessions-scored-2026-12-24).
- **The index costs text in every session**, about 3.5 KB, whether or not the session needs a note. Every workload here needs notes in three of its five sessions; a user whose sessions seldom do pays the same and gains less.
- **The index suits these cases.** It lists the newest 100 subjects at most. The facts x and y are always among the newest notes of a workload, and stores of 10 or 100 notes fit almost whole. A fact that has aged out of the index is tested by t only, in the larger stores.
- **The two changes were scored together.** The run cannot say how much of the gain is the index and how much the reworded text.
- **No hostile note** was in any store. Version B lets an agent use a value after a check that finds nothing, and no session tested a planted one.
- **One suite**, one run per workload and arm.

## What comes next

The first pool is spent for this folder, because version B is being revised after its result was read. The revised version B needs a declaration on the second pool, one Haiku suite and then the Opus check.
