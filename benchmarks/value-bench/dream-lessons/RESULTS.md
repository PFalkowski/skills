# dream-lessons value benchmark: results

## Stage 1 in brief (2026-12-16, scripts only, no model)

Stage 1 drives each store with scripts at 10, 100, 1,000 and 10,000 memories; the full run took about 20 minutes. Stage 2, where a real agent has to find and use the store, has not run, so none of this says whether the lessons store helps an agent.

- **Correctness.** At every scale, notes, automem, palace-plain and lessons recalled 100 of 100 queries with no stale answers, and every update and forget passed (5 of 5 at 10 memories, 20 of 20 above). The no-memory floor (`none`) recalled 0 of 100, as designed. Stage 1 shows no correctness difference among the four stores under scripted use.
- **Time per recall.** The lessons hook takes about 35 ms per prompt at every scale (34 to 36 ms median), against about 1 ms for a notes `grep` or an automem `cat`, and about 77 ms for palace-plain, which makes two calls. The cost is one node process start, and it did not grow from 10 to 10,000 memories. It is paid on every prompt, not only on fact queries: a scripted session of 10 prompts spends 0.32 to 0.34 s in the hook (median), about twice palace-plain's 0.15 s.
- **Bytes injected.** About 285 bytes per recall at every scale, and 0 calls, because the hook injects the match without a tool call. Notes inject about 50 bytes; automem grows with scale (157 bytes at 10, 1.4 KB at 1,000, 12.7 KB at 10,000, since it reads a whole topic file); palace-plain reads 414 to 615 bytes. Over a scripted session of 10 prompts the lessons arm injects a median 571 to 577 bytes at every scale; automem injects 1.0 KB at 10 memories and 28 KB at 10,000; palace-plain 1.3 to 1.8 KB; notes about 100 to 200 bytes.
- **Disk.** The lessons store is always 6 files: 3.9 KB apparent (24.6 KB allocated) at 10, 242 KB at 1,000 and 2.0 MB at 10,000. That is about 3.7 times the notes file (545 KB) at 10,000 and 0.77 times palace-plain's 2.6 MB apparent, which is spread over 10,462 files and 44 MB allocated. Seeding went through `add` in batches, so the seed time per memory (3.4 ms at 10, then under 0.5 ms) is not comparable with the one-call-per-memory writes of the other arms.
- **False-positive rate.** Of 132 prompts that ask for no fact, 6 injected a lesson at 10 and at 100 memories (4.5 %; at most 297 bytes), and none did at 1,000 and 10,000 (0.0 %). The run does not record which prompts fired or why the rate falls with scale; no cause was investigated. Facts named only in a file path are never injected, because the hook sees the prompt alone; a lookup on the path's terms found 100 %, 95 %, 90 % and 100 % of them (5, 20, 20 and 20 facts), and 3 of 20 unrelated paths (15 %) returned a lesson at 10 memories, 0 of 20 at every larger scale.
- **Starvation and caps.** No fact query was starved by the per-session cap, and no query lost its lesson to the hook's 64 candidates (0 of 5, 80, 100 and 100). A hook run reads a median 18, 32, 101 and 160 index entries at the four scales, 1.4 to 15 KB.
- **Damage, at 1,000 memories.** Cutting a file to half or deleting it was detected every time (all 500 recalls in the aggregate cells; 100 of 100 for every file of the live generation). A flipped byte was detected in 258 of 500 recalls, with no silent error in the aggregate cell, and the other 242 recalled correctly. File by file, a flipped byte in `keys.idx`, `post.bin`, `lessons.off` or `lessons.dat` gave no silent wrong answer in 400 recalls: 388 were correct and 12 were detected (2, 4, 4 and 2). `CURRENT` and `manifest.json` flips were detected every time. The same damage to a notes file lost or staled 237 of 500 recalls with no error (D2), and automem lost a few facts silently; the lessons store had no silent misses and no silent wrong answers. An earlier version of this cell reported 7 silent wrong answers; that was a grading error (the 20 updated records were graded against their value before the update), fixed and rerun. The per-file cells were rerun alone at 1,000 memories, so the other tables of this file are from the first run. The per-file table exists for the lessons arm only, so the other arms have no comparable count.
- **Update residue.** 0 replaced values were left in a file of the store at any scale.

### What was not measured

- Whether an agent finds, trusts and uses an injected lesson, and what it costs in tokens and money: that is stage 2, which has not run and needs the owner's token.
- The agent's own judgment about what is worth a lesson, and the dream session that writes lessons.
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


