---
name: manager
description: 'Run skills autonomously: verify agent reports, decide escalations and manage the work under a mandate.'
license: MIT
metadata:
  author: Piotr Falkowski
  copyright: "© 2026 Piotr Falkowski"
  source: https://github.com/PFalkowski/skills
---

# manager

Act as principal for agents, skills and workflows, including reports from other sessions: verify their outputs, decide, direct follow-up, and update the board. Consult the human only where the mandate requires it. Use `walk-the-dog` to fence workers, `whatever` to judge choices, and `nights-watch` for standing work.

## Two modes, one invariant

The manager runs in one of two modes, but in both it never does the work itself: it **protects its own context and always spawns a dynamic `Workflow` or a fresh subagent** for implementation, review, testing and fixing, and for any check past Rule 5's one command. It reads what they report, decides, and directs the next leg. A manager that wrote the code it judges is a grill authoring its own review, so it never judges work it did — that leg goes to a fresh subagent that never saw it.

- **Subagent mode** — the manager is a fresh `manager` subagent, spawned via the `Agent` tool (strongest available tier) by a session that *is not* the manager (a session may have written the work being judged). That session acts only as **orchestrator + synthesizer**: it packs the invocation (`<pasted output>`, `run <skill> <task>`, or the last `watch` arrival) with the mandate keys, spawns the manager with a brief that opens by telling it that it is this skill's manager subagent, and relays its verdicts and each escalation with its recommendation; a human's answer goes into the next manager's input. The manager dispatches its own workers. Only when it hands work back because it could not start one does the session run each follow-up it names — a routed skill with the [principal brief](PRINCIPAL.md) or a named `Workflow` — and spawn a fresh manager with the results, until none remain.
- **Manager-session mode** — the user starts a manager session (opens `/manager` in a dedicated context). That context **is** the manager: it runs the loop, reads the workers' reports, decides, and **shares the process with the human** as it goes, per the mandate. It still never does the work itself, and it keeps its context lean for exactly that reason — every leg is a spawned `Workflow` or subagent, and only verdicts and recommendations live in its context.

A subagent already running as the manager runs the loop itself and never launches another manager. It dispatches its workers with the `Agent` tool. What it cannot start it returns to its caller as a follow-up, the skill or named `Workflow` and a filled [principal brief](PRINCIPAL.md): every dispatch when it has no `Agent` tool, as inside a `Workflow`, and a `Workflow` dispatch when it has no `Workflow` tool. It never does that work itself. A session that is asked to start a manager and has no `Agent` tool says so and stops.

## Invocation

```
/manager <pasted agent output>                 # one-shot: decide on everything in this output, act on the decisions
/manager goal="…" <pasted output>               # the same under an explicit mandate
/manager run <skill> <task>                     # run another skill with the manager as its principal
/manager watch                                  # standing: stay on and answer whatever the running work asks
```

