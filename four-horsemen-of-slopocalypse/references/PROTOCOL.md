# Protocol — ledger, contract, evidence, messages, caps

The run's state lives outside the tree so it survives the worktree and stays out of the diff:
`~/.agent-state/<repo-slug>/four-horsemen-of-slopocalypse/<run-id>/`, written `<state>/`. `<run-id>` is
`<YYYY-MM-DD>-<feature>`. Record the path in the PR description, or in the tracker issue before the
PR exists. A resumed run reuses the recorded path; never overwrite another run's folder.

## File layout

```
<state>/
  ledger.md          # Marshal: mandate, current phase, slices, scope fence, decisions, messages, budget
  contract.md        # Testwright: goal, non-goals, acceptance atoms, interfaces, slices, open questions
  tests.md           # Testwright: atom -> test -> command -> RED evidence -> GREEN evidence
  plan.md            # Builder: approach, slices, interfaces, failure modes, alternatives, test strategy
  findings.md        # Griller: finding table, verdicts, fixes, re-review
  baseline.txt       # Testwright: baseline command, exit code, one-line result
  reports/           # optional: the short reports, one file per leg
```

Operational state stays here. The durable deliverable is what a future reader needs without knowing a
run happened: the PR's spec, plan and review notes, and the committed ADRs, runbooks and lessons
entries. Committed records follow [`agent-state.md`](../../docs/agent-state.md). A repo's `CLAUDE.md` may
override the committed home for process records; link those from the PR.

## ledger.md

```markdown
# Four Horsemen — <feature>

## Mandate
- Goal:
- Done when:
- Non-goals:
- Hard lines:
- Budget: <tokens|$>; spent:
- merge=<allow|ask>; approvals=<allow|ask>; post=<draft|post>; tickets=<file|draft>
- Tiers: Testwright <tier>; Builder <tier>; Griller <tier>; fact-check <tier>
- Loop caps: plan 2; test-contract 2; review 3; fact-check per claim 1

## Current
- Phase:
- Slice:
- Owner:
- Gate:
- Last evidence:
- Updated: <ISO-8601>

## Slices
| id | atom(s) | test(s) | state | commit | last evidence |
|---|---|---|---|---|---|

## Scope fence
- In scope: <files/modules/public surfaces>
- Out of scope, filed: <ticket/PR link> — <one line, found by whom>

## Decisions
- [<time>] <subject> <VERDICT> <ask in <=12 words> — <reason> [<evidence>]

## Messages
- [<time>] <from> -> <to>: <claim/ask> [<evidence>] -> <verdict or next pointer>

## Budget
- Spent / ceiling:
- Stop: <yes/no; why>
```

Every phase updates `Current` and the slice row before it exits. The Marshal records each gate
decision before dispatching the next leg. The ledger is the single source of truth for resumption.

## contract.md

```markdown
# Contract — <feature>

## Goal
<one paragraph; observable outcome>

## Non-goals
- <what this change deliberately does not do>

## Acceptance atoms
Built with atomic-decomposition. The root is an `all` parent: every atom must hold.
- A1 <one plain sentence> | boundary: <public surface> | known-bad variant: <what must fail> | command: <settles it>
- A2 ...

## Interfaces
- <new/changed public symbol, signature, schema, config key, event>

## Failure modes
- <mode> -> <what blocks it or which test covers it>

## Open questions
- <question> — owner: <Testwright|Builder|Griller|human>; default if unresolved: <...>
```

The contract is frozen before RED. A later change to an atom is a contract revision: it needs a
reason, the Testwright's edit, the Griller's re-check and the Marshal's decision. It counts against
the test-contract cap.

## tests.md

```markdown
# Test manifest — <feature>

| atom | test (path::name) | command | RED evidence (date, real output) | GREEN evidence (sha, output) | known-bad check | owner |
|---|---|---|---|---|---|---|
| A1 | ... | ... | ... | ... | ... | Testwright |
```

Rules:
- **A test nobody has seen fail certifies nothing.** The RED evidence column is mandatory before
  GREEN. Capture the command and the real failing output, not a summary.
- **A test that could pass on the old code is not RED.** If the old code already passes it, the atom
  was already satisfied or the test is wrong; fix the contract or the test before GREEN. For a new
  API, a compile or import failure is RED only when the test names the missing behaviour and would
  fail on a stub that returns a wrong value; if in doubt, stub the interface first and watch the
  assertion fail.
- **GREEN survives a revert.** The Testwright re-runs the test at HEAD and on the pre-change or
  known-bad variant in a scratch copy. If it passes on both, it does not exercise the change.
- **No test is weakened to make a build pass.** If a test is wrong, the Testwright revises it with a
  reason and the Griller rechecks the revision. The Builder never edits it.
- **Implementation-internal tests belong to the Builder.** The public acceptance tests in this file
  are the shared contract; the Builder may add unit tests inside a slice, and they are reviewed like
  code.

