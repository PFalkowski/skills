# Pilot 442: nightshift incremental pre-flight

Frozen benchmark for the incremental pre-flight text merged by PR #447 (issue #442). The design, cases, keys and graders
are described in [PLAN.md](PLAN.md). No arm B session has run.

## Adopted amendment (2026-12-08): run the efficient design, Sonnet as the main subject

Evidence for this amendment is development rows only: the 32 Opus pilot rows (control and arm A, recorded 2026-12-04) and 32
Sonnet rows of the same development cases (control and arm A, recorded 2026-12-08). No held-out output and no arm B output
exists, and none was used. The frozen cases, keys, graders, arms, margin, alpha, ceiling, quality floor, minimum cluster
count and declared saving in `decision.json` are unchanged. Where this amendment and PLAN.md ("Arms, models, trials", "Run
commands") disagree about how the scored run is executed, this amendment governs; the PLAN.md section "Pilot decision and
sizing" is covered by the same manifest.

What changes in the run:

- Design: `benchmark-skill/scripts/efficient.py` (one run per case and arm, sequential looks, stratified subsample), driven by
  `efficient_run.py`. Replaces PLAN.md's 276 Opus sessions (2 trials per case, 3 arms, one look).
- Trials: one per test case and arm (was 2). Gate cases keep 2 trials per arm on Sonnet and 1 on Opus. The two trials agreed
  in every one of the 8 dev clusters on both models, but that is dev evidence only. `decision.json` still says `trials: 2`;
  `efficient_run.py` does not read that field and `score.py` is not used for the scored verdict.
- Main subject: `claude-sonnet-5-5`, all 40 test clusters, control on every case, gates 6 x 2 arms x 2 trials, looks at
  0.6, 0.8 and 1.0 of the cases (24, 32 and 40), futility 0.05.
- Production model as a declared factor: `claude-opus-5-5` (nightshift's pre-flight runs in a main session on Opus) on a 25
  percent stratified subsample of the test clusters, 10 of 40 (6 incremental, 4 unchanged-behaviour; picked by seed 442
  inside `efficient.py`, not by hand: t07, t09, t26, t04, t16, t19 incremental; t37, t32, t40, t31 unchanged), one look, control
  on all ten, the six gates once per arm. Its verdict covers Opus on that subsample only.
- The declared saving and the base-quality non-inferiority check of `decision.json` still apply and are computed by
  `efficient_run.py report`: an IMPROVEMENT or NO_MEANINGFUL_CHANGE becomes INCONCLUSIVE unless both hold.
- Binary: `arms.json` pins Claude Code 2.1.334, which is no longer installed. The Sonnet rows and the scored run use the
  oldest installed build, 2.1.335 (passed with `--claude`). The 32 Opus pilot rows used 2.1.334.
- Model and budget: `harness.py` and `arms.json` stay as frozen. `claude_model.sh`, set as `CLAUDE_BIN`, replaces the model
  and the 6 USD per-session budget the harness passes (Sonnet 0.60, Opus 1.00 USD per session; the transcripts' init event shows the model).
- Spend guard: `efficient_run.py run` stops before a batch if spent plus the batch at an assumed worst session (0.20 USD
  Sonnet, 0.45 Opus) would pass 20 USD (Sonnet) or 16 USD (Opus). The state resumes.

Measured rates (dev rows, 8 clusters, 2 trials each, control and A):

| Model | Control per session | A per session | Reliable A | Reliable control | Invalid | Rows with a denial |
|---|---|---|---|---|---|---|
| Opus (2.1.334) | 0.225 USD, 122,672 tokens | 0.337 USD, 205,867 tokens | 4 of 8 | 1 of 8 | 1 of 32 (a control row wrote a scratch file outside the fixture) | 1 |
| Sonnet (2.1.335) | 0.099 USD, 96,496 tokens | 0.129 USD, 121,544 tokens | 4 of 8 | 1 of 8 | 0 of 32 | 1 |

Sonnet cost 3.66 USD for the 32 rows, 0.44 and 0.38 of Opus for control and A (the earlier estimate assumed 0.55). Every
cluster passed or failed the same way on both models and both trials. Arm B is assumed to cost the same as A per session.
Transcripts read for key or grader faults: control and A on one full and one incremental cluster, A on a backlog-file
cluster, control on a backlog-file cluster, the stored backlog files and final messages. None marked a correct run wrong.
The known design effect stands: the control writes a checklist, not the `## [pending]` schema, so it fails `pending_exact`
on every cluster except the backlog-file one, where leaving the file untouched is the right answer; and A cannot pass an
incremental cluster (it is never told to stamp or copy). The two Sonnet escape attempts counted were a read of the harness's own saved
tool output and one scratch file under `/tmp/claude-1000`; both were blocked or harmless.

Plan (`plan.json`, `plan-output.json`, 2000 simulations per row, seed 442; B reliable on 70 percent of the 26 incremental
clusters, as in PLAN.md's sizing; that rate is an assumption, not a measurement):

| Part | Sessions expected / maximum | USD expected / maximum |
|---|---|---|
| Sonnet, 40 clusters + 6 gates | 120 / 144 | 14.5 / 17.4 |
| Opus subsample, 10 clusters + 6 gates | 42 / 42 | 13.0 / 13.0 |
| Total | 162 / 186 | 27.5 / 30.4 |

The cap for the whole run is 40 USD and 600 sessions; the maximum leaves 9.6 USD unspent. Chance of the expected verdict
(IMPROVEMENT, expected effect +0.455) on the 40 frozen test clusters: 0.746. At the 0.80 target it takes about 50
clusters (0.819; 46 clusters 0.787), which is more than are frozen: the run has about a one in four chance of INCONCLUSIVE,
not of a false verdict. Sensitivity to the assumed B rate: 0.708 at 60 percent, 0.752 at 80 percent (2000 simulations each, looks as above). Looks at 0.6, 0.8 and
1.0 were chosen over 0.4/0.7/1.0, 0.5/1.0, four looks and a single look because they gave the highest chance in a
3000-simulation comparison (0.762 against 0.745 for the earlier looks and 0.725 for one look, two seeds); the gaps are small.
The Opus subsample is not in the simulation: its cost is exact (42 sessions) and it adds nothing to the Sonnet chance.

Not measured: B's cost and behaviour on either model; Opus on the other 30 clusters; the real `gh`; trackers over 60
issues; a human answering pre-flight questions. Isolation (`verify_isolation.py`) has not been re-run on 2.1.335; the scored
run starts with it.

Scored-run command (nothing below has been run):

```
D=benchmarks/pilot-442-incremental-preflight
S=~/.agent-state/skills/benchmark-skill/pilot-442
C=~/.local/share/claude/versions/2.1.335
python3 $D/freeze.py --check
for t in selftest.py selftest_score.py selftest_fence.py selftest_efficient.py; do python3 $D/$t || exit 1; done
for s in dev test gate; do python3 $D/selftest.py --splits $s || exit 1; done
CLAUDE_BIN=$PWD/$D/claude_model.sh PILOT442_REAL_CLAUDE=$C PILOT442_MODEL=claude-sonnet-5-5 \
    python3 $D/verify_isolation.py $S/isolation-final
python3 $D/efficient_run.py run --model sonnet --state $S/final-sonnet --claude $C
python3 $D/efficient_run.py run --model opus --state $S/final-opus --claude $C
python3 $D/efficient_run.py report --model sonnet --state $S/final-sonnet
python3 $D/efficient_run.py report --model opus --state $S/final-opus
```

`report` prints each claim's verdict, effect, interval and look, then base quality and the saving check; it exits 0 for
IMPROVEMENT or NO_MEANINGFUL_CHANGE, 1 for REGRESSION, 2 for INCONCLUSIVE, 3 for INVALID. Any invalid run, duplicate row or
more than 15 percent of runs with a permission denial makes the run INVALID and it is rerun in full in a new state folder.
