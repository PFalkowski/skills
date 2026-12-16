---
name: four-horsemen-of-slopocalypse
description: 'Four-agent TDD lifecycle for risky work: independent RED tests, build, adversarial review, manager.'
disable-model-invocation: true
license: MIT
metadata:
  author: Piotr Falkowski
  copyright: "© 2026 Piotr Falkowski"
  source: https://github.com/PFalkowski/skills
---

# four-horsemen-of-slopocalypse — four agents, one contract, no drift

A four-agent lifecycle for changes where being wrong is costly. The **Testwright** writes the baseline and the RED tests; the **Builder** implements; the **Griller** attacks the plan, tests and diff; the **Marshal** manages scope, messages, budget and gates. The gates are `sdlc-old-fashioned`'s gates compressed into four contexts.

**Do not summon the horsemen for small work.** Four agents cost several times the tokens of one. Use [`go-go-go`](../go-go-go/SKILL.md) for a fix, chore or spike; use [`sdlc-old-fashioned`](../sdlc-old-fashioned/SKILL.md) or a single agent when independent test authorship buys nothing. Summon them for public APIs, schemas or data, money, security or multi-subsystem changes. The skill runs only when named (`/four-horsemen-of-slopocalypse`); unnamed high-stakes work goes to `sdlc-old-fashioned`.

## Four roles, one writer per artifact

| Role | Owns | Must not |
|---|---|---|
| **Testwright** | Baseline, acceptance atoms, RED tests, test manifest, regression tests | Write or weaken production code; edit a test to make a build pass |
| **Builder** | Plan, production code, refactor, docs touched by the change | Write or edit acceptance tests; change the contract; act outside the slice |
| **Griller** | Adversarial review of the contract, tests and diff; finding evidence | Fix code; accept an unverified finding; grade its own work |
| **Marshal** | Mandate, ledger, gates, messages, budget, scope, verdicts | Do the legwork; read a full transcript into its context |

The Marshal is **this session** by default; it spawns the other three. If the caller's context is already polluted, an extra Orchestrator may spawn a Marshal subagent — that is five processes and costs more, so use it only when needed. If the harness has no `Agent`/`Task` tool, stop and say this skill needs subagents; do not simulate four roles in one context.

Testwright and Builder share **artifacts** (`contract.md`, `tests.md`), not prose; every message is short and evidence-backed; the Builder owns implementation-internal tests, so the split sits only at the public behaviour boundary.

## Before the first dispatch

1. **Right-size and set the mandate.** Read the repo's `CLAUDE.md`, `README` and `CONTRIBUTING`, the tracker item, and [`templates/autonomy.md`](../templates/autonomy.md) for the autonomy flag. Write one paragraph: goal, done condition, non-goals, hard lines, budget, `merge=`, model tiers. If the work is not load-bearing, route it out and stop.
2. **Orient and isolate.** Follow `sdlc-old-fashioned` Step 0.7: `pwd`, `git status`, `git worktree list`; work in a worktree and branch unless the user overrides; in a cloud session stay on the given branch. Reuse its state convention with this skill's name: `<state>/` is `~/.agent-state/<repo-slug>/four-horsemen-of-slopocalypse/<run-id>/`.
3. **Write the ledger.** Create `<state>/ledger.md` with the mandate, current phase, scope fence and budget, and empty decision and message logs. Point every brief at it; never paste it.
4. **Pick tiers.** Strongest available for Testwright and Griller; strongest for design-heavy Builder slices, house worker tier for mechanical slices; cheapest capable tier per fact-check. In a local-model session (`CLAUDE_LOCAL=1`) run one agent at a time, and hand every Griller review to a normal session, as `code-review-grill` requires for load-bearing diffs.

## The lifecycle — do not advance until the gate is met

| Phase | Owner | Gate / evidence |
|---|---|---|
| **0 — Mandate** | Marshal | Mandate written; worktree isolated; state root and ledger exist; budget and tiers named; non-load-bearing work routed out. |
| **1 — Contract** | Testwright leads; Builder plans; Griller attacks; Marshal freezes | Baseline is green, or the Marshal has decided to fix it first. The goal is split with [`atomic-decomposition`](../atomic-decomposition/SKILL.md) into acceptance atoms, each with an observable boundary and a known-bad variant. The Builder's plan maps every atom to a vertical slice and names interfaces, failure modes and alternatives. The Griller checks the split with `atomic-decomposition`'s probes (needed, sufficient, every way) and attacks the plan with [`invert`](../invert/SKILL.md). Every open question is resolved or deferred. **No production code.** |
| **2 — RED** | Testwright writes; Griller reviews; Marshal gates | Each atom has at least one failing test at the public boundary, run and watched to fail for the right reason (an assertion, not a typo or import error), with the command and output recorded in `tests.md`. Tests assert behaviour, not implementation shape, and no assertion restates its own setup or mocks. **No production code.** |
| **3 — GREEN, per slice** | Builder implements; Testwright verifies; Griller reviews; Marshal decides | Builder makes the smallest architecturally honest change under [`less-is-more`](../less-is-more/SKILL.md) and [`no-comment`](../no-comment/SKILL.md), runs the full suite, refactors with tests green, commits per slice, and updates docs the slice invalidates. Testwright re-runs the RED tests at HEAD and shows they fail on the pre-change or known-bad variant. Griller reviews the slice or accumulated diff with [`code-review-grill`](../code-review-grill/SKILL.md); every finding is verified. Marshal resolves each finding with one verdict; for each finding to fix, the Testwright first writes a regression test that fails, then the Builder fixes it, then the delta goes to a fresh Griller briefed with `findings.md`. **No test is weakened to make a build pass.** |
| **4 — Close** | Testwright re-baselines; Builder documents; Griller does the final review; Marshal merges and retros | Full baseline and full suite green at HEAD, with evidence. Docs, ADRs, changelog and observability match the shipped behaviour. Griller's final review covers the whole delta and confirms earlier findings are fixed or carried as filed tickets. Marshal runs the merge gate, posts spec, plan, review notes, verdicts and retro on the PR, commits ADRs, runbooks and lessons entries, and runs [`wrap-up`](../wrap-up/SKILL.md)'s sweep. Retro names what the briefs got wrong and what to evolve. |