## findings.md

```markdown
# Findings — <feature>

| id | location | scope | kind | severity | finding | expected | verification | verdict | fix | re-review |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | path:line | diff | behaviour | ⚠️ | ... | path:line | in-repo: <command> | APPROVE | <sha> | fixed |
```

`scope`, `kind`, `severity` and `verification` take the values of `code-review-grill`'s
[standard finding payload and severity legend](../../code-review-grill/REFERENCE.md). The Griller
fills every column but `verdict` (the Marshal's APPROVE, REDIRECT, DEFER, ESCALATE or VETO) and `fix` (the
Builder's commit, entered by the Marshal); `re-review` is fixed, partial or regressed.

Every finding carries its verification: a runnable snippet and real output, an exact in-repo
`path:line` with the command that found it, or two authoritative links for a documentable claim. An
unverified executable claim is withheld and listed as **Not run**, with the command that would settle
it. The Marshal applies the [`code-review-grill`](../../code-review-grill/REFERENCE.md) posting bar
before a finding holds the PR or becomes a class ticket.

## Message and verdict shapes

Worker report (≤12 lines), the same shape for every role:

```
ROLE: <Testwright|Builder|Griller>
LEG: <Testwright: baseline|contract|red|green-verify|regression; Builder: plan|green|fix|docs|close;
     Griller: contract|red|slice-review|final-review|re-review>
STATUS: <DONE|BLOCKED|NEEDS-DECISION|APPROVE|REDIRECT|VETO>
EVIDENCE: <commands + key output; file:line; commit sha>
ARTIFACTS: <paths/commits>
NEXT: <one line>
```

Marshal brief (≤15 lines):

```
ROLE: <role>
OBJECTIVE: <one outcome for this leg>
INPUTS: <pointers to contract.md, tests.md, plan.md, findings.md, ledger.md; never pasted content>
BOUNDARIES: <files/scope; do not touch X; no test edits; no push/merge>
DONE: <the gate and the evidence required>
RETURN: <the report shape>
```

Marshal verdict:

```
MANAGER VERDICT — <subject>
Confirmed: <n> claims checked; <m> held, <k> did not [<evidence pointers>]
A1 APPROVE   <ask/decision> — <reason> [<evidence>]
A2 REDIRECT  <ask> -> <what instead> — <reason>
A3 DEFER     <open item> -> <ticket ref> — <reason>
A4 ESCALATE  <ask> -> human, recommendation: <...> — <hard line / underdetermined because ...>
A5 VETO      <ask> — <reason> [<evidence>]
Next: <in order>
Report back with: <what closes this>
```

A `FACTCHECK:` line is a request, not a verdict:

```
FACTCHECK: <one falsifiable claim> | why it matters | method (run|citation|two sources) | what it blocks
```

The Marshal dispatches it to a fresh [`fact-check`](../../fact-check/SKILL.md) subagent. The
requesting worker does not grade its own claim. The result is one line in the ledger and a pointer in
the next brief.

## Gates and failure handling

- **Red baseline:** stop; the Marshal decides fix-first or route-out. Do not start RED on a red
  baseline.
- **Wrong test:** the Testwright revises with a written reason; the Griller rechecks; the Marshal
  records it. Counts against the test-contract cap.
- **Wrong plan or atom:** loop to Phase 1. Do not build on an unapproved contract.
- **Review finding:** the Marshal decides one verdict. APPROVE executes or unleashes exactly that
  step; REDIRECT dispatches the right process; DEFER files a ticket (or drafts it under
  `tickets=draft`); ESCALATE goes to the human with a recommendation; VETO tells the worker why and
  what to do instead.
- **Worker dies or returns a malformed report:** re-dispatch changing one variable at a time
  (resume, fresh process, model). A worker that keeps dying at a write is told to write
  incrementally.
- **Budget or cap reached:** stop the leg, record the blocker and the default chosen, report. Never
  cut corners to finish.
- **Missing skill or tool:** perform the role manually to the same standard and record the loss of
  independence in the ledger. Never let the author grade their own artifact.

## Worktree, cloud and cleanup

Follow [`sdlc-old-fashioned`](../../sdlc-old-fashioned/SKILL.md) Step 0.7. Default to a worktree and
branch; override on request ("work in place" / "no worktree"). In a cloud session
(`CLAUDE_CODE_REMOTE=true`) stay on the given branch and run one slice per session. The state root dies
with the container, so at every gate also mirror the ledger's `Current` block and slice table into
the PR description, or into the tracker issue before the PR exists; a resumed cloud session rebuilds
`<state>/` from that mirror. Elsewhere the state folder is outside the tree, so it survives worktree cleanup. Attended: propose removing the worktree once the
PR is pushed; autonomous: [`wrap-up`](../../wrap-up/SKILL.md) removes a clean worktree after its
branch merges.
