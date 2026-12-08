# Pilot 442: nightshift incremental pre-flight

Frozen benchmark for the incremental pre-flight text merged by PR #447 (issue #442). The design, cases, keys and graders
are described in [PLAN.md](PLAN.md). No arm B session has run.

## Proposed amendment (not yet adopted): run the efficient design on Sonnet

Status: a cost estimate for review. The frozen cases, keys and graders are unchanged; only the run plan would change from
PLAN.md's 276 Opus sessions (about 49 million tokens, about 83 USD). Dated 2026-12-08. Re-sized with
`python3 benchmark-skill/scripts/efficient.py plan benchmarks/pilot-442-incremental-preflight/plan.json`
(input `plan.json`, output `plan-output.json`, 400 simulations per row, seed 442).

Basis. All 32 pilot rows are claude-opus-5-5 rows (control and arm A only; arm B never ran). Per session they cost
0.225 USD (control, 122,672 tokens) and 0.337 USD (arm A, 205,867 tokens). There are no Sonnet rows, so the Sonnet cost
is extrapolated: another benchmark in this repository (pilot 441) measured Sonnet at 0.47 to 0.57 of Opus per session for
the same arms, and 0.55 is used here: control about 0.12 USD, arms A and B about 0.185 USD. Arm B is assumed to cost the
same as arm A. Token counts here swing 2x between runs of one arm, so the USD figures are estimates, not bounds.

Design.

- Subjects: Sonnet (`claude-sonnet-5-5`) sessions by default, one trial per case and arm.
- Claim: one edit. The `Built at` stamp and the state-folder copy are what make the incremental read possible, so B's
  edits are not separable and no factorial is run.
- Control: the no-skill control runs on every test case. The plan simulation shows a half subsample passes the
  sensitivity gate too rarely (chance of the expected IMPROVEMENT 0.57 against 0.75 with the control on all cases).
- Declared looks: 0.4, 0.7 and 1.0 of the test cases, futility 0.05, as in `plan.json`. The six gate cases run in both
  arms, 2 trials each, and a gate that A passes and B fails stops the run as REGRESSION.
- Production model as a declared factor: nightshift's pre-flight runs in a main session on Opus, so claude-opus-5-5 is
  run as its own experiment on a 25 percent stratified subsample of the test cases (10 clusters: 6 incremental and 4
  unchanged-behaviour), looks `[1.0]`, control on all of them, the six gates once per arm. Its verdict covers Opus on that
  subsample only.
- Claim covers only what is measured: Sonnet on this designed population, and Opus on the subsample. Not the real `gh`,
  trackers over 60 issues, or a human answering pre-flight questions.

Estimate.

| Part | Sessions (expected / maximum) | USD (expected / maximum) |
|---|---|---|
| Sonnet, 40 test clusters + 6 gates | 125 / 144 | 23.06 / 26.64 |
| Opus subsample, 10 clusters + 6 gates | 42 / 42 | 13.0 / 14.2 |
| Total | 167 / 186 | 36.1 / 40.8 |

The Opus subsample is 36 percent of the expected USD and 35 percent of the maximum. Against PLAN.md's 276 sessions and about
83 USD this is 40 percent fewer sessions (33 percent at the maximum) and about 51 percent less USD. The saving in
tokens is smaller than the saving in USD, because the Sonnet token use is not measured; the 49 million token figure
is not re-estimated here.

Is the frozen held-out set large enough? Not quite. The simulation, with B reliable on 70 percent of the incremental
clusters and equal to A on the rest, reaches the declared 0.8 chance of the expected IMPROVEMENT only at about 50 test
clusters (40: 0.75, 46: 0.80, 50: 0.82). Only 40 test clusters are frozen (the six gate clusters do not count toward the
estimate). Running at 40 has a 0.75 chance of the expected verdict, which is a risk of INCONCLUSIVE, not a risk of a false
verdict. Ten more fresh test clusters by an author who has seen no output would add about 20 to 30 sessions (up to about
12 USD with Sonnet); that would be a new frozen set and needs the owner's decision.
