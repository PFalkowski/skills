# Results: suite 2, one scored run (2026-12-05)

The frozen plan in [../README.md](../README.md) was run once, as written. `sha256sum -c FROZEN.sha256`
passed first, and no arm B result existed before the run. Arm A is `d9c8a7f^`, arm B is `d9c8a7f`
(the merge commit of PR 449). `origin/main` has since changed `code-review-grill/SKILL.md`,
`manager/SKILL.md` and `manager/PRINCIPAL.md`; the run used `d9c8a7f` as frozen, not the newer text.
Arm file hashes are in [arms.sha256.json](results/arms.sha256.json).

## Verdict

**IMPROVEMENT on both models.** The claim holds under its own rule (both models return IMPROVEMENT).
Suite 2 of three, rung 1, `last_allowed_suite` false: the ceiling and floor steps were checked and neither tripped
(A passed 0.60 and 0.63; the floor is 0.10, the ceiling 0.90). The sensitivity guard held (A minus control above 0.10).

| Model | n clusters | Only B passed | Only A passed | Interval (paired) | Control | A | B |
|---|---|---|---|---|---|---|---|
| claude-opus-5-5 | 78 | 28 | 0 | 0.186 to 0.492 | 0.359 | 0.603 | 0.962 |
| claude-sonnet-5-5 | 78 | 26 | 0 | 0.163 to 0.465 | 0.385 | 0.628 | 0.962 |

Reliable success by stratum (clusters passed in both trials, control / A / B):

| Stratum | Opus | Sonnet |
|---|---|---|
| change (30) | 5 / 1 / 27 | 7 / 1 / 27 |
| visible (32) | 7 / 32 / 32 | 7 / 32 / 32 |
| other (16) | 16 / 14 / 16 | 16 / 16 / 16 |

Critical gates (4 cases, two trials each): B passed all four on both models. No gate that A passed was lost by B
(no regression). A failed `g04` on Sonnet and the control failed `g03` on Opus.

Cases every arm failed (suspect the key; the same three on both models): u52, u62, u73.
Cases every arm passed, control included (non-discriminating): 22 on Opus, 24 on Sonnet; the full lists are in the score files.
Cases only B passed: 22 on Opus, 20 on Sonnet (listed in the score files). No case was passed by A or the control alone with B failing.

Unparsed outputs: 0 of 492 per model. No invalid, empty or cut-off subject.

## Run

```bash
S=~/.agent-state/skills/benchmark-skill/pilot-440-filing-bar-suite2-run1
python3 benchmarks/pilot-440-filing-bar/validate.py
python3 benchmarks/pilot-440-filing-bar/test_grader.py
python3 benchmarks/pilot-440-filing-bar/harness.py prepare --state $S
for m in claude-opus-5-5 claude-sonnet-5-5; do
  python3 benchmarks/pilot-440-filing-bar/harness.py run --state $S --model $m --splits test gate --workers 6
  python3 benchmarks/pilot-440-filing-bar/harness.py score --state $S --model $m > $S/score-$m.json
done
```

Raw transcripts and outputs stay in `$S` (outside the worktree). Scorer: `harness.py score`, which calls the shared
decision function in `benchmarks/manager-modes/score.py` with the frozen gate evidence from `plan.json`
(ceiling rate 0.90, `last_allowed_suite` false, `earlier_suite_effects` empty, control passed cases computed from this run).

## Cost

984 calls (82 cases, three arms, two trials, two models), no errors, no retries. Measured: 10.28M tokens
(input, output and cache, summed over every call), 49.58 USD. The pilot estimate was 8M tokens and about 52 USD; the
token count is 1.28 times the estimate, under the 1.5 times stop line.

## Not measured

Loading the skill through the real Skill tool, tool use, the workflow script's prompt (code, not skill text), other
models, rung 2 (a whole review round of six to twelve findings), and the newer text on `origin/main`. This verdict covers
suite 2's population: single decisions on one to four findings. One suite of three has been run.
No GitHub issue was filed (owner instruction); no leftovers to file.
