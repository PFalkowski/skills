@templates/CLAUDE.md
@templates/autonomy.md

# This repository is public
Everything here is world-readable, commits, branch names, PR text and comments included. Never name a private repository or anything that identifies one: its issue or PR numbers, paths, product or domain. Say "the managed repo" or "one lifecycle run" instead, and keep only counts that show scale.

# Changing a skill
A change to what a skill tells an agent to do merges only when a benchmark proves what it claims; without that proof the change is not needed. Before editing, name the claim and freeze the cases with [benchmark-skill](benchmark-skill/SKILL.md). A claimed gain needs an IMPROVEMENT verdict on that outcome. A claim of the same behaviour at lower cost, such as a shortening, needs NO_MEANINGFUL_CHANGE and the measured saving. Every other verdict blocks the PR: grow or redesign the suite, revise the change, or drop it.

Make the suite able to decide before the scored run. Pilot it, then size the cluster count so the claimed effect can clear the margin ([METHOD.md](benchmark-skill/METHOD.md) § Primary metric and uncertainty, § Ceiling and floor effects). Run it on the model that runs the skill in production. Keep it repeatable: frozen cases and keys, a fixed trial count, scripted grading, and the run command in the PR. Put the verdict, the counts and what was not measured in the PR. An edit that only fixes a typo or a link is exempt; a rewrite or a shortening is not.
