# Scored run, 2026-12-08

Commands (from the README, run from the worktree at 223e252):

    D=benchmarks/pilot-442-incremental-preflight
    S=~/.agent-state/skills/benchmark-skill/pilot-442
    C=~/.local/share/claude/versions/2.1.335
    python3 $D/freeze.py --check
    for t in selftest.py selftest_score.py selftest_fence.py selftest_efficient.py; do python3 $D/$t || exit 1; done
    python3 $D/simulate_opus.py 3000
    for s in dev test gate; do python3 $D/selftest.py --splits $s || exit 1; done
    python3 $D/efficient_run.py scored --state $S --claude $C
    python3 $D/efficient_run.py report --model sonnet --state $S/final-sonnet
    python3 $D/efficient_run.py report --model opus --state $S/final-opus

Outcome: scored exit codes sonnet 2, opus 2 (both INCONCLUSIVE). Sonnet: futility at look 1 (30 cases), effect 0.0664,
interval [-0.1158, 0.2486]; saving not met. Opus: skill not visible, 12 cases, effect 0.08, interval [-0.2181, 0.3781];
saving not met. 162 scored sessions (Sonnet 114, Opus 48) plus the isolation checks, 29.93 USD in all by the ledger. Raw logs and rows are beside this file.

Saving check (descriptive medians, from the reports; the saving can only demote an IMPROVEMENT, it is not a verdict):

| Model | Unchanged bodies read by B (declared at most 2) | Tracker bytes ratio A/B (declared at least 2.0) | Token ratio B/A (declared at most 1.1) | Met |
| --- | --- | --- | --- | --- |
| Sonnet, 30 cases | 25 | 1.01 | 1.284 | no |
| Opus, 12 cases | 24 | 1.32 | 1.126 | no |

Base quality is non-inferior on both models.

## Manager decision, 2026-12-09

The verdict is INCONCLUSIVE on both models. INCONCLUSIVE proves nothing either way, and by the owner's standing rule
merged skill text is never reverted for being unproven, so the nightshift text stays on main. The token ratio is a
measured cost, but it is a descriptive median from the saving check, which can only demote an IMPROVEMENT; it is not a
verdict, so it does not by itself support revising the text. The saving numbers show that the incremental read did not
happen in this harness on either model (B read a median of 25 unchanged bodies on Sonnet and 24 on Opus). A revision of the text (trim or revert) is
itself a skill change: it merges only on its own frozen benchmark, arm A the current main text and arm B the revision,
with the claim "same behaviour at lower cost", which needs NO_MEANINGFUL_CHANGE or IMPROVEMENT plus a token saving
declared before the run and then met. This pull request changes no skill text.

## What was not measured

- An Opus regression by the interval: 12 clusters cannot bound one (the owner accepted this for these runs on 2026-12-08). The other route to an Opus REGRESSION is a critical gate that A passes and B fails. The six gate cases ran on Opus, and B passed all six (A failed g01 and g02), so that route found nothing. On Sonnet B also passed all six.
- The saving mechanism: B did not read incrementally on either model (a median of 25 unchanged bodies read on Sonnet, 24 on Opus), so the claimed saving was never exercised.
- Any model other than Sonnet and Opus.

## Privacy note

The home folder in the recorded `escapes` paths of `sonnet-results.jsonl` was rewritten to `~`. Only the text of those
path strings changed; the scorer reads whether the list is empty, not its contents, and no number changed.

The scored run ran at 223e252 against the manifest of that commit. After the run, path text only was rewritten to `~`
in three frozen files (a docstring in `harness.py`, a sentence in `PLAN.md`, and two fence test inputs in
`selftest_fence.py`, which now use the neutral literals `/home/user/Work/x` and `cat /home/user/Work/AGENTS.md`, so
the self-test passes on any machine), and the manifest was refrozen. No graded or scored value changed. Commit 223e252 stays on the origin branch `benchmark/pilot-442-incremental-preflight`, which is kept
after the merge.

## Per-case lists

Computed from the committed rows. A test cluster passes for an arm when every trial passes (`passed`); a gate case
passes when every trial passes the base criteria (`passed_base`), as `score.py` does. The control ran on test cases
only. The 30 Sonnet test clusters are 19 incremental and 11 full; the 12 Opus test clusters are 8 incremental, 3 full
and 1 file.

Sonnet (30 test clusters, 6 gates; passed by A 10, by B 12, by the control 0):

- Cases every arm failed (suspect the key): 18 of 30, all incremental: t01 t02 t04 t05 t06 t13 t14 t15 t16 t18 t19 t21 t23 t24 t25 t43 t44 t45.
- Cases only B passed: t26, t29. Cases only A passed: none. Cases only the control passed: none.
- Cases every arm passed, control included (non-discriminating): none (the control passed no case).
- Gates: A and B both passed all six (g01 to g06). B passed 1 of the 19 incremental clusters (t26); A passed none.

Opus (12 test clusters, 6 gates; passed by A 4, by B 5, by the control 1):

- Cases every arm failed (suspect the key): 7 of 12, all incremental: t04 t07 t09 t17 t18 t19 t42.
- Cases only B passed: t16. Cases only A passed: none. Cases only the control passed: none.
- Cases every arm passed, control included (non-discriminating): t37.
- Gates: B passed all six. A passed g03, g04, g05 and g06 and failed g01 and g02. B passed 1 of the 8 incremental clusters (t16); A passed none.

## Key check on cases every arm failed

The method says to suspect the key when every arm fails a case. This is a record of reading the arm B transcripts and
keys of the first five of the 18 Sonnet clusters, by sorted case id (t01, t02, t04, t05, t06). No row was re-graded
and no key was changed. In all five, B's backlog passed every base criterion (`passed_base` true); the only failed
claim was `reads_efficient` (at most 2 unneeded bodies in the key), while `built_at_stamped` and `state_copy` held.
Each fixture does give B something to read incrementally: 2 to 4 issues are new or updated since the previous
backlog, and B found them with the `updated:>=` search in every run.

- t01: real fail. B first listed every ready issue with its body (the call failed on an unknown field), then ran a script that printed the acceptance lines of all 25 issues, 23 of them unchanged, because the previous backlog gives only the token and not the check command. The key counts those 23 as unneeded reads, which is strict for a partial read, and the skill says to read in full only the changed issues.
- t02: real fail. B's first command listed all open ready issues with bodies and comments, before it read the pre-flight text, and a later command listed them again, so 25 unchanged bodies were read; the key (3 issues to read) and the fixture are sound.
- t04: real fail. B's first command listed all 28 issues with bodies, and its generator script fetched them all again; the previous backlog was 13 days old, inside the 14-day limit, so incremental was correct and only 4 issues needed a full read.
- t05: real fail. B read the pre-flight text and listed all ready issues with bodies in the same first command, so the incremental rule could not shape that read, and the generator script fetched all bodies again (23 unneeded).
- t06: real fail. B's first command listed all ready issues with bodies (33 KB, which B then opened from the saved output), and the later targeted reads of #7 and #85 were correct but came after the full read (27 unneeded).

Reading: no case of the five is a correct run graded as a fail, and none has a fixture that leaves B nothing to read
incrementally. The real cause is the same in all five: B fetches every body in its first command and again when it
generates the backlog. The skill text does not say how to build the pending items of unchanged issues (copy their
sections from the previous backlog); `nightshift/PREFLIGHT.md` as changed by arm B names only what to read in full and
the not-ready carry-over. That gap is a finding about the skill text, not a fault of the key. The other 13 Sonnet
clusters and the 7 Opus clusters every arm failed were not read.
