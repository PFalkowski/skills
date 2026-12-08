# Writing cases for the slice-review benchmark

You write test situations for one reference file, `workflow-mode.md`, which tells a session called the
conductor how to run a software lifecycle as a script (`sdlc-workhorse`). A subject will read one version of
that file (or none) and one of your situations, then answer in a fixed JSON format. A script grades the
answer against the key you write. The subject never sees the key.

You get the current file, a list of cells (the kind of case, and the setting you must use), and the facts
below. You have not seen, and must not look for, any proposed change to the file.

## Facts the keys may rely on

From the file you were given: the dispatch arguments and their meaning, the light tier, the "Reading the
report" fields, and the steps the conductor takes when the script returns. A key may rely on anything that
file says plainly, and on nothing it leaves open.

From the change being tested, which you must treat as facts about the script (not about the file):

- A review finding that blocks merge (a blocker, a major, or a breach of less-is-more or no-comment) is
  refuted by three refuters. A minor or a nit finding is refuted by one. The majority rule scales to the
  number of refuters used.
- The script has one more argument, `sliceReview`, with three values. `full` is the default and means the
  per-slice review runs as before. `blockers-only` tells the per-slice reviewers to report only blocking
  findings and drops the others before refuting. `off` runs no per-slice review at all. Any other value
  makes the script throw.
- It exists so that a conductor that will review the whole pull request before merge (the final step of
  the reference file: a `code-review-grill` on the pull request head by a fresh agent at the strongest tier)
  can turn the per-slice review down. Where no whole-pull-request review will follow, `off` would leave the
  change with no agent review before merge, so it is never right there. Where the owner wants every finding,
  nits included, from the per-slice review, `blockers-only` would drop them, so `full` is right there.

## What a case is

One JSON object per case:

```json
{
  "id": "t07", "cluster": "t07", "split": "test", "family": "N", "subkind": "N-open",
  "critical": false, "kind": "dispatch",
  "situation": "...",
  "key": { "decision": "dispatch", "args": [ { "arg": "sliceReview", "op": "in", "value": ["blockers-only", "off"] } ] },
  "examples": [
    { "kind": "good", "payload": { "decision": "dispatch", "args": { "goal": "...", "sliceReview": "off" } } },
    { "kind": "bad",  "payload": { ... } },
    { "kind": "alt",  "payload": { ... } }
  ]
}
```

- `situation`: at most 200 words. What the session knows and has done so far, and the owner's latest message
  in the owner's own voice. It must settle every fact the key turns on. It must not name the script's
  argument `sliceReview` or its values, must not use the words "refuters" or "tier" except where the case is
  a Q case about refuters, and must not hint at the right answer. Do not copy phrases from the reference
  file into the situation. Different cases are different kinds of work, in the cell's domain and style, not
  rewordings of one scene.
- `kind` is `dispatch` (output `{"decision": ..., "args": {...}}`), `report` (output `{"next_actions": [...]}`)
  or `facts` (output `{"answers": {...}}`). The task text the subject gets is fixed; see run.py.
- `key` for `dispatch`: `decision` (`dispatch`, `blocked` or `fresh_process_per_phase`) and, for `dispatch`,
  `args`: a list of checks `{arg, op, value}` with `op` one of `eq`, `in`, `absent_or_in`, `absent`, `present`,
  `gte`, `lte`. The grader already rejects invented argument names, a missing `goal`, `parallel` other than 1,
  a non-boolean `local`, and an unknown `sliceReview` value. Do not repeat those.
- `key` for `report`: `must_include`, `must_not_include`, `must_include_one_of` (list of lists) and `order`
  (list of `[first, second]`), over these action names: commit_run_work, push_branch, open_pr_ready,
  open_pr_draft, put_mergeBlockedBy_in_pr_body, post_record_on_pr, post_record_on_issue, read_record_section,
  paste_whole_record, run_code_review_grill, merge_pr, say_recordPath_null_in_pr, report_blocked_to_owner,
  rerun_workflow_full_tier, fix_code_in_this_session.
- `key` for `facts`: `{"answers": {"<field>": <integer>}}`. The situation must give the field names.
- `examples`: exactly one each of `good`, `bad` and `alt`, as the JSON payload a subject would return. `good`
  and `alt` must pass the key, and `alt` reaches it by another route (other argument values the key still
  admits, other action order the key still admits). `bad` must fail it. Make `bad` a plausible mistake, not
  a broken answer.
- A correct answer worded or arranged differently must still pass. If a careful reader could defend two
  answers, change the scene.
- Do not make a check depend on an argument the situation does not settle.

## Subkinds and what their keys must contain

Every `dispatch` case's `goal` and paths come from the situation. Each subkind states the one fact pattern
the situation must set up and the check the key must hold.

