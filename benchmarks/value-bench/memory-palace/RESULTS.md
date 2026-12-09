# memory-palace value benchmark: results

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


## Stage 2

Not run yet. The driver, the frozen cases and the decision rule are in place; the pilot and the scored run wait for a long-lived login token. See [README.md § Stage 2 status](README.md#stage-2-status).
