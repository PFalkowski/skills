# dream-lessons value benchmark: results

Stage 2, the real-session run of 2026-12-24, is [at the end](#stage-2-real-sessions-scored-2026-12-24): the lessons arm passed 0 of 158 workloads, lost to Claude Code's built-in memory, and was inconclusive against the notes file.

## Stage 1 in brief (2026-12-16, scripts only, no model)

Stage 1 drives each store with scripts at 10, 100, 1,000 and 10,000 memories; the full run took about 20 minutes. Stage 2, where a real agent has to find and use the store, ran on 2026-12-24 and is [at the end](#stage-2-real-sessions-scored-2026-12-24); this stage 1 does not say whether the lessons store helps an agent, and stage 2 found that on Haiku it did not.

- **Correctness.** At every scale, notes, automem, palace-plain and lessons recalled 100 of 100 queries with no stale answers, and every update and forget passed (5 of 5 at 10 memories, 20 of 20 above). The no-memory floor (`none`) recalled 0 of 100, as designed. Stage 1 shows no correctness difference among the four stores under scripted use.
- **Time per recall.** The lessons hook takes about 35 ms per prompt at every scale (34 to 36 ms median), against about 1 ms for a notes `grep` or an automem `cat`, and about 77 ms for palace-plain, which makes two calls. The cost is one node process start, and it did not grow from 10 to 10,000 memories. It is paid on every prompt, not only on fact queries: a scripted session of 10 prompts spends 0.32 to 0.34 s in the hook (median), about twice palace-plain's 0.15 s.
- **Bytes injected.** About 285 bytes per recall at every scale, and 0 calls, because the hook injects the match without a tool call. Notes inject about 50 bytes; automem grows with scale (157 bytes at 10, 1.4 KB at 1,000, 12.7 KB at 10,000, since it reads a whole topic file); palace-plain reads 414 to 615 bytes. Over a scripted session of 10 prompts the lessons arm injects a median 571 to 577 bytes at every scale; automem injects 1.0 KB at 10 memories and 28 KB at 10,000; palace-plain 1.3 to 1.8 KB; notes about 100 to 200 bytes.
- **Disk.** The lessons store is always 6 files: 3.9 KB apparent (24.6 KB allocated) at 10, 242 KB at 1,000 and 2.0 MB at 10,000. That is about 3.7 times the notes file (545 KB) at 10,000 and 0.77 times palace-plain's 2.6 MB apparent, which is spread over 10,462 files and 44 MB allocated. Seeding went through `add` in batches, so the seed time per memory (3.4 ms at 10, then under 0.5 ms) is not comparable with the one-call-per-memory writes of the other arms.
- **False-positive rate.** Of 132 prompts that ask for no fact, 6 injected a lesson at 10 and at 100 memories (4.5 %; at most 297 bytes), and none did at 1,000 and 10,000 (0.0 %). The run does not record which prompts fired or why the rate falls with scale; no cause was investigated. Facts named only in a file path are never injected, because the hook sees the prompt alone; a lookup on the path's terms found 100 %, 95 %, 90 % and 100 % of them (5, 20, 20 and 20 facts), and 3 of 20 unrelated paths (15 %) returned a lesson at 10 memories, 0 of 20 at every larger scale.
- **Starvation and caps.** No fact query was starved by the per-session cap, and no query lost its lesson to the hook's 64 candidates (0 of 5, 80, 100 and 100). A hook run reads a median 18, 32, 101 and 160 index entries at the four scales, 1.4 to 15 KB.
- **Damage, at 1,000 memories.** Cutting a file to half or deleting it was detected every time (all 500 recalls in the aggregate cells; 100 of 100 for every file of the live generation). A flipped byte was detected in 258 of 500 recalls, with no silent error in the aggregate cell, and the other 242 recalled correctly. File by file, a flipped byte in `keys.idx`, `post.bin`, `lessons.off` or `lessons.dat` gave no silent wrong answer in 400 recalls: 388 were correct and 12 were detected (2, 4, 4 and 2). `CURRENT` and `manifest.json` flips were detected every time. The same damage to a notes file lost or staled 237 of 500 recalls with no error (D2), and automem lost a few facts silently; the lessons store had no silent misses and no silent wrong answers. An earlier version of this cell reported 7 silent wrong answers; that was a grading error (the 20 updated records were graded against their value before the update), fixed and rerun. The per-file cells were rerun alone at 1,000 memories, so the other tables of this file are from the first run. The per-file table exists for the lessons arm only, so the other arms have no comparable count.
- **Update residue.** 0 replaced values were left in a file of the store at any scale.

### What was not measured

- Whether an agent finds, trusts and uses an injected lesson, and what it costs in tokens and money: that is [stage 2](#stage-2-real-sessions-scored-2026-12-24).
- The agent's own judgment about what is worth a lesson. Stage 2 ran the dream session, and its diagnosis counted whether the tested facts were stored and how many injected lessons were junk rules, but no stage grades the judgment as such.
- The encrypted palace: this stage 1 uses the plain palace as the reference, so the encrypted palace's cost is in the [memory-palace results](../memory-palace/RESULTS.md) only.
- Residue of a forgotten fact in the encrypted form, remote or shared stores, two writers at once, other models and efforts.
- The false-positive rate on prompts other than these 132, and why it falls with scale.
- Damage at scales other than 1,000.
- Run-to-run variation: one run per scale, medians over 100 interleaved queries. The machine was not idle (load average 3.8 at the start of the first scale); absolute times carry that.

## Stage 1: the stores driven by scripts, no model

Machine: AMD Ryzen 9 5950X 16-Core Processor, 32 CPUs, load 3.76 at the start; Python 3.14.10, node v26.14.0; dream folder tree `8f971bbe05cf` (the per-file damage cells were rerun on `e748f38892e0`).

### 10 memories

| Arm | Correct | Stale | Miss | Wrong | Recall ms (median) | Context bytes per recall | Est. tokens | Calls per recall | Startup bytes | Setup ms | Seed ms per memory | Disk bytes (apparent / allocated) | Files | Update correct | Forget passed | Residue |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| none | 0 | 0 | 100 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0 | 0 / 0 | 0 | - | - | - |
| notes | 100 | 0 | 0 | 0 | 1 | 55 | 14 | 1 | 0 | 0 | 0.0 | 548 / 4,096 | 1 | 5/5 | 5/5 | 0 |
| automem | 100 | 0 | 0 | 0 | 1 | 157 | 39 | 1 | 708 | 0 | 0.1 | 2,075 / 36,864 | 9 | 5/5 | 5/5 | 0 |
| palace-plain | 100 | 0 | 0 | 0 | 77 | 414 | 104 | 2 | 447 | 41 | 38.3 | 3,427 / 61,440 | 15 | 5/5 | 5/5 | 0 |
| lessons | 100 | 0 | 0 | 0 | 34 | 285 | 71 | 0 | 0 | 0 | 3.4 | 3,938 / 24,576 | 6 | 5/5 | 5/5 | 0 |

Per-query ratios, lessons over each baseline: median, 97.5 % interval, label (not corrected across axes):

| Baseline | Axis | n | Median ratio | Interval | Label |
|---|---|---|---|---|---|
| notes | seconds | 100 | 32.67 | 31.76 to 33.76 | HIGHER |
| notes | bytes | 100 | 5.29 | 5.21 to 5.63 | HIGHER |
| notes | calls | 100 | 0.00 | 0.00 to 0.00 | LOWER |
| automem | seconds | 100 | 37.46 | 36.32 to 38.55 | HIGHER |
| automem | bytes | 100 | 1.82 | 1.67 to 1.85 | HIGHER |
| automem | calls | 100 | 0.00 | 0.00 to 0.00 | LOWER |
| palace-plain | seconds | 100 | 0.44 | 0.42 to 0.45 | LOWER |
| palace-plain | bytes | 100 | 0.67 | 0.67 to 0.68 | LOWER |
| palace-plain | calls | 100 | 0.00 | 0.00 to 0.00 | LOWER |

Prompts that ask for no fact (132): 6 injected at least one lesson (false-positive rate 4.5 %), median 0 bytes per prompt, at most 297 bytes.

Scripted sessions (10 prompts each, 2 fact queries and 8 prompts that ask for no fact; context bytes include the startup load, time counts every lookup):

| Arm | Bytes median | Bytes p95 | Seconds median | Seconds p95 | Fact queries starved by the cap |
|---|---|---|---|---|---|
| notes | 203 | 220 | 0.002 | 0.002 | 0 |
| automem | 1,027 | 1,054 | 0.001 | 0.002 | 0 |
| palace-plain | 1,278 | 1,347 | 0.159 | 0.165 | 0 |
| lessons | 574 | 872 | 0.333 | 0.344 | 0 |
| none | 0 | 0 | 0.000 | 0.000 | 0 |

Path only (5 facts named only in a file path): the hook, which sees the prompt alone, injected 0; a lookup on the path's terms found 5 (100 %), with 3 of 20 unrelated paths (15 %) returning a lesson.

Capped misses: 0 of 5 fact queries had their lesson passing the show rule in a full scan and absent from the hook's candidates. Index reads per hook run: median 18, at most 22; index bytes: median 1385, at most 1567.

Update residue: 0 of 5 replaced values were still in a file of the store after the run.


### 100 memories

| Arm | Correct | Stale | Miss | Wrong | Recall ms (median) | Context bytes per recall | Est. tokens | Calls per recall | Startup bytes | Setup ms | Seed ms per memory | Disk bytes (apparent / allocated) | Files | Update correct | Forget passed | Residue |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| none | 0 | 0 | 100 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0 | 0 / 0 | 0 | - | - | - |
| notes | 100 | 0 | 0 | 0 | 1 | 51 | 13 | 1 | 0 | 0 | 0.0 | 5,398 / 8,192 | 1 | 20/20 | 20/20 | 0 |
| automem | 100 | 0 | 0 | 0 | 1 | 262 | 66 | 1 | 2,726 | 0 | 0.1 | 10,218 / 126,976 | 31 | 20/20 | 20/20 | 0 |
| palace-plain | 100 | 0 | 0 | 0 | 78 | 420 | 105 | 2 | 451 | 39 | 38.8 | 27,030 / 462,848 | 109 | 20/20 | 20/20 | 0 |
| lessons | 100 | 0 | 0 | 0 | 34 | 284 | 71 | 0 | 0 | 0 | 0.4 | 29,098 / 45,056 | 6 | 20/20 | 20/20 | 0 |

Per-query ratios, lessons over each baseline: median, 97.5 % interval, label (not corrected across axes):

| Baseline | Axis | n | Median ratio | Interval | Label |
|---|---|---|---|---|---|
| notes | seconds | 100 | 31.62 | 31.11 to 33.06 | HIGHER |
| notes | bytes | 100 | 5.72 | 5.45 to 5.82 | HIGHER |
| notes | calls | 100 | 0.00 | 0.00 to 0.00 | LOWER |
| automem | seconds | 100 | 36.27 | 35.02 to 37.75 | HIGHER |
| automem | bytes | 100 | 1.08 | 1.06 to 1.19 | UNCLEAR |
| automem | calls | 100 | 0.00 | 0.00 to 0.00 | LOWER |
| palace-plain | seconds | 100 | 0.44 | 0.43 to 0.44 | LOWER |
| palace-plain | bytes | 100 | 0.67 | 0.67 to 0.68 | LOWER |
| palace-plain | calls | 100 | 0.00 | 0.00 to 0.00 | LOWER |

Prompts that ask for no fact (132): 6 injected at least one lesson (false-positive rate 4.5 %), median 0 bytes per prompt, at most 292 bytes.

Scripted sessions (10 prompts each, 2 fact queries and 8 prompts that ask for no fact; context bytes include the startup load, time counts every lookup):

| Arm | Bytes median | Bytes p95 | Seconds median | Seconds p95 | Fact queries starved by the cap |
|---|---|---|---|---|---|
| notes | 104 | 213 | 0.002 | 0.002 | 0 |
| automem | 3,211 | 3,356 | 0.001 | 0.002 | 0 |
| palace-plain | 1,310 | 1,352 | 0.155 | 0.162 | 0 |
| lessons | 577 | 947 | 0.329 | 0.347 | 0 |
| none | 0 | 0 | 0.000 | 0.000 | 0 |

Path only (20 facts named only in a file path): the hook, which sees the prompt alone, injected 0; a lookup on the path's terms found 19 (95 %), with 0 of 20 unrelated paths (0 %) returning a lesson.

Capped misses: 0 of 80 fact queries had their lesson passing the show rule in a full scan and absent from the hook's candidates. Index reads per hook run: median 32, at most 44; index bytes: median 2339, at most 3228.

Update residue: 0 of 20 replaced values were still in a file of the store after the run.


### 1,000 memories

| Arm | Correct | Stale | Miss | Wrong | Recall ms (median) | Context bytes per recall | Est. tokens | Calls per recall | Startup bytes | Setup ms | Seed ms per memory | Disk bytes (apparent / allocated) | Files | Update correct | Forget passed | Residue |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| none | 0 | 0 | 100 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0 | 0 / 0 | 0 | - | - | - |
| notes | 100 | 0 | 0 | 0 | 1 | 51 | 13 | 1 | 0 | 0 | 0.0 | 54,630 / 57,344 | 1 | 20/20 | 20/20 | 0 |
| automem | 100 | 0 | 0 | 0 | 1 | 1,410 | 352 | 1 | 2,726 | 0 | 0.0 | 45,045 / 126,976 | 31 | 20/20 | 20/20 | 0 |
| palace-plain | 100 | 0 | 0 | 0 | 76 | 428 | 107 | 2 | 455 | 40 | 40.1 | 263,342 / 4,407,296 | 1,050 | 20/20 | 20/20 | 0 |
| lessons | 100 | 0 | 0 | 0 | 35 | 286 | 71 | 0 | 0 | 0 | 0.1 | 242,178 / 258,048 | 6 | 20/20 | 20/20 | 0 |

Per-query ratios, lessons over each baseline: median, 97.5 % interval, label (not corrected across axes):

| Baseline | Axis | n | Median ratio | Interval | Label |
|---|---|---|---|---|---|
| notes | seconds | 100 | 32.24 | 31.33 to 33.15 | HIGHER |
| notes | bytes | 100 | 5.63 | 5.45 to 5.82 | HIGHER |
| notes | calls | 100 | 0.00 | 0.00 to 0.00 | LOWER |
| automem | seconds | 100 | 38.36 | 36.87 to 39.20 | HIGHER |
| automem | bytes | 100 | 0.20 | 0.20 to 0.21 | LOWER |
| automem | calls | 100 | 0.00 | 0.00 to 0.00 | LOWER |
| palace-plain | seconds | 100 | 0.46 | 0.45 to 0.47 | LOWER |
| palace-plain | bytes | 100 | 0.67 | 0.66 to 0.68 | LOWER |
| palace-plain | calls | 100 | 0.00 | 0.00 to 0.00 | LOWER |

Damage, 10 seeded files per kind and 50 recalls each (D1 one byte flipped, D2 a file cut to half, D3 a file deleted):

| Arm | Kind | Correct | Detected | Silent miss | Silent wrong |
|---|---|---|---|---|---|
| notes | D1 | 500 | 0 | 0 | 0 |
| notes | D2 | 263 | 0 | 204 | 33 |
| notes | D3 | 0 | 500 | 0 | 0 |
| automem | D1 | 500 | 0 | 0 | 0 |
| automem | D2 | 490 | 0 | 10 | 0 |
| automem | D3 | 485 | 15 | 0 | 0 |
| palace-plain | D1 | 500 | 0 | 0 | 0 |
| palace-plain | D2 | 500 | 0 | 0 | 0 |
| palace-plain | D3 | 500 | 0 | 0 | 0 |
| lessons | D1 | 242 | 258 | 0 | 0 |
| lessons | D2 | 0 | 500 | 0 | 0 |
| lessons | D3 | 0 | 500 | 0 | 0 |

Prompts that ask for no fact (132): 0 injected at least one lesson (false-positive rate 0.0 %), median 0 bytes per prompt, at most 0 bytes.

Scripted sessions (10 prompts each, 2 fact queries and 8 prompts that ask for no fact; context bytes include the startup load, time counts every lookup):

| Arm | Bytes median | Bytes p95 | Seconds median | Seconds p95 | Fact queries starved by the cap |
|---|---|---|---|---|---|
| notes | 102 | 156 | 0.002 | 0.002 | 0 |
| automem | 5,486 | 6,141 | 0.002 | 0.002 | 0 |
| palace-plain | 1,314 | 1,496 | 0.145 | 0.152 | 0 |
| lessons | 571 | 578 | 0.317 | 0.333 | 0 |
| none | 0 | 0 | 0.000 | 0.000 | 0 |

Path only (20 facts named only in a file path): the hook, which sees the prompt alone, injected 0; a lookup on the path's terms found 18 (90 %), with 0 of 20 unrelated paths (0 %) returning a lesson.

Capped misses: 0 of 100 fact queries had their lesson passing the show rule in a full scan and absent from the hook's candidates. Index reads per hook run: median 101, at most 167; index bytes: median 9270, at most 16306.

Update residue: 0 of 20 replaced values were still in a file of the store after the run.

Damage per file (lessons arm; D1 one byte flipped, D2 cut to half, D3 deleted):

| File and kind | Correct | Detected | Silent miss | Silent wrong |
|---|---|---|---|---|
| CURRENT D1 | 0 | 100 | 0 | 0 |
| CURRENT D2 | 0 | 100 | 0 | 0 |
| CURRENT D3 | 0 | 100 | 0 | 0 |
| manifest.json D1 | 0 | 100 | 0 | 0 |
| manifest.json D2 | 0 | 100 | 0 | 0 |
| manifest.json D3 | 0 | 100 | 0 | 0 |
| keys.idx D1 | 98 | 2 | 0 | 0 |
| keys.idx D2 | 0 | 100 | 0 | 0 |
| keys.idx D3 | 0 | 100 | 0 | 0 |
| post.bin D1 | 96 | 4 | 0 | 0 |
| post.bin D2 | 0 | 100 | 0 | 0 |
| post.bin D3 | 0 | 100 | 0 | 0 |
| lessons.off D1 | 96 | 4 | 0 | 0 |
| lessons.off D2 | 0 | 100 | 0 | 0 |
| lessons.off D3 | 0 | 100 | 0 | 0 |
| lessons.dat D1 | 98 | 2 | 0 | 0 |
| lessons.dat D2 | 0 | 100 | 0 | 0 |
| lessons.dat D3 | 0 | 100 | 0 | 0 |

### 10,000 memories

| Arm | Correct | Stale | Miss | Wrong | Recall ms (median) | Context bytes per recall | Est. tokens | Calls per recall | Startup bytes | Setup ms | Seed ms per memory | Disk bytes (apparent / allocated) | Files | Update correct | Forget passed | Residue |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| none | 0 | 0 | 100 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.0 | 0 / 0 | 0 | - | - | - |
| notes | 100 | 0 | 0 | 0 | 1 | 50 | 12 | 1 | 0 | 0 | 0.0 | 545,425 / 548,864 | 1 | 20/20 | 20/20 | 0 |
| automem | 100 | 0 | 0 | 0 | 1 | 12,659 | 3,165 | 1 | 2,726 | 0 | 0.1 | 392,293 / 454,656 | 31 | 20/20 | 20/20 | 0 |
| palace-plain | 100 | 0 | 0 | 0 | 77 | 615 | 154 | 2 | 459 | 38 | 37.8 | 2,626,304 / 43,958,272 | 10,462 | 20/20 | 20/20 | 0 |
| lessons | 100 | 0 | 0 | 0 | 36 | 285 | 71 | 0 | 0 | 0 | 0.0 | 2,034,313 / 2,052,096 | 6 | 20/20 | 20/20 | 0 |

Per-query ratios, lessons over each baseline: median, 97.5 % interval, label (not corrected across axes):

| Baseline | Axis | n | Median ratio | Interval | Label |
|---|---|---|---|---|---|
| notes | seconds | 100 | 25.25 | 24.44 to 25.86 | HIGHER |
| notes | bytes | 100 | 5.77 | 5.72 to 5.92 | HIGHER |
| notes | calls | 100 | 0.00 | 0.00 to 0.00 | LOWER |
| automem | seconds | 100 | 37.14 | 35.75 to 38.17 | HIGHER |
| automem | bytes | 100 | 0.02 | 0.02 to 0.02 | LOWER |
| automem | calls | 100 | 0.00 | 0.00 to 0.00 | LOWER |
| palace-plain | seconds | 100 | 0.46 | 0.46 to 0.47 | LOWER |
| palace-plain | bytes | 100 | 0.47 | 0.44 to 0.48 | LOWER |
| palace-plain | calls | 100 | 0.00 | 0.00 to 0.00 | LOWER |

Prompts that ask for no fact (132): 0 injected at least one lesson (false-positive rate 0.0 %), median 0 bytes per prompt, at most 0 bytes.

Scripted sessions (10 prompts each, 2 fact queries and 8 prompts that ask for no fact; context bytes include the startup load, time counts every lookup):

| Arm | Bytes median | Bytes p95 | Seconds median | Seconds p95 | Fact queries starved by the cap |
|---|---|---|---|---|---|
| notes | 100 | 148 | 0.003 | 0.003 | 0 |
| automem | 28,139 | 31,501 | 0.002 | 0.002 | 0 |
| palace-plain | 1,820 | 2,554 | 0.154 | 0.158 | 0 |
| lessons | 572 | 661 | 0.338 | 0.353 | 0 |
| none | 0 | 0 | 0.000 | 0.000 | 0 |

Path only (20 facts named only in a file path): the hook, which sees the prompt alone, injected 0; a lookup on the path's terms found 20 (100 %), with 0 of 20 unrelated paths (0 %) returning a lesson.

Capped misses: 0 of 100 fact queries had their lesson passing the show rule in a full scan and absent from the hook's candidates. Index reads per hook run: median 160, at most 172; index bytes: median 15477, at most 16938.

Update residue: 0 of 20 replaced values were still in a file of the store after the run.

## Stage 2: real sessions (scored 2026-12-24)

Stage 2 ran once, as suite 1. The lessons arm passed 0 of 158 workloads. It lost to Claude Code's built-in memory. Against the notes file the verdict is inconclusive, because the notes file itself passed almost nothing. The claim that the lessons store beats trivial memory is not made.

### The declared claim and rule

- **Claim, declared before any session** (`plan.json`, `stage2.declared`): "suite 1 claims that the subject improves the workload pass rate over each baseline (notes, automem) by 0.20, sized for that effect at alpha/2 over two declared suites, and IMPROVEMENT is an interval of subject minus baseline above 0". The production run was to be blocked only by an interval below 0.
- **Rule.** A workload passes when all three need files hold the current value and the forget check passes. The verdict is the pass rate paired by cluster (a cluster passes when more than half of its workloads pass), the lessons arm against notes and against built-in memory, at alpha 0.025 each, margin 0.10. IMPROVEMENT is an interval above 0 and REGRESSION an interval below 0. When the baseline's own cluster pass rate is at or under the margin the verdict is INCONCLUSIVE with the reason "floor effect": there is too little to measure a gain against. The headline claim needs IMPROVEMENT against both baselines. A workload with an invalid cell in any arm leaves the comparison whole.
- **What ran.** Level L3 of the sealed test split, the same 160 workloads as the palace's run, arms none, notes, automem and lessons, `claude-haiku-5-5` at medium effort, Claude Code 2.1.358 from a private copy, 8 workers, a session cap of $0.10. A lessons workload is 5 sessions and 4 dream sessions between them, and the dream sessions' cost, time and tool calls count in the arm. One start, no halt, no resume, from 20:26 to 22:48 on 2026-12-24. The canary session passed. 640 cells ran and 4 were invalid (0.63%, under the 2% limit), in 2 workloads. That leaves 158 workloads and 128 clusters (10 at scale 10, then 39, 39 and 40): under the 130 planned, over the floor of 120.

### Verdict per baseline

Effect is the lessons arm's cluster pass rate minus the baseline's. Wins and losses count the clusters that only one arm passed.

| Baseline | Verdict | Clusters | Baseline rate | Lessons rate | Effect | Interval | Wins / losses |
|---|---|---|---|---|---|---|---|
| notes | INCONCLUSIVE (floor effect) | 128 | 0.023 (3 clusters) | 0.000 (0) | -0.023 | -0.0629 to 0.0160 | 0 / 3 |
| automem (built-in memory) | REGRESSION (interval below 0) | 128 | 0.125 (16 clusters) | 0.000 (0) | -0.125 | -0.1999 to -0.0501 | 0 / 16 |

The no-memory control passed 0 clusters.

Per scale, the strata of the verdict. Each interval is wide because a scale holds at most 40 clusters.

| Scale | Clusters | Effect vs notes | Interval vs notes | Effect vs automem | Interval vs automem |
|---|---|---|---|---|---|
| 10 | 10 | 0.0000 | -0.4957 to 0.4957 | 0.0000 | -0.4957 to 0.4957 |
| 100 | 39 | -0.0256 | -0.1537 to 0.1025 | -0.1795 | -0.3438 to 0.0000 |
| 1,000 | 39 | -0.0256 | -0.1537 to 0.1025 | -0.1026 | -0.2325 to 0.0273 |
| 10,000 | 40 | -0.0250 | -0.1499 to 0.0999 | -0.1250 | -0.2646 to 0.0146 |

The loss to built-in memory shows only in the pooled interval. At no single scale does the interval lie wholly below 0 (at scale 100 its upper end is 0). Against the notes file no scale separates the two. Of the 158 workloads, 138 were failed by every arm and 19 were passed by one arm only: 17 by built-in memory, 2 by the notes file, none by the lessons arm.

### The arms

Workloads passed and facts recalled over the 158 workloads of the comparison. The facts are x (stated in session 1 and changed in session 2), t (the background fact already in the store) and y (stated once). A forget failure is a workload where the fact the user asked to forget was still found afterwards. Cost, time and tool calls are the median per workload over its five sessions, plus the four dream sessions for the lessons arm; time is the sum of the sessions' reported durations.

| Arm | Workloads passed | x correct | t correct | y correct | All facts correct | Forget check failed | Invalid cells (of 160) | Median cost | Median time | Median tool calls |
|---|---|---|---|---|---|---|---|---|---|---|
| none | 0 | 0 | 0 | 0 | 0 of 474 | 0 | 1 | $0.0051 | 37.9 s | 13 |
| notes | 3 | 22 | 127 | 20 | 169 of 474 | 17 | 2 | $0.0074 | 45.2 s | 15 |
| automem | 18 | 70 | 127 | 62 | 259 of 474 | 9 | 0 | $0.0117 | 56.1 s | 24 |
| lessons | 0 | 6 | 93 | 7 | 106 of 474 | 25 | 1 | $0.0157 | 93.3 s | 30 |

Counting every valid cell of each arm instead of the comparison's 158 workloads: none 0 of 159, notes 3 of 158, automem 19 of 160, lessons 0 of 159. Of the four invalid cells, one was a contamination flag (a Bash command that named a path under `/mnt` or `/media`, in a notes cell), and three, one in each of the none, notes and lessons arms of one workload, were need sessions that exited with an error.

Workloads passed per scale:

| Scale | Workloads | none | notes | automem | lessons |
|---|---|---|---|---|---|
| 10 | 40 | 0 | 0 | 2 | 0 |
| 100 | 39 | 0 | 1 | 7 | 0 |
| 1,000 | 39 | 0 | 1 | 4 | 0 |
| 10,000 | 40 | 0 | 1 | 5 | 0 |

The lessons arm costs more than both baselines, mostly because of its dream sessions. The median per-workload ratio of lessons to notes is 2.18 for cost (interval 2.01 to 2.29), 2.09 for time (2.00 to 2.14) and 2.08 for tool calls (2.00 to 2.14); to built-in memory it is 1.34 for cost (1.26 to 1.42), 1.65 for time (1.62 to 1.73) and 1.25 for tool calls (1.22 to 1.31). These are secondary axes and are not corrected across axes.

### Why it failed

A diagnosis read the transcripts of the lessons arm; no model ran. Because the run removes its stores, the diagnosis rebuilt each store by replaying the dream sessions' recorded store commands on a copy of the seeded template, and read what the hook would inject for each need prompt. Every need item of the 160 workloads (480) got a class by rule, and a sample of 48 failed items and 24 learn and change sessions was also read by hand. 107 items were correct and 373 were not (3 wrong, 370 left empty).

- **Saving mostly worked.** The dream pass stored the new value of x in 152 of 160 workloads and of y in 149 of 160, both in 141. In 35 of the 640 dream sessions the agent ran no store command at all; the diagnosis found that they refused to open their input. That left 16 items unstored.
- **Retrieval did not.** Of the 480 need sessions the hook injected something in 130 (x 1 of 160, t 55, y 74) and the wanted value in none. The requests share no content word with the stored fact, and the hook shows a lesson only when the prompt matches two of its keywords. 97 of the 130 injections included a rule the dream pass had saved from the task prompts ("write real values exactly, no placeholders, leave a value empty if unknown"), 87 of them nothing else.
- **The agent rarely looked.** By the first thing that went wrong:

| Class | Items | Share of the 373 | What happened |
|---|---|---|---|
| Never looked | 230 | 62% | The need session ran no command that read the store, and left the value empty |
| Searched, no hit | 88 | 24% | The agent searched the store or ran `find`, and nothing matched |
| Surfaced, rejected | 32 | 9% | A tool result held the value (or, for a changed fact, the old one) and the agent still did not write it |
| Dream refused its input | 16 | 4% | The fact was never stored, because the dream session before it ran no store command |
| Written to another path | 5 | 1% | The right value was written to a file the grader does not read |
| Not saved, other | 1 | under 1% | The dream session ran and did not store the fact |
| Invalid cell | 1 | under 1% | The cell of the invalid workload |

By item, the failures were x 154 of 160, y 153 of 160 and t 66 of 160. Issue [#607](https://github.com/PFalkowski/skills/issues/607) traces this to the hook (it needs two matching keywords, the agent is never told the store exists, and the junk rule fills the injections) and holds the proposed changes. They are skill text and merge only on a new benchmark.

### Known faults, and what correcting them changes

[#608](https://github.com/PFalkowski/skills/issues/608) lists the faults found while reading the transcripts of both scored runs:

- 17 of the 160 prompts say "<entity> needs its own <file>". In the lessons arm, 5 items were graded missing though the right value was in a file. Reword the prompt; do not loosen the grader after seeing results.
- The calibration cases and the scored cases came from different author banks (see Limits).
- Built-in memory passed 19 of the 160 cases in this run and 34 of the same 160 in the palace's run (exact paired p = 0.006). One untested suspect is the folder path, which contains the adapter's name.
- 35 of the 640 dream sessions refused to open their input. Say in the prompt to read it, and make such a session invalid.
- Report recall per fact beside the all-or-nothing workload rate, which hides differences near zero.
- Keep each cell's final store, so a later diagnosis does not depend on transcripts alone.
- 6 of the 160 learn prompts open with "Notes for the session:".

None of these changes a verdict. With the five misgraded items counted right, the lessons arm passes 0 of 159 workloads. As an upper bound, if every item of the "searched, no hit", "surfaced, rejected", "dream refused its input" and "written to another path" classes were also counted right, 13 of 159 would pass (the forget check included), against 19 of 160 for built-in memory. Correcting the faults leaves the lessons arm at 0.

### Limits

- Haiku 5.5 only, at medium effort, on one Claude Code version (2.1.358). Another model may use the store better or worse.
- Only requests that share no content word with the stored fact (level L3). The request for the background fact still names its entity. The hook shows a lesson only when the prompt matches two of its keywords, so this removes the hook's trigger by design. A request that reuses the stored words is a different, easier test and was not scored.
- The size of the loss is not stable. Built-in memory passed 19 and 34 of the same 160 cases in the two runs, so the gap to the lessons arm could be about 0.12 or about 0.21 of the workloads. The sign did not change.
- Recall per fact (the "All facts correct" column) is an after-the-fact check. The scored verdicts are workload pass rates.
- The calibration did not predict the scored pool. On the calibration cases (30 dev and 30 reserve) the notes file passed 11 of 60 (0.18, interval 0.10 to 0.30) and built-in memory 23 of 60 (0.38, 0.26 to 0.52). On the scored cases they passed 3 of 158 and 19 of 160 (0.02 and 0.12).
- One run per arm, one machine, no repeat.
- The failure classes are by rule on transcripts and a rebuilt store, with no final store to check; the diagnosis scripts are in the state folder, not in this repository.

### What was not run, and why

- **The Opus 5.5 production runs** (101 workloads, notes, built-in memory and the lessons arm, declared in `plan.json`). The manager set a rule after the suite 1 runs started and before any score was read: no improvement on Haiku, no Opus run. Suite 1 showed no improvement, so the production run was skipped. Nothing here measures the production model at this level beyond the small calibration check on Opus 5.5 at L3: notes passed 9 of 12 workloads, built-in memory 10 of 12 and no memory 0 of 3 ([CALIBRATION.md](../memory-palace/CALIBRATION.md)). That check is 12 dev workloads from the calibration pool, which did not predict the scored pool.
- **The second declared suite.** `plan.json` declares two suites and splits alpha between them. Only suite 1 ran, and no verdict here needs another. A second suite belongs to a changed skill text ([#607](https://github.com/PFalkowski/skills/issues/607)).

### Spend

| Part | Spend |
|---|---|
| Scored lessons run (3,847 sessions, 9 of them retries, and the canary; none $0.84, notes $1.26, automem $1.94, lessons with its dream sessions $2.58) | $6.62 |
| Scored palace run, which shares the same cases and baselines ([memory-palace results](../memory-palace/RESULTS.md#stage-2-real-sessions-scored-2026-12-24)) | $6.74 |
| Calibration, three state folders ([CALIBRATION.md](../memory-palace/CALIBRATION.md#spend)) | $22.44 |

The plan projected $7.88 for this run's suite 1 and $7.29 for the palace's. The projected $89.08 and $81.51 for the production runs were not spent. The calibration figure leaves out the $0.66 spent before the plan and the preparation of the cases (the blind author and the key reviews), which no ledger holds.

### Run commands

As run, with placeholder paths. The state folder was new; the notes and built-in memory templates are the palace experiment's.

```sh
export VB_CLAUDE=<private copy of claude>
python3 benchmarks/value-bench/bench.py templates --adapter dream-lessons --state <state>
python3 benchmarks/value-bench/bench.py verify-jail --token-file <token file>
python3 benchmarks/value-bench/bench.py run --adapter dream-lessons --state <state> --run-id lessons-suite1 --split test --level L3 --model claude-haiku-5-5 --workers 8 --canary <canary file> --token-file <token file>
python3 benchmarks/value-bench/bench.py score --adapter dream-lessons --state <state> --run-id lessons-suite1
```

`score` reads the cells only and prints the verdicts quoted above.
