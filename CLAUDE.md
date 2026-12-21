@templates/CLAUDE.md
@templates/autonomy.md

# This repository is public
Everything here is world-readable: commits, branch names, PR text and comments included. Never name a private repository or anything that identifies one — its issue or PR numbers, paths, product or domain. Say "the managed repo" or "one lifecycle run" instead, and keep only counts that show scale.

# Comments
Zero comments in code: express in code what you would put in a comment. Tests allow AAA markers only (`# Arrange`, `# Act`, `# Assert`). Anything worth documenting goes in an ADR, PRD or the commit/PR description; git holds the rest.

# Changing a skill
A behaviour change merges only when a benchmark proves it. Name the claim and freeze the cases per [benchmark-skill](benchmark-skill/SKILL.md), the current text as arm A and the changed text as arm B. Score the skill's whole job on a mix of cases the old text handles, cases a no-skill run fails, and cases that need the change; a suite of only the new behaviour ends in a floor effect. A claimed gain needs IMPROVEMENT. A claimed shortening — same behaviour, lower cost — needs NO_MEANINGFUL_CHANGE or IMPROVEMENT, plus a saving declared before the run. Any other verdict blocks the PR. A larger or redesigned suite is a new frozen experiment on fresh held-out cases, within the rung cap declared before the first run.

Make the suite able to decide before the scored run: pilot it, then size the independent cases so the claimed effect clears the margin ([METHOD.md](benchmark-skill/METHOD.md) § Primary metric and uncertainty, § Ceiling and floor effects). Subjects run as Sonnet sessions by default; when the skill runs on another model in production, that model is a factor on a declared subsample, and the claim covers only what was measured. Keep it repeatable: frozen cases and keys, a fixed trial count, grading by script or by a judge calibrated as [JUDGING.md](benchmark-skill/JUDGING.md) describes, and the run command in the PR. Put the verdict, the counts and what was not measured in the PR. A typo or link fix is exempt; a rewrite or shortening is not.
