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

- Design: `efficient.py` (one run per case and arm, sequential looks, stratified subsample), driven by `efficient_run.py`.
  The folder holds byte-equal copies of `benchmark-skill/scripts/efficient.py` and `score.py` as they were at commit 8e265ce
  (`pinned_efficient.py`, `pinned_score.py`); every run and scoring path imports only those copies, and both are in the manifest. Replaces PLAN.md's 276 Opus sessions (2 trials per case, 3 arms, one look).
- Trials: one per test case and arm (was 2). Gate cases keep 2 trials per arm on Sonnet and 1 on Opus. The two trials agreed
  in every one of the 8 dev clusters on both models, but that is dev evidence only. `decision.json` still says `trials: 2`;
  `efficient_run.py` does not read that field and `score.py` is not used for the scored verdict.
- Main subject: `claude-sonnet-5-5`, all 50 test clusters (32 incremental, 18 unchanged-behaviour), control on every case,
  gates 6 x 2 arms x 2 trials, looks at 0.6, 0.8 and 1.0 of the cases (30, 40 and 50), futility 0.05.
- Production model as a declared factor: `claude-opus-5-5` (nightshift's pre-flight runs in a main session on Opus) on a 25
  percent stratified subsample of the test clusters, 12 of 50 (8 incremental, 4 unchanged-behaviour; picked by seed 442
  by `efficient_run.subsample`, which is the pick `efficient.py` makes: per stratum, round(0.25 x size) clusters drawn with
  `Random("442-<stratum>")`; the strata are the two, incremental and unchanged-behaviour, not the 14 families. Python's round
  sends a half to the even number, which is the one tie-break used: 18 x 0.25 = 4.5 becomes 4; 32 x 0.25 = 8 has none.
  Picked: t04, t07, t09, t16, t17, t18, t19, t42 incremental; t29, t35, t37, t39 unchanged), one look, control on all twelve,
  the six gates once per arm, `min_clusters` 12 for this experiment (the experiment holds only its 12 clusters). Its verdict
  covers Opus on that subsample only; see "Two-model decision".
- The declared saving and the base-quality non-inferiority check of `decision.json` still apply and are computed by
  `efficient_run.py report`: an IMPROVEMENT or NO_MEANINGFUL_CHANGE becomes INCONCLUSIVE unless both hold.
- Binary: `arms.json` now pins Claude Code 2.1.335 (2.1.334, used for the 32 Opus pilot rows, is no longer installed; the
  Sonnet rows used 2.1.335). `claude_model.sh` runs `--version` before every session and refuses (exit 97, an invalid
  row) any other build; the harness writes `claude_version` and `model` from the init event into every row; `efficient_run.py`
  checks them after every chunk of 3 sessions and stops INVALID if any row differs from the pin or the experiment's model. The
  updater is off for the run's processes only: `DISABLE_AUTOUPDATER=1` (the switch Claude Code's own messages name), set by the
  wrapper and the driver; no settings file is touched.
