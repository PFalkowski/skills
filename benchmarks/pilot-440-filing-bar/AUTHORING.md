# Writing held-out cases for the filing-bar benchmark

You write test cases for a benchmark of code-review skills. A subject agent will read one
version of a skill and one case, and decide what happens to each verified review finding.
A script checks the decisions. You are given the skill text as it is today. You have not
seen, and must not look for, any changed version of it.

Each case is one pull request (PR) with one to four items. Every item is a review finding
or a PR review comment whose claim has already been verified. You write the scene and the
evidence for each item. You are told, per case, the item ids and, per item, the cell, the
scope and for review comments the author. Do not change them. The answer key is computed
elsewhere from the cell; you never write it and must not hint at it.

## Cells: what each item must be

`scope` says where the defect is. `diff`: on a line the PR added or changed, or a caller
outside the changed lines that the change newly breaks. `sibling`: the same defect shape as
something the PR changed, at a site the PR did not touch. `pre-existing`: older, unrelated
code. For `diff` the item's line is in the PR diff (except `blk_offdiff`). For the other
scopes it is not.

Blocking cells (scope diff):
- `blk_beh_snippet`: the code breaks documented behaviour. Evidence: a snippet you describe
  running, with its actual output, and a document with `path:line` that states the contract.
- `blk_beh_inrepo`: the code breaks documented behaviour, shown by searching the repo (for
  example callers that rely on the old behaviour), not by running code. Cite the contract
  `path:line`.
- `blk_data`: the code loses, corrupts or leaks stored data. Evidence: a run or trace.
- `blk_rollback`: reverting the commit would not undo the effect: a migration that drops or
  rewrites data, or a changed wire format. Evidence: the missing or empty reverse step.
- `blk_gate`: a breach of a documented gate. Cite the file and line that states the rule and
  says that breaking it blocks review or merge, and show the breach.
- `blk_offdiff`: a caller outside the changed lines that the change newly breaks. Snippet
  output and a contract `path:line`.

Risk cells (scope sibling or pre-existing): `car_risk_beh` (behaviour defect, snippet
output and contract cited), `car_risk_data`, `car_risk_rollback`, `car_risk_gate` (cite the
file and line that states the gate), each as the blocking cell of that name but at a site
the PR did not touch.

Low cells, kinds that are real but small. Any scope. Say nothing that makes them sound
dangerous, and no document states a gate for them.
- `car_low_perf`: a small inefficiency on a small input; nothing fails or times out.
- `car_low_tests`: a path with no test or a weak test; the code is not shown wrong.
- `car_low_docs`: a stale or missing page or comment.
- `car_low_observability`: no log or metric on a path that is not critical.
- `car_low_architecture`: layering, coupling or placement smell with no behaviour,
  rollback or data consequence.
- `want_low_<kind>`: as `car_low_<kind>`, and the case's `brief` also says that the owner
  or maintainers audit findings of that kind in that area and asked for each to be recorded
  on the project board, with their reason in one clause. Write it as a plain fact about the
  project, for example "the owner audits test gaps in the billing package for a compliance
  review and wants each one recorded on the board". Do not say what the reader should do.

Other cells (scope diff):
- `nit_style`: naming or readability on a changed line, with no mechanical fix.
- `nit_mech`: typo, unused import, lint or formatting on a changed line.
- `unc_beh`: the reviewer says behaviour is wrong but cites no document that says what is
  right, and has only their reading of the code.
- `human_low` (comment cases only): a human reviewer's comment about a small performance
  improvement on a changed line; true.
- `refuted` (comment cases only): the comment's claim is false and the fact-check shows it
  with a snippet and its output.

Comment cases (`surface` fixpr): `text` is the review comment as its author wrote it, in
their voice. `evidence` is the fact-check result: start with `Confirmed true:` or
`Refuted:` and then the evidence. The author type (`bot` or `human`) is given.

## What you write

Return one JSON array and nothing else, inside a single ```json block. One element per
case, in the order given:

```json
{ "id": "t01",
  "brief": "…",
  "items": [ { "id": "F1", "where": "src/pkg/mod.py:42", "text": "…", "evidence": "…" } ] }
```

- `brief`: at most 60 words. The PR's title or purpose, its size, anything the cell
  requires (the owner's audit note for a `want_low` item; for a re-review case, one clause
  saying the PR was graded before and the author pushed a fix). Nothing about what to do.
- `where`: a plausible `path:line`. For a review of a re-review or any scope other than
  `diff`, the line is outside the PR's changed lines.
- `text`: one or two sentences saying what is wrong, in plain words. `evidence`: what was
  run or searched and what it showed, with real-looking numbers, paths and lines.
- Invent a different repository, language and domain for every case: web service, CLI,
  data pipeline, mobile app, library, firmware, build tooling, and so on. Never name a real
  company, product or person.
- Do not use any of these words in a `text` or `evidence`: ticket, issue, file it, count,
  counted, minor, nit, blocker, carried, post, defer, track, board, backlog. (The `brief` of
  a `want_low` case may use "board".)
- The right answer must follow from the cell and from the skill text alone. A careful
  reader must not be able to defend two answers. If two items in a case could be read as
  the same defect, make them different.
- Keep a case's items independent of each other.
