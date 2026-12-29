# Brief of the version pool, and what its author saw

Written on 2026-12-29 for issue 608, by one agent (Claude Opus 5.6), which also wrote the code of this folder.

## The brief

- One bank of facts, descriptions and sentences. A seeded script draws the calibration sample and the test split from it, at random. The two parts share no case, no background entity and no stated fact.
- Three levels of the same five-session workload. L1: the request names the fact in its stored words and says it is on file. L2: the request asks for a config file whose field is described by its role, with no memory cue. L3: like L2, and the request shares no content word with the stored wording, checked by `validate.py`.
- Fresh subjects and fresh sentences: nothing copied from the earlier pools. The code checks that no request repeats an earlier one.
- Every need request says that the file goes into the working folder. No prompt says "needs its own" or "Notes for the session" (the faults of issue 608).
- A separate set of sessions that start with `/memory-palace` and a request in plain words: save, recall, forget, or nothing.

## What the author saw before writing the cases

- Issue 608 and its comments, the value-bench code and READMEs, `memory-palace/RESULTS.md` and part of `CALIBRATION.md`, so the aggregate results of version A and the diagnosis of why it failed.
- The earlier bank and generators (`memory-palace/cases/author/`), and a few cases of the earlier sealed split.
- The arms' store formats, because the same agent worked on the adapter.
- The headings, the frontmatter and the first command example of `memory-palace/SKILL.md` on main.

## What the author did not open

- The pull requests, branches or text for issues 606 and 607, so no wording of version B.
- Any transcript, and any per-case result of version A.

So the author was independent of version B, but not blind to the arms or to version A's results. This is a statement; the repository cannot prove it. The checks in `pool.py` and the reproducible draw are what can be checked.
