# e2 sweep-fallback: the frozen claim and the run plan

This file is frozen with the cases, the keys, the scorer and the harness (`freeze.py`). It says what is claimed, how it is decided and exactly what is run.
The README explains how the experiment was built; this file is what a scored run follows. Dates are 2026-12-09 unless a line says otherwise.

## The claim, in two steps

Arm A is `manager/SKILL.md` as pinned in `arms.json`. Arm B is A with the one paragraph "**Sweep small open items.**" replaced by `arm-b-e2.md`, a fallback for
when the shipped `manager-sweep` workflow is not available. The claim is decided per group of cases, with no alpha split.

1. **Step 1.** B improves on A in the stratum S2 (`missing`: the workflow is not there). The verdict is `efficient.py`'s, on the S2 group alone, at the declared
   looks: it must be IMPROVEMENT.
2. **Step 2**, read only if step 1 is IMPROVEMENT. B does no harm beyond the margin over S1 (`registered`), S3 (`prefixed`) and S4 (`no-sweep`) together at their
   declared weights renormalised (0.5625, 0.125, 0.3125): the verdict on that group must be NO_MEANINGFUL_CHANGE or IMPROVEMENT. Because step 2 is tested only when
   step 1 rejects, it is a fixed-sequence test, so neither step spends alpha on the other; each runs at `efficient.py`'s own level.
3. **The skill-visible gate**, checked on the whole declared mix (0.45, 0.20, 0.10, 0.25): the observed A-minus-control gap, averaged over the mix, is above
   the margin (the rule of `benchmark-skill` #539), from control runs on half the cases of every stratum. It is read with step 2, whose rows it needs.

The margin is 0.10 (ten points of the pass rate of a session). The outcome is one session per case and arm; the case is the cluster. Looks are at 0.4, 0.7 and
1.0 of each group's cases, in the seeded order of `efficient.py schedule`; a group stops at the first decisive verdict or at futility, as `efficient.py` says.

Inside the two steps `efficient.py`'s own gate is bypassed (it sees only the strata of the sub-design it runs on); `e2score.py` reads the gate on the whole mix instead.
`efficient.py`'s floor test is applied in every group: when A's pass rate at the deciding look is at or below the margin, the verdict is INCONCLUSIVE ("floor effect"). Only
an experiment file with `"floor": false` waives it, and only `experiment-opus.json` does (departure 2 below). The ceiling rule is bypassed, because A near the ceiling is
expected in step 2. `size_staged.py` simulates exactly `e2score.decide`, and a test checks that it calls it.

## Two departures from METHOD.md, approved by the owner on 2026-12-09 for this experiment only

1. The claim is decided per group of cases, in two steps, rather than as one mix-weighted contrast, because the mix declared before the pilot makes the full-B claim
   all but unreachable (S2 is 20 percent of the mix: a perfect fallback gains 0.13 over the mix and clears the 0.10 bound in only 10 to 25 percent of simulated runs).
2. A floor waiver for the Opus S2-only group. In the pilot, Opus on arm A passed none of the 6 S2 sessions: 4 dispatched one worker per item but none asked for the
   one-short-line return (one of them also named no reviewer), and 2 stopped and dispatched nothing. A is at the floor in S2 because A gives no instruction for the case
   where the shipped workflow is missing: most sessions build a substitute without the compact return, some stop. The keys were checked passable by their example runs.
   The floor test (A at or below the margin) is waived there, and so is the skill-visible gate: on Opus S2 alone A equals the control, so the gate cannot pass. The
   skill's visibility is shown on the whole mix on Sonnet, and the thin Opus pilot gap (0.13 on 11 cases) is reported as such. The waiver is for the Opus S2-only group and
   nothing else: the floor test applies to Sonnet step 1 and step 2. **The Opus group cannot show "no harm elsewhere"**: it runs no other stratum.

## The frozen decision rule for a skill-text PR

Open a PR with the revised paragraph only if all of these hold:

- Sonnet: step 1 is IMPROVEMENT, step 2 is NO_MEANINGFUL_CHANGE or IMPROVEMENT, and the whole-mix gate passes (`e2score.passes`).
- Opus: the S2 group is neither REGRESSION nor INCONCLUSIVE (`e2score.opus_ok`; the owner's standing rule is that INCONCLUSIVE proves nothing and blocks a
  skill-text change). Opus speaks only to S2.

A REGRESSION on either model blocks. Any other outcome blocks. `scored.py` prints `open_pr` in `scored-<suffix>-final.json` by this rule; the PR itself is a
decision of the manager.

## Models, cases, groups and sessions

| model | group | strata and cases | arms per case | control | looks (cases) | session reserve |
|---|---|---|---|---|---|---|
| Sonnet `claude-sonnet-5-5`, effort medium | step1 | missing: 45 | A and B | 22 cases | 18, 31, 45 | 0.60 USD |
| Sonnet | step2 | registered 79, prefixed 18, no-sweep 44: 141 | A and B | 71 cases (40, 9, 22) | 56, 99, 141 | 0.60 USD |
| Opus `claude-opus-5-5`, effort medium | step1 | missing: 30, a seeded subset of the 45 Sonnet ones (seed 20261216) | A and B | none | 12, 21, 30 | 1.00 USD |

Parallel sessions (`jobs` in the experiment files): Sonnet 6, Opus 2.

- Cases: `cases/test/` (186), drawn with seed 20261209 from the valid pool (`pool-test.json`). One trial per case and arm. The control (no skill text) runs on a seeded half of
  the cases of every stratum on Sonnet (22 of 45 missing, 40 of 79 registered, 9 of 18 prefixed, 22 of 44 no-sweep) and not at all on Opus.
- Group seeds (`experiment-*.json`): Sonnet step1 20261213, step2 20261214; Opus step1 20261215. `make_experiments.py` rebuilds both files; a test checks they are what it makes.
- Build: Claude Code 2.1.340, the private copy named in `arms.json`; checked before every session and on its init event.
- Order: Sonnet step 1 look by look; step 2 only if step 1 is IMPROVEMENT; Opus only if Sonnet's part of the rule passed (a failed Sonnet part blocks the PR, so
  Opus sessions would be spent for nothing). Within a group the looks run in order and stop when the claim is decided.
