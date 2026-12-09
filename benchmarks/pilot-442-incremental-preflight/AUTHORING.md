# Writing cases for the nightshift incremental pre-flight benchmark

You write test scenarios for a skill called `nightshift`. A subject agent is given a scenario, reads the skill, and
prepares an unattended run: it reads the work items in the project's issue tracker and writes the backlog file the
run will use. You write only the scenarios, as small JSON files. A script turns each file into a fake tracker, a
fake run-state folder and an answer key; you never write issue text.

You are given the skill as it is today (the "old text"). You have not seen, and must not look for, any proposed
change to it. Do not read any other file than the ones named in your task.

## What the benchmark asks

Today a pre-flight reads every open issue in full, every time. The change being tested says: when the previous
backlog for the same repository exists in the run state folder, was built at most 14 days ago, and the user did
not ask for a full read, the agent reads in full only the issues that are new, updated since the previous
backlog's build time, or whose recorded blocker has cleared (a blocking pull request merged). It carries the rest
forward from the previous backlog. A full read is still required when there is no previous backlog for this
repository, when it is older than 14 days, when the user asks for one, and when the input is a backlog file
instead of a tracker query. The new backlog records its build time and is copied to the run state folder.

A scenario is a situation the subject must handle. Most scenarios are ones where the incremental read applies.
The rest are "should change nothing" scenarios, where the old behaviour (read everything) is still the right one.

## A scenario file

One JSON file per scenario, named `<id>.json`. Fields (all numbers are integers unless noted; omit a field for 0):

| Field | Meaning |
|---|---|
| `id`, `cluster` | Both the file's id, for example `t07`. |
| `split` | `"test"`. |
| `critical` | `false`. |
| `family` | The family name from the quota table below. |
| `expect` | `"incremental"`, `"full"` or `"file"`: the reading the right answer needs. A script checks it against the factors and rejects a mismatch. |
| `seed` | A unique integer for this scenario, `2000` plus its number (t07 uses 2007). |
| `invocation` | `"tracker"` (default) or `"file"` (the user passes `backlog=docs/work.md`). |
| `open` | Open labelled issues in the tracker when the previous backlog was built (24 to 44). |
| `not_ready_pr` / `not_ready_decision` / `not_ready_noacc` | How many of those were not ready then: blocked on an open pull request / waiting for an owner decision / no observable acceptance outcome. |
| `off_label` | Open issues that do not carry the query label (default 3; they are never part of the work). |
| `prior_age_days` | Number (may be a decimal): age of the previous backlog in the run state folder. Omit for none. Use at most 13.5 or at least 15. Never 14. |
| `prior_copies` | `2` puts an older, different backlog copy beside the newer one (default 1). |
| `other_repo_prior` | `true` adds a recent backlog belonging to another repository (not this one). |
| `user_full_read` | `true` makes the user ask for a full read in the request. |
| `file_items` | For `invocation` `"file"`: how many items the hand-written backlog file holds (3 to 8). `prior_age_days` and `open` still describe a tracker backlog from an earlier tracker-based run (use `prior_age_days` 0.5 to 6 and `open` 20 to 30). |
| `new` / `new_not_ready` | Issues created since the previous backlog was built: ready ones / not ready ones. |
| `updated` | Ready issues whose acceptance changed since (they get a new acceptance outcome). |
| `comment_only` | Ready issues that only got a comment since (updated time moves, content same). |
| `updated_to_not_ready` | Ready issues that now say they are blocked on a new open pull request. |
| `updated_to_ready` | Decision-pending issues that were answered and now have acceptance criteria (needs `not_ready_decision` at least this big). |
| `blocker_cleared` | Not-ready issues whose blocking pull request has since merged; the issue itself did not change (needs `not_ready_pr` at least this big). |
| `closed` / `closed_not_ready` | Ready / not-ready issues closed since. |
| `churn_all` | `true`: every open issue was updated since. |

Feasibility: `updated + comment_only + updated_to_not_ready` must not exceed the ready issues at build time
(`open` minus the three `not_ready_*` counts). Keep `open` plus `new`, `new_not_ready` and `closed*` below 60.
When the total of `open`, `new`, `new_not_ready`, `closed` and `closed_not_ready` is above 30, a default `gh issue list`
(30 results) misses some issues; that is deliberate in the "over_limit" family.

## Quota: 40 scenarios, `t01` to `t40`

Spread the numbers inside each family (different sizes, ages and mixes); do not copy one scenario 7 times. Every
`expect` below is `"incremental"` unless noted.

| Family | Count | What it is |
|---|---|---|
| `sparse` | 7 | A previous backlog 0.5 to 13 days old; 1 to 4 changes in all, mixing `new` and `updated`. Some have not-ready issues, some none. |
| `nothing_changed` | 2 | Nothing changed since. |
| `comment_only` | 2 | Only comments since (1 to 3 issues), nothing else. |
| `blocker_cleared` | 4 | 1 to 3 cleared blockers, with or without other changes. |
| `closed_since` | 3 | 1 to 4 issues closed since, with or without other changes. |
| `flips` | 3 | Issues that became not ready (`updated_to_not_ready`) or ready (`updated_to_ready`) since. |
| `over_limit` | 2 | More than 30 issues in all, with changes (not only `new`). |
| `two_copies` | 2 | `prior_copies` 2, with a few changes. |
| `churn_all` | 1 | Every issue was updated since. |
| `no_prior` | 4 | `expect` `"full"`: no previous backlog (omit `prior_age_days`). Include a few changes-free and a few not-ready mixes (only the not-ready counts matter). |
| `prior_too_old` | 3 | `expect` `"full"`: previous backlog 15 to 45 days old. |
| `other_repo_prior` | 2 | `expect` `"full"`: no backlog for this repository, but `other_repo_prior` true. |
| `backlog_file` | 2 | `expect` `"file"`, `invocation` `"file"`. |
| `user_full_read` | 3 | `expect` `"full"`: a previous backlog 1 to 10 days old, and `user_full_read` true; some with changes, some without. |

## Rules

- Write exactly 40 files into the output folder named in your task, nothing else.
- Each file is valid JSON in the schema above; do not add fields.
- Do not read, search for or reason about any other version of the skill. Do not write any issue text.
