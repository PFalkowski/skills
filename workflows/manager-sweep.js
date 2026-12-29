export const meta = {
  name: 'manager-sweep',
  description: 'Sweep small ready tickets and resolve PR conflicts: one fixer per item, then review until nothing blocks',
  phases: [{ title: 'Fix' }, { title: 'Review' }],
}
// args: { startedAt: '12-02 18:58',
//         items: [{ id: 'T1', kind: 'ticket', ticket: 12, instruction: 'fix the typo in README' },
//                 { id: 'C1', kind: 'conflict', pr: 40, instruction: 'merge origin/main into the PR branch' }, ...],
//         maxRounds: 4, local: true (one agent at a time, for a local-model session), tiers: { fix: 'opus', review: 'opus' } }
//
// The manager's small-item sweep and conflict resolution, shipped so a conductor dispatches it
// instead of writing it again. Each item gets one fixer in its own worktree; each PR then gets a
// fresh strongest-tier reviewer, and findings go to a fixer and a re-review of the delta until
// nothing blocks. The script returns one short line per PR; the full verdicts stay in the PR.
// It never merges: the manager merges under its mandate once mergeReady is true.

if (typeof args === 'string') {
  try { args = JSON.parse(args) } catch {
    throw new Error('manager-sweep: args must be a JSON object, not plain text. Expected {"items": [{"id": "T1", "kind": "ticket", "ticket": 12, "instruction": "..."}], "repo": "owner/name"}.')
  }
}

const maxRounds = args.maxRounds ?? 4
const fixModel = args.tiers?.fix ?? 'opus'
const reviewModel = args.tiers?.review ?? 'opus'

const NO_SPAWN = `You are the ONLY agent on your task. You have no Agent, Task or Workflow tool — do
NOT delegate or spawn; anything that appears to work is role-play. Do the work yourself.`
const RM_RULE = 'Never write an rm whose target is a bare variable or an open glob: use a literal absolute path or a guarded quote such as "${dir:?}" (full rule: the rm bullet in the global CLAUDE.md).'
const DATES = 'Take any date or time from the `date` command, never from memory.'

const SHA = /\b[0-9a-f]{40}\b/i
const sha = s => (String(s ?? '').match(SHA) || [''])[0].toLowerCase()

const FIXED = { type: 'object', properties: {
  pr: { type: 'number' },
  head: { type: 'string', minLength: 1 },
  summary: { type: 'string' } },
  required: ['pr', 'head'] }

const REVIEWED = { type: 'object', properties: {
  head: { type: 'string', minLength: 1 },
  blockers: { type: 'number' },
  minor: { type: 'number' },
  nits: { type: 'number' },
  verdict: { type: 'string' } },
  required: ['head', 'blockers'] }

const FILING_BAR = `Count minor and nit findings in the review summary; do not file them. File a
ticket only for a behaviour, data, rollback or gate risk, or a security finding, or when the
summary names why a human would want it on the board. Post the review summary on the PR as
"Reviewed at <40-hex head sha>".`

const fixPrompt = it => it.kind === 'conflict'
  ? `Resolve the merge conflict on PR #${it.pr} of ${args.repo ?? 'this repo'}. ${it.instruction ?? ''}
   Work in your own worktree on the PR branch: fetch, merge origin/<base> into it, resolve the
   conflicts keeping the intent of both sides, run the repo checks, push. ${DATES} ${NO_SPAWN} ${RM_RULE}
   Return {pr, head: the full 40-hex sha you pushed, summary: one line}.`
  : `Fix ticket #${it.ticket} of ${args.repo ?? 'this repo'}: ${it.instruction ?? ''}
   Work in your own worktree on a new branch from a fresh origin/main. Test-first where code
   changes. Touch only what the ticket needs. Open a PR that says "Closes #${it.ticket}".
   ${DATES} ${NO_SPAWN} ${RM_RULE}
   Return {pr, head: the full 40-hex sha you pushed, summary: one line}.`

const reviewPrompt = (pr, head, round, prev) =>
  `Run code-review-grill on PR #${pr} of ${args.repo ?? 'this repo'} at head ${head}${
    round > 1 ? `, reviewing only the delta since ${prev}` : ''}. You did not write it.
   ${FILING_BAR} ${DATES} ${NO_SPAWN} ${RM_RULE}
   Return {head: the 40-hex sha you reviewed, blockers: open blocking findings, minor, nits,
   verdict: one short phrase}.`

const fixReviewPrompt = (pr, head) =>
  `Run fix-pr in auto mode on PR #${pr} of ${args.repo ?? 'this repo'} at head ${head}: address every
   open review thread (fix, answer, or note it as carried), run the repo checks, push. ${DATES} ${NO_SPAWN} ${RM_RULE}
   Return {pr, head: the full 40-hex sha you pushed, summary: one line}.`

const failed = []

phase('Fix')
const items = args.items ?? []
const fixStage = async it => {
  const f = await agent(fixPrompt(it), { label: `fix:${it.id}`, phase: 'Fix', model: fixModel, effort: 'low',
    schema: FIXED, isolation: 'worktree' })
  if (!f || !sha(f.head)) { failed.push({ id: it.id, why: 'fixer died or returned no head sha' }); return null }
  return { id: it.id, pr: f.pr, head: sha(f.head) }
}
const reviewStage = async st => {
  if (!st) return null
  phase('Review')
  let head = st.head, prev = null, round = 0, last = null
  while (round < maxRounds) {
    round++
    const r = await agent(reviewPrompt(st.pr, head, round, prev),
      { label: `review:${st.id}:${round}`, phase: 'Review', model: reviewModel, effort: 'high', schema: REVIEWED,
        isolation: 'worktree' })
    if (!r) { failed.push({ id: st.id, why: `reviewer died in round ${round}` }); return null }
    last = { reviewed: sha(r.head), blockers: r.blockers, verdict: r.verdict ?? '' }
    if (!last.blockers) break
    prev = head
    const f = await agent(fixReviewPrompt(st.pr, head),
      { label: `fixpr:${st.id}:${round}`, phase: 'Review', model: fixModel, effort: 'low', schema: FIXED,
        isolation: 'worktree' })
    if (!f || !sha(f.head)) { failed.push({ id: st.id, why: `fix-pr died in round ${round}` }); return null }
    head = sha(f.head)
  }
  return { ...st, head, ...last, mergeReady: last.blockers === 0 && !!last.reviewed && last.reviewed === head }
}

let results
if (args.local) {
  results = []
  for (const it of items) {
    try { results.push(await reviewStage(await fixStage(it))) } catch { results.push(null) }
  }
} else {
  results = await pipeline(items, fixStage, reviewStage)
}
items.forEach((it, i) => {
  if (!results[i] && !failed.some(f => f.id === it.id)) failed.push({ id: it.id, why: 'an agent call threw' })
})

const prs = results.filter(Boolean)
return {
  lines: prs.map(p => `#${p.pr} ${p.head.slice(0, 12)} ${p.verdict || (p.blockers ? 'blocked' : 'clean')} blockers=${p.blockers} ${p.mergeReady ? 'ready' : 'not-ready'}`),
  prs: prs.map(({ id, pr, head, blockers, mergeReady }) => ({ id, pr, head, blockers, mergeReady })),
  failed,
  complete: failed.length === 0 }