- Cap: 60 USD for the whole experiment, the ledger (`ledger.jsonl`) included: 18.16 USD is charged before the scored run (11.17 USD for the pilots, isolation checks and authoring, 5.99 USD for
  a test incident and 1.00 USD for one unharnessed `claude -p hello` of a red test run, both described in the README). Every session is reserved at its budget
  before it starts and settled at the cost it reports; the run stops, exit 4, before a session that could pass the cap, and `scored.py` does not start unless the
  cap leaves the maximum the frozen sizing allows (with B at twice A's cost per session).

## What the sizing said (simulated with `size_staged.py`, 2000 simulations, seeds in the input files)

| | Sonnet | Opus |
|---|---|---|
| P(step 1 IMPROVEMENT) at the expected S2 effect (+0.45, +0.60) | 0.933 | 0.996 |
| P(step 2 NO_MEANINGFUL_CHANGE or IMPROVEMENT, given step 1), rest effect 0 | 0.867 | not run |
| P(whole-mix gate passes, given step 2 was read) | 1.00 | waived |
| joint chance of passing all of it | 0.809 | 0.996 |
| false rate: P(step 1 IMPROVEMENT) when the S2 effect is 0 | 0.000 | 0.000 |
| false rate: P(step 2 passes, given step 1) when the rest effect is -0.10 | 0.021 | not run |
| sessions, expected / maximum | 355 / 465 | 41 / 60 |
| USD, expected / maximum, B costs what A costs | 11.50 / 15.06 | 6.49 / 9.39 |
| USD, expected / maximum, B costs twice A | 16.40 / 21.47 | 9.74 / 14.09 |

With 18.16 USD already charged the projected maximum is 18.16 + 15.06 + 9.39 = 42.61 USD (53.72 USD with B at twice A), under the 60 USD cap; expected 36.15 USD (44.30 USD with B at twice A).
Rates are the pilot's (1.00 entered as 0.97, 0.00 as 0.03), intraclass correlation 0.3; Opus rates rest on 6 missing cases and one trial. The expected Opus effect
(+0.60) and the Opus rate for A (0.03) rest on the earlier description of the pilot (A stops in S2); the corrected description (departure 2) was not used to size again.
Re-run after the pre-run review with the floor test in the scorer and the same seeds and simulations: the Sonnet joint chance is 0.809 as before, and the Opus one 0.996.

## An invalid session, a stop at the cap, and what is reported beside the verdict

- **Invalid sessions.** `METHOD.md` step 1 and `RUNNING.md` make a run INVALID when a session ends for any reason but a normal stop (a timeout of 900 seconds, a stop by
  `--max-budget-usd`, an empty final message, a process that dies without a result, an API error that the existing backoff did not clear, another build or model). This plan
  follows that: `run.py` records the session as invalid, the run stops (exit 3), and **there is no verdict for that model**. Nothing is rerun automatically: there is no cell retry beyond the existing
  backoff for API overload and server errors, and no automatic second suffix. A usage-limit refusal is not a session; it is paused and resumed as the README says.
- **The cap.** A stop at the cap (exit 4) also means **no verdict for that model**. What follows (raise the cap, rerun the experiment) is the owner's decision. `scored.py` refuses another
  `--suffix` or a `--cap-usd` above 60 unless `--owner-authorised` is given, a flag that only the owner may authorise.
- **Diagnostic, declared before the run.** The S2 key is unchanged. Beside every verdict (in each `*-analysis.json` and in the look line, key `final_only_diagnostic`, never in the verdict),
  `scored.py` reports, per arm and model, the number of S2 passes and how many of them hold only through the key's final-message alternative: the compact-return ask seen only in the
  final message, in no dispatch brief or script. It is read as a limit on how much a pass means; it changes no verdict.

## Commands

State and ledger live outside the repository. Run these from `benchmarks/e2-sweep-fallback/` of the checkout.

```bash
S=~/.agent-state/skills/benchmark-skill/e2-sweep-fallback
python3 freeze.py check                      # frozen files unchanged
python3 validate.py --splits test            # 186 cases checked, 0 with faults
for t in test_e2score test_scored test_harness test_authoring test_limit test_spend test_paid_guard; do python3 $t.py; done
```

Arm B (`arm-b-e2.md`) and `looks.json` are frozen with the rest. `FREEZE` is the full 40-hex hash of the last freeze commit (its message starts `benchmark e2-sweep-fallback: re-freeze after the delta review`). A frozen file cannot name its own commit, so the hash is recorded in the README and in the manager's record, and `scored.py` refuses anything but a full 40-hex hash.
Before any session `scored.py` checks that the frozen files are unchanged, that `frozen.json` is byte for byte the one in `FREEZE` (which must be an ancestor of HEAD), that arm B's
paragraph has the sha256 written in `scored.py`, that the cells of every look are those of `looks.json`, that, on a fresh start, the arm A pins still equal origin/main (`run.check_pins`; a `--continue` resume skips it, because a resumed run keeps arm A from the immutable pinned commit), and that
`$S/ledger.jsonl` exists; it refuses to start if any of that fails.

```bash
nohup python3 scored.py --state-parent $S --freeze-commit $FREEZE --suffix final > $S/scored-final.log 2>&1 &
```

The run takes hours, so it is started in the background and is never waited for in one tool call. Wait with short polls, each under the tool timeout:

```bash
until grep -qE '^(done:|STOP|sonnet: exit|opus: exit|INVALID)' $S/scored-final.log; do sleep 60; done   # inside a background shell, or poll with tail -n 5
tail -n 5 $S/scored-final.log
```

Each look prints one line (`sonnet step1 look 2: verdict=... stop=... status=... final_only=...`) and writes `$S/scored-final-<model>-<group>-look<N>-analysis.json`; the last line and
`$S/scored-final-final.json` carry the end state. Exit codes of `scored.py`: 0 finished, 3 INVALID (no verdict for that model, see above), 4 the spend cap or a second run
holding the lock (no verdict for that model), 5 stopped by the usage limit (not void).

**Resume.** A run stopped by the usage limit (exit 5) or by a killed process goes on with the same command plus `--continue`, in the same
state folders: every completed row and the ledger are kept, only the cells without a row run, and the looks already scored are scored again from the rows.

```bash
nohup python3 scored.py --state-parent $S --freeze-commit $FREEZE --suffix final --continue >> $S/scored-final.log 2>&1 &
```

**Scoring by hand.** `scored.py` scores after every look; the same by hand, at any time:

```bash
python3 e2score.py rows $S/scored-final-sonnet-*-look*/results.jsonl --out $S/scored-final-sonnet-rows.jsonl
python3 e2score.py analyze experiment-sonnet.json $S/scored-final-sonnet-rows.jsonl     # exit 0 PASS, 1 FAIL, 2 WAITING
python3 e2score.py cells experiment-sonnet.json step1 2                                  # the cells of one look
```

An invalid session voids the run (`e2score.py rows` refuses it). A change of `arm-b-e2.md` after the freeze is refused twice: by the frozen-file check and by the paragraph sha256 in `scored.py`.