**Mapping to `sdlc-old-fashioned`.** Its Phases 1–6 (baseline, spec, requirements grill, plan, plan review, slicing) map to Phase 1 here; Phase 7 (RED) to Phase 2; Phases 8–10 (GREEN, review, refactor/deepen) to Phase 3; Phases 11–13 (document, merge, retro) to Phase 4. The gates are the same. The difference is execution: the Testwright and Builder keep one context each, each Griller leg is a fresh agent briefed with `findings.md`, and the Marshal is this session.

**The Builder's SDLC.** The Builder reads `sdlc-old-fashioned` once for its gate text and runs only the parts this skill assigns: plan and slicing in Phase 1, GREEN and refactor in Phase 3, docs in Phase 4. The Testwright owns the baseline and RED; the Griller owns both adversarial reviews; the Marshal holds the gates.

## The Marshal's loop

The Marshal follows [`manager`](../manager/SKILL.md): it never does the work; it verifies reality, decides every ask, updates the board, and protects its context. For each worker report:

1. **Read the report, not the transcript.** Accept only the report shape in [PROTOCOL](references/PROTOCOL.md). Read the ledger diff and the one evidence pointer that could change the verdict.
2. **Verify load-bearing claims.** One cheap command if that settles it (`git diff --stat`, the test command, `gh pr checks`). Otherwise dispatch a fresh [`fact-check`](../fact-check/SKILL.md) subagent with one falsifiable claim. Treat an unverified load-bearing claim as false.
3. **Grill scope and process.** Does the report serve the mandate? Is the diff inside the scope fence? Is the claim backed by a run, a cited line, or two sources? Did a worker wander? File out-of-scope discoveries immediately; never absorb them.
4. **Decide one verdict per ask.** APPROVE / REDIRECT / DEFER / ESCALATE / VETO, with a reason and evidence pointer. Log one line in the ledger. Tell the worker with the verdict block; pass pointers to the next worker, not summaries.
5. **Hold the gate and the budget.** Advance only when the phase gate is met. At the loop cap or budget ceiling, stop and report; do not cut corners. Irreversible actions (protected-branch merge, publish, migration, spend) go to the human with a recommendation.

The Marshal is the **second griller**: it grills evidence, scope and process while the Griller grills the artifact. It may spawn fact-check subagents; workers request them with a `FACTCHECK:` line and never grade their own claim.

## Messages, evidence, and stopping

- **One writer per artifact.** Testwright writes `baseline.txt`, `contract.md` and `tests.md`; Builder writes `plan.md` and code; Griller writes `findings.md` except its `verdict` and `fix` columns, which the Marshal fills; Marshal writes `ledger.md`. Anyone may read all of them. A worker that finds out-of-scope work names it in its report; the Marshal logs it.
- **Short reports.** Every worker returns at most 12 lines: `ROLE`, `LEG`, `STATUS`, `EVIDENCE`, `ARTIFACTS`, `NEXT`. Findings go in `findings.md`, not the report. Marshal briefs at most 15 lines: `ROLE`, `OBJECTIVE`, `INPUTS` (pointers), `BOUNDARIES`, `DONE`, `RETURN`.
- **Live or fresh.** If `SendMessage` and resident subagents exist, keep a worker alive across a short clarification and log the exchange in one ledger line. Otherwise spawn fresh per leg and carry the verdict and artifacts in the brief. Never ask a worker that wrote an artifact to grade it.
- **Loop caps** (declare before Phase 1): plan rounds ≤2, test-contract revisions ≤2, review rounds ≤3, fact-check per claim ≤1. On a cap, the Marshal stops that leg, records the blocker, and decides: re-scope, escalate, or ship with a filed ticket.
- **Tool fallback.** If `Agent` is missing, stop (this skill needs subagents). If `SendMessage` is missing, use fresh workers. If a skill named here is missing, say so and perform that role to the same standard; record the loss of independence in the ledger.

## References

Read these before the first dispatch, then only as needed:
- [references/ROLES.md](references/ROLES.md) — the exact brief for each horseman.
- [references/PROTOCOL.md](references/PROTOCOL.md) — the ledger, contract, test manifest, finding table, message and loop-cap schemas.
