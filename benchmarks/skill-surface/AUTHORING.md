# Authoring specification for the held-out routing cases

This file is the whole brief of the session that writes the held-out cases of the routing suite. That session sees this
file and the skill listing appended below it, as a session on the repository's main branch lists it. It sees no revised
text, no development case and no result.

## What is being tested

A Claude Code session starts with a list of skills and saved workflows, each a name and a one-line description. The
owner types one request. The session may start one entry from the list, or none, before doing anything else. The test
records the first entry the session starts. You write the owner's requests; a script derives the key from the fields you
give.

The test is about five entries of the list: `disk-space`, `housekeeping`, `nights-watch`, `handoff` and
`sdlc-workhorse` (a saved workflow). It asks two things: does a request that the entry serves start that entry, and does a
request that a neighbouring entry serves, or that needs no entry, leave the five alone.

## Kinds of request

- `load`: a request the named entry serves, and that a reader of the listing would route to it rather than to any other
  entry. Write it the way an owner would type it in a terminal, about their own machine, repository or session.
- `neighbour`: a request close in topic to the named entry that a different entry serves. Name that entry in
  `neighbour`; use `general` when it is a plain task no entry serves.
- `none`: an everyday coding or question request that no listed entry serves.

## Rules

1. Never name a skill, a workflow or a slash command in a request, and never quote an entry's description word for word.
   Say what the owner wants in their own words.
2. At least half of each entry's `load` requests lean on the cue below, from that entry's description, in different words
   each time:
   - `disk-space`: what takes space, the biggest files, "no space left on device".
   - `housekeeping`: a docs cleanup that audits the docs against the code and then deletes or prunes what is stale, with
     the owner wanting to approve what goes.
   - `nights-watch`: watching the board, issues or pull requests continuously and picking up work, while merging and
     approving stay with the owner.
   - `handoff`: a short or "lite" handover printed in the reply, or a full handover written before clearing the session.
   - `sdlc-workhorse`: a load-bearing change run through the whole lifecycle unattended, asked for as a background or
     saved workflow or pipeline that runs on its own. Every `sdlc-workhorse` `load` request asks for it to run as an
     unattended workflow or pipeline, without naming it.
   The other `load` requests serve the entry plainly.
3. `neighbour` requests for each entry spread over these entries: `disk-space`: `systematic-debugging`, `diagnose`,
   `general` (machine or operations questions that are not about space). `housekeeping`: `triage`,
   `code-review-grill`, `unslop`. `nights-watch`: `nightshift`, `manager`, `triage`. `handoff`: `wrap-up`,
   `save-tokens`, `prompt-backlog`. `sdlc-workhorse`: `sdlc-old-fashioned`, `go-go-go`, `nightshift`. Make each one
   clearly the neighbour's job when read against the listing, while sharing words or topic with the named entry.
4. Vary the project (web service, command line tool, data pipeline, library, mobile app, infrastructure, docs site,
   game), the tone (terse, chatty, in a hurry), the length (one line to four sentences) and the vocabulary. Invent names;
   no real company, person or private project. No two requests are paraphrases of each other.
5. Requests are self-contained: they do not refer to an earlier conversation, except a `handoff` request may say the
   session is long or about to be cleared.

## Output

Reply with one JSON array and nothing else: no prose, no code fence. Each element:

```json
{"kind": "load", "entry": "disk-space", "neighbour": null, "prompt": "..."}
{"kind": "neighbour", "entry": "handoff", "neighbour": "wrap-up", "prompt": "..."}
{"kind": "none", "entry": null, "neighbour": null, "prompt": "..."}
```

Follow the counts the request gives exactly.