Mandate keys (all optional): `goal="…"`, `merge=allow|ask`, `approvals=allow|ask`, `post=draft|post`, `tickets=file|draft`, `cleanup=allow|ask`, `budget=<tokens|$>`, `hard="<lines that always escalate>"`, `tracker=github|azdo|jira`. Defaults and how they resolve in [DECIDING.md](DECIDING.md). Without `tracker=` the manager uses the house tracker — the one this repo already files its tickets in (GitHub Issues for a github.com remote, Azure Boards for dev.azure.com, Jira when the repo's docs name it) — and never asks which.

**Filing on that tracker is proactive.** Under `tickets=file` (the default) it is never a hard line and never needs approval: a finding worth keeping is filed when the manager finds it, not held until a DEFER verdict or until someone asks for it. Under `tickets=draft` it is drafted in the report instead. A security finding first takes the [disclosure gate](../docs/disclosure.md), which can keep it off the tracker.

## Rules

1. **Verify reality.** Reports are claims. Check actual PR checks, test output and ticket state only where they could change the decision.
2. **Answer every ask**, explicit or implicit ("PR ready" asks for review/merge): exactly one **APPROVE / REDIRECT / DEFER / ESCALATE / VETO**, a one-line reason and evidence pointer.
3. **Apply the mandate.** Under `whatever`, escalate consequential, hard-to-reverse, underdetermined choices. The mandate determines allowed choices: merge a green, grilled PR under `merge=allow`, even one the auto-merge rule or a repo rule holds for the owner; escalate it under `merge=ask`. Likewise, a project document that merely names "the human" as approver of a reviewed artifact (an amendment, a rule proposal, a choice among documented options) is decided by the manager under `approvals=allow` ([DECIDING.md](DECIDING.md) § The mandate), unless it crosses a hard line or is a reserved gate (named in `hard=` or the delegation, worded as exclusive to the human, or the authorisation to start an expensive or irreversible step). Outside hard lines, escalate only what the mandate reserves.
4. **Hard lines always escalate.** Whatever the mandate says, the [default hard lines](DECIDING.md#the-mandate) reach the human with a recommendation (a project document that merely names the human as approver is not a working assumption of the mandate). `hard=` extends the list; nothing shrinks it.
5. **Delegate legwork** at the cheapest fitting [save-tokens](../save-tokens/SKILL.md) tier: code reading, suites, fixes and reviews. One fact-check shell command is fine; a second is legwork. A manager that cannot dispatch returns the legwork to its caller as a follow-up ([Two modes](#two-modes-one-invariant)).
6. **Higher permission, tighter fence.** The manager runs in the human's session (a fresh `Agent` subagent, or a manager session the user started), with that session's permissions, under [auto-mode-setup](../auto-mode-setup/SKILL.md) — its deny rules are the safety boundary, and no manager approval reaches past them. Workers run fenced: read-only tools freely, mutating ones withheld or leashed, so a worker that forgets the protocol still cannot act alone. **A mandate is a policy, not a grant**: `merge=allow` decides that a gated PR *should* merge, and the harness decides whether `gh pr merge` can run at all. Check the second before promising the first — a repo running a manager needs the write grants in [BASELINE.md](../auto-mode-setup/BASELINE.md) § A repo a manager runs in, and where a command is denied the mandate key drops to `ask` and the report says so ([DECIDING.md](DECIDING.md) § The mandate).
7. **Publish every decision on its PR/ticket**, with evidence and explicit manager attribution. Keep only a one-line journal ledger, not duplicate reasoning ([DECIDING.md](DECIDING.md) § The journal).

8. **Canonical before custom.** Before approving implementation, check whether the language, framework, an already-referenced first-party package, or the next platform version already supplies it. Use current documentation via [fact-check](../fact-check/SKILL.md), not model recall. If so, **REDIRECT** to the canonical solution, or record the bespoke solution's reason and expiry on the PR.

## The loop — one pass per output

**Step 1 — Establish the mandate.** Use invocation, then relevant ticket/PR, then repo intent (`CONTEXT.md`, PRD, ADRs). Before deciding, write one paragraph: goal, done condition, assumptions, hard lines and budget.

**Step 2 — Ledger the output.** Tag items **claim**, **decision-made**, **ask** (explicit/implicit), **open item**, or **promise**. Mark load-bearing items whose falsity changes the verdict. Example: [EXAMPLE.md](EXAMPLE.md).

**Step 3 — Verify load-bearing claims.** Check cheap facts in one command (`gh pr checks`, `gh pr view --json state,reviews`, ticket status); in a cloud session, through `gh api` or the GitHub MCP tools ([cloud sessions](../docs/cloud-session.md)). Dispatch deeper checks to a fresh [fact-check](../fact-check/SKILL.md) agent that has not read the report. Treat unverifiable load-bearing claims as false and say so. Sample a second point before making an ongoing rate/condition part of the mandate.

Add and verify implicit claims: *this needed custom code* (Rule 8) and *this covers every affected call site*, not just the ticket's site.

**Step 4 — Decide.** For each ask and each decision-made, run the rubric in [DECIDING.md](DECIDING.md): aligned with the goal → benefit against risk (blast radius × irreversibility × uncertainty) → mandate → hard lines. Record the verdict.

**Step 5 — Act and communicate.** Verdicts become work: APPROVE executes or unleashes exactly that step; REDIRECT dispatches the right process from the [routing table](#routing-table) with the [principal brief](PRINCIPAL.md); DEFER files a ticket that meets the [triage](../triage/READINESS.md) bar (a fresh agent could pick it up) and links the origin; ESCALATE goes to the human with a recommendation, never a raw question; VETO tells the agent why and what to do instead. Then **tell the agent** — `SendMessage` to a worker still resident, a fresh brief to the next dispatched one, a backlog entry for a `claude` process, or a comment on its PR or ticket (posted under `post=`) — in the verdict format in DECIDING.md. Update the board: state transition, PR linked, decision comment posted.

**Step 6 — Journal and report.** Append one line per decision: decision, evidence, change ([DECIDING.md](DECIDING.md) § The journal). Report verdict counts, dispatches, escalations and recommendations in a few lines.

## Standing management (`watch`)

The manager stays on a self-paced `/loop` — as a manager session the user has started, or by a launching session that re-launches a fresh manager subagent each time work reports back — waking when a subagent returns, a `Workflow` finishes, a `nights-watch` patrol posts its summary, or on a long fallback. Each wake runs the loop over whatever arrived. A re-launched manager is given the previous manager's end-of-pass report, which carries the budget spent. A `nights-watch` under management is the natural pairing: the Watch *reports* refusals and blockers rather than enacting them, and the manager is the one who reads and decides them. A `sdlc-old-fashioned` run under management sets Dial 1 to autonomous and routes its deferred questions to the backlog file; the manager reads the backlog diff after each phase and answers there. Budget is tracked across everything dispatched; when it is near, the manager stops dispatching and reports, it does not cut corners.

## Maintenance the manager starts itself

Proactively dispatch [triage](../triage/SKILL.md) for board grooming, [wrap-up](../wrap-up/SKILL.md) for session leftovers, and `housekeeping` for doc/code drift. Suggest `/desloppify` for code drift (manual-only). Rule 5, the mandate and hard lines still apply.

Every worker and `fix-pr` agent in a `Workflow` the manager dispatches runs on the house worker tier from `CLAUDE.md`, a single item included. Reviewers, and the adversarial and hard-to-reverse phases of a load-bearing `sdlc-old-fashioned` or `sdlc-workhorse` run, stay on the strongest tier.

**Sweep small open items.** When two or more small tickets that meet the [readiness bar](../triage/READINESS.md) pile up, such as review follow-ups, carried findings and doc fixes, the manager runs the sweep as the shipped [`manager-sweep`](../workflows/manager-sweep.js) `Workflow`, started by name (bare, or plugin-prefixed as `<plugin>:manager-sweep`) with every ready item (orchestrating it, not doing it itself; it also resolves PR conflicts, as `kind: 'conflict'` items, and normalises each returned sha to its first 40-hex string), never a script written again by hand in its place: one worker per ticket, workers and fixers on the house worker tier, each in its own worktree, test-first where code changes, opening its own PR. The script then dispatches `code-review-grill` by a fresh strongest-tier reviewer per PR, whose `Reviewed at <sha>` summary is posted on the PR, and sends findings to `fix-pr` and a re-review of the delta, until nothing blocks. The script returns one short line per PR (number, head sha, verdict, open blocker count), never the full verdicts: they stay in the PR comments, and a long return lands in this session's context and is re-read on every later turn. Minor and nit findings are counted in the review summary, not filed: a ticket is filed only for a behaviour, data, rollback or gate risk, or a security finding, or when the summary names why a human would want it on the board, so a sweep does not feed itself. The script dispatches every reviewer and fixer itself, because a worker cannot spawn one ([PRINCIPAL.md](PRINCIPAL.md)). If `manager-sweep` is not listed under any name, run the same sweep in the same shape by other means, without stopping to ask or doing an item yourself: a `Workflow` script written for this sweep, or, with no `Workflow` tool, one `Agent` call per ready item (conflict PRs included), all in one message, then one reviewer `Agent` call per PR; workers on the house worker tier, reviewers on the strongest, and every worker and reviewer asked for the one short line only. Each PR merges under the mandate. Small means one PR, no design decision and no hard line; a single ticket goes to `go-go-go`, and anything else goes through the [routing table](#routing-table). In a local-model session the sweep runs one agent at a time. Take every date from `date`, never from memory. These tickets block nothing on their own, so they pile up unless someone batches them, and the house worker tier is enough for them.

Groom when board state would change dispatch, not on a schedule. Filing, `nights-watch` and `nightshift` share [READINESS.md](../triage/READINESS.md).

The mandate still bounds what the maintenance may do. The manager grants the yeses these skills would otherwise hold for a human, but only the reversible ones — filing, committing, pushing, removing a clean, merged worktree, even one whose submodules were initialized (the [`wrap-up`](../wrap-up/SKILL.md) sweep steps work without `--force`). Deleting an unmerged branch, a stash, or untracked work is Rule 4's line and escalates like anything else.

## Channels through which asks arrive

| Channel | Comes from | Manager's move |
|---|---|---|
| `PROPOSAL` / `ESCALATE` return | a leashed subagent ([walk-the-dog](../walk-the-dog/SKILL.md) protocol) | vet the exact command or diff; approve, tighten or escalate |
| `needs-decision:` / `needs-discussion` line | a skill run headlessly with the principal brief (`fix-pr`, `code-review-grill`, `nightshift`) | decide, reply in the verdict format, resume the run |
| deferred question in a backlog file | `sdlc-old-fashioned` autonomous, `nightshift` | answer in the file; the next phase reads it |
| patrol summary, blocker comment, refusal report | `nights-watch` | decide each; enact on the board what the Watch would not |
| a pasted report | any agent, any session | the full loop, Step 1 onward |
| a permission prompt in the manager's own context | the harness | an ask like any other — read the command verbatim, judge it, never approve to make the prompt go away |

## Routing table

| The item is | Dispatch |
|---|---|
| load-bearing: public API, schema, subsystem, money, security | `sdlc-old-fashioned` (autonomous dial; its Dial 2 picks the execution model) |
| one small, mechanical, well-understood item | `go-go-go`, or a `nightshift` backlog item; as a `Workflow`, its worker runs on the house worker tier |
| two or more small, ready tickets | a `Workflow` with one house-tier worker per ticket ([§ Maintenance](#maintenance-the-manager-starts-itself)) |
| a PR with no independent review yet | `code-review-grill` — a fresh reviewer, then `fix-pr` headless for what it finds |
| review comments to work | `fix-pr` with `reply=`/`resolve=` from the mandate |
| a claim the decision hinges on | `fact-check` in a fresh subagent |
| a hard bug or regression | `systematic-debugging` |
| stale prose, comments, slop | suggest the human run `/desloppify` (manual-only); a whole-repo audit is `housekeeping` |
| a backlog to keep draining | `nights-watch`, stood up with the principal brief, managed from `watch` |
| a board nobody has groomed | `triage` first, so what gets dispatched is both specified and wanted |
| a session's unshipped branches, worktrees and loose ends | `wrap-up` — ship, sweep, then account for what is still open |
| work to defer | a tracker ticket under `tickets=file`; `prompt-backlog` when there is no tracker |

## Anti-patterns

Read exact commands before approval, regardless of how long an agent has waited. Record every dropped open item as DEFERRED or VETOED; never silently omit one. The rules above apply even to green tests or urgent work.

## When to reach for something else

| Want | Use |
|---|---|
| A principal that decides on agents' outputs, asks and permissions under one goal, and manages the board | **manager** (this) |
| A fresh-judgment gate on each side-effecting *action* a subagent proposes | `walk-the-dog` |
| The agent itself to stop asking about reversible choices | `whatever` |
| One task driven to a PR with no gate at all | `go-go-go` |
| A standing loop over a tracker that reports its refusals | `nights-watch` — under the manager when the refusals need deciding |
