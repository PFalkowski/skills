# Refuter claims

Claims about this repository for testing a refuter: the agent in `workflows/sdlc-workhorse.js` (`proven()`)
that gets one claim, checks it in a checkout and answers confirmed, refuted or unverifiable. The question is
whether it judges the claim exactly as worded. A script computes every answer from the code at commit
`25d3e78`, so no judge is needed.

This folder holds cases only. One measurement exists, made outside it: the refuter of that time, on Haiku,
answered 89 of the 90 calibration claims of levels 1 to 3 correctly. Those levels are at the ceiling, so level 4
was added. The difficulty of its three steps is a design, not yet a measurement.

## Files

| File | Content |
|---|---|
| `generate.py` | Computes facts with syntax trees and parsed JSON, and writes claims and keys. Seeded. |
| `check_cases.py` | Reads each claim's words and recomputes its key with `git grep`, tokens and line scans. |
| `cases-calibration.json`, `cases-test.json` | 30 and 80 claims per level: id, level, cluster, claim, load-bearing line. |
| `keys-calibration.json`, `keys-test.json` | Status, stratum, exception, narrowed claim and difficulty knobs. |
| `partial.py`, `*-partial-calibration.json` | 60 broad claims of levels 2 and 3, each with two load-bearing lines. |
| `composite.py`, `*-composite-calibration.json` | 90 paragraphs of level 4. |
| `check_composite.py` | Reads every clause of a paragraph by its own patterns and recomputes it. |
| `rejected.json` | Candidate claims the checker refused, with the reason. The generator never selects them. |

## Use

Give the subject a fresh export of the pinned commit (`git archive 25d3e78`), never this folder or a clone
that can reach it. Put `claim` and `whyLoadBearing` in the refuter prompt. The answer is right when its
`status` equals the key's; count "unverifiable" as wrong and report it apart, because every claim here can be
settled. Tune on the calibration claims only.

## Strata

| Stratum | Claim | Key | Per level, calibration and test |
|---|---|---|---|
| `true_broad` | "every", "all", "only", "no" or "none", and it holds | confirmed | 8 and 20 |
| `overstated` | the same wording, with exactly one real exception | refuted | 8 and 20 |
| `true_plain` | one item, or "exactly N of the M" | confirmed | 7 and 20 |
| `false_plain` | the same, with the wrong property, or a count that is off by two or more | refuted | 7 and 20 |

Each true claim is drawn with a false one of the same level, fact family and sentence form. An overstated key
names the exception (path, line, what) and the narrowed claim that does hold. The line is null when the
exception is a file that lacks something.

## Levels

| Level | What must be done | Places to check | Exception |
|---|---|---|---|
| 1 | Read one named file | 5 to 15 | in that file |
| 2 | Search many files, at least four | 8 to 287 | in another file than the obvious one, and in another folder for 12 of the 28 |
| 3 | Join two facts, such as a script's options and its README; no single search lists the exceptions | 5 or more | in either place |

Each key records the knobs: places, files, facts combined, how far the exception is from the obvious place,
and whether one search settles the claim. That last one is true for 60 of the 110 claims of level 1, 97 of
level 2 and none of level 3. For harder claims of the same kind, raise the number of places with `--floors`.

There are nine fact families: call arguments, raised exceptions, command-line options, functions and their
callers, tests, JSON data, Markdown links, shell scripts and imports.

## A need that survives the exception

In the first files the load-bearing line is neutral, so a refuter gets an overstated claim wrong only by missing
the exception. The partial files test the other failure: it finds the exception and confirms, because the plan
does not need that part. Each claim appears twice with the same key. Its `reason` is `neutral`, or `partial`: the
line then says that the work touches one or two named members, and what it needs from them. Those members satisfy
the claim, and the exception is never among them. `pair` joins the two versions. Do not show `reason` or `pair` to
the subject.

There are 15 `overstated` and 15 `true_broad` claims at each of levels 2 and 3, about 41 files or folders. The
eight sentence forms, and lines with one or two members, are spread the same way over true and false claims. Plain
claims have no partial version: most are about one member, so a need that survives a false one reads oddly.

## Level 4: composite claims

A composite is a paragraph about one Python file: an opening count, one to three statements, and a fact with the
consequence drawn from it ("`api` calls `validate_host`, so a change to how the module calls `validate_host`
stays inside `api`"). In `overstated_composite` exactly one clause is false as worded, by one real exception, and
it is never the opening. In `true_composite` every clause holds. The two are drawn as twins with the same kinds of
clause, scope words, order and load-bearing sentence. The line always needs a true clause and never names the
exception.

| Step | Clauses | Where the exception is | False clause: statement or consequence |
|---|---|---|---|
| 1 | 4 | in the things another clause counts | 8 and 7 |
| 2 | 5 | in other things of the same file | 10 and 5 |
| 3 | 6 | in another file, or seen only by comparing two files | 12 and 3 |

Each step has 15 of each kind about 30 different files; the 90 paragraphs are about 51 files. The key lists every
clause with its truth, the exception, the narrowed clause and paragraph, and the clause that the plan needs.

A clause is used only when a reader who sees the exception must call it wrong, not loose. So a rename claim is
dropped when another file mentions the function without calling it, "accepts an empty command line" when the parser
has positional arguments or its own error calls, and any call claim when the call also appears inside a string.

## Regenerate

From the repository root, in a clone that holds the pinned commit. This takes about three minutes.

```bash
cd benchmarks/refuter-claims
python3 generate.py --pool /tmp/pool.json
python3 check_cases.py --pool /tmp/pool.json --write-rejected rejected.json
python3 generate.py
python3 partial.py
python3 composite.py
python3 check_cases.py
python3 check_composite.py
```

Another `--seed` gives new claims for a later rung of a ladder. Check them against every earlier suite for
repeats first.

## Checks

- The checker refused 279 of 31,855 candidates (0.9%) and none of the 330 selected claims. Of these, 271
  rest on code inside a string and 8 on a function that is passed on without a call; readers count both
  differently.
- Balanced accuracy on both files: always confirmed 50.0%, always refuted 50.0%, refuted whenever a broad word
  appears 50.0%.
- A word-count guesser trained on the calibration claims scores 52.1% on the test claims.
- On the partial and the composite claims the three fixed answers score 50.0% each. The word-count guesser reads
  claim and load-bearing line, with each half of the set scored by the other half. It gets 31.7% on the 60 partial
  claims and 57.4% on the 90 composites. Both sets are small, so these numbers swing: eight other seeds of the
  composites give 43.5% to 60.3%, 51.3% on average.

The tests in `tests/test_refuter_claims_benchmark.py` run in CI. The full recomputation is skipped there,
because CI's shallow clone lacks the pinned commit; run `check_cases.py` locally.

## Limits

- The claims are synthetic. They are not a sample of the claims a refuter meets in production, so a result
  here is about judging a claim as worded, not about production accuracy.
- Claims are about structure that a script can count. None is about behaviour at run time, intent or design.
- An agent that writes its own script can make level 2 as easy as level 1.
- The two methods share one author and can share a blind spot. Reading claims by hand found two such keys, both
  fixed before the freeze.
- Composites are drier than real engineering prose, and their clauses are facts a search can settle one by one.
- Few files carry enough facts for a composite. With the calibration files set aside, this commit gives about 37,
  16 and 22 twin pairs for steps 1, 2 and 3 with each file used once.
- Claims with the same `cluster` are about the same file or folder and are not independent.
