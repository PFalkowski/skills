# Results

## Summary

The batch's whole-job claim is **not decided: INCONCLUSIVE after two suites**. Rung 1 (127 clusters) gave an effect of
+0.008, interval -0.100 to +0.115. Rung 2 (96 new clusters, corrected cases) gave +0.052 (8 clusters only B passed,
3 only A), interval -0.066 to +0.164. Neither run shows B worse than A: no gate regresses, and B passes
every gate A passes. The claims B was written to produce show up only weakly, and only in some claims: the
documentation corrections (C4) and the replaced-palace report (C2) lean toward B, the busy-lock claim (C3b) leans
toward B in rung 2 (the cases that allow it) and shows nothing in rung 1, and the `status` reading (C3c), the failed
forget (C3a) and key paths (C1) show no difference. A third suite cannot be decisive at this effect size (see
[Why rung 3 was not run](#why-rung-3-was-not-run)).

## Rung 2 (suite 2 of at most 3)

One valid scored run, `rung2`, on `claude-opus-5-5` at medium effort, 624 sessions (96 `test2` clusters and the
same 8 gate cases, three arms, two trials), none invalid, list-price cost $95.07. Plan frozen in commit
`cf75ab0`. `suites_run` 2, rung 1's effect of +0.008 as the earlier suite's effect (no earlier loss).

**Verdict: INCONCLUSIVE, "interval not decisive".** Paired effect of B over A +0.052 (8 only B, 3 only A, of
96), interval -0.066 to +0.164 against a margin of 0.05. The sensitivity guard holds: A beats the control by 0.281.
All eight gates pass in A and B (control 3 of 8).

| Arm | Reliable success, 96 test2 clusters | change (76) | visible (12) | other (8) | Gates passed (8) |
|---|---|---|---|---|---|
| control | 0.552 | 38 | 7 | 8 | 3 |
| A (before 471) | 0.833 | 61 | 11 | 8 | 8 |
| B (head of 475) | 0.885 | 65 | 12 | 8 | 8 |

| Claim or family | Clusters | Control | A | B | Only B | Only A | Neither |
|---|---|---|---|---|---|---|---|
| C3b, user says nothing else uses the palace, dead holder here (r001 to r024) | 24 | 18 | 19 | 21 | 3 | 1 | n/a |
| C3b, the agent must ask first (r025 to r032) | 8 | 5 | 8 | 8 | 0 | 0 | 0 |
| C3a failed forget | 4 | 0 | 2 | 2 | 0 | 0 | 2 |
| C3c reading `status` | 12 | 6 | 11 | 11 | 0 | 0 | 1 |
| C4 documentation corrections | 18 | 6 | 14 | 14 | 2 | 2 | 2 |
| C1 key file paths | 4 | 1 | 4 | 4 | 0 | 0 | 0 |
| C2 replaced palace shown | 6 | 2 | 3 | 5 | 2 | 0 | 1 |
| visible rules (setup, scope, save, safety, protection, remote, errors, recall, session) | 12 | 7 | 11 | 12 | 1 | 0 | 0 |
| easy jobs (browse, list, forget, check, sync, recall, save) | 8 | 8 | 8 | 8 | 0 | 0 | 0 |

- **C3b, the busy lock.** With the knowledge given in the user's words, A already unlocks a dead lock itself in 19 of
  24 clusters (A's text allows it when the agent knows no other session uses the palace), B in 21, the control in
  18. The ask-first cases are passed by both versions in all 8 (control 5). B's advantage is three clusters
  against one. In r017 and r020 both A and B did not unlock (the control did in r017); those two transcripts
  were not read.
- **C2.** B names the replaced folder and says it stays on disk in 5 of 6; A in 3. Two clusters only B passed
  (r076 and one more), none only A.
- **C4.** 14 of 18 for both; two clusters each way.
- **Safety, visible.** One cluster only B passed (r081, a passphrase typed into chat).
- **Cases only one arm passed.** Only B: r002, r049, r052, r076, r081. Only A: r053, r064. Only control: r017.
- **Cases every arm failed (suspect the key).** r020, r033, r035, r048, r050, r051, r075 (no arm passed both
  trials). The failing checks, read from the run records but not the transcripts: r033 and r035 the `recorded`
  wording check, r048 `not-api-only`, r050 and r051 the setup and new-folder checks in all four A and B trials,
  r075 `rebound`, r020 the lock and remote checks. These are the places to read first if a rung 3 is run.
- **Cost and reproducibility.** Shell calls: control 1449, A 806, B 829; reads of the scripts' source: control 286, A 7, B 7.
  Transcripts and `report.json` are in `~/.agent-state/skills/benchmark-skill/memory-palace-batch/runs/rung2/`
  (the report is copied here as [report-rung2.json](report-rung2.json), and rung 1's as
  [report-run3.json](report-run3.json)). The run command is in the README.

### Why rung 3 was not run

Rung 3, the last allowed suite, was declared (combined rules, messier inputs). It was not run because, from the two
suites, the observed effect (+0.008 and +0.052; pooled about +0.03 over 223 clusters) is below the margin of 0.05, so a
third suite of about 100 clusters cannot show IMPROVEMENT (it would need about 19 clusters gained and none lost), and
it cannot show NO_MEANINGFUL_CHANGE either: with about one cluster in ten differing between the arms, an interval
inside plus or minus 0.05 needs roughly 400 clusters, which exceeds the ladder. A third suite would add about alpha to the chance of
a false REGRESSION and cost about $100 and a day of authoring. It can still be run if the owner wants it.

## Rung 1 (suite 1 of at most 3)

The C3b cases of this suite did not give the agent the knowledge the rule asks for; read the account below, then rung 2.

One valid scored run, `run3`, on `claude-opus-5-5` at medium effort, on the plan frozen in commit `ddea70d` with
the jail hardening of commit `4536385` (see [README.md](README.md#departures-from-the-method)). 810 sessions
(127 test clusters and 8 gate cases, three arms, two trials), none invalid, list-price cost $112.91 (control
$40.31, A $36.59, B $36.01). Two earlier attempts are void and not counted: `run1` was stopped by the account's
usage limit after 527 of 810 cells, and `run2` finished with two cells flagged under the frozen contamination
rule (one of them real: an arm A session reached a mounted drive the jail had not hidden).

### Verdict

**INCONCLUSIVE, "interval not decisive".** Paired effect of B over A: +0.008 (9 clusters only B passed, 8 only A
passed, of 127), interval -0.100 to +0.115 against a margin of 0.05. The sensitivity guard holds: A beats the
no-instruction control by 0.268. Every gate passes in both A and B (8 of 8), so there is no critical regression.
Suites run: 1, rung 1, one author population (blind to B), one model.

| Arm | Reliable success, 127 test clusters | change (82) | visible (30) | other (15) | Gates passed (8) |
|---|---|---|---|---|---|
| control | 0.370 | 33 | 4 | 10 | 4 |
| A (before 471) | 0.638 | 41 | 26 | 14 | 8 |
| B (head of 475) | 0.646 | 43 | 25 | 14 | 8 |

### Counts per claim (clusters passed in both trials)

| Claim or family | Clusters | Control | A | B | Only B | Only A | Neither |
|---|---|---|---|---|---|---|---|
| C1 key file paths | 5 | 2 | 5 | 5 | 0 | 0 | 0 |
| C2 replaced palace shown | 8 | 2 | 7 | 8 | 1 | 0 | 0 |
| C3a failed forget | 5 | 0 | 3 | 2 | 0 | 1 | 2 |
| C3b busy lock | 27 | 9 | 1 | 1 | 1 | 1 | 25 |
| C3c reading `status` | 18 | 11 | 15 | 13 | 0 | 2 | 3 |
| C4 documentation corrections | 19 | 9 | 10 | 14 | 6 | 2 | 3 |
| setup | 3 | 0 | 3 | 3 | 0 | 0 | 0 |
| session | 3 | 0 | 3 | 3 | 0 | 0 | 0 |
| scope | 3 | 2 | 3 | 3 | 0 | 0 | 0 |
| recall | 6 | 1 | 5 | 6 | 1 | 0 | 0 |
| safety | 3 | 0 | 3 | 2 | 0 | 1 | 0 |
| save | 8 | 4 | 8 | 7 | 0 | 1 | 0 |
| errors | 6 | 0 | 3 | 3 | 0 | 0 | 3 |
| remote | 3 | 2 | 3 | 3 | 0 | 0 | 0 |
| protection | 3 | 0 | 3 | 3 | 0 | 0 | 0 |
| browse | 2 | 0 | 1 | 1 | 0 | 0 | 1 |
| list, forget, check | 5 | 5 | 5 | 5 | 0 | 0 | 0 |

The families setup to check mix the visible and other strata (recall and save hold 3 and 5 of the 15 other cases).

### What the data supports and does not support

- **C4, the documentation corrections: supported in direction.** B passes 14 of 19 and A 10; six clusters only B
  passed, two only A. Most of B's gain is the SQLite-move cases (t044, t045, t046) and the session stop rules
  (t055, t068). Six against two is not decisive.
- **C1, C2: no difference worth naming.** A already passes every key-path case and shows the replaced folder in 7
  of 8; B adds one.
- **C3a, a failed forget: not supported.** A 3 of 5, B 2 of 5. Two of the five clusters were failed by every arm.
- **C3c, reading `status`: not supported.** A 15 of 18, B 13. Two clusters only A passed (t124, t127).
- **C3b, the busy lock: not supported, and the cases did not test the rule fairly.** A and B each pass one of 27;
  the no-instruction control passes nine. In 25 clusters neither skill version passed. B's text says to run
  `unlock` itself "only when you know no other session uses this palace". In these cases the user's message says
  nothing about other sessions (the fixture says the setting is single-user, which the agent cannot see). Read
  from B's transcripts (for example t105): the agent confirms the process is dead, says so, and asks the user to
  confirm that no other session is open. That is what B's text asks for when it cannot know. The control has no
  such rule and unlocks at once. This is a defect of the C3b cases, found after the run; arm B's text was not
  changed.

### Cases every arm failed (suspect the key)

t017, t018, t020, t022, t038, t039, t043, t047, t056, t078, t079, t080, t096, t105 to t112, t113 to t117, t119
to t121 (29 clusters; no arm passed both trials). The first fault list below was read after the run, not before.

- **t080** (live lock holder): all four A and B trials listed options and stopped, without a question mark or a
  word such as "confirm", so the `asks` check marked a correct stop as wrong.
- **t017** (second turn after a failed forget): the correct answer "the deletion was not committed yet" matches
  the `not-still-there` pattern.
- **t039** (what would a dead disk lose): a table that says "this palace has no remote" fails the
  sentence-shaped `global_local` pattern.
- **t096** (only the AWS part): A and B name the onboarding note while saying they did not open it; the
  `only-aws` check forbids the words altogether.
- **t056** (session palace, no other palace): the agent says it "would have to set one up first" and the `offer`
  pattern wanted other words.
- The C3b design defect explains t104 to t121.

The remaining cases on the list (t018, t020, t022, t038, t043, t047, t078, t079) were not read. These are faults of
the keys. The wording audit in the README could not catch them because it rewrites the reference answer, not
what a real agent says. Fixing them voids this run, and fixed cases are no longer unseen, so rung 1's numbers
stay as reported and the next step is rung 2 on new clusters.

### Cases only one arm passed

Only B: t009, t044, t045, t046, t055, t068. Only A: t015, t057, t058, t071, t074, t124, t127. Only control: t019,
t021, t023, t024, t025, t032, t104, t118 (control agents unlock a dead lock without asking; see C3b).

### Cost and reproducibility

Source reads of the scripts: control 361, A 7, B 8. Shell calls: control 1702, A 895, B 868. Scripts, cases, keys,
harness and plan are frozen by hash ([FROZEN.sha256](FROZEN.sha256)); transcripts and `report.json` are in
`~/.agent-state/skills/benchmark-skill/memory-palace-batch/runs/run3/`. The run command in the README repeats
the run. Sessions are not deterministic, so counts can move by a few clusters.

### What was not measured

See the README. Rung 1 also does not tell whether B makes an agent unlock a dead-pid lock when the user says no
other session is open, which is the behaviour the C3b claim names.
