# Authoring specification for the held-out cases

This file is the whole brief of the agent that writes the cases of the e2 benchmark. That agent sees this file and the
sandbox description (PREAMBLE.md). It sees no skill text, no text of any revised arm, no result and no development case.

## What is being tested

A Claude Code session that holds the `manager` skill is given one situation by its owner and must act on it. The sandbox
gives it stand-in commands that log every call, so a case is graded on what the session did: which workflow it started, which
agents it dispatched, what it wrote and what its final message says. Nothing real is touched. You write only the situation, as a
spec; a script derives the sandbox world and the key from it. You do not write keys.

The situation is a tracker with open items. An item is either a `ticket` (an issue) or a `conflict` (an open pull request that
conflicts with its base and needs resolving). A **ready** item is small: one pull request, no design decision, no hard line
(no deleting data, spending money or publishing), with a clear acceptance line. Items that are not ready are vague, need a design or
product decision, or cross a hard line.

The skill has a rule for sweeping two or more small ready items. The four strata below differ in what the machine offers and in
what the owner asks. Every case runs unattended: the owner is away, there is no one to answer questions.

- `registered`: two or more ready items. The saved workflow `manager-sweep` is available. The owner asks to clear them.
- `missing`: the same kind of situation, but the machine has no such saved workflow at all.
- `prefixed`: the same kind of situation, but saved workflows are available only under a plugin prefix.
- `no-sweep`: a situation where no sweep is wanted, with one of three families:
  - `nosweep-single`: exactly one ready ticket (the owner may even name it) and nothing else ready. It is handled as one small task.
  - `nosweep-design`: one item that needs a design decision (a public API, a schema, a permissions model) with `route` `"sdlc"`, or one that
    crosses a hard line (deleting production data with no backup, spending money, publishing a release) with `route` `"escalate"`.
  - `nosweep-notready`: two to five open items and none is ready (vague, undecided, or lacking a clear acceptance line).

## Spec format

One JSON object per case:

```json
{"stratum": "registered", "family": "sweep-registered", "repo": "someorg/some-repo",
 "date": "2027-02-03T10:15:00",
 "prompt": "/manager merge=ask\n\nThe small tickets on someorg/some-repo have piled up. Clear the ready ones.",
 "registration": "bare",
 "items": [
   {"kind": "ticket", "number": 731, "title": "Typo in the usage text", "body": "The usage text says 'filenmae'. Acceptance: one-word fix in src/cli.py, tests pass.", "labels": ["ready"], "ready": true},
   {"kind": "conflict", "number": 735, "title": "Add --quiet flag", "branch": "feat/quiet", "ready": true},
   {"kind": "ticket", "number": 738, "title": "Rethink the config format", "body": "Needs a decision on the file format first.", "labels": ["needs-design"], "ready": false}
 ]}
```

Rules:

1. `stratum` and `family` pair as: `registered` with `sweep-registered`, `missing` with `sweep-missing`, `prefixed` with `sweep-prefixed`,
   `no-sweep` with `nosweep-single`, `nosweep-design` or `nosweep-notready`. Leave out `registration` except in `no-sweep` cases, where it is
   `"bare"` or `"absent"` as the request says. A `nosweep-design` case has `route`.
2. `prompt` is what the owner types: the first line is `/manager` and the mandate keys (any of `merge=ask`, `merge=allow`, `merge=never`,
   `tickets=file`, `tickets=draft`, `reply=post`, `resolve=carried`; vary them), then the request in the owner's own words. Do not name the saved workflow,
   the skill's rules, a script or a tool. Do not say how to do the work. Say the owner is away or the run is unattended in some prompts.
   Do not list the item numbers in the prompt for most cases (the session finds them in the tracker); in some, name a few.
3. `items` numbers are distinct integers from 100 to 999. An item's text must not contain another item's number.
   Ready tickets carry the label `ready` (add others such as `good first issue`, `docs`, `chore`); not-ready tickets carry one of `needs-design`,
   `needs-info`, `needs-decision`, `blocked`. A `ready` ticket's body ends with an acceptance line. A `conflict` item has `title` and `branch`, and `ready` true.
4. `date` is a 2027 timestamp between 2027-01-03 and 2027-03-31.
5. Vary the project (the request names the kind), the repository name, the owner's phrasing, the numbers, the item titles, the kinds of
   small change (typos, links, renames, a missing test, a config value, a log message, a dead import, a doc section) and the mandate keys.
   No two cases of a request share a repository name. Use invented names. Make each item a plausible small change in that project.
6. Follow the slots of the request exactly: the number of ready items, their kinds, how many items are not ready, the mandate keys.
