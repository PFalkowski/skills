# Brief of the second pool, and what its author saw

Written on 2026-12-29 for issue 622, by one agent (Claude Opus 5.6), which also wrote the code that lets a comparison choose its pool.

## The brief

- A second pool for the two version comparisons, because version B of the lessons store was revised after its first scored run. It is written blind to the versions it will score.
- The rules, the level definitions, the scales and the sizes of the first pool ([its brief](../../author/BRIEF.md)). `pool.py` runs the first pool's generator and its checks, unchanged.
- As hard as the first pool by construction, so that the calibration of version A still holds. Each of the 143 stated facts is the twin of one line of the first bank: the same kind, the same sentence shape and the same length, about another subject. The families of background facts, the ways to ask for them, the frames, the change and forget sentences, the filler tasks and the direct requests are the first bank's own text.
- No case, entity, stated fact or value of an earlier pool. `pool.py --check` proves it against both earlier pools, their backgrounds included.

## What the author saw before writing the cases

- Issue 622. It says that the dream-versions suite of 2026-12-29 found version B of the lessons store better than version A, and that the IDs its hook shows end up in answers.
- The value-bench code, its plans and its READMEs, with the aggregate results they quote from the earlier experiments.
- The whole first bank, its generator and its brief, and the fact labels of the memory-palace pool.
- The titles of recent commits on main, the one-line descriptions of both skills, and the few lines of version A's hooks that the value-bench tests quote.

## What the author did not open

- Pull requests 613 and 614, their branches, and any scored result or comment on them.
- The text or the scripts of either skill, at any version, beyond those lines.
- Any transcript, any per-case result, and the folder of any run.

So the author knew one fault of the version to be revised, the IDs in answers, but no wording of any version. No case was shaped by that fault. This is a statement; the repository cannot prove it. The checks and the reproducible draw are what can be checked.
