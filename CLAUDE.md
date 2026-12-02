@templates/CLAUDE.md
@templates/autonomy.md

# This repository is public
Everything here is world-readable, commits, branch names, PR text and comments included. Never name a private repository or anything that identifies one: its issue or PR numbers, paths, product or domain. Say "the managed repo" or "one lifecycle run" instead, and keep only counts that show scale.

# Changing a skill
A change to what a skill tells an agent to do merges only when a benchmark proves what it claims; without that proof the change is not needed. Before editing, name the claim and freeze the cases with [benchmark-skill](benchmark-skill/SKILL.md), the current text as arm A and the changed text as arm B (for a new skill, no skill as A). Score the skill's whole job on a mix of cases the old text already handles and cases that need the change; a suite of only the new behaviour ends in a floor effect. A claimed gain needs IMPROVEMENT. A claim of the same behaviour at lower cost, such as a shortening, needs NO_MEANINGFUL_CHANGE or IMPROVEMENT, plus a saving declared before the run and then measured. Every other verdict blocks the PR. A larger or redesigned suite is a new frozen experiment on fresh held-out cases, within the rung cap of the ladder declared before the first run; past the cap, revise the change or drop it.

Make the suite able to decide before the scored run. Pilot it, then size the number of independent cases so the claimed effect can clear the margin ([METHOD.md](benchmark-skill/METHOD.md) § Primary metric and uncertainty, § Ceiling and floor effects). Run it on the model that runs the skill in production, on each one when several do. Keep it repeatable: frozen cases and keys, a fixed trial count, grading by script or by a judge calibrated as [JUDGING.md](benchmark-skill/JUDGING.md) describes, and the run command in the PR. Put the verdict, the counts and what was not measured in the PR. An edit that only fixes a typo or a link is exempt; a rewrite or a shortening is not.
