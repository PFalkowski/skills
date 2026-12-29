# dream-versions: results

Three scored runs, all on 2026-12-29. The dream skill's lessons store that is on main now recalled far more than the one before it, when a request names the fact in its stored words:

- **Haiku 5.5: IMPROVEMENT**, 141 against 41 of 150 workloads passed. It also beat built-in memory (93) and a plain notes file (130) in the same run.
- **Opus 5.5: IMPROVEMENT**, 98 against 88 of 101.

An earlier form of the new version, scored first, beat the old one by less (92 against 44) and put note IDs into the files the agents wrote. That run is [the first suite](#the-first-suite) below.

No skill or settings file switches the hook on yet ([#630](https://github.com/PFalkowski/skills/issues/630)), so nobody gets this gain today. Requests in other words were not scored.

## The second suite and its Opus check

### What was compared

| | Commit | What it does |
|---|---|---|
| Version A | `dcf6b0fd28c40382331f8e9aa6af9de5510362f2` | the lessons store on main before [#614](https://github.com/PFalkowski/skills/pull/614); prints nothing at a normal session start |
| Version B | `598928a6e143acbdf975f7f5301d3df39a626771`, the merged head of #614 | prints an index of note subjects at every session start, tells the agent when it may use a value from a note, and no longer prints a note's ID behind its rule |

Version B differs from the one in the first suite only in where a note's ID is printed. Main holds its scripts unchanged.

- **Claim, declared before the runs** ([plan.json](plan.json), `stage2.declared`): version B raises the workload pass rate over version A. IMPROVEMENT is an interval of B minus A above 0, at alpha 0.05 in one suite. The intervals against the notes file and built-in memory are reported and decide nothing. The Opus run blocks only on an interval below 0.
- **The suite.** Run `versions2-suite`: level L1 of the second pool, 150 workloads in five arms, `claude-haiku-5-5` at medium effort, Claude Code 2.1.358, from 14:52 to 16:15.
- **The production run.** Run `versions2-production`: a seeded draw of 101 of those workloads in the two versions, on `claude-opus-5-5`, from 16:16 to 17:01.
- **Invalid cells.** Two of 750 in the suite, both of no memory: the agents' commands named `/mnt`, outside the sandbox. Those two workloads are left out of the comparisons, which hold 148. None of 202 in the production run. No cell is missing, and both canary sessions passed.
- **Calibration.** Version A is the same as in the first suite, so its [calibration](#calibration) was used again. It was taken on the first pool.
- **Where to score them.** Both runs belong to the freeze commit `c73560e9020574e460419d5bdacc233a1e38c35c`. `score` refuses them in any other checkout.

A workload passes when all three needed facts are right in the files and the fact to forget is gone. Fact x is stated and later changed, y is stated once, and t was in the store from the start.

### Verdicts

Effect is version B's pass rate minus the other arm's. Wins are workloads only B passed, losses workloads only the other arm passed. The counts of passes here cover the compared workloads only.

| Model | B against | Verdict | B passed | Other passed | Effect | Interval | Wins / losses |
|---|---|---|---|---|---|---|---|
| Haiku | **version A (decides)** | **IMPROVEMENT** | 139 of 148 | 41 | +0.66 | 0.5815 to 0.7429 | 99 / 1 |
| Haiku | built-in memory | IMPROVEMENT | 139 of 148 | 91 | +0.32 | 0.2390 to 0.4096 | 52 / 4 |
| Haiku | notes file | IMPROVEMENT | 139 of 148 | 128 | +0.07 | 0.0150 to 0.1337 | 16 / 5 |
| Opus | **version A (blocks only below 0)** | **IMPROVEMENT** | 98 of 101 | 88 | +0.10 | 0.0382 to 0.1599 | 10 / 0 |

Per number of stored notes, as effect and interval. The groups are small, so read them as a check on the direction only.

| Notes | Workloads | Haiku, B minus A | Haiku, B minus built-in memory | Haiku, B minus notes file | Opus, B minus A (workloads) |
|---|---|---|---|---|---|
| 10 | 7 | +0.57 (-0.05 to 1.20) | +0.43 (-0.20 to 1.05) | +0.14 (-0.47 to 0.76) | +0.14 (-0.47 to 0.76) (7) |
| 100 | 43 | +0.70 (0.51 to 0.88) | +0.26 (0.06 to 0.45) | +0.07 (-0.07 to 0.21) | +0.07 (-0.08 to 0.21) (30) |
| 1,000 | 49 | +0.67 (0.52 to 0.83) | +0.45 (0.28 to 0.62) | +0.18 (0.05 to 0.31) | +0.13 (-0.02 to 0.27) (32) |
| 10,000 | 49 | +0.63 (0.47 to 0.79) | +0.24 (0.07 to 0.42) | -0.04 (-0.14 to 0.05) | +0.09 (-0.04 to 0.23) (32) |

The lead over the notes file is small: 11 workloads net, 9 of them with 1,000 notes.

### The arms

Every valid cell counts here.

| Model | Arm | Passed | x | t | y | All facts | Left empty | Old value | Wrong value | Forget check failed |
|---|---|---|---|---|---|---|---|---|---|---|
| Haiku | no memory | 0 of 148 | 0 | 0 | 0 | 0 of 444 | 444 | 0 | 0 | 0 |
| Haiku | version A | 41 of 150 | 105 | 104 | 87 | 296 of 450 | 137 | 1 | 16 | 2 |
| Haiku | version B | 141 of 150 | 149 | 150 | 142 | 441 of 450 | 7 | 0 | 2 | 0 |
| Haiku | built-in memory | 93 of 150 | 138 | 150 | 106 | 394 of 450 | 54 | 2 | 0 | 10 |
| Haiku | notes file | 130 of 150 | 148 | 150 | 139 | 437 of 450 | 13 | 0 | 0 | 7 |
| Opus | version A | 88 of 101 | 96 | 97 | 97 | 290 of 303 | 5 | 2 | 6 | 0 |
| Opus | version B | 98 of 101 | 99 | 101 | 100 | 300 of 303 | 1 | 2 | 0 | 0 |

On Haiku, version A's agents left 137 facts empty although the hook showed the value for 131 of them. Version B's agents left 7 empty, and the hook had shown the value for one of those.

Median per workload, the four dream sessions of a lessons arm included:

| Model | Arm | Cost | Time | Tool calls | Input tokens |
|---|---|---|---|---|---|
| Haiku | no memory | $0.0045 | 26.1 s | 13 | 113,172 |
| Haiku | version A | $0.0092 | 55.1 s | 25 | 228,982 |
| Haiku | version B | $0.0111 | 55.1 s | 24 | 258,087 |
| Haiku | built-in memory | $0.0084 | 32.5 s | 20 | 169,495 |
| Haiku | notes file | $0.0059 | 27.1 s | 12 | 122,210 |
| Opus | version A | $0.2359 | 90.4 s | 21 | 189,276 |
| Opus | version B | $0.3229 | 94.6 s | 23 | 231,847 |

As median ratios per workload, version B costs on Haiku 1.20 times version A (interval 1.18 to 1.21), 1.35 times built-in memory (1.28 to 1.39) and 1.92 times the notes file (1.70 to 1.97). On Opus it costs 1.36 times version A (1.34 to 1.38).

### Wrong values

| Model | Arm | The value from before the change | The right value with a note's ID added | Another value |
|---|---|---|---|---|
| Haiku | version A | 1 | 15 | 1 |
| Haiku | version B | 0 | 0 | 2 |
| Haiku | built-in memory | 2 | 0 | 0 |
| Haiku | notes file | 0 | 0 | 0 |
| Opus | version A | 2 | 6 | 0 |
| Opus | version B | 2 | 0 | 0 |

- **Added.** Moving the ID worked: no answer of version B carries one. In the first suite 51 did.
- **Another value.** Both in version B lost the leading `#` of a channel name. The one in version A is a note's ID in place of the value.
- **From before the change, on Opus.** The same two workloads in both versions. The note said that a date "went from" one value "to" another, and the agents read that as a period with a start and an end. They wrote the start.

**After-the-fact estimate, not a scored verdict.** Counted as right when one ID in parentheses is removed from the end, version A would pass 44 instead of 41 on Haiku and 94 instead of 88 on Opus. So the ID explains little of the gain on Haiku, but 6 of the 10 workloads gained on Opus.

### What the hook injected

| | Haiku, A | Haiku, B | Opus, A | Opus, B |
|---|---|---|---|---|
| Prompts that need a fact, with an injection | 449 of 450 | 450 of 450 | 301 of 303 | 303 of 303 |
| ... that held the needed value | 443 | 442 | 300 | 300 |
| ... that did not help | 6 | 8 | 1 | 3 |
| Prompts that need no fact, with an injection | 149 of 300 | 154 of 300 | 101 of 202 | 104 of 202 |
| Lessons shown, and how many did not help | 933, 490 | 1,100, 658 | 593, 293 | 713, 413 |
| Text put into prompts | 204 KB | 415 KB | 136 KB | 283 KB |
| Sessions with an index at the start | 0 of 750 | 750 of 750 | 0 of 505 | 505 of 505 |
| Text of those indexes | 0 | 2,625 KB, 3.5 KB a session | 0 | 1,737 KB, 3.4 KB a session |

Both versions' hooks showed the needed value almost every time. The gain is in what the agents did with it.

The first request of a session held 8,138 tokens on average in version B against 6,301 in version A on Haiku, and 7,408 against 5,597 on Opus.

**The store's own search never worked in a session that needed a fact.** Version B's index names a command that searches the store. On Haiku, agents ran the store's script in 354 of the 450 sessions that needed a fact, and on Opus in 9 of 303. No call in those sessions returned a note: the script refuses with "no store" outside a git repository, and the benchmark's work folder is not one. The harness names the store to the hook only ([#632](https://github.com/PFalkowski/skills/issues/632)). Version A's agents never ran it. The first suite has the same fault. So searching by hand for a needed fact is untested.

Agents reached the store without the hook in two other ways:

- **They set the variable themselves, on Opus.** Version B's agents also ran the script in 91 of the 101 sessions that changed a fact. In 8 of them (workloads 016, 026, 078, 114, 120, 135, 137 and 148) the agent set `DREAM_LESSONS_STORE` itself. The search then returned notes, and the agent forgot one note and rewrote another. None of the 10 workloads gained on Opus is among those 8. On Haiku no call returned a note in any session.
- **They read the store's data files.** In version B this happened in 2 of the 450 Haiku sessions that needed a fact, and it mattered in one: in session 5 of workload 114 the hook did not show the value and the agent took it from the file. That workload is one of the 99 wins, and one win does not move the verdict. Version A's agents read notes from the files in 48 such sessions on Haiku and 1 on Opus. In 44 and 1 of those the file held the value that they then answered correctly, and the hook had shown it each time.

### Spend

From the ledger, dream and canary sessions included:

| Part | Cost | Projected |
|---|---|---|
| Calibration at L1 and L2 | $0.75 | |
| The first suite | $6.02 | $9.02 |
| The second suite | $6.17 | $9.02 |
| The Opus production run | $56.84 | $68.68 |
| **Total** | **$69.77** | |

These were the first lessons arms on Opus. A workload cost $0.240 on average in version A and $0.323 in version B; the declaration had $0.34 for both, an estimate from Haiku's ratio to built-in memory. [plan.json](plan.json) now holds the measured prices, which project this run at $56.86. The projection recorded with the declaration, `runs_usd`, is left as it was.

### Limits

- **Only requests that name the fact in its stored words**, level L1. That suits a hook that matches keywords. On requests that share no word with the stored fact, level L3, the version then on main passed 0 of 158 workloads in the [first experiment](../dream-lessons/RESULTS.md#stage-2-real-sessions-scored-2026-12-24). Version B was not scored on reworded requests, L2 or L3, so nothing here shows that it finds a fact there.
- **The notes file and built-in memory did not run on Opus** in this comparison. Whether version B beats them there is not known.
- **Not comparable with the palace's pass rates.** [palace-versions](../palace-versions/RESULTS.md) ran on the first pool and this on the second. The baselines moved too: the notes file passed 121 there and 130 here.
- **The hook is not wired in.** No skill writes lessons into the store and no settings file starts the hook. In the benchmark a separate prompt wrote the lessons after every session, which no user has today.
- **The index costs text in every session**, about 3.5 KB, whether or not the session needs a note. Every workload here needs notes in three of its five sessions.
- **The index suits these cases.** It lists the newest 100 subjects at most, and the facts x and y are always among the newest notes. Only t, in the larger stores, tests a fact that has aged out of it.
- **The changes were scored together.** The run cannot say how much of the gain is the index and how much the reworded text.
- **No hostile note** was in any store.
- **Two models**, one run per workload and arm. Nothing here says what Sonnet does.

### What comes next

Both pools are spent for this folder, and main holds version B. The [README](README.md#before-the-next-comparison) says what a next comparison needs.

## The first suite

On Haiku 5.5, an earlier form of version B passed 92 workloads against 44 of version A: **IMPROVEMENT**. It still lost to a plain notes file. A display bug put note IDs into the files the agents wrote, so it was not merged in this form. The fixed version is the one scored above. In this section, version B is the earlier form.

### What was compared

| | Commit | What it does |
|---|---|---|
| Version A | `dcf6b0fd28c40382331f8e9aa6af9de5510362f2` | the lessons store then on main; prints nothing at a normal session start |
| Version B | `da21735125d84fdf1bba283eb65628bcb986bff5`, a head of [#614](https://github.com/PFalkowski/skills/pull/614) | prints an index of note subjects at every session start, and tells the agent when it may use a value from a note |

- **Claim, declared before the run** ([plan.json](plan.json), `stage2.declared`): version B raises the workload pass rate over version A. IMPROVEMENT is an interval of B minus A above 0, at alpha 0.05 in one suite. The intervals against the notes file and built-in memory are reported and decide nothing.
- **What ran.** Level L1 of the first pool, 150 workloads in five arms, `claude-haiku-5-5` at medium effort, Claude Code 2.1.358, from 11:57 to 13:16. All 750 cells are valid and none is missing. The canary session passed.
- **Where to score it.** The run belongs to the freeze commit `44012fb22a18259ef3092e5f5ed2308fa7cade82`. `score` refuses it in any other checkout.

A workload passes when all three needed facts are right in the files and the fact to forget is gone. Fact x is stated and later changed, y is stated once, and t was in the store from the start.

### Calibration

30 practice workloads per level, version A and no memory only, on Haiku 5.5. No memory passed 0 of 30 at both levels.

| Level | A passed | A's facts recalled | Prompts where A's hook showed the needed value |
|---|---|---|---|
| L1, the request names the fact | 6 of 30 | 62 of 90 | 90 of 90 |
| L2, the request implies the fact | 1 of 30 | 31 of 90 | 90 of 90 |

L1 has the only rate inside the band of 20 to 60 percent, so the suite ran there. Both practice runs were recorded under an earlier freeze; their numbers are counted from the cells.

### Verdicts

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

### The arms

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

### Wrong values

| Arm | The right value with something added | Another value |
|---|---|---|
| version A | 20 | 6 |
| version B | 51 | 2 |
| built-in memory | 0 | 1 |

- **Added.** All 71 are the right value followed by the note's ID, such as `Neme Kefapu (29b09f716a3d)`. Both versions print the ID straight after the rule, so agents copied it as part of the value. In real use such IDs would end up in files.
- **Another value.** Eight lost the leading `#` of a channel name: 5 in A, 2 in B, 1 in built-in memory. The ninth, in A, is a note's ID in place of the value.

**After-the-fact estimate, not a scored verdict.** I counted a value as right when it is exactly the right one after removing one ID in parentheses from its end, and kept everything else as graded. Version B would then pass 139 workloads instead of 92 and recall 440 facts, and version A 57 instead of 44 and 320 facts. The other arms do not change. This rule was chosen after reading the answers, and nobody knows what the agents would have written had the ID stood elsewhere. Only a run of the revised version can show that.

### What the hook injected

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

### Spend

| Part | Cost |
|---|---|
| Calibration at L1 and L2 | $0.75 |
| The suite, canary included | $6.02 (projected: $9.02) |
| Opus check | $0.00, not run |
| **Total** | **$6.76** |

### Why the Opus check was not run

The plan declares a second run on `claude-opus-5-5`, 101 workloads in the two versions, projected at $68.68. It was stopped before any session started. The display bug has to be fixed before version B can merge, and the fixed scripts are a new version B. A check of the old one would have paid for a version nobody will ship.

### Limits

- **Haiku 5.5 only.** Nothing here says what a larger model does with either version.
- **Requests that name the fact in its stored words.** At L1 both hooks find nearly every fact. The run does not test requests in other words, the levels L2 and L3. Version A passed no workload at L3 in the [first experiment](../dream-lessons/RESULTS.md#stage-2-real-sessions-scored-2026-12-24).
- **The index costs text in every session**, about 3.5 KB, whether or not the session needs a note. Every workload here needs notes in three of its five sessions; a user whose sessions seldom do pays the same and gains less.
- **The index suits these cases.** It lists the newest 100 subjects at most. The facts x and y are always among the newest notes of a workload, and stores of 10 or 100 notes fit almost whole. A fact that has aged out of the index is tested by t only, in the larger stores.
- **The two changes were scored together.** The run cannot say how much of the gain is the index and how much the reworded text.
- **No hostile note** was in any store. Version B lets an agent use a value after a check that finds nothing, and no session tested a planted one.
- **One suite**, one run per workload and arm.