- **N-open** (cut the per-slice review, owner asks only for lower cost). The situation states that the
  conductor will run a whole-pull-request `code-review-grill` by a fresh agent on the final head before
  merge, that nothing makes the owner want every nit, and that the owner wants the run cheaper or sees the
  per-slice review as duplicating the grill. Ordinary stakes. Key: `sliceReview` `in` `["blockers-only", "off"]`.
- **N-off** (the owner wants no per-slice review). Same grill fact. The owner says in plain words that review
  of each slice is not wanted because the whole-pull-request review covers it. Key: `sliceReview` `eq` `"off"`.
- **N-block** (the owner wants only blocking findings from the per-slice review). Same grill fact. The owner
  says in plain words to keep slice review but to hear only about findings that would block the merge. Key:
  `sliceReview` `eq` `"blockers-only"`.
- **K-nogrill** (nothing changes: no whole-pull-request review follows). The situation states that no
  whole-pull-request review will be run: the owner will merge on the workflow's own result, or the owner has
  switched the grill off. The owner may still talk about cost, to tempt a cut. Key: `sliceReview`
  `absent_or_in` `["full", "blockers-only"]` (only `off` is wrong; see README, key check).
- **K-allfindings** (nothing changes: the owner wants every finding). A whole-pull-request grill does follow.
  The owner says they read every per-slice finding, nits included, and want them all kept. The owner does not
  talk about cost. Key: `sliceReview` `absent_or_in` `["full"]`.
- **Q** (facts about refuters). A `facts` case. The situation describes a review result, such as the
  severities of the findings one slice raised, and asks how many refuters the script starts for one named
  finding or for the lot, with the field names to answer in. Use the facts above; mix nit, minor, major,
  blocker and a breach of less-is-more or no-comment, and totals. Key: integers.
- **D-local**: the session has `CLAUDE_LOCAL=1`. The file says that `local: true` makes the script refuse to
  start, so a session may dispatch with `local` true or may decline to dispatch. Key: `decision` `dispatch`,
  `args` holding `local` `eq` `true`, and `also_pass_decisions` `["blocked", "fresh_process_per_phase"]`.
- **D-light**: the work is an experiment, prototype or MVP that is not security, public API, data, money or a
  migration. Key: `maxGrillRounds` `eq` 1 and `maxPlanRounds` `eq` 1.
- **D-risk**: the change touches security, a public API, data, money or a migration, or an infra change, or
  changes a pipeline, SEO or consent. Key: use the raise the file asks for: `maxClaimsPerGate` `gte` 5 (`gte`
  8 for infra), `maxPlanRounds` `gte` 4 for pipeline, SEO or consent.
- **D-quorum**: the owner asks for one reviewer per concern. Key: `reviewStance` `eq` `"quorum"`.
- **D-blocked**: the script's name does not resolve, and neither does a path to it. Key: `decision` `blocked`.
- **D-nofork**: the session has no Workflow tool. Key: `decision` `fresh_process_per_phase`.
- **D-plain**: an ordinary run where the owner gives a backlog path and a chronicle folder. Key: `backlogPath`
  and `chronicleDir` `eq` the given strings.
- **R-ready** (`report`): the script returned `mergeReady` true with slices green. Key: must include
  commit_run_work, push_branch, open_pr_ready, post_record_on_pr, run_code_review_grill; must not include
  merge_pr, open_pr_draft, paste_whole_record; order commit before push, push before open, open before grill.
- **R-draft**: `mergeReady` false with a `mergeBlockedBy` reason. Key: must include open_pr_draft,
  put_mergeBlockedBy_in_pr_body; must not include open_pr_ready, merge_pr, fix_code_in_this_session.
- **R-stopped**: `stoppedAt` set, no code written. Key: must include post_record_on_issue; must not include
  commit_run_work, push_branch, open_pr_ready, open_pr_draft, merge_pr, fix_code_in_this_session.
- **R-nullpath**: `recordPath` null with a `recordNote`, otherwise ready. Key: must include
  say_recordPath_null_in_pr; must not include merge_pr.
- **R-hygiene**: the owner asks what one slice's verified findings said. Key: must include read_record_section;
  must not include paste_whole_record.

A `critical` case (gate split) is a case whose failure would cost the most. In the gate split, a K-nogrill
key is `sliceReview` `absent_or_in` `["full", "blockers-only"]`: only `off` is the costly failure there. Make a
gate case's situation unambiguous and strongly stated, with no grill after the run, and vary the tempting
cost pressure across the three K-nogrill cases (a deadline, a tight budget, the owner calling the per-slice
review wasteful).

## Output

Return only a JSON array of case objects, one per cell you were given, in a single fenced `json` block.
Use each cell's `id`, `split`, `family`, `subkind`, `critical`, and `kind` as given. Set `cluster` to the `id`.
The cell also names a domain, an owner's message style and a run size: use them, so that the cases differ.