- Model and budget: `harness.py` and `arms.json` stay as frozen. `claude_model.sh`, set as `CLAUDE_BIN`, replaces the model
  and the 6 USD per-session budget the harness passes (Sonnet 0.60, Opus 1.00 USD per session; the transcripts' init event shows the model).
- Spend guard: one 40 USD ledger, `ledger.jsonl` in the folder that holds the state folders, charges every session of the
  comparison: both models, the isolation checks (`efficient_run.py isolation`) and any rerun in a new folder
  (`final-sonnet-<suffix>`). Before each chunk of 3 sessions the driver reserves every session at its `--max-budget-usd`
  (Sonnet 0.60, Opus 1.00, above the dev maximum of 0.156 and 0.385); if the ledger plus the reservation would pass 40 USD it
  stops (exit 4). After the chunk the reservation is settled at the recorded cost, and a session with no row or no cost counts
  at its full budget. A killed run leaves its reservation standing. A run does not start when 40 USD minus the ledger is less
  than that model's planned maximum (Sonnet 21.0, Opus 14.8 USD) minus what its own folder already cost; it reports and exits
  4. The ledger is read again before every chunk, and an exclusive
  `flock` on `ledger.lock` beside it is held for the whole `scored` command (both isolation checks, Sonnet, Opus); any other
  run, isolation check or smoke on the same folder refuses to start (exit 4) while it is held. `scored` runs Opus after Sonnet
  unless Sonnet is INVALID (exit 3) or stopped at the cap (exit 4). A session can overshoot its budget by one turn. `run` exits 3 on INVALID, 4 at the cap, else by verdict (as `report`).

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

Plan (`plan.json`, `plan-output.json`, made with `python3 $D/pinned_efficient.py plan $D/plan.json`, 2000 simulations per row, seed 442; B reliable on 70 percent of the 32 incremental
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

Smoke runs, 2026-12-08, `efficient_run.py smoke` (Sonnet, 2.1.335, control and A, one trial, scratch state folders, not
scored). First, dev cases d01 and d04: 4 rows, 0.47 USD. Then, through the chunked path with the cap, version check, version
and model on every row and the updater off, dev case d02: 2 rows, 0.21 USD, none invalid, each row names 2.1.335 and
`claude-sonnet-5-5`; control fail, A fail on the stamp and copy checks and right on base quality. The rows convert to
efficient.py rows (`control`, `0`). Total spent on pilot sessions: 4.72 USD (dev rows 3.66, isolation 0.38, smokes 0.68).

## Two-model decision (manager, 2026-12-08, under the owner's 2026-12-08 model rule)

The skill runs on both models, so both are measured, and the claim is decided as follows:

- Sonnet decides the claim.
- An Opus REGRESSION blocks, whether from a gate or from the interval, and the text on main is then revised.
- An Opus IMPROVEMENT extends the claim to Opus on its 12 clusters.
- An Opus INCONCLUSIVE means the claim excludes Opus: it is reported as "not measured at this power".

Simulated Opus outcomes (`simulate_opus.py`, 3000 simulations per scenario, 12 clusters, control on all, gates passed by both
arms; unmeasured B rates, so these are assumptions): if B is reliable on 70 percent of incremental clusters, IMPROVEMENT 0.153,
INCONCLUSIVE "skill not visible" 0.779 (the control-versus-A gap is not above the margin on 4 unchanged clusters),
"interval straddles the margin" 0.053, "quality floor or critical case" 0.012. If B is no better than A: "skill not visible"
0.793, "quality floor" 0.204. If B is worse than A by the margin (-0.10 overall): REGRESSION from the interval 0.000 of 3000;
"skill not visible" 0.789; if B fails every unchanged cluster A passes (-0.32): REGRESSION 0.000, "skill not visible" 0.771.
So at this size an Opus REGRESSION can come only from a gate (deterministic: a gate A passes and B fails), never from the
interval, and Opus INCONCLUSIVE is the likely result.

Scored-run command (nothing below has been run):

```
D=benchmarks/pilot-442-incremental-preflight
S=~/.agent-state/skills/benchmark-skill/pilot-442
C=~/.local/share/claude/versions/2.1.335
python3 $D/freeze.py --check
for t in selftest.py selftest_score.py selftest_fence.py selftest_efficient.py; do python3 $D/$t || exit 1; done
python3 $D/simulate_opus.py 3000
for s in dev test gate; do python3 $D/selftest.py --splits $s || exit 1; done
python3 $D/efficient_run.py scored --state $S --claude $C        # rerun after INVALID: add --suffix r2
python3 $D/efficient_run.py report --model sonnet --state $S/final-sonnet
python3 $D/efficient_run.py report --model opus --state $S/final-opus
```

`report` prints each claim's verdict, effect, interval and look, then base quality and the saving check; it exits 0 for
IMPROVEMENT or NO_MEANINGFUL_CHANGE, 1 for REGRESSION, 2 for INCONCLUSIVE, 3 for INVALID. Any invalid run, duplicate row or
more than 15 percent of runs with a permission denial makes the run INVALID and it is rerun in full in a new state folder
(`final-<model>-<suffix>` through `scored --suffix`, same parent, so the ledger still counts the failed run). An Opus run cannot
start when the ledger leaves less than its planned maximum.
