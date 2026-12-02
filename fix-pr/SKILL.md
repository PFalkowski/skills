---
name: fix-pr
description: 'Resolve PR review comments and unresolved threads.'
license: MIT
metadata:
  author: Piotr Falkowski
  copyright: "© 2026 Piotr Falkowski"
  source: https://github.com/PFalkowski/skills
---

# fix-pr — work a PR's review comments to resolution, truth first

**A review comment is a claim, not an order.** No comment is acted on until it has been fact-checked, and no non-obvious fix is implemented until *it* has been fact-checked too. The bias, when choosing between valid fixes, is fixed and explicit: **security first, then maintainability, then ease of understanding**.

## Step 0 — Resolve the PR and check out its branch

1. Identify the PR from the argument (number, URL, or current branch):
   - **GitHub** → `gh pr view <n> --json number,url,title,headRefName,baseRefName`.
   - **Cloud session** → `gh pr` commands fail on GraphQL here and at every later step. Read the PR (state, head, base) with `gh api repos/{owner}/{repo}/pulls/<n>`, review bodies with `gh api --paginate .../pulls/<n>/reviews`, threads with `gh api --paginate .../pulls/<n>/ccr/review_threads`, and check out with `git fetch origin <head> && git checkout <head>`. Work only on a PR whose head branch the session may push ([cloud sessions](../docs/cloud-session.md)).
   - **Azure DevOps** → delegate resolution and all later thread mechanics to [AZURE-DEVOPS.md](../code-review-grill/AZURE-DEVOPS.md).
2. Check out the PR head branch (`gh pr checkout <n>`, or fetch + checkout). If the current checkout is on unrelated dirty work, use a worktree instead of disturbing it.
3. Pull the review threads — **unresolved/active only** by default:
   - **GitHub** → `gh api --paginate repos/{owner}/{repo}/pulls/<n>/comments` for inline comments and `gh pr view --json reviews,comments` for review bodies; group into threads and drop resolved ones (GraphQL `reviewThreads.isResolved`, read with `gh api graphql --paginate` and an `$endCursor` variable, is the reliable source for resolution state).
   - **Azure DevOps** → threads API via the sibling skill; keep `status=active`.
4. Present the inventory: a numbered list (`C1`, `C2`, …) with file:line, author, and a one-line gist. This numbering is used everywhere below.

## Step 1 — Pick the mode

If the invocation didn't name one, ask: **hybrid** (default), **interactive**, or **auto**. Under [`CLAUDE_AUTONOMY`](../templates/autonomy.md#the-autonomy-flag)`=autonomous` don't ask: use **auto**, and Step 4 posts the replies, files the carried tickets the filing rule clears and resolves the threads without asking (`reply=post`, `resolve=carried`, `tickets=file`), except a security finding, which takes the [disclosure gate](../docs/disclosure.md).

