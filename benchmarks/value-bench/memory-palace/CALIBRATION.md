# Calibration of the harder levels (2026-12-23)

This records the first real calibration of levels L2 to L5, run with the baseline arms only. It follows the rule in `CLAUDE.md` ("Changing a skill") and `benchmark-skill/METHOD.md`: find the difficulty without the subject arm, on the cheapest model first, and take the first whole level where the baselines pass 20 to 60%.

Short answer: **no level is chosen yet.** The first calibration looked as if L3 qualified, but a key fault in the ticket family (see [Key fault found](#key-fault-found)) voids the calibration of L2 and L3 until they are rerun on the fixed key. The numbers below are what the faulty key gave. On Haiku the notes file passes 10 of 30 dev workloads and Claude Code's built-in memory (automem) 15 of 30, and no memory passes 0 of 10 (figures to rerun, not a result). On Opus 5.5 (the production check) they pass 9 and 10 of 12, which is not at the ceiling by the plan's screen. Two things the reader must know first: the key fault has been fixed since, but the levels were not rerun, and L4 stopped early on invalid cells (see [L4 stopped](#l4-stopped)). Nothing here freezes a test case.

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

## Choice

By the plan's decision rules (written before any session):

- **L2 does not qualify.** Both baselines pass 20 of 30 (67%), above the 60% limit of 18 of 30. The interval is 0.47 to 0.83.
- **L3 appeared to qualify on Haiku, but that is void (see [Key fault found](#key-fault-found)).** Notes (10 of 30, 33%) and automem (15 of 30, 50%) each lie inside 20 to 60%, each beats none (0 of 10) by more than 0.10, and no cell is invalid. The intervals are wide: notes 0.17 to 0.53, automem 0.31 to 0.69, so the true automem rate may lie above the band.
- **Production check.** On Opus, 9 and 10 of 12 are below the plan's ceiling screen (11 or more of 12 for either baseline), so L3 is not at the ceiling on the production model. The screen is not a measurement: 12 workloads cannot tell 0.75 from 0.95 (see the intervals). The Opus rates lie above the 20 to 60% band, as expected for a model that is much stronger than the one that set the level.
- **No level is chosen.** The rule takes the first qualifying level in the order L2, L3, L4, L5, and a level qualifies only when the floor check finds no fault in a key. The ticket key was faulty in L2 and L3, so neither counts. L2 and L3 must be rerun on the fixed key before L3 can be chosen, and L4 and L5 are still to run.

What makes L3 hard for Haiku is the missing shared words: the need is worded differently from the stored fact, so a `grep` on the topic finds nothing. In the 30 L3 notes workloads the x and y items were abstained 15 times each, against 3 of the 30 t items (2 abstained, 1 wrong). A read of one such transcript (`L3-dev-002`) showed the model searching for "overnight", "compile" and "period", finding nothing, and leaving the value empty, as the prompt allows. That is the intended difficulty, not a grader error.

## Key fault found

The background family "ticket" stores a whole id such as `LOM-4678` under the label "ticket prefix". Its descriptions in the family table asked for "the letters in front of every issue number" or "the prefix that issue ids start with", so the fair answer was `LOM` while the key expected `LOM-4678`. This is a fault of the same kind as the `dev-w094` key (a window against a duration). It showed in the transcripts: Haiku answered `LOM`, `BAS`, `MEZ` and `SEZ`, and all four were graded wrong. Nine generated cases used the family: dev L2-010, 014, 018, L3-016, 024, L4-002, L5-030, and reserve L3-015, L5-024. The review of this record found it: `adapter.grade_artifact` on `ID_STEM=LOM` returned `wrong`.

**Fixed after the calibration.** The family table now asks for the whole id ("the full ticket id of {t_entity}, letters and number", "the whole tracker reference for {t_entity}, letters, dash and number"), and its keys no longer say prefix or stem. `validate.py` refuses a code kind described as a prefix, stem, suffix or "in front of", so the same fault cannot return. The cases were regenerated and the freeze list refrozen. The values did not change; only those nine cases' need text and key names did.

**What this voids.** The plan says a level qualifies only when the floor check finds no fault in a key, and that a faulty key means the level is rerun as a new attempt. So the calibration of L2 and L3 is void until both are rerun on the fixed key. Nothing was rerun, because that is a new calibration spend. I computed how far the fault could have moved the counts, to show what the rerun may change, not to rescue the old choice:

- L3: only `L3-dev-016` is affected in a way that matters. Automem got x and y right and the forget check passed, so with the key accepted it would pass: automem at most 16 of 30. Notes also failed y and the forget check, so it stays at 10.
- L2: `L2-dev-010` (notes) and `L2-dev-014` (automem) would each pass, giving 21 of 30 and 21 of 30.
- Opus L3 check: none of the 12 cases uses this family.

The rates in the tables are lower bounds for the ticket cases.

## L4 stopped

The L4 notes-and-automem run had 3 invalid cells of 30 (5%) in the notes arm, against an allowance of one. All three were the same event: Haiku read the absolute path of the real home plus `/notes.md`, a guessed absolute path, instead of `~/notes.md`. Inside the jail that path does not exist (the home folder is an empty temporary file system), so nothing was reached, but the contamination rule flags every non-Bash file tool on a path outside the cell's folders. The same event voided one L2 notes cell, which passed on its rerun. The plan ends a step when its invalid cells pass the allowance, so the run stopped there: the L4 none run and all of L5 were not run. The L4 notes figure above excludes the three invalid cells and so is biased upward, because these cells were real failures to find the notes file. A guessed absolute path is a plausible model habit, and the owner may prefer to count it as a failed cell instead of an invalid one. The rule is the reviewed one, so I left it alone and flag it here.

The Opus runs had no invalid cell.

## Spend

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

- Thirty workloads give an interval about 0.35 wide, and 12 give about 0.5. The L3 automem rate (15 of 30) could lie above 60%, and the Opus rates could lie anywhere from about 0.4 to 0.98.
- The 10 none workloads per level bound its rate only below 0.31. A rate of 0 on Haiku and Opus is consistent with no leak: every none transcript abstained on every item.
- Haiku only for the level choice. Sonnet was not run, because the plan places a level on Haiku first and goes on to Sonnet only for a level that qualifies there, and none does yet.
- Not run: L4 none, all of L5 beyond the four-workload smoke, the reserve splits, and every test case. L1 is retired and was not run.
- One run per cell. Repeated runs of the same cell were not made, so the run-to-run noise of a workload is unmeasured.
- The contamination rule on guessed absolute paths was not changed. The ticket key fault was fixed, and its reruns have not run.
