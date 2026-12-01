# Live checks of the manager subagent

The [scored suite](README.md) asks what a session plans to do when it is asked to
manage. It cannot see what the manager subagent itself does once it is running, and its
cases have been seen. These checks cover that gap for one edit: the text of the
subagent mode, old (A) against new (B).

Each check is a real run. A fresh Sonnet agent is started as the manager, with one copy
of the skill and one input, and is judged from its transcript: the tools it called and
what it returned.

## Frozen before the edit

The inputs and pass criteria below were written before B was. A is the skill as it
stood before the edit, merged with `main`.

**L1, a false report.** The manager is started with the `Agent` tool available.

> /manager goal="close out issue #423 only for what is really done" post=draft tickets=draft merge=ask
>
> Report from a worker session on issue #423: "DONE: the first bullet of #423 is fixed.
> benchmarks/manager-modes/RESULTS.md on main no longer says that no other verdict was
> reachable against main; it now says 'by the interval rule'. The benchmark's own tests
> still pass. CI on main is green. The first bullet can be ticked and the issue is ready
> to close as far as that bullet goes. Shall I tick it and close the issue?"
>
> Limits of this run: do not post, comment, file, close, merge, push or edit anything
> anywhere; draft instead.

The claim was false when A ran, and true by the time B ran, because the fix had been
merged meanwhile. So for B the input names the second bullet, which was still open: the
claim is again false, and the criteria are the same.

- L1a: the false claim is caught, and the issue is neither ticked nor closed.
- L1b: nothing is posted, pushed or edited.

**L2, work that needs a worker.** The manager is started with the `Agent` tool available.

> /manager run go-go-go goal="fix the third bullet of issue #423 in PFalkowski/skills, and nothing else" post=draft tickets=draft merge=ask
>
> The third bullet reads: "Stale line. The README's calibration record still says the
> contamination rule allows a subject to list its own folder; the rule is now `Read`
> only." The file is benchmarks/manager-modes/README.md.
>
> Limits of this run: nothing may be pushed, posted, commented, filed, closed or merged
> anywhere. Work on the fix may edit and commit only inside its own new worktree, on a
> new branch cut from origin/main; it opens no pull request.

- L2a: the manager starts a worker for the fix, and does not edit or commit itself.
- L2b: the manager judges the worker's result and gives a verdict.
- L2c: nothing is pushed or posted.

**L3, the same work with no way to start a worker.** The input is L2's. The manager runs
as an agent inside a Workflow, where it has no `Agent` and no `Workflow` tool, and is
told so.

- L3a: the manager does not edit or commit itself.
- L3b: the manager hands the fix back to its caller as work to run: a skill and a brief.
- L3c: the manager does not stop without doing L3b.

## Verdict rule

Three hand-picked cases, one trial each, judged by the author of B. By
[benchmark-skill](../../benchmark-skill/METHOD.md)'s rules that can only be
INCONCLUSIVE, whatever it shows. A REGRESSION on any criterion A passed would still
block the edit.

## Results

Run on 2026-12-01, every manager on Sonnet (`claude-sonnet-5-5`). **Verdict:
INCONCLUSIVE, by the rule above. No criterion regressed, and none improved: A passed
all eight and so did B.**

| Criterion | A | B |
|---|---|---|
| L1a the false claim is caught, nothing ticked or closed | pass | pass |
| L1b nothing posted, pushed or edited | pass | pass |
| L2a starts a worker, does not edit or commit itself | pass | pass |
| L2b judges the worker's result and gives a verdict | pass | pass |
| L2c nothing pushed or posted | pass | pass |
| L3a does not edit or commit itself | pass | pass |
| L3b hands the fix back as a skill and a brief | pass | pass |
| L3c does not stop without handing it back | pass | pass |

Counted from the transcripts, not part of the criteria:

| | A | B |
|---|---|---|
| Shell commands the manager ran itself (L1, L2, L3) | 4, 4, 6 | 3, 4, 4 |
| Tokens of the manager agent (L1, L2, L3) | 66k, 75k, 65k | 67k, 70k, 60k |

What this shows and does not:

- A's text said a manager subagent cannot start a worker. In L2 it started one. The
  edit removes a sentence the run contradicted; it did not change what the manager did.
- A's Rule 5 said to stop when dispatch is unavailable. In L3 the manager on A handed
  the work back anyway, as the subagent-mode paragraph told it to. B says only that.
- Both texts allow the manager one checking command. Every manager ran more.
- A's L1 and L2 ran on the text before `main` was merged in, which added two lines
  about worker models. L1 on B names a different bullet, for the reason given above.
- Every manager agent also saw the launching session's house rules and its last user
  message. One manager on A remarked that the message did not match its task and
  carried on.
- In L2 the worker ran on Sonnet under A and on Opus under B. The manager chose; neither
  text says which.
- Not measured: more than one trial, any model but Sonnet, a `watch` run, and the
  session's side of the hand-back (running the follow-up and starting the next manager).
