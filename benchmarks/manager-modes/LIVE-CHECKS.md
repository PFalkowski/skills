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

Not yet run on B.