- **interactive** — every confirmed comment is presented to the user with options; the user picks.
- **hybrid** (default) — mechanical comments (typo, import, lint, formatting; the list in [code-review-grill REFERENCE, § The bar](../code-review-grill/REFERENCE.md#the-bar--what-may-be-posted-inline-or-fixed-in-this-pr)) are fixed autonomously by subagents; everything substantive goes through the interactive flow. Only the substantive ones ever reach the user.
- **auto** — nothing is presented mid-run; every confirmed comment gets the recommended fix. The end-of-run consent gate (Step 4) still applies in every mode.

**Headless invocation** (driven by another skill — e.g. [sdlc-old-fashioned](../sdlc-old-fashioned/SKILL.md), `go-go-go`, `nights-watch` — or any context with no user to answer) is not a fourth mode but a constraint: see [Headless — driven by another skill](#headless--driven-by-another-skill). Detect it when the caller says so, or when the run is a subagent/Workflow with no interactive user; never block a headless run on a question.

## Step 2 — Fact-check every comment (all modes, no exceptions)

For each comment, before any fix is considered, run [fact-check](../fact-check/SKILL.md) on the comment's claim:

- **Executable claims** ("this throws on empty input", "this regex misses X", "this leaks the handle") → minimal runnable snippet or targeted test, with the snippet and its actual output kept as evidence. An executable claim — what the code does at runtime — is grounded only by running it and showing the real output, never by an in-repo citation or a source link in its place; a comment making one that cannot be run is neither confirmed nor refuted, and goes to needs-discussion rather than being acted on.
- **Codebase claims** ("this duplicates Y", "callers rely on Z") → exact `path:line` citations found by grep.
- **Doc/API/standard claims** ("this API is deprecated", "the spec requires…") → two or more authoritative sources, deep-linked.

Verdicts:
- **Confirmed** → the claim is true **and** it meets the bar ([code-review-grill REFERENCE, § The bar](../code-review-grill/REFERENCE.md#the-bar--what-may-be-posted-inline-or-fixed-in-this-pr)): in the diff, and of a merge-relevant kind. Two comments pass the kind prong whatever their kind, scope still applying: one a human reviewer wrote (not a bot or an automated review), and a mechanical one (typo, import, lint, formatting). Proceed to Step 3.
- **Noted** → the claim is true, the comment is a bot's, it is on a changed line, and its kind is `style` and not mechanical. No code, no ticket. Draft a reply that it is noted; log it `noted`.
- **Carried** → the claim is true and it fails the bar: a sibling or pre-existing site, or a kind that is not merge-relevant (`perf`, `observability`, `tests`, `docs`, `architecture`, `style`) with no documented gate behind it. No code, no test, no commit in this PR. Apply the **filing rule** ([code-review-grill REFERENCE, § The bar](../code-review-grill/REFERENCE.md#the-bar--what-may-be-posted-inline-or-fixed-in-this-pr)): only a `behaviour`, `data`, `rollback` or `gate` kind, a security finding, or one with a stated reason a human wants it on the board gets a ticket. For those, draft one class ticket per defect shape (reuse an existing ticket for the same shape), draft a reply naming the ticket, and mark the thread carried; Step 4 or `tickets=` decides whether the ticket is filed. Every other Carried finding gets no ticket: draft a reply that it is counted, and list it with its `path:line` under the Minor count. A Carried security or data-loss defect is drafted at blocker priority and named first in the report whatever the mode or policy; a security one is filed only through the [disclosure gate](../docs/disclosure.md).
- **Refuted** → do **not** implement anything. Record the refutation with its evidence; in interactive/hybrid mode show it to the user immediately (they may still want a change — reviewer intent can be right even when the stated reason is wrong). In auto mode it becomes a drafted reply for Step 4, never a silent skip.
- **Unverifiable** → treat as substantive and interactive in every mode; never auto-fix on an ungrounded claim — this is where an executable claim that could not be run lands, per above.

## Step 3 — Resolve, one comment at a time

Work the list **one comment to conclusion, then the next** — no half-open threads. For each confirmed comment:

1. **Generate all defensible candidate resolutions**, without an artificial shortlist. If none is good, offer 2–3 least-bad options with their problems. State trade-offs, recommend exactly one, mark weak options and explain why. Rank by the house bias below.
2. **Fact-check every non-obvious candidate** before offering or applying it: verify it is actually implementable here (the API exists at the pinned version, the pattern compiles, the config key is real) *and* that it actually resolves the comment's issue — a plausible fix that doesn't survive a snippet run is not an option, it's a guess.
3. **Trace every candidate's ripple before offering or applying it.** For changed signatures, contracts, invariants, validation, config or timing, `git grep` callers and dependents (as in [code-review-grill](../code-review-grill/SKILL.md) Step 3). Extend the candidate to cover broken dependents or mark it not-recommended with the ripple named. Fix and TDD-test all dependents broken by the chosen change in this PR. Unbroken sibling defects go to the class ticket. Anything beyond the comment's site and broken dependents is a new carried finding, or `needs-discussion` if scoping needs the author; do not fix it here.
4. **Route by mode:**
   - **interactive** → present the options (AskUserQuestion fits well: recommended first, trade-offs in the descriptions), implement the user's pick.
   - **hybrid** → mechanical comments go to autonomous fixers — a dynamic Workflow of subagents at the house worker tier is the recommended shape (one agent per comment, run one after another in the PR's working tree: a `for` loop of `await agent()` calls, not `pipeline()` or `parallel()`, which run items concurrently). Substantive comments follow the interactive route.
   - **auto** → implement the recommended option. Per-issue dynamic Workflow or synchronous main-context fixes are both legitimate — pick per situation: independent, non-overlapping comments parallelise well, each fixer in its own worktree (`isolation: 'worktree'`) whose change is merged onto the PR branch before Step 4's combined commit; entangled ones (same file, same invariant) are safer sequential in one context.
5. **Fix in TDD fashion — always.** Every code change follows red → green, in every mode, including subagent fixers:
   - **Red first**: write the test that proves the comment's point — it must fail against the current code, for the stated reason, before any production code is touched. The fact-check snippet from Step 2 is usually the seed of this test; promote it into the suite rather than discarding it. A test that passes before the fix proves nothing and is rejected as a false red.
   - **Green by fixing the code**, not by weakening the test. Run the test again and show it passing.
   - **Tests are permanent**: the red-turned-green test is preserved and committed alongside the fix — never deleted, skipped, or left out of the commit. It is the regression guard that keeps the reviewer's finding fixed.
   - The only exemption is a change with no observable behaviour to assert on (pure formatting, comment wording, a rename with no semantic effect) — there, run the existing suite green instead and say so; anything a test *could* distinguish gets one.
6. Log the outcome per comment: `C<n> → fixed (option chosen, evidence)` / `carried <ticket>` / `noted` / `refuted (evidence)` / `needs-discussion`.

Repeat until the inventory is exhausted.

## Step 4 — Combined commit, push, then ask about replies

1. **Before every push, verify the PR is still open** (`gh pr view <n> --json state`, or Azure DevOps equivalent), including resumed sessions and later fix rounds. If closed or merged, do not push to its branch. Cherry-pick the pending fix onto the current default branch, open a fresh PR referencing the original, and report the changed path before proceeding.
2. **One combined commit** for the run (or a small series if the fixes are genuinely unrelated), whose message maps comments to resolutions (`Address review: C1 guard null stream, C2 rename per review, …`). The commit contains the new tests together with the fixes they prove — a fix without its red-turned-green test is not ready to commit. Push it to the PR branch — the push is automatic; it is the normal, expected next step of "fix my PR".
3. **Then stop and ask** — never auto-post to the review conversation (headless runs don't ask: they follow the caller's `reply=`/`resolve=`/`tickets=` policy, defaulting to draft-only — see [Headless](#headless--driven-by-another-skill)):
   - *Reply to each thread with how it was addressed?* Drafted replies cite the fix commit; for carried comments, the class ticket; for refuted comments, the refuting evidence (politely: "checked this — see snippet/output; happy to change it anyway if you prefer").
   - *File the Carried class tickets the filing rule clears?* The security or data-loss one is named first.
   - *Resolve/close the threads that were fixed, and the carried and noted ones?* GitHub → resolve via GraphQL `resolveReviewThread`; Azure DevOps → set thread status `fixed`/`closed` via [AZURE-DEVOPS.md](../code-review-grill/AZURE-DEVOPS.md).
4. Post only what the user approves; post one reply first, confirm it landed, then the rest. Refuted threads are replied to but left **unresolved** unless the user says otherwise — the reviewer gets to disagree. Carried threads are resolved only once their reply links the ticket, or says the finding is counted.

## Headless — driven by another skill

In unattended runs, the **caller is the principal**. Return decisions to it; never block on a user question.

1. **Mode coerces to auto.** Interactive and the interactive half of hybrid are impossible; every confirmed comment gets the recommended fix and every carried comment the filing rule clears gets its class ticket (filed or drafted per rule 3, never skipped), and the rest are counted, not ticketed. All the invariants that don't need a human still hold in full: fact-check gate, the bar, ripple trace, TDD red→green with tests committed, house bias.
2. **What would have been a question becomes a report line.** Unverifiable comments, refuted comments, and confirmed-but-declined items (e.g. a comment asking to weaken security) are **not** silently decided and **not** blocked on — they are skipped with the evidence recorded and returned to the caller as `needs-discussion`, exactly as a human would have received them.
3. **Posting follows the caller's stated policy, never a guess.** The caller may pass `reply=post|draft`, `resolve=fixed|carried|none` (`carried` resolves fixed and noted threads, and carried ones only when `tickets=file` gave them a ticket or the filing rule counted them instead; `fixed` resolves fixed ones only; a thread resolves only once its reply is posted, so `resolve=` never exceeds `reply=` and under `reply=draft` nothing resolves) and `tickets=file|draft`. If the caller specified nothing, the safe default is **draft, post nothing, file nothing**: pushing the fix commit is still automatic and still subject to the still-open check in Step 4 (it is the point of the run), but replies, thread resolution and class tickets stay as drafted text in the report. A carried security or data-loss defect heads the report as a drafted blocker ticket whatever the policy; `tickets=` decides whether it is filed, after the [disclosure gate](../docs/disclosure.md) for a security one.
4. **Return a structured report** the caller can consume without re-reading the run: per-comment outcome (`C<n> → fixed <option> | carried <ticket> | noted | refuted <evidence> | needs-discussion <why>`), the fix commit SHA(s), the tests added, the ripple findings handled, the class tickets filed or drafted (a security or data-loss one flagged as blocker), and the drafted (or posted) replies.

## The house bias (what "best option" means here)

The bias ranks candidate fixes for a comment that already meets the bar (Step 2); it never decides scope. When candidates tie on correctness, rank them by, in order:
1. **Security** — validate at the boundary, fail closed, least privilege, no secrets in code or logs. A comment that *weakens* security (e.g. "just catch and ignore") is confirmed-but-declined: present the concern instead of the fix.
2. **Maintainability** — the fix the next person can safely modify: named intent, no duplicated knowledge, invariants enforced in one place.
3. **Ease of understanding** — boring and explicit over clever; if the fix needs a comment to be believed, prefer the version that doesn't.
Micro-performance, diff size, and "matches what I'd have written" rank below all three and never override them.
