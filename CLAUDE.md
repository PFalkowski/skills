@templates/CLAUDE.md
@templates/autonomy.md

# This repository is public
Everything here is world-readable, commits, branch names, PR text and comments included. Never name a private repository or anything that identifies one: its issue or PR numbers, paths, product or domain. Say "the managed repo" or "one lifecycle run" instead, and keep only counts that show scale.

# Changing a skill
A new skill, or a change to what a skill, agent or workflow prompt tells an agent to do, merges only when a benchmark proves its claim; without that proof it is not needed. Run it with [benchmark-skill](benchmark-skill/SKILL.md), arm A the current text (no skill for a new skill) and arm B the new text:

1. Before editing, name the claim and declare the difficulty levels and how many suites you may run; alpha is split over them. Score the whole job: cases the old text handles and a run with no skill fails, and cases that need the change.
2. Find the difficulty without B: run A and the no-skill control on the cheapest model first (Haiku, Sonnet, then production's) and take the first whole level where A passes 20 to 60%, or 40 to 80% for a same-behaviour claim ([METHOD.md](benchmark-skill/METHOD.md)).
3. Size the run with `efficient.py plan`, then freeze fresh cases, keys and trial count. Grade by script or by a judge calibrated as [JUDGING.md](benchmark-skill/JUDGING.md) describes.
4. Run A again beside B. A claimed gain needs IMPROVEMENT: the interval of B minus A lies above 0. The same behaviour at lower cost needs NO_MEANINGFUL_CHANGE or IMPROVEMENT, plus a saving declared before the run and then measured. Every other verdict blocks the PR. Another try is a declared suite on fresh cases; after the last, revise the change or drop it.
5. If production uses another model, run it too, sized by METHOD.md. There only an interval below 0 blocks.

Put the verdict, the effect and interval per model and stratum, the counts, the run command and what was not measured in the PR. An edit is exempt when it only fixes a typo or a link, or corrects a statement about the code that a run or a test proves wrong, without changing what an agent is told to do; put that proof in the PR. A rewrite or a shortening is not exempt.
