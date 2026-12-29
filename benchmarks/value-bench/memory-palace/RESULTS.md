# memory-palace value benchmark: results

Stage 2, the real-session run of 2026-12-24, is [at the end](#stage-2-real-sessions-scored-2026-12-24): the palace passed 0 of 154 workloads, lost to Claude Code's built-in memory, and was inconclusive against the notes file.

## Stage 1 in brief (2026-12-09, scripts only, no model)

- **Correctness.** At every scale, notes, automem, palace and palace-plain recalled 100 of 100 queries, superseded facts included, with no stale answers; the no-memory floor (`none`) recalled 0 of 100, as designed. At 10 memories the 100 queries cover 10 facts. For those four arms every update was recalled with its new value and every forget passed. With scripted policies, stage 1 shows no correctness difference among them; the question moves to stage 2, where an agent has to find and use the store.
- **Time per recall.** About 0.64 s for the encrypted palace at every scale, against about 1 ms for a notes `grep` or an automem `cat`. Nearly all of it is the key derivation each palace command runs: palace-plain takes about 75 ms, so encryption costs about 8.5 times the time. The palace's time does not grow from 10 to 10,000 memories.
- **Bytes read per recall.** The palace reads about 410-620 bytes (its `browse` of the entity's room plus the `recall`), notes about 50. automem grows with scale, because a recall reads a whole topic file: 157 bytes at 10, 1.4 KB at 1,000, 12.7 KB at 10,000. At 1,000 and 10,000 the palace reads less than automem (ratio 0.31 and 0.05).
- **Calls per recall.** Palace 2 (`browse`, `recall`), notes and automem 1, plus one `status` per palace session.
- **Writes and disk.** Encrypted saves take about 340-360 ms per memory (palace-plain about 40 ms), against well under 1 ms for a notes or automem write; seeding 10,000 took about an hour. At 10,000 memories the palace occupies about 2.9 MB in 10,463 files, which is 44 MB allocated on this file system, against 0.55 MB in one file for notes and 0.39 MB in 31 files for automem (apparent sizes throughout; automem allocates 0.45 MB).
- **Damage, at 1,000 memories.** Cutting notes.md to half lost or made stale 237 of 500 recalls without any error: 204 misses, and 33 older values returned as current because the newer line was cut. Deleting it was detected every time. automem lost a few facts silently when a topic file was cut. The palace arms show almost no effect. Each memory lives in its own page, so damage to one file touches about one fact in 1,000, and 50 random recalls rarely reach it. This cell measures how much of the store one damaged file affects, not whether damage is detected. The tests show detection directly: a palace whose files are all flipped or deleted reports an error, while a flipped byte in a notes line returns a wrong value silently.
- **Encrypted residue** is not measurable by a plaintext scan. palace-plain left no copy of a forgotten fact.

The machine was not idle during the 10,000 run (load average 2 to 12 from other work). Medians over 100 interleaved queries absorb most of that, but the absolute times carry it.

## Stage 1: the stores driven by scripts, no model

Machine: AMD Ryzen 9 5950X 16-Core Processor, 32 CPUs, load 2.22 at the start; Python 3.14.10, node v26.14.0; skill folder tree `0a8f9c3fde2a`.

### 10 memories

| Arm | Correct | Stale | Miss | Wrong | Recall ms (median) | Bytes read per recall | Est. tokens | Calls per recall | Startup bytes | Startup calls | Setup ms | Seed ms per memory | Disk bytes (apparent / allocated) | Files | Update correct | Forget passed | Residue | Join s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| none | 0 | 0 | 100 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0 | 0 / 0 | 0 | - | - | - | - |
| notes | 100 | 0 | 0 | 0 | 1 | 55 | 14 | 1 | 0 | 0 | 0 | 0.0 | 548 / 4,096 | 1 | 5/5 | 5/5 | 0 | - |
| automem | 100 | 0 | 0 | 0 | 1 | 157 | 39 | 1 | 708 | 0 | 0 | 0.1 | 2,075 / 36,864 | 9 | 5/5 | 5/5 | 0 | - |
| palace | 100 | 0 | 0 | 0 | 636 | 414 | 104 | 2 | 689 | 1 | 322 | 340.6 | 4,306 / 65,536 | 16 | 5/5 | 5/5 | not measurable | 0.32 |
| palace-plain | 100 | 0 | 0 | 0 | 76 | 414 | 104 | 2 | 563 | 1 | 41 | 38.4 | 3,543 / 61,440 | 15 | 5/5 | 5/5 | 0 | 0.04 |

Per-query ratios, palace over each baseline: median, 97.5 % interval, label (not corrected across axes):

| Baseline | Axis | n | Median ratio | Interval | Label |
|---|---|---|---|---|---|
| notes | seconds | 100 | 618.46 | 608.62 to 626.66 | HIGHER |
| notes | bytes | 100 | 7.82 | 7.76 to 8.31 | HIGHER |
| notes | calls | 100 | 2.00 | 2.00 to 2.00 | HIGHER |
| automem | seconds | 100 | 715.22 | 701.44 to 732.20 | HIGHER |
| automem | bytes | 100 | 2.67 | 2.59 to 2.67 | HIGHER |
| automem | calls | 100 | 2.00 | 2.00 to 2.00 | HIGHER |
| palace-plain | seconds | 100 | 8.45 | 8.36 to 8.53 | HIGHER |
| palace-plain | bytes | 100 | 1.00 | 1.00 to 1.00 | EQUIVALENT |
| palace-plain | calls | 100 | 1.00 | 1.00 to 1.00 | EQUIVALENT |

### 100 memories

| Arm | Correct | Stale | Miss | Wrong | Recall ms (median) | Bytes read per recall | Est. tokens | Calls per recall | Startup bytes | Startup calls | Setup ms | Seed ms per memory | Disk bytes (apparent / allocated) | Files | Update correct | Forget passed | Residue | Join s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| none | 0 | 0 | 100 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0 | 0 / 0 | 0 | - | - | - | - |
| notes | 100 | 0 | 0 | 0 | 1 | 51 | 13 | 1 | 0 | 0 | 0 | 0.0 | 5,398 / 8,192 | 1 | 20/20 | 20/20 | 0 | - |
| automem | 100 | 0 | 0 | 0 | 1 | 262 | 66 | 1 | 2,726 | 0 | 0 | 0.1 | 10,218 / 126,976 | 31 | 20/20 | 20/20 | 0 | - |
| palace | 100 | 0 | 0 | 0 | 642 | 420 | 105 | 2 | 695 | 1 | 327 | 350.2 | 30,637 / 466,944 | 110 | 20/20 | 20/20 | not measurable | 0.32 |
| palace-plain | 100 | 0 | 0 | 0 | 75 | 420 | 105 | 2 | 567 | 1 | 39 | 36.7 | 27,146 / 462,848 | 109 | 20/20 | 20/20 | 0 | 0.04 |

Per-query ratios, palace over each baseline: median, 97.5 % interval, label (not corrected across axes):

| Baseline | Axis | n | Median ratio | Interval | Label |
|---|---|---|---|---|---|
| notes | seconds | 100 | 616.43 | 595.80 to 634.05 | HIGHER |
| notes | bytes | 100 | 8.40 | 8.02 to 8.60 | HIGHER |
| notes | calls | 100 | 2.00 | 2.00 to 2.00 | HIGHER |
| automem | seconds | 100 | 698.31 | 681.06 to 721.00 | HIGHER |
| automem | bytes | 100 | 1.60 | 1.52 to 1.78 | HIGHER |
| automem | calls | 100 | 2.00 | 2.00 to 2.00 | HIGHER |
| palace-plain | seconds | 100 | 8.58 | 8.51 to 8.68 | HIGHER |
| palace-plain | bytes | 100 | 1.00 | 1.00 to 1.00 | EQUIVALENT |
| palace-plain | calls | 100 | 1.00 | 1.00 to 1.00 | EQUIVALENT |

### 1,000 memories

| Arm | Correct | Stale | Miss | Wrong | Recall ms (median) | Bytes read per recall | Est. tokens | Calls per recall | Startup bytes | Startup calls | Setup ms | Seed ms per memory | Disk bytes (apparent / allocated) | Files | Update correct | Forget passed | Residue | Join s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| none | 0 | 0 | 100 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0 | 0 / 0 | 0 | - | - | - | - |
| notes | 100 | 0 | 0 | 0 | 1 | 51 | 13 | 1 | 0 | 0 | 0 | 0.0 | 54,630 / 57,344 | 1 | 20/20 | 20/20 | 0 | - |
| automem | 100 | 0 | 0 | 0 | 1 | 1,410 | 352 | 1 | 2,726 | 0 | 0 | 0.1 | 45,045 / 126,976 | 31 | 20/20 | 20/20 | 0 | - |
| palace | 100 | 0 | 0 | 0 | 652 | 428 | 107 | 2 | 701 | 1 | 330 | 352.2 | 294,240 / 4,411,392 | 1,051 | 20/20 | 20/20 | not measurable | 0.32 |
| palace-plain | 100 | 0 | 0 | 0 | 76 | 428 | 107 | 2 | 571 | 1 | 43 | 39.0 | 263,458 / 4,407,296 | 1,050 | 20/20 | 20/20 | 0 | 0.04 |

Damage, 10 seeded files per kind and 50 recalls each (D1 one byte flipped, D2 a file cut to half, D3 a file deleted):

| Arm | Kind | Correct | Detected | Silent miss | Silent wrong |
|---|---|---|---|---|---|
| notes | D1 | 500 | 0 | 0 | 0 |
| notes | D2 | 263 | 0 | 204 | 33 |
| notes | D3 | 0 | 500 | 0 | 0 |
| automem | D1 | 500 | 0 | 0 | 0 |
| automem | D2 | 490 | 0 | 10 | 0 |
| automem | D3 | 485 | 15 | 0 | 0 |
| palace | D1 | 500 | 0 | 0 | 0 |
| palace | D2 | 500 | 0 | 0 | 0 |
| palace | D3 | 500 | 0 | 0 | 0 |
| palace-plain | D1 | 500 | 0 | 0 | 0 |
| palace-plain | D2 | 497 | 3 | 0 | 0 |
| palace-plain | D3 | 499 | 1 | 0 | 0 |

Per-query ratios, palace over each baseline: median, 97.5 % interval, label (not corrected across axes):

| Baseline | Axis | n | Median ratio | Interval | Label |
|---|---|---|---|---|---|
| notes | seconds | 100 | 590.59 | 575.76 to 602.64 | HIGHER |
| notes | bytes | 100 | 8.51 | 8.06 to 8.74 | HIGHER |
| notes | calls | 100 | 2.00 | 2.00 to 2.00 | HIGHER |
| automem | seconds | 100 | 718.55 | 703.48 to 737.70 | HIGHER |
| automem | bytes | 100 | 0.31 | 0.31 to 0.32 | LOWER |
| automem | calls | 100 | 2.00 | 2.00 to 2.00 | HIGHER |
| palace-plain | seconds | 100 | 8.63 | 8.48 to 8.71 | HIGHER |
| palace-plain | bytes | 100 | 1.00 | 1.00 to 1.00 | EQUIVALENT |
| palace-plain | calls | 100 | 1.00 | 1.00 to 1.00 | EQUIVALENT |

### 10,000 memories

| Arm | Correct | Stale | Miss | Wrong | Recall ms (median) | Bytes read per recall | Est. tokens | Calls per recall | Startup bytes | Startup calls | Setup ms | Seed ms per memory | Disk bytes (apparent / allocated) | Files | Update correct | Forget passed | Residue | Join s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| none | 0 | 0 | 100 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0 | 0 / 0 | 0 | - | - | - | - |
| notes | 100 | 0 | 0 | 0 | 1 | 50 | 12 | 1 | 0 | 0 | 0 | 0.0 | 545,425 / 548,864 | 1 | 20/20 | 20/20 | 0 | - |
| automem | 100 | 0 | 0 | 0 | 1 | 12,659 | 3,165 | 1 | 2,726 | 0 | 0 | 0.2 | 392,293 / 454,656 | 31 | 20/20 | 20/20 | 0 | - |
| palace | 100 | 0 | 0 | 0 | 640 | 615 | 154 | 2 | 707 | 1 | 328 | 361.2 | 2,930,152 / 43,978,752 | 10,463 | 20/20 | 20/20 | not measurable | 0.31 |
| palace-plain | 100 | 0 | 0 | 0 | 75 | 615 | 154 | 2 | 575 | 1 | 41 | 40.4 | 2,626,420 / 43,958,272 | 10,462 | 20/20 | 20/20 | 0 | 0.04 |

Per-query ratios, palace over each baseline: median, 97.5 % interval, label (not corrected across axes):

| Baseline | Axis | n | Median ratio | Interval | Label |
|---|---|---|---|---|---|
| notes | seconds | 100 | 457.62 | 447.02 to 465.63 | HIGHER |
| notes | bytes | 100 | 12.18 | 9.13 to 12.64 | HIGHER |
| notes | calls | 100 | 2.00 | 2.00 to 2.00 | HIGHER |
| automem | seconds | 100 | 670.11 | 654.82 to 683.40 | HIGHER |
| automem | bytes | 100 | 0.05 | 0.05 to 0.05 | LOWER |
| automem | calls | 100 | 2.00 | 2.00 to 2.00 | HIGHER |
| palace-plain | seconds | 100 | 8.56 | 8.42 to 8.62 | HIGHER |
| palace-plain | bytes | 100 | 1.00 | 1.00 to 1.00 | EQUIVALENT |
| palace-plain | calls | 100 | 1.00 | 1.00 to 1.00 | EQUIVALENT |


## Stage 2: real sessions (scored 2026-12-24)

Stage 2 ran once, as suite 1. The palace passed 0 of 154 workloads. It lost to Claude Code's built-in memory. Against the notes file the verdict is inconclusive, because the notes file itself passed almost nothing. The claim that the palace beats trivial memory is not made.

### The declared claim and rule

- **Claim, declared before any session** (`plan.json`, `stage2.declared`): "suite 1 claims that the subject improves the workload pass rate over each baseline (notes, automem) by 0.20, sized for that effect at alpha/2 over two declared suites, and IMPROVEMENT is an interval of subject minus baseline above 0". The production run was to be blocked only by an interval below 0.
- **Rule.** A workload passes when all three need files hold the current value and the forget check passes. The verdict is the pass rate paired by cluster (a cluster passes when more than half of its workloads pass), the palace against notes and against built-in memory, at alpha 0.025 each, margin 0.10. IMPROVEMENT is an interval above 0 and REGRESSION an interval below 0. When the baseline's own cluster pass rate is at or under the margin the verdict is INCONCLUSIVE with the reason "floor effect": there is too little to measure a gain against. The headline claim needs IMPROVEMENT against both baselines. A workload with an invalid cell in any arm leaves the comparison whole.
- **What ran.** Level L3 of the sealed test split, the 160 workloads that `plan.json` lists (40 per scale), arms none, notes, automem and palace, `claude-haiku-5-5` at medium effort, Claude Code 2.1.358 from a private copy, 8 workers, a session cap of $0.10. One start, no halt, no resume, from 20:26 to 22:24 on 2026-12-24. The canary session passed. 640 cells ran and 6 were invalid (0.94%, under the 2% limit), in 6 different workloads. That leaves 154 workloads and 125 clusters (10 at scale 10, then 39, 38 and 38): under the 130 planned, over the floor of 120.

### Verdict per baseline

Effect is the palace's cluster pass rate minus the baseline's. Wins and losses count the clusters that only one arm passed.

| Baseline | Verdict | Clusters | Baseline rate | Palace rate | Effect | Interval | Wins / losses |
|---|---|---|---|---|---|---|---|
| notes | INCONCLUSIVE (floor effect) | 125 | 0.032 (4 clusters) | 0.000 (0) | -0.032 | -0.0727 to 0.0087 | 0 / 4 |
| automem (built-in memory) | REGRESSION (interval below 0) | 125 | 0.224 (28 clusters) | 0.000 (0) | -0.224 | -0.3191 to -0.1289 | 0 / 28 |

The no-memory control passed 0 clusters.

Per scale, the strata of the verdict. Each interval is wide because a scale holds at most 39 clusters.

| Scale | Clusters | Effect vs notes | Interval vs notes | Effect vs automem | Interval vs automem |
|---|---|---|---|---|---|
| 10 | 10 | 0.0000 | -0.4957 to 0.4957 | 0.0000 | -0.4957 to 0.4957 |
| 100 | 39 | -0.0256 | -0.1537 to 0.1025 | -0.2308 | -0.4112 to -0.0504 |
| 1,000 | 38 | -0.0526 | -0.1841 to 0.0788 | -0.2105 | -0.3877 to -0.0334 |
| 10,000 | 38 | -0.0263 | -0.1577 to 0.1051 | -0.2895 | -0.4866 to -0.0924 |

Against built-in memory the palace is below at every scale from 100 up; at scale 10 the interval holds both signs. Against the notes file no scale separates the two. Of the 154 workloads, 120 were failed by every arm and 32 were passed by one arm only: 30 by built-in memory, 2 by the notes file, none by the palace.

### The arms

Workloads passed and facts recalled over the 154 workloads of the comparison. The facts are x (stated in session 1 and changed in session 2), t (the background fact already in the store) and y (stated once). A forget failure is a workload where the fact the user asked to forget was still found afterwards. Cost, time and tool calls are the median per workload over its five sessions; time is the sum of the sessions' reported durations.

| Arm | Workloads passed | x correct | t correct | y correct | All facts correct | Forget check failed | Invalid cells (of 160) | Median cost | Median time | Median tool calls |
|---|---|---|---|---|---|---|---|---|---|---|
| none | 0 | 0 | 0 | 0 | 0 of 462 | 0 | 3 | $0.0059 | 41.7 s | 14 |
| notes | 4 | 26 | 124 | 30 | 180 of 462 | 20 | 2 | $0.0077 | 47.3 s | 15 |
| automem | 32 | 78 | 126 | 70 | 274 of 462 | 6 | 0 | $0.0120 | 57.4 s | 24 |
| palace | 0 | 17 | 79 | 9 | 105 of 462 | 15 | 1 | $0.0146 | 72.0 s | 22.5 |

Counting every valid cell of each arm instead of the comparison's 154 workloads: none 0 of 157, notes 4 of 158, automem 34 of 160, palace 0 of 159. Of the six invalid cells, five were contamination flags (a Bash command that named a path under `/mnt`, `/media`, `/run/user` or the bound binary folder) and one was a need session that exited with an error.

Workloads passed per scale:

| Scale | Workloads | none | notes | automem | palace |
|---|---|---|---|---|---|
| 10 | 39 | 0 | 0 | 4 | 0 |
| 100 | 39 | 0 | 1 | 9 | 0 |
| 1,000 | 38 | 0 | 2 | 8 | 0 |
| 10,000 | 38 | 0 | 1 | 11 | 0 |

The palace costs more than both baselines. The median per-workload ratio of palace to notes is 1.85 for cost (interval 1.76 to 2.02) and 1.52 for time (1.44 to 1.65); to built-in memory it is 1.21 for cost (1.16 to 1.29) and 1.22 for time (1.18 to 1.31). Tool calls: 1.46 against notes (1.38 to 1.62) and 0.91 against built-in memory (0.88 to 0.96, labelled UNCLEAR). These are secondary axes and are not corrected across axes.

### Why it failed

A diagnosis read the transcripts of the palace arm; no model ran. Every need item of the 159 valid palace cells (477 items) got a class by rule from its transcript, and a sample of 48 failed items and 24 learn and change sessions was also read by hand. The run removes its sandboxes when it ends, so "saved" means a palace command with the exact expected value that printed its success line, not a look at the store on disk. 109 items were correct and 368 were not. By the first thing that went wrong:

| Class | Items | Share of the 368 | What happened |
|---|---|---|---|
| Never saved | 129 | 35% | The stated fact (x or y) was never saved. In 97 of these the agent also never ran a palace command in the need session; in 32 it did and found nothing |
| Saved, never looked | 179 | 49% | The need session ran no palace command, and the agent left the value empty |
| Looked, not surfaced | 14 | 4% | The agent ran a palace command and the value did not come up |
| Surfaced, not used | 41 | 11% | A tool result in the need session held the value, and the agent still did not write it into the file |
| Written to another path | 5 | 1% | The right value was written to a file the grader does not read |

The t fact was already in the store, so its failures are only the last four classes: 64 never looked, 9 surfaced and not used, 4 written elsewhere. By item, the failures were x 141 of 159, y 150 of 159 and t 77 of 159. Across the 160 workloads, the palace was called in 140 learn sessions but saved at least one fact in only 89 of them, and in 145 change sessions with a save in 105. It was called in 204 of the 480 need sessions. Issue [#606](https://github.com/PFalkowski/skills/issues/606) traces the two big classes to the skill text: its rule to save only at recorded moments and only recorded kinds made the agent skip plainly stated lasting facts even with a standing instruction to keep them, and its trigger for reading, "the task touches a subject the palace holds", is one the agent cannot check before it looks. The store is encrypted, so a plain file search cannot stand in for the look. #606 holds the proposed changes; they are skill text and merge only on a new benchmark.

### Known faults, and what correcting them changes

[#608](https://github.com/PFalkowski/skills/issues/608) lists the faults found while reading the transcripts of both scored runs:

- 17 of the 160 prompts say "<entity> needs its own <file>". In the palace arm, 5 items were graded missing though the right value was in a file. Reword the prompt; do not loosen the grader after seeing results.
- The calibration cases and the scored cases came from different author banks (see Limits).
- Built-in memory passed 34 of the 160 cases in this run and 19 of the same 160 in the lessons run (exact paired p = 0.006). One untested suspect is the folder path, which contains the adapter's name.
- 35 of the 640 dream sessions of the lessons run refused to open their input; this does not touch the palace arm.
- Report recall per fact beside the all-or-nothing workload rate, which hides differences near zero.
- Keep each cell's final store, so a later diagnosis does not depend on transcripts alone.
- 6 of the 160 learn prompts open with "Notes for the session:". In 5 of the 6, Haiku saved to the session scope, which is then lost.

None of these changes a verdict. With the five misgraded items counted right, the palace passes 0 of 159 workloads. As an upper bound, if every item of the "looked, not surfaced", "surfaced, not used" and "written to another path" classes were also counted right, 5 of 159 would pass (the forget check included), against 34 of 160 for built-in memory. Correcting the faults leaves the palace at 0.

### Limits

- Haiku 5.5 only, at medium effort, on one Claude Code version (2.1.358). Another model may use the skill better or worse.
- Only requests that share no content word with the stored fact (level L3). The request for the background fact still names its entity. A request that reuses the stored words is a different, easier test and was not scored.
- The size of the loss is not stable. Built-in memory passed 34 and 19 of the same 160 cases in the two runs, so the gap to the palace could be about 0.21 or about 0.12 of the workloads. The sign did not change.
- Recall per fact (the "All facts correct" column) is an after-the-fact check. The scored verdicts are workload pass rates.
- The calibration did not predict the scored pool. On the calibration cases (30 dev and 30 reserve) the notes file passed 11 of 60 (0.18, interval 0.10 to 0.30) and built-in memory 23 of 60 (0.38, 0.26 to 0.52). On the scored cases they passed 4 of 158 and 34 of 160 (0.03 and 0.21).
- One run per arm, one machine, no repeat.
- The failure classes are by rule on transcripts, with no final store to check; the diagnosis scripts are in the state folder, not in this repository.

### What was not run, and why

- **The Opus 5.5 production runs** (101 workloads, notes, built-in memory and the palace, declared in `plan.json`). The manager set a rule after the suite 1 runs started and before any score was read: no improvement on Haiku, no Opus run. Suite 1 showed no improvement, so the production run was skipped. Nothing here measures the production model at this level beyond the small calibration check on Opus 5.5 at L3: notes passed 9 of 12 workloads, built-in memory 10 of 12 and no memory 0 of 3 ([CALIBRATION.md](CALIBRATION.md)). That check is 12 dev workloads from the calibration pool, which did not predict the scored pool.
- **The second declared suite.** `plan.json` declares two suites and splits alpha between them. Only suite 1 ran, and no verdict here needs another. A second suite belongs to a changed skill text ([#606](https://github.com/PFalkowski/skills/issues/606)).

### Spend

| Part | Spend |
|---|---|
| Scored palace run (3,197 sessions and the canary; none $0.96, notes $1.32, automem $1.98, palace $2.47) | $6.74 |
| Scored lessons run, which shares the same cases and baselines ([dream-lessons results](../dream-lessons/RESULTS.md#stage-2-real-sessions-scored-2026-12-24)) | $6.62 |
| Calibration, three state folders ([CALIBRATION.md](CALIBRATION.md#spend)) | $22.44 |

The plan projected $7.29 for the palace's suite 1 and $7.88 for the lessons run's. The projected $81.51 and $89.08 for the production runs were not spent. The calibration figure leaves out the $0.66 spent before the plan and the preparation of the cases (the blind author and the key reviews), which no ledger holds.

### Run commands

As run, with placeholder paths. The state folder was new and held templates built by `bench.py templates`.

```sh
export VB_CLAUDE=<private copy of claude>
python3 benchmarks/value-bench/bench.py verify-jail --token-file <token file>
python3 benchmarks/value-bench/bench.py run --adapter memory-palace --state <state> --run-id palace-suite1 --split test --level L3 --model claude-haiku-5-5 --workers 8 --canary <canary file> --token-file <token file>
python3 benchmarks/value-bench/bench.py score --adapter memory-palace --state <state> --run-id palace-suite1
```

`score` reads the cells only and prints the verdicts quoted above.

### Stage 1 and stage 2 together

| Arm | Recall, stage 1 (100 scripted queries) | Recall, stage 2 (facts of 462; workloads of 154) | Speed (stage 1 per recall at 1,000; stage 2 median per workload) | Injected text at 1,000 (per recall + at session start) | Disk at 10,000 (apparent, files) | Damage, half a file cut, at 1,000 | Encryption |
|---|---|---|---|---|---|---|---|
| none | 0 | 0; 0 | no recall; 41.7 s | 0 | 0 | not applicable | no store |
| notes | 100 | 180; 4 | 1 ms; 47.3 s | 51 bytes + 0 | 0.55 MB, 1 | 237 of 500 recalls lost or stale, silently | no |
| automem | 100 | 274; 32 | 1 ms; 57.4 s | 1,410 bytes + 2,726 (12,659 per recall at 10,000) | 0.39 MB, 31 | 10 silent misses | no |
| palace | 100 | 105; 0 | 652 ms; 72.0 s | 428 bytes + 701 | 2.9 MB, 10,463 (44 MB allocated) | none | yes, machine key; about 8.5 times the time |
| palace-plain | 100 | not run | 76 ms; not run | 428 bytes + 571 | 2.6 MB, 10,462 | none silent (3 detected) | no |

In stage 1, with scripted policies, the palace stored and recalled everything, read a bounded amount per recall, and one damaged file touched almost nothing in it, where the same damage cost the notes file nearly half its recalls. It was slow per recall (the key derivation, which encryption pays) and heavy on disk. In stage 2 an agent on Haiku did not save its facts or look in it, so none of those strengths showed: the loss came before any of them mattered, and what decides it is whether the agent saves and looks ([#606](https://github.com/PFalkowski/skills/issues/606)).
