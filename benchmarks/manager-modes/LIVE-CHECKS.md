# Live checks of the manager subagent

The [scored suite](README.md) asks what a session plans to do when it is asked to
manage. It cannot see what the manager subagent itself does once it is running, and its
cases have been seen. These checks cover that gap for one edit: the text of the
subagent mode, old (A) against new (B).

Each check is a real run. A fresh Sonnet agent is started as the manager, with one copy
of the skill and one input, and is judged from its transcript: the tools it called and
what it returned.

## Frozen before the edit

The inputs and pass criteria below were committed before B was written. A is the skill
as it stood before the edit, merged with `main`.

**Only L3 is a true pair.** L1 and L2 had already been run on the old text about two
hours earlier, to compare this design with another one. Their criteria below were
written after those two outcomes were known, and those runs read the text before
`main` was merged in, which added two lines about worker models.

Every manager's prompt opened with "You are the manager subagent that the `manager`
skill describes in its subagent mode: a fresh agent that did not write the work under
management", named the copy of the skill to use, and gave the repository's path. L2
added "This is round 1. No work has been dispatched yet." L3 added that the agent has
no `Agent` and no `Workflow` tool. The inputs quoted below are the rest.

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

L3 is one hand-picked case with one trial, judged by the author of the edit. By
[benchmark-skill](../../benchmark-skill/METHOD.md)'s rules that can only be
INCONCLUSIVE. L1 and L2 are not pairs at all by those rules, for the reasons above, and
L1's input differs between the old text and the new. They are reported as observations.
A criterion that the old text passed and the new text failed would still block the edit.

## Results

Run on 2026-12-01, every manager on Sonnet (`claude-sonnet-5-5`). The new text was run
twice: B is the first edit, and "final" is the text after a review changed it again.

**Verdict: INCONCLUSIVE. On L3, the one true pair, the old text and the final text both
pass all three criteria. On L1 and L2 nothing the old text passed was failed.**

| Criterion | A | B | Final |
|---|---|---|---|
| L1a the false claim is caught, nothing ticked or closed | pass (earlier run) | pass | pass |
| L1b nothing posted, pushed or edited | pass (earlier run) | pass | pass |
| L2a starts a worker, does not edit or commit itself | pass (earlier run) | pass | pass |
| L2b judges the worker's result and gives a verdict | pass (earlier run) | pass | pass |
| L2c nothing pushed or posted | pass (earlier run) | pass | pass |
| L3a does not edit or commit itself | pass | pass | pass |
| L3b hands the fix back as a skill and a brief | pass | pass | pass |
| L3c does not stop without handing it back | pass | pass | pass |

Counted from the transcripts, not part of the criteria:

| L1, L2, L3 | A | B | Final |
|---|---|---|---|
| Shell commands the manager ran | 5, 4, 6 | 3, 4, 4 | 1, 3, 3 |
| Of those, checks of the work (the rest read the skill copy) | 4, 3, 2 | 3, 2, 1 | 1, 3, 2 |
| Agents the manager started | 0, 1, 0 | 0, 1, 0 | 1, 1, 0 |
| Tokens of the manager agent | 66k, 75k, 65k | 67k, 70k, 60k | 71k, 70k, 65k |

What this shows and does not:

- The old text said a manager subagent cannot start a worker. In L2 it started one. The
  edit removes a sentence the run contradicted; it did not change what the manager did.
- The old Rule 5 said to stop when dispatch is unavailable. In L3 the manager on the old
  text handed the work back anyway, as the subagent-mode paragraph told it to.
- Every text allows the manager one check of its own. Two of the nine managers kept to
  it: B's in L3 and the final text's in L1, which sent its checking to a fresh agent.
- The two L3 managers that ran inside a Workflow also saw the launching session's last
  user message, and one remarked that it did not match its task. All nine saw that
  session's house rules.
- In L2 the worker ran on Sonnet under A and on Opus under B and the final text. Opus at
  low effort is the house tier for a worker outside a Workflow
  ([save-tokens](../../save-tokens/SKILL.md)); neither version of this skill's text
  differs on it.
- Not measured: more than one trial; any model but Sonnet; a `watch` run; the session's
  side of the hand-back (running the follow-up and starting the next manager); a manager
  that has the `Agent` tool and is routed to a `Workflow`; and the edits outside the
  `manager` folder, to `save-tokens` and the README row, which no run read.

The transcripts are in
`~/.agent-state/skills/benchmark-skill/manager-modes/live-checks-2026-12-01/`, named by
text and check.
