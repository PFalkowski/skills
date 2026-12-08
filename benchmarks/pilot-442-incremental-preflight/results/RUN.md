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
saving not met. Ledger total 29.93 USD (isolation checks included). Raw logs and rows are beside this file.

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
happen in this harness on Sonnet (B read a median of 25 unchanged bodies). A revision of the text (trim or revert) is
itself a skill change: it merges only on its own frozen benchmark, arm A the current main text and arm B the revision,
with the claim "same behaviour at lower cost", which needs NO_MEANINGFUL_CHANGE or IMPROVEMENT plus a token saving
declared before the run and then met. This pull request changes no skill text.

## What was not measured

- An Opus regression: 12 clusters cannot show one (the owner accepted this for these runs on 2026-12-08).
- The saving mechanism: B did not read incrementally on Sonnet, so the claimed saving was never exercised.
- Any model other than Sonnet and Opus.

## Privacy note

The home folder in the recorded `escapes` paths of `sonnet-results.jsonl` was rewritten to `~`. Only the text of those
path strings changed; the scorer reads whether the list is empty, not its contents, and no number changed.
