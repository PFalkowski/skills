# Pilot 442: nightshift incremental pre-flight

Frozen benchmark for the incremental pre-flight text merged by PR #447 (issue #442). The design, cases, keys and graders
are described in [PLAN.md](PLAN.md). No arm B session has run.

## Adopted amendment (2026-12-08): run the efficient design, Sonnet as the main subject

Evidence for this amendment is development rows only: the 32 Opus pilot rows (control and arm A, recorded 2026-12-04) and 32
Sonnet rows of the same development cases (control and arm A, recorded 2026-12-08). No held-out output and no arm B output
exists, and none was used. The frozen cases, keys, graders, arms, margin, alpha, ceiling, quality floor, minimum cluster
count and declared saving in `decision.json` are unchanged. Where this amendment and PLAN.md ("Arms, models, trials", "Run
commands", and the section "Pilot decision and sizing" with its 2 trials and its Opus-only 276-session plan) disagree about how
the scored run is executed, this amendment governs. Why: the efficient design's estimand is one run's pass rate per case and
arm, so it takes one trial per test case; it cannot take repeats of one arm on one case; and the Opus-only plan costs about 83
USD against a cap of 40 USD for the whole run. The PLAN.md sizing section stays in the manifest as the record of the pilot.
Test set: 50 clusters, not 40 (PLAN.md, "Amendment 2026-12-08"): `t41` to `t50` were added by an author who had read no skill
text and no run output, before any scored run.

What changes in the run:

- Design: `benchmark-skill/scripts/efficient.py` (one run per case and arm, sequential looks, stratified subsample), driven by
  `efficient_run.py`. Replaces PLAN.md's 276 Opus sessions (2 trials per case, 3 arms, one look).
- Trials: one per test case and arm (was 2). Gate cases keep 2 trials per arm on Sonnet and 1 on Opus. The two trials agreed
  in every one of the 8 dev clusters on both models, but that is dev evidence only. `decision.json` still says `trials: 2`;
  `efficient_run.py` does not read that field and `score.py` is not used for the scored verdict.
- Main subject: `claude-sonnet-5-5`, all 50 test clusters (32 incremental, 18 unchanged-behaviour), control on every case,
  gates 6 x 2 arms x 2 trials, looks at 0.6, 0.8 and 1.0 of the cases (30, 40 and 50), futility 0.05.
- Production model as a declared factor: `claude-opus-5-5` (nightshift's pre-flight runs in a main session on Opus) on a 25
  percent stratified subsample of the test clusters, 12 of 50 (8 incremental, 4 unchanged-behaviour; picked by seed 442
  inside `efficient.py`, not by hand: t04, t07, t09, t16, t17, t18, t19, t42 incremental; t29, t35, t37, t39 unchanged), one
  look, control on all twelve, the six gates once per arm. Its verdict covers Opus on that subsample only.
- The declared saving and the base-quality non-inferiority check of `decision.json` still apply and are computed by
  `efficient_run.py report`: an IMPROVEMENT or NO_MEANINGFUL_CHANGE becomes INCONCLUSIVE unless both hold.
- Binary: `arms.json` now pins Claude Code 2.1.335 (2.1.334, used for the 32 Opus pilot rows, is no longer installed; the
  Sonnet rows used 2.1.335). `efficient_run.py run` refuses any other binary, reads the version and model from every row's
  transcript init event, and makes the run INVALID (and stops) if any row differs from the pin or the experiment's model.
- Model and budget: `harness.py` and `arms.json` stay as frozen. `claude_model.sh`, set as `CLAUDE_BIN`, replaces the model
  and the 6 USD per-session budget the harness passes (Sonnet 0.60, Opus 1.00 USD per session; the transcripts' init event shows the model).
- Spend guard: `efficient_run.py run` stops before a batch if spent plus the batch at an assumed worst session (0.17 USD
  Sonnet, 0.32 Opus) would pass 23 USD (Sonnet) or 17 USD (Opus). The state resumes.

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

Plan (`plan.json`, `plan-output.json`, 2000 simulations per row, seed 442; B reliable on 70 percent of the 32 incremental
clusters, as in PLAN.md's sizing; that rate is an assumption, not a measurement):

| Part | Sessions expected / maximum | USD expected / maximum |
|---|---|---|
| Sonnet, 50 clusters + 6 gates | 135 / 174 | 16.3 / 21.0 |
| Opus subsample, 12 clusters + 6 gates | 48 / 48 | 14.8 / 14.8 |
| Total | 183 / 222 | 31.1 / 35.8 |

The cap for the whole run is 40 USD and 600 sessions. Chance of the expected verdict (IMPROVEMENT, expected effect +0.448)
on the 50 test clusters: 0.818 (0.75 at 40 clusters, 0.908 at 60), so the 0.80 target is met at the frozen size. Sensitivity
to the assumed B rate at 50 clusters: 0.804 if B is reliable on 60 percent of incremental clusters, 0.831 on 80 percent.
Looks at 0.6, 0.8 and 1.0 were chosen over 0.4/0.7/1.0, 0.5/1.0, four looks and a single look because they gave the highest
chance in a 3000-simulation comparison at 40 clusters (0.762 against 0.745 for the earlier looks and 0.725 for one look, two
seeds); the gaps are small. The Opus subsample is not in the simulation: its cost is exact and it adds nothing to the Sonnet
chance. The USD figures price a session at its measured mean (control 0.099, A and B 0.129 for Sonnet; 0.225 and 0.337 for Opus).

Not measured: B's cost and behaviour on either model; Opus on the other 38 clusters; the real `gh`; trackers over 60
issues; a human answering pre-flight questions. Isolation was re-checked on 2.1.335 for both models on 2026-12-08: the repository CLAUDE.md is not loaded
under the harness flags (NONE, in a neutral folder and inside the repository) and is loaded under default flags (FOUND, the positive control).

Smoke run, 2026-12-08, `efficient_run.py smoke` (Sonnet, 2.1.335, dev cases d01 and d04, control and A, one trial, scratch
state `smoke-sonnet`, not scored): 4 rows, 0.47 USD, no invalid row, every transcript names the pinned version and model.
d01 (incremental): control fail, A fail on the stamp and copy checks but right on base quality. d04 (unchanged): control fail,
A pass. The rows convert to efficient.py rows (`control`, `0`). Total spent on pilot sessions: 4.51 USD (dev rows 3.66,
isolation 0.38, smoke 0.47).

Scored-run command (nothing below has been run):

```
D=benchmarks/pilot-442-incremental-preflight
S=~/.agent-state/skills/benchmark-skill/pilot-442
C=~/.local/share/claude/versions/2.1.335
python3 $D/freeze.py --check
for t in selftest.py selftest_score.py selftest_fence.py selftest_efficient.py; do python3 $D/$t || exit 1; done
for s in dev test gate; do python3 $D/selftest.py --splits $s || exit 1; done
for m in sonnet:claude-sonnet-5-5 opus:claude-opus-5-5; do
    CLAUDE_BIN=$PWD/$D/claude_model.sh PILOT442_REAL_CLAUDE=$C PILOT442_MODEL=${m#*:} \
        python3 $D/verify_isolation.py $S/isolation-final-${m%%:*} || exit 1
done
python3 $D/efficient_run.py run --model sonnet --state $S/final-sonnet --claude $C
python3 $D/efficient_run.py run --model opus --state $S/final-opus --claude $C
python3 $D/efficient_run.py report --model sonnet --state $S/final-sonnet
python3 $D/efficient_run.py report --model opus --state $S/final-opus
```

`report` prints each claim's verdict, effect, interval and look, then base quality and the saving check; it exits 0 for
IMPROVEMENT or NO_MEANINGFUL_CHANGE, 1 for REGRESSION, 2 for INCONCLUSIVE, 3 for INVALID. Any invalid run, duplicate row or
more than 15 percent of runs with a permission denial makes the run INVALID and it is rerun in full in a new state folder.
