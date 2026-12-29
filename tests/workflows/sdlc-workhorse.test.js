// Tests for sdlc-workhorse.js — run: node tests/workflows/sdlc-workhorse.test.js
//
// WHY THIS EXISTS.
//
// The review stage carries a rule the script cannot enforce by reading well: a QUORUM MUST BE
// CONVENED BY THE SCRIPT. An agent() dispatched inside a Workflow holds no Agent/Task tool, so
// telling one reviewer "you are a quorum reviewer, concerns: a, b, c" does not produce a quorum —
// it produces one agent role-playing three, and the independence that is the entire reason to pay
// for a quorum is gone silently. Nothing throws. The report still says the concerns were reviewed.
//
// That is the same shape as every serious bug hunt.js has had, and the same shape as the
// nights-watch grill defect (PFalkowski/skills#46, where 9 rangers hit it across 3 patrols): a
// CORRECT RULE, DEFEATED AT THE SEAM WHERE IT'S INVOKED. It is invisible to a unit test of the
// review prompt, because such a test asks the prompt what it says rather than asking the script
// how many reviewers it actually dispatched.
//
// So these tests run the REAL script with stubbed agent/parallel/pipeline and assert on WHAT IT
// DISPATCHED and WHAT IT RETURNED. When you change the review stage: add the assertion, then
// BREAK YOUR FIX ON PURPOSE and watch it fail. A test that has never failed is a decoration.
//
// The stubs mirror the documented Workflow contract, which is the authority here:
//   - parallel(thunks) resolves a throwing thunk to null and NEVER rejects
//   - pipeline(items, ...stages) passes (prevResult, originalItem, index) to each stage, and a
//     stage that throws drops that item to null
const fs = require('fs')
const path = require('path')

const SRC = fs.readFileSync(path.join(__dirname, '../../workflows', 'sdlc-workhorse.js'), 'utf8')
  .replace(/^export const meta = \{[\s\S]*?^\}$/m, '')

async function runWorkhorse ({ args, agentFn, budget }) {
  const logs = []
  const calls = []                       // every agent() the script dispatched, in order
  const fn = new Function('args', 'budget', 'agent', 'parallel', 'pipeline', 'phase', 'log',
    `return (async () => { ${SRC} })()`)
  const parallel = thunks => Promise.all(thunks.map(async t => { try { return await t() } catch { return null } }))
  const pipeline = async (items, ...stages) => Promise.all(items.map(async (item, i) => {
    try {
      let v = item
      for (const s of stages) v = await s(v, item, i)
      return v
    } catch { return null }
  }))
  const spy = async (prompt, opts) => { calls.push({ prompt, opts }); return agentFn(prompt, opts) }
  const out = await fn(args, budget || { total: null, spent: () => 0, remaining: () => Infinity },
    spy, parallel, pipeline, () => {}, m => logs.push(m))
  const rec = calls.find(c => c.opts.label === 'record')
  const full = rec ? JSON.parse(rec.prompt.match(/<record>\n([\s\S]*)\n<\/record>/)[1]) : {}
  return { ...out, ...full, compact: out, logs, calls }
}

// A stub that carries every phase to the review stage and stops fighting us there.
// `reviews` maps a concern name (or '_single') to the findings that reviewer returns.
const WORKSPACE = { path: '/repo/.claude/worktrees/run', branch: 'workhorse/run', runHead: 'h0', mainPath: '/repo',
  mainBranch: 'master', mainHead: 'm0', defaultBranch: 'master', defaultHead: 'm0', reflogCount: 7 }
let heads = 0
const mkAgent = ({ reviews = {}, reviewDies = [] } = {}) => async (prompt, opts) => {
  const L = opts.label
  if (L === 'workspace') return WORKSPACE
  if (L.startsWith('guard:')) return { ok: true, runHead: 'h' + (++heads), problems: [], reflogCount: 7, reflog: [], changes: [], testExitCode: 0, testOutput: 'PASS' }
  if (L === 'baseline') return { green: true, pitfalls: [], missingGuardrails: [],
    checks: [{ command: 'npm test', passed: true, output: 'ok' }] }
  if (L === 'spec') return { problem: 'p', goal: 'g', scope: ['s'], nonGoals: ['n'], successCriteria: ['c'] }
  if (L.startsWith('claims:')) return { claims: [] }        // no claims → no refute rounds on artifacts
  if (L.startsWith('grill:')) return { holes: [], verdict: 'sharp' }
  if (L.startsWith('plan:')) return { approach: 'a', components: ['c'], failureModes: [{ failure: 'f', blockedBy: 'b' }],
    alternativesRejected: [{ alternative: 'x', whyRejected: 'y' }], testStrategy: 't' }
  if (L.startsWith('plan-review:')) return { verdict: 'approved', findings: [] }
  if (L === 'slice') return { slices: [{ id: 's1', title: 'S1', acceptanceCriterion: 'AC', effort: 'low' }] }
  if (L.startsWith('red-check:')) return { status: 'confirmed', evidence: 'failed on the assertion' }
  if (L.startsWith('red:')) return { testPath: 't.js', testCommand: 'npm test', output: 'FAIL', failedForTheRightReason: true }
  if (L.startsWith('green:')) return { passed: true, output: 'PASS', summary: 'done' }
  if (L.startsWith('review:')) {
    const concern = L.split(':')[2] || '_single'
    if (reviewDies.includes(concern)) return null
    return { findings: reviews[concern] || [] }
  }
  if (L.startsWith('refute:')) return { status: 'confirmed', evidence: 'reproduced it' }
  if (L === 'decompose') return { split: 'all', nodes: [{ id: 'A1', parent: 'root', text: 'the atom holds', settle: 'node atom.js' }] }
  if (L === 'split-check') return { status: 'confirmed', evidence: 'enough and needed' }
  if (L === 'answer') return { answers: [] }
  if (L === 'document') return { docsChanged: ['README.md'], adrsWritten: [], baselineStillGreen: true, baselineOutput: 'ok' }
  if (L === 'record') return { written: true }
  if (L === 'retro') return { lessons: [], reflection: 'r' }
  throw new Error(`unstubbed agent label: ${L}`)
}

const finding = o => ({ summary: 'off-by-one in loop', failureScenario: 'n=0 → crash', severity: 'minor', file: 'a.js', ...o })
const baseArgs = o => ({ dispatchedBy: 'sdlc-old-fashioned', goal: 'build the thing', chronicleDir: '/c', ...o })
const reviewCalls = r => r.calls.filter(c => c.opts.label.startsWith('review:'))
const findingsOf = r => r.slices.flatMap(s => s.verifiedFindings)
const promptFor = (r, label) => (r.calls.find(c => c.opts.label === label) || {}).prompt || ''

let pass = 0, fail = 0
const t = async (n, fn) => { try { const r = await fn(); if (r) { pass++; console.log('  ok  ' + n) }
  else { fail++; console.log('FAIL  ' + n) } } catch (e) { fail++; console.log('FAIL  ' + n + ': ' + e.message) } }

;(async () => {
console.log('single stance (the default) — exactly one reviewer, unlensed:')
{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: mkAgent({ reviews: { _single: [finding()] } }) })
  await t('dispatches exactly one review agent', () => reviewCalls(r).length === 1)
  await t('...labelled without a concern suffix', () => reviewCalls(r)[0].opts.label === 'review:s1')
  await t('...and its finding reaches the report', () => findingsOf(r).length === 1)
}

console.log('\ncompact result — the conductor gets a short answer, the full record goes to disk:')
{
  const big = 'x'.repeat(5000)
  const r = await runWorkhorse({ args: baseArgs({ goal: 'g'.repeat(100) }), agentFn: async (p, o) => o.label === 'spec'
    ? { problem: big, goal: 'g', scope: [big], nonGoals: ['n'], successCriteria: ['c'] }
    : o.label.startsWith('review:') ? { findings: [finding({ severity: 'minor' })] } : mkAgent()(p, o) })
  const c = r.compact
  await t('the returned result stays under 2000 characters', () => JSON.stringify(c).length < 2000)
  await t('...it names the record path', () => /sdlc-workhorse\/.+\/record\.json$/.test(c.recordPath))
  await t('...the agent was told to write that same path', () => r.calls.find(x => x.opts.label === 'record').prompt.includes(c.recordPath))
  await t('...it carries mergeReady, the slice list and finding counts',
    () => c.mergeReady === true && c.slices.length === 1 && c.slices[0].green === true && c.findingsBySeverity.minor === 1)
  await t('...it holds no spec or plan', () => !('spec' in c) && !('plan' in c))
  await t('...the full record still holds the spec', () => r.spec.problem === big)
  const lost = await runWorkhorse({ args: baseArgs(), agentFn: async (p, o) => o.label === 'record' ? null : mkAgent()(p, o) })
  await t('a record that was not written gives recordPath null and a note',
    () => lost.compact.recordPath === null && /not (written|kept)|did not write/.test(lost.compact.recordNote))
}

console.log('\none working tree (parallel 1) — slices build one after another:')
{
  const base = mkAgent()
  const twoSlices = async (prompt, opts) => opts.label === 'slice'
    ? { slices: [{ id: 's1', title: 'S1', acceptanceCriterion: 'AC1', effort: 'low' },
                 { id: 's2', title: 'S2', acceptanceCriterion: 'AC2', effort: 'low' }] }
    : base(prompt, opts)
  const at = (r, label) => r.calls.findIndex(c => c.opts.label === label)
  const serial = await runWorkhorse({ args: baseArgs(), agentFn: twoSlices })
  await t('the second slice starts only after the first is reviewed',
    () => at(serial, 'review:s1') >= 0 && at(serial, 'red:s2') > at(serial, 'review:s1'))
  await t('...and no builder is sent to a separate worktree',
    () => serial.calls.every(c => c.opts.isolation === undefined))
  let dispatched = 0
  let refusal = null
  try {
    await runWorkhorse({ args: baseArgs({ parallel: 2 }), agentFn: async (p, o) => { dispatched++; return twoSlices(p, o) } })
  } catch (e) { refusal = e }
  await t('parallel 2 is refused before any agent runs',
    () => refusal && /parallel > 1 is not supported/.test(refusal.message) && dispatched === 0)
}

console.log('\nquorum — THE SEAM: the script convenes it, one agent per concern:')
{
  const concerns = ['security', 'architecture', 'tests']
  const r = await runWorkhorse({
    args: baseArgs({ reviewStance: 'quorum', reviewConcerns: concerns }),
    agentFn: mkAgent({ reviews: {
      security: [finding({ summary: 'secret in log', file: 'a.js' })],
      architecture: [finding({ summary: 'layering violation', file: 'b.js' })],
      tests: [finding({ summary: 'no regression test', file: 'c.js' })],
    } }) })
  // If a single agent were told "you are a quorum", this would be 1. That is the bug.
  await t('dispatches ONE review agent PER CONCERN, not one agent told to be several',
    () => reviewCalls(r).length === [...concerns, 'quality-standard'].length)
  await t('...each labelled with its own concern', () =>
    concerns.every(c => reviewCalls(r).some(x => x.opts.label === `review:s1:${c}`)))
  await t('...each reviewer is given exactly one lens', () =>
    reviewCalls(r).every(x => (x.prompt.match(/YOUR LENS:/g) || []).length === 1))
  await t('...and no reviewer is handed the whole concern list (that is what collapsed them)',
    () => !reviewCalls(r).some(x => concerns.every(c => x.prompt.includes(c))))
  await t('findings from EVERY concern reach the report', () => findingsOf(r).length === 3)
}

console.log('\nno reviewer is ever told to convene a quorum itself (the #46 regression guard):')
{
  const r = await runWorkhorse({ args: baseArgs({ reviewStance: 'quorum', reviewConcerns: ['security', 'tests'] }),
    agentFn: mkAgent({ reviews: {} }) })
  await t('every reviewer is told it is the SINGLE reviewer for its task',
    () => reviewCalls(r).every(x => /you ARE the single adversarial reviewer/.test(x.prompt)))
  await t('...and explicitly told not to spawn, since it has no tool to do it with',
    () => reviewCalls(r).every(x => /do NOT try to convene a quorum or spawn reviewer subagents/i.test(x.prompt)))
  await t('...and told the script already fanned the quorum out',
    () => reviewCalls(r).every(x => /already fanned out by the script/i.test(x.prompt)))
}

// ---------------------------------------------------------------------------
// THE QUALITY STANDARD IS A GATE, NOT ADVICE. less-is-more and no-comment bind
// every line, so a verified breach blocks merge like a bug. The seam: a reviewer
// labels a stray comment "nit", and a severity-only gate would wave it through.
// ---------------------------------------------------------------------------
const QUALITY = p => /less-is-more/.test(p) && /no-comment/.test(p)

console.log('\nthe quality standard reaches the builder and the reviewer:')
{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: mkAgent() })
  await t('the GREEN/refactor agent is held to less-is-more and no-comment', () => QUALITY(promptFor(r, 'green:s1')))
  await t('...and the single reviewer grades the diff against both', () => QUALITY(promptFor(r, 'review:s1')))
  const rule = reviewCalls(r)[0].opts.schema.properties.findings.items.properties.rule
  await t('a review finding can name the rule it breaks',
    () => !!rule && ['behaviour', 'less-is-more', 'no-comment'].every(v => rule.enum.includes(v)))
}

console.log('\nunder quorum, exactly one reviewer carries the quality lens:')
{
  const r = await runWorkhorse({ args: baseArgs({ reviewStance: 'quorum', reviewConcerns: ['security', 'tests'] }),
    agentFn: mkAgent() })
  await t('the script appends it when the caller did not list it',
    () => reviewCalls(r).length === 3 && reviewCalls(r).some(c => c.opts.label === 'review:s1:quality-standard'))
  await t('...only that reviewer carries the rule', () =>
    reviewCalls(r).filter(c => QUALITY(c.prompt)).map(c => c.opts.label).join() === 'review:s1:quality-standard')
  await t('...and the addition is logged, never silent', () => r.logs.some(m => /quality-standard/.test(m)))
}
{
  const r = await runWorkhorse({ args: baseArgs({ reviewStance: 'quorum', reviewConcerns: ['correctness', 'quality-standard'] }),
    agentFn: mkAgent() })
  await t('a caller who listed it gets it once, not twice', () => reviewCalls(r).length === 2)
  await t('...and nothing is logged as appended', () => !r.logs.some(m => /appended/.test(m)))
}

console.log('\na verified quality finding blocks merge whatever its severity:')
const nitOn = (rule, refute = 'confirmed') => {
  const base = mkAgent({ reviews: { _single: [finding({ severity: 'nit', ...(rule && { rule }) })] } })
  return async (prompt, opts) => opts.label.startsWith('refute:') && opts.phase === 'Review'
    ? { status: refute, evidence: 'checked the diff' } : base(prompt, opts)
}
{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: nitOn('no-comment') })
  await t('a verified no-comment nit makes the run not merge-ready', () => r.mergeReady === false)
  await t('...and says why in mergeBlockedBy', () => r.mergeBlockedBy.some(m => /no-comment/.test(m)))
  await t('...and the report carries the rule', () => findingsOf(r)[0].rule === 'no-comment')
  await t('...and the refuters are told which rule they are attacking',
    () => r.calls.filter(c => c.opts.label.startsWith('refute:') && c.opts.phase === 'Review')
      .every(c => /Rule: no-comment/.test(c.prompt)))
  await t('...and what refutes it: outside the diff, a why-comment, a smaller change that breaks the test',
    () => r.calls.filter(c => c.opts.label.startsWith('refute:') && c.opts.phase === 'Review')
      .every(c => /not in this slice's diff/.test(c.prompt) && /why rather than what/.test(c.prompt)
        && /keep the slice's test green/.test(c.prompt)))
}
{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: nitOn(null) })
  await t('a verified behaviour nit does not block', () => r.mergeReady === true)
}
{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: nitOn('no-comment', 'refuted') })
  await t('a refuted quality finding does not block', () => r.mergeReady === true)
}

console.log('\ndedupe — overlapping lenses must not be paid for twice:')
{
  const dup = finding({ summary: 'Off-by-one in LOOP', file: 'a.js' })
  const r = await runWorkhorse({ args: baseArgs({ reviewStance: 'quorum', reviewConcerns: ['security', 'tests'] }),
    agentFn: mkAgent({ reviews: { security: [finding()], tests: [dup] } }) })
  await t('the same defect found by two lenses collapses to one finding', () => findingsOf(r).length === 1)
  await t('...and only the surviving one is verified (no wasted refute round)',
    () => r.calls.filter(c => c.opts.label.startsWith('refute:')).length === 1)  // 1 minor finding, 1 refuter
}
{
  const r = await runWorkhorse({ args: baseArgs({ reviewStance: 'quorum', reviewConcerns: ['security', 'tests'] }),
    agentFn: mkAgent({ reviews: { security: [finding({ file: 'a.js' })], tests: [finding({ file: 'b.js' })] } }) })
  await t('the same summary in a DIFFERENT file is not a duplicate', () => findingsOf(r).length === 2)
}

console.log('\na dead reviewer must not take the quorum down with it:')
{
  const r = await runWorkhorse({ args: baseArgs({ reviewStance: 'quorum', reviewConcerns: ['security', 'architecture'] }),
    agentFn: mkAgent({ reviews: { architecture: [finding()] }, reviewDies: ['security'] }) })
  await t('the surviving lens still reports (parallel resolves a dead thunk to null)',
    () => findingsOf(r).length === 1)
  await t('...and the run does not throw', () => typeof r.mergeReady === 'boolean')
}

// ---------------------------------------------------------------------------
// THE PREMISE FLOOR — the same shape of seam as the quorum above. "opus for
// design" was a DEFAULT in an Object.assign, so a caller passing
// cfg.tiers: {grill: 'haiku'} bought an unexamined premise at full price and
// nothing said so. The rule read fine; it was defeated where it was applied.
// These assert on the model the script ACTUALLY dispatched, not on the table.
// ---------------------------------------------------------------------------
const tierOf = (r, pred) => r.calls.filter(c => pred(c.opts.label)).map(c => c.opts.model)
const PREMISE = l => l === 'spec' || l.startsWith('grill:') || l.startsWith('plan:') || l.startsWith('plan-review:')

console.log('\nthe premise gates are FLOORED at opus, not merely defaulted to it:')
{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: mkAgent() })
  await t('spec/grill/plan/plan-review all dispatch at opus by default',
    () => tierOf(r, PREMISE).length === 4 && tierOf(r, PREMISE).every(m => m === 'opus'))
}
{
  // THE SEAM: a caller trying to buy a cheap premise. Object.assign alone honours this.
  const r = await runWorkhorse({
    args: baseArgs({ tiers: { spec: 'haiku', grill: 'haiku', plan: 'haiku', planReview: 'sonnet', document: 'sonnet' } }),
    agentFn: mkAgent() })
  await t('cfg.tiers CANNOT lower a premise phase below opus',
    () => tierOf(r, PREMISE).every(m => m === 'opus'))
  await t('...and the substitution is logged, never silent',
    () => r.logs.some(m => /floor/i.test(m) && /opus/.test(m)))
  await t('...while a NON-premise phase is still freely tunable',
    () => { const d = tierOf(r, l => l === 'document'); return d.length === 1 && d[0] === 'sonnet' })
}
{
  const r = await runWorkhorse({ args: baseArgs({ tiers: { plan: 'gpt-cheap' } }), agentFn: mkAgent() })
  await t('an UNRECOGNISED tier name is clamped too (unknown is not evidence of capable)',
    () => tierOf(r, l => l.startsWith('plan:')).every(m => m === 'opus'))
}

// ---------------------------------------------------------------------------
// ONLY PROVEN CLAIMS ARE HELD. The old gate returned just the refuted claims,
// so the survivors were discarded with the failures and the next phase re-read
// the raw artifact — inheriting every assertion, including unexamined ones.
// ---------------------------------------------------------------------------
const mkClaimAgent = ({ claims, verdicts }) => {
  const base = mkAgent()
  return async (prompt, opts) => {
    const L = opts.label
    // Claims default to the largest blast radius so existing cases stay above any cap; pass
    // {claim, blastRadius} to exercise the ranking.
    if (L.startsWith('claims:')) {
      return { claims: claims.map(c => (typeof c === 'string'
        ? { claim: c, whyLoadBearing: 'load-bearing', blastRadius: 'total' }
        : { whyLoadBearing: 'load-bearing', ...c })) }
    }
    if (L.startsWith('refute:')) {
      const hit = claims.map(c => (typeof c === 'string' ? c : c.claim)).find(c => prompt.includes(c))
      return { status: verdicts[hit] || 'confirmed', evidence: `verdict for ${hit}` }
    }
    return base(prompt, opts)
  }
}

console.log('\nthe premise is fact-checked and only the survivors are carried forward:')
{
  const r = await runWorkhorse({
    args: baseArgs(),
    agentFn: mkClaimAgent({
      claims: ['the API returns 404 on missing', 'the cache is write-through'],
      verdicts: { 'the cache is write-through': 'refuted' } }) })
  const planPrompt = promptFor(r, 'plan:r1')
  const premiseSection = planPrompt.slice(planPrompt.indexOf('VERIFIED PREMISE'), planPrompt.indexOf('<spec>'))
  await t('a PROVEN claim is handed to the next phase as verified premise',
    () => premiseSection.includes('the API returns 404 on missing'))
  await t('a REFUTED claim is NOT carried forward as established',
    () => !premiseSection.includes('the cache is write-through'))
  await t('...and its rejection is reported, not swallowed',
    () => r.logs.some(m => /did not survive refutation/.test(m) && /write-through/.test(m)))
}
{
  // The spec and the requirements grill are premise gates too — previously only
  // the plan's claims were ever refuted, so the definition of "correct" that
  // becomes the RED tests reached the build unexamined.
  const r = await runWorkhorse({
    args: baseArgs(), agentFn: mkClaimAgent({ claims: ['x is true'], verdicts: {} }) })
  const extracted = r.calls.filter(c => c.opts.label.startsWith('claims:')).map(c => c.opts.label)
  await t('the SPEC is adjudicated, not just the plan', () => extracted.includes('claims:spec'))
  await t('the SHARPENED SPEC (which becomes the acceptance criteria) is adjudicated too',
    () => extracted.includes('claims:sharpened spec'))
}
{
  const r = await runWorkhorse({
    args: baseArgs(),
    agentFn: mkClaimAgent({ claims: ['everything is fine'], verdicts: { 'everything is fine': 'refuted' } }) })
  await t('when NOTHING survives, the next phase is told so explicitly',
    () => /VERIFIED PREMISE: none/.test(promptFor(r, 'plan:r1')))
}
{
  // proven() folds an all-`unverifiable` vote into `why` as the joined evidence (never empty),
  // rather than the generic "no verifier returned a verdict" placeholder that fires only when a
  // verifier agent dies outright. A claim nobody could run is not the same failure as a claim
  // nobody looked at, and the report must say which one happened.
  const r = await runWorkhorse({
    args: baseArgs(),
    agentFn: mkClaimAgent({ claims: ['the timeout is 30s'], verdicts: { 'the timeout is 30s': 'unverifiable' } }) })
  await t('an all-unverifiable claim is rejected, not silently held',
    () => !promptFor(r, 'plan:r1').includes('the timeout is 30s'))
  await t('...and the gate logs it as unsettled, not refuted',
    () => r.logs.some(l => /0 held, 0 refuted, 1 unsettled/.test(l)) && !r.logs.some(l => /did not survive refutation/.test(l)))
  await t('...with a non-empty explanation in the log, not the dead-verifier placeholder',
    () => r.logs.some(m => /no refuter could settle/.test(m) && /the timeout is 30s/.test(m)
      && /verdict for the timeout is 30s/.test(m) && !/no verifier returned a verdict/.test(m)))
}

console.log('\nmandatory fact-check reaches the premise agents themselves, not just the refuters:')
{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: mkAgent() })
  const grounded = l => /MANDATORY/.test(promptFor(r, l)) && /fact-check/.test(promptFor(r, l))
    && /UNPROVABLE = FALSE/.test(promptFor(r, l))
  await t('the spec agent is required to ground its claims before writing them', () => grounded('spec'))
  await t('the grill agent is too', () => grounded('grill:r1'))
  await t('the plan agent is too', () => grounded('plan:r1'))
}

console.log('\ninvert reaches the plan and its review — read by path, since the Skill tool refuses a manual-only skill:')
{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: mkAgent() })
  const inverts = l => /invert\/SKILL\.md/.test(promptFor(r, l)) && /manual-only/.test(promptFor(r, l))
    && !/Use the "invert" skill/.test(promptFor(r, l))
  await t('the plan agent is told to read invert/SKILL.md', () => inverts('plan:r1'))
  await t('...and so is the plan reviewer', () => inverts('plan-review:r1'))
  await t('...who files a failure the plan does not block as a finding',
    () => /does not already block is a finding/.test(promptFor(r, 'plan-review:r1')))
  const planSchema = r.calls.find(c => c.opts.label === 'plan:r1').opts.schema
  await t('every failure mode must say what blocks it', () =>
    (planSchema.properties.failureModes.items.required || []).includes('blockedBy'))
  await t('...with no parallel inversion field beside it', () => !('inversion' in planSchema.properties))
}

// ---------------------------------------------------------------------------
// THE REFUTER FAN-OUT IS BOUNDED, AND WHAT IT DROPS IS NAMED. Refuters were 93
// of 103 agents on a measured P3 fix. The cap spends the budget on the claims
// with the largest blast radius, and a claim
// already adjudicated is not re-proved when a later round re-extracts it.
// ---------------------------------------------------------------------------
console.log('\nthe refuter fan-out is bounded by the claim cap:')
{
  const r = await runWorkhorse({
    args: { ...baseArgs(), maxClaimsPerGate: 2 },
    agentFn: mkClaimAgent({
      claims: [
        { claim: 'detail that can change freely', blastRadius: 'moderate' },
        { claim: 'the whole design rests on this', blastRadius: 'total' },
        { claim: 'a section would need redesign', blastRadius: 'major' },
      ],
      verdicts: {},
    }),
  })
  const refuted = r.calls.filter(c => (c.opts.label || '').startsWith('refute:'))
  const attacked = s => refuted.some(c => c.prompt.includes(s))

  await t('the largest-blast-radius claim is attacked', () => attacked('the whole design rests on this'))
  await t('...and the next largest, up to the cap', () => attacked('a section would need redesign'))
  await t('the lowest-blast-radius claim is dropped',
    () => !attacked('detail that can change freely'))
  await t('each examined claim gets exactly one refuter', () => {
    const perClaim = refuted.filter(c => c.prompt.includes('the whole design rests on this'))
    return perClaim.length === 1
  })
  await t('what the cap dropped is reported, never silently cut',
    () => (r.logs || []).join('\n').includes('detail that can change freely'))
}

console.log('\na claim proved once is not re-proved when a later gate re-extracts it:')
{
  const shared = 'the same claim both gates lean on'
  const r = await runWorkhorse({
    args: baseArgs(),
    agentFn: mkClaimAgent({ claims: [shared], verdicts: {} }),
  })
  const forShared = r.calls.filter(c => (c.opts.label || '').startsWith('refute:') && c.prompt.includes(shared))
  const gates = r.calls.filter(c => (c.opts.label || '').startsWith('claims:')).length
  await t('it is extracted at more than one gate', () => gates > 1)
  await t('...but refuted only once, by one refuter', () => forShared.length === 1)
}

console.log('\nevery claim gets exactly one refuter, blocking review findings included:')
{
  const claim = 'the cache is write-through'
  const r = await runWorkhorse({ args: baseArgs(), agentFn: mkClaimAgent({ claims: [claim], verdicts: {} }) })
  const forClaim = r.calls.filter(c => (c.opts.label || '').startsWith('refute:') && c.prompt.includes(claim))
  await t('a premise claim is refuted by one agent, labelled refute:1', () => forClaim.length === 1 && forClaim[0].opts.label === 'refute:1')
  await t('...whose prompt does not call it one vote of several',
    () => !/one vote of/.test(forClaim[0].prompt))
}
// ---------------------------------------------------------------------------
// STAMPED OUTPUT. The stamp identifies WHICH RUN a line came from. It is the
// watcher's clock, passed in — the script has none (Date.now() throws here), so
// the failures to guard are a line that silently loses its stamp, and an absent
// stamp rendering as "[undefined]", which reads like a real timestamp.
// ---------------------------------------------------------------------------
// A GATE THAT DID NOT RUN NEVER READS AS A GATE THAT PASSED. agent() returns null when a
// subagent dies, and every `|| []` that turns that null into "no findings" or "no claims"
// opens the gate it was meant to hold. mergeReady is what the dispatchers act on.
// ---------------------------------------------------------------------------
const overriding = (overrides, base = mkAgent()) => async (prompt, opts) => {
  for (const [prefix, fn] of Object.entries(overrides)) {
    if (opts.label.startsWith(prefix)) { const v = await fn(prompt, opts); if (v !== undefined) return v }
  }
  return base(prompt, opts)
}
const nSlices = n => ({ slices: Array.from({ length: n }, (_, i) =>
  ({ id: `s${i + 1}`, title: `S${i + 1}`, acceptanceCriterion: `AC${i + 1}`, effort: 'low' })) })
const blockerFinding = finding({ summary: 'SQL injection in query builder', severity: 'blocker' })

console.log('\nthe defaults cap the refuter fan-out at 3 claims per gate and the design at 2 rounds:')
{
  const manyClaims = { claims: ['c1', 'c2', 'c3', 'c4', 'c5'].map(c => ({ claim: c, blastRadius: 'major' })) }
  const claimed = await runWorkhorse({ args: baseArgs(), agentFn: overriding({ 'claims:': () => manyClaims }) })
  const attacked = new Set(claimed.calls.filter(c => c.opts.label.startsWith('refute:'))
    .flatMap(c => ['c1', 'c2', 'c3', 'c4', 'c5'].filter(n => c.prompt.includes(`"${n}"`) || c.prompt.includes(n))))
  await t('by default 3 claims are examined, not 5', () => attacked.size === 3)
  const raised = await runWorkhorse({ args: baseArgs({ maxClaimsPerGate: 5 }), agentFn: overriding({ 'claims:': () => manyClaims }) })
  await t('maxClaimsPerGate: 5 examines 5', () => ['c1', 'c2', 'c3', 'c4', 'c5'].every(n =>
    raised.calls.some(c => c.opts.label.startsWith('refute:') && c.prompt.includes(n))))
  const rejecting = await runWorkhorse({ args: baseArgs(), agentFn: overriding({
    'plan-review:': () => ({ verdict: 'revise', findings: [{ category: 'x', concern: 'redo', mustFix: true }] }) }) })
  const planRounds = rejecting.calls.filter(c => /^plan:r\d+$/.test(c.opts.label)).length
  await t('by default the plan gets 2 rounds, then the run stops', () => planRounds === 2 && rejecting.stoppedAt !== undefined)
}

console.log('\na gate that did not run never reads as passed:')
{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: mkAgent({ reviewDies: ['_single'] }) })
  await t('a dead single reviewer blocks mergeReady', () => r.mergeReady === false)
  await t('...and says why', () => r.mergeBlockedBy.some(b => /review did not run/.test(b)))
}
{
  const r = await runWorkhorse({ args: baseArgs({ reviewStance: 'quorum', reviewConcerns: ['security', 'tests'] }),
    agentFn: mkAgent({ reviewDies: ['security', 'tests', 'quality-standard'] }) })
  await t('a quorum whose every lens died blocks mergeReady', () => r.mergeReady === false)
}
{
  const r = await runWorkhorse({ args: baseArgs({ reviewStance: 'quorum', reviewConcerns: ['security', 'tests'] }),
    agentFn: mkAgent({ reviewDies: ['security'] }) })
  await t('one dead lens blocks too — that concern was never reviewed',
    () => r.mergeReady === false && r.mergeBlockedBy.some(b => /security/.test(b)))
}
{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: mkAgent({ reviews: { _single: [blockerFinding] } }) })
  const review = r.calls.filter(c => (c.opts.label || '').startsWith('refute:') && c.opts.phase === 'Review')
  await t('a blocking review finding is refuted by exactly one agent', () => review.length === 1)
}

{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: overriding({ 'refute:': () => null },
    mkAgent({ reviews: { _single: [blockerFinding] } })) })
  await t('a blocker whose refuters all died is not dropped: it blocks as unadjudicated',
    () => r.mergeReady === false && r.mergeBlockedBy.some(b => /unadjudicated/.test(b)))
}
{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: overriding(
    { 'refute:': () => ({ status: 'unverifiable', evidence: 'no runtime' }) },
    mkAgent({ reviews: { _single: [blockerFinding] } })) })
  await t('...and the same when every refuter answers "unverifiable"', () => r.mergeReady === false)
}
{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: overriding(
    { 'refute:': () => ({ status: 'refuted', evidence: 'the guard is at a.js:3' }) },
    mkAgent({ reviews: { _single: [blockerFinding] } })) })
  await t('a finding actually refuted is dropped and does not block (control)', () => r.mergeReady === true)
}
{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: overriding({ 'refute:': () => null },
    mkAgent({ reviews: { _single: [finding({ severity: 'nit' })] } })) })
  await t('an unadjudicated nit does not block — it would not block if confirmed either', () => r.mergeReady === true)
}
{
  let round = 0
  const r = await runWorkhorse({ args: baseArgs(), agentFn: overriding({
    'claims:plan': () => (round === 1 ? null : undefined),
    'plan:': () => { round++ },
    'plan-review:r1': () => ({ verdict: 'revise', findings: [{ category: 'x', concern: 'y', mustFix: true }] }) }) })
  await t('a dead extractor in a plan round that was then replaced does not block the approved plan',
    () => r.mergeReady === true)
}
{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: overriding({ 'claims:plan': () => null }) })
  await t('a dead claim extractor at the plan gate blocks mergeReady', () =>
    r.mergeReady === false && r.mergeBlockedBy.some(b => /plan/.test(b)))
}
{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: overriding(
    { 'red-check:': () => ({ status: 'unverifiable', evidence: 'could not run it' }) }) })
  await t('a RED the checker could not confirm is not a real red', () =>
    r.mergeReady === false && r.slices[0].skipped === 'false red')
}
{
  const r = await runWorkhorse({ args: baseArgs({ maxSlices: 1 }), agentFn: overriding({ slice: () => nSlices(2) }) })
  await t('slices left past the maxSlices cap block mergeReady', () =>
    r.mergeReady === false && r.mergeBlockedBy.some(b => /cap/.test(b)))
}
{
  let r = null
  try {
    r = await runWorkhorse({ args: baseArgs(), agentFn: overriding({ 'green:': () => { throw new Error('budget exceeded') } }) })
  } catch {}
  await t('one tree: a slice that throws does not reject the run', () => r !== null)
  await t('...the retro still runs and the slice is reported as not landed', () =>
    r && r.calls.some(c => c.opts.label === 'retro') && r.mergeReady === false &&
    /budget exceeded/.test(r.slices[0].skipped || ''))
}

// ---------------------------------------------------------------------------
// INPUTS THAT WOULD LET A GATE PASS SILENTLY ARE REFUSED, AND A DEAD AGENT IS NO VOTE.
// ---------------------------------------------------------------------------
const rejects = async (args, re) => {
  try { await runWorkhorse({ args, agentFn: mkAgent() }); return false } catch (e) { return re.test(e.message) }
}

console.log('\nconfig that would skip or fake a gate throws:')
await t('maxPlanRounds 0 throws', () => rejects(baseArgs({ maxPlanRounds: 0 }), /maxPlanRounds must be at least 1/))
await t('a fable tier throws', () => rejects(baseArgs({ tiers: { document: 'fable' } }), /never run on fable/))
{
  const r = await runWorkhorse({ args: baseArgs({ reviewStance: 'quorum', reviewConcerns: 'security' }), agentFn: mkAgent() })
  const labels = reviewCalls(r).map(c => c.opts.label).sort()
  await t('a string reviewConcerns is one concern, not its characters',
    () => labels.join() === 'review:s1:quality-standard,review:s1:security')
}

console.log('\na dead refuter is no verdict:')
{
  const claim = 'the cache is write-through'
  const base = mkClaimAgent({ claims: [claim], verdicts: {} })
  const r = await runWorkhorse({ args: baseArgs(), agentFn: overriding(
    { 'refute:': () => null }, base) })
  const p = promptFor(r, 'plan:r1')
  await t('a dead refuter does not hold a premise claim',
    () => !p.slice(p.indexOf('VERIFIED PREMISE'), p.indexOf('<spec>')).includes(claim))
}
{
  const claim = 'the cache is write-through'
  const base = mkClaimAgent({ claims: [claim], verdicts: {} })
  let n = 0
  const r = await runWorkhorse({ args: baseArgs(), agentFn: overriding(
    { 'refute:': () => (++n <= 1 ? null : undefined) }, base) })
  const p = promptFor(r, 'plan:r1')
  await t('a transient death is not memoized: the later gate re-proves the claim',
    () => p.slice(p.indexOf('VERIFIED PREMISE'), p.indexOf('<spec>')).includes(claim) &&
          r.calls.filter(c => c.opts.label.startsWith('refute:') && c.prompt.includes(claim)).length === 2)
}

console.log('\ntiers.refuters escalates a claim from the cheapest refuter; without it nothing changes:')
{
  const LIST = [{ model: 'haiku', effort: 'low' }, { model: 'sonnet' }, { model: 'opus', effort: 'max' }]
  const refutes = r => r.calls.filter(c => c.opts.label.startsWith('refute:'))
  // `answers` maps a model to its verdict; a model without one returns nothing, like a dead agent.
  const reviewing = (refuters, answers, summaries) => runWorkhorse({ args: baseArgs(refuters && { tiers: { refuters } }), agentFn: overriding(
    { 'refute:': (p, o) => answers[o.model] ? { status: answers[o.model], evidence: `${o.model} evidence` } : null },
    mkAgent({ reviews: { _single: summaries.map(summary => finding({ summary, severity: 'blocker' })) } })) })
  const outcome = r => findingsOf(r).length ? 'confirmed' : r.mergeBlockedBy.some(b => /unadjudicated/.test(b)) ? 'unsettled' : 'refuted'

  // Frozen from the script as it was before tiers.refuters existed.
  const BEFORE = 'workspace sonnet/low, baseline opus/low, spec opus/high, claims:spec opus/medium, refute:1 opus/high, grill:r1 opus/high, ' +
    'claims:sharpened spec opus/medium, plan:r1 opus/high, plan-review:r1 opus/high, claims:plan opus/medium, refute:1 opus/high, ' +
    'decompose opus/high, split-check opus/high, refute:1 opus/high, answer opus/high, refute:1 opus/high, slice opus/medium, red:s1 opus/low, ' +
    'red-check:s1 opus/high, guard:s1:red sonnet/low, green:s1 opus/low, guard:s1:green sonnet/low, review:s1 opus/high, refute:1 opus/high, ' +
    'refute:1 opus/high, refute:1 opus/high, refute:1 opus/high, document opus/medium, retro opus/medium, record sonnet/low'
  const untiered = await runWorkhorse({ args: baseArgs(), agentFn: overriding({
    'claims:spec': () => ({ claims: [{ claim: 'the spec claim', whyLoadBearing: 'w', blastRadius: 'total' }] }),
    'claims:plan': () => ({ claims: [{ claim: 'the plan claim', whyLoadBearing: 'w', blastRadius: 'total' }] }),
    'refute:': p => /Claim: (the plan claim|the atom holds|finding 1)\n/.test(p) && !p.includes('ANSWER-EVIDENCE') ? { status: 'unverifiable', evidence: 'no runtime' }
      : p.includes('Claim: finding 2\n') ? { status: 'refuted', evidence: 'guarded' } : p.includes('Claim: finding 3\n') ? null : undefined,
    'answer': () => ({ answers: [{ id: 'C1', action: 'answered', evidence: 'ANSWER-EVIDENCE ran it' }] }),
  }, mkAgent({ reviews: { _single: ['0', '1', '2', '3'].map(n => finding({ summary: `finding ${n}` })) } })) })
  await t('without a list the run dispatches the same calls as before, in the same order, on the same models and efforts',
    () => untiered.calls.map(c => `${c.opts.label} ${c.opts.model}/${c.opts.effort}`).join(', ') === BEFORE)
  await t('...and neither logs nor records anything new', () => !untiered.logs.some(l => /Refuters:/.test(l)) && !('refutations' in untiered))

  const many = Array.from({ length: 1000 }, (_, i) => `finding ${i} drops the last row`)
  const summaryOf = c => c.prompt.match(/^Claim: (.*)$/m)[1]
  const sampled = async texts => refutes(await reviewing(LIST, { haiku: 'confirmed', sonnet: 'confirmed' }, texts))
    .filter(c => c.opts.model === 'sonnet').map(summaryOf).sort()
  const spotted = await sampled(many)
  await t(`about 5% of plain confirmations are spot-checked (${spotted.length} of ${many.length})`, () => spotted.length >= 30 && spotted.length <= 70)
  await t('...chosen by the claim text alone, so a resumed run picks the same ones',
    async () => (await sampled([...many].reverse())).join() === spotted.join())
  const spot = spotted[0]
  const plain = many.find(m => !spotted.includes(m))

  const TWO = [LIST[0], LIST[2]]
  for (const [refuters, text, answers, asked, expected] of [
    [LIST, plain, { haiku: 'confirmed' }, 'haiku', 'confirmed'],
    [LIST, plain, { haiku: 'refuted', sonnet: 'refuted' }, 'haiku,sonnet', 'refuted'],
    [LIST, plain, { haiku: 'unverifiable', sonnet: 'unverifiable' }, 'haiku,sonnet', 'unsettled'],
    [LIST, plain, { haiku: 'refuted', sonnet: 'confirmed', opus: 'confirmed' }, 'haiku,sonnet,opus', 'confirmed'],
    [LIST, plain, { haiku: 'refuted', sonnet: 'confirmed', opus: 'refuted' }, 'haiku,sonnet,opus', 'refuted'],
    [LIST, plain, { haiku: 'unverifiable', sonnet: 'refuted', opus: 'confirmed' }, 'haiku,sonnet,opus', 'confirmed'],
    [LIST, plain, { sonnet: 'confirmed', opus: 'refuted' }, 'haiku,sonnet,opus', 'refuted'],
    [LIST, plain, { opus: 'confirmed' }, 'haiku,sonnet,opus', 'confirmed'],
    [LIST, plain, { haiku: 'refuted', sonnet: 'confirmed' }, 'haiku,sonnet,opus', 'unsettled'],
    [TWO, plain, { haiku: 'refuted', opus: 'confirmed' }, 'haiku,opus', 'confirmed'],
    [TWO, plain, { haiku: 'unverifiable', opus: 'refuted' }, 'haiku,opus', 'refuted'],
    [TWO, plain, { haiku: 'refuted' }, 'haiku,opus', 'unsettled'],
    [[LIST[0]], spot, { haiku: 'confirmed' }, 'haiku', 'confirmed'],
    [LIST, spot, { haiku: 'confirmed', sonnet: 'confirmed' }, 'haiku,sonnet', 'confirmed'],
    [LIST, spot, { haiku: 'confirmed', sonnet: 'refuted', opus: 'confirmed' }, 'haiku,sonnet,opus', 'confirmed'],
    [LIST, spot, { haiku: 'confirmed', sonnet: 'refuted', opus: 'refuted' }, 'haiku,sonnet,opus', 'refuted'],
    [TWO, spot, { haiku: 'confirmed', opus: 'refuted' }, 'haiku,opus', 'refuted'],
  ]) {
    const r = await reviewing(refuters, answers, [text])
    const told = refuters.map(({ model }) => `${model} ${answers[model] || 'no verdict'}`).join(', ')
    await t(`${text === spot ? 'spot check: ' : ''}${told} -> asks ${asked}, ${expected}`,
      () => refutes(r).map(c => c.opts.model).join() === asked && outcome(r) === expected)
  }

  const split = await reviewing(LIST, { haiku: 'refuted', sonnet: 'confirmed', opus: 'refuted' }, [plain])
  const single = await reviewing(null, { opus: 'confirmed' }, [plain])
  await t('each refuter runs at its own effort, or at efforts.verify when it names none',
    () => refutes(split).map(c => `${c.opts.label} ${c.opts.effort}`).join() === 'refute:1 low,refute:2 high,refute:3 max')
  await t('every refuter gets the very prompt a single refuter gets, so none learns of another verdict',
    () => new Set([...refutes(split), ...refutes(single)].map(c => c.prompt.replace(/\bh\d+\b/g, 'sha'))).size === 1)

  const tally = await reviewing(TWO, { haiku: 'confirmed', opus: 'refuted' }, [plain, spot])
  const refuterLines = r => r.logs.filter(l => /^Refuters: /.test(l))
  await t('the run logs one line with claims per model, escalations, spot checks and overturned ones', () =>
    refuterLines(tally).join() === 'Refuters: haiku 2 claim(s), opus 1 claim(s); 0 escalated; 1 spot-checked, 1 overturned' &&
    refuterLines(split).join() === 'Refuters: haiku 1 claim(s), sonnet 1 claim(s), opus 1 claim(s); 1 escalated; 0 spot-checked, 0 overturned')
  const dead = await reviewing(TWO, { haiku: 'confirmed' }, [spot])
  await t('a spot check whose refuter died is not counted as overturned', () => /1 spot-checked, 0 overturned$/.test(refuterLines(dead).join()))
  await t('the record keeps every vote with its model', () => JSON.stringify(split.refutations) === JSON.stringify([{ phase: 'Review', claim: plain,
    spotCheck: false, votes: [{ model: 'haiku', status: 'refuted' }, { model: 'sonnet', status: 'confirmed' }, { model: 'opus', status: 'refuted' }] }]))

  const gated = (answers, refuters = LIST) => runWorkhorse({ args: baseArgs({ tiers: { refuters } }), agentFn: overriding({
    'refute:': (p, o) => { const a = answers(o); return a ? { status: a, evidence: `${o.model} evidence` } : null } },
  mkClaimAgent({ claims: [plain], verdicts: {} })) })
  const settled = await gated(o => ({ haiku: 'refuted', sonnet: 'confirmed', opus: 'confirmed' })[o.model])
  await t('an escalated verdict is memoized: a later gate that extracts the same claim asks nobody', () => refutes(settled).length === 3)
  let opusCalls = 0
  const retried = await gated(o => o.model === 'opus' ? (opusCalls++ ? 'confirmed' : null) : 'refuted', TWO)
  await t('a dead deciding refuter is not memoized: the later gate asks again and can hold the claim',
    () => refutes(retried).map(c => c.opts.model).join() === 'haiku,opus,haiku,opus')
  const refused = await gated(o => ({ haiku: 'refuted', sonnet: 'confirmed', opus: 'refuted' })[o.model])
  await t('the planner is shown every vote on a refuted claim', () => ['vote refuted: haiku evidence', 'vote confirmed: sonnet evidence',
    'vote refuted: opus evidence'].every(line => promptFor(refused, 'plan:r2').includes(line)))

  for (const [what, refuters] of Object.entries({ 'an empty list': [], 'more than three refuters': [...LIST, { model: 'opus' }], 'a bare model name': ['sonnet'],
    'a refuter without a model': [{ effort: 'low' }], 'a fable refuter': [{ model: 'sonnet' }, { model: 'fable' }],
    'an unknown effort': [{ model: 'sonnet', effort: 'extreme' }], 'a list that is not a list': { model: 'sonnet' } })) {
    await t(`${what} throws`, () => rejects(baseArgs({ tiers: { refuters } }), /tiers\.refuters must be/))
  }
}

console.log('\na verdict on one slice is not reused for another:')
{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: overriding({
    slice: () => nSlices(2),
    'refute:': prompt => (prompt.includes('Slice: S1') ? { status: 'refuted', evidence: 'guarded' }
      : prompt.includes('Slice: S2') ? { status: 'confirmed', evidence: 'repro' } : undefined) },
    mkAgent({ reviews: { _single: [blockerFinding] } })) })
  const s2 = r.slices.find(s => s.id === 's2')
  await t('s2 keeps its own confirmed blocker', () => s2.verifiedFindings.length === 1 && r.mergeReady === false)
}

console.log('\na grill that dies later keeps the earlier round:')
{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: overriding({
    'grill:r1': () => ({ holes: [], verdict: 'needs-another-round', acceptanceCriteria: ['AC-from-round-1'] }),
    'grill:r2': () => null }) })
  await t('round 1 criteria reach the plan', () => promptFor(r, 'plan:r1').includes('AC-from-round-1'))
}

console.log('\na rejected plan always says why:')
{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: overriding({
    'plan-review:r1': () => ({ verdict: 'revise', findings: [{ category: 'x', concern: 'consider caching', mustFix: false }] }) }) })
  await t('non-must-fix findings are forwarded', () =>
    /consider caching/.test(promptFor(r, 'plan:r2')) && /REJECTED/.test(promptFor(r, 'plan:r2')))
  const r2 = await runWorkhorse({ args: baseArgs(), agentFn: overriding({
    'plan-review:r1': () => ({ verdict: 'revise', findings: [] }) }) })
  await t('with no findings the planner still learns it was rejected', () => /REJECTED/.test(promptFor(r2, 'plan:r2')))
}

console.log('\nan approved plan with a refuted claim does not forward optional findings:')
{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: overriding({
    'claims:plan': () => ({ claims: [{ claim: 'plan claim X', blastRadius: 'total' }] }),
    'refute:': prompt => prompt.includes('plan claim X') ? { status: 'refuted', evidence: 'no' } : undefined,
    'plan-review:r1': () => ({ verdict: 'approved', findings: [{ category: 'perf', concern: 'OPTIONAL-consider caching', mustFix: false }] }) }) })
  await t('the refuted claim is forwarded but the optional finding is not', () =>
    promptFor(r, 'plan:r2').includes('plan claim X') && !promptFor(r, 'plan:r2').includes('OPTIONAL-consider caching'))
}

console.log('\nan approved last round is not vetoed by a refuted claim, and claims must quote the saved plan:')
{
  const planWithPath = () => ({ approach: 'a', components: ['c'], failureModes: [{ failure: 'f', blockedBy: 'b' }],
    alternativesRejected: [{ alternative: 'x', whyRejected: 'y' }], testStrategy: 't', planPath: 'docs/plan.md' })
  const refutedClaim = { 'plan:': planWithPath,
    'claims:plan': () => ({ claims: [{ claim: 'plan claim X', quote: 'X is so', whyLoadBearing: 'w', blastRadius: 'total' }] }),
    'quotes:plan': () => ({ missing: [] }),
    'refute:': prompt => prompt.includes('plan claim X') ? { status: 'refuted', evidence: 'no' } : undefined }
  const r = await runWorkhorse({ args: baseArgs({ maxPlanRounds: 1 }), agentFn: overriding(refutedClaim) })
  await t('approved, 0 must-fix, 1 refuted claim on the last round still reaches slicing',
    () => r.stoppedAt === undefined && r.calls.some(c => c.opts.label === 'slice'))
  await t('...and the refuted claim is recorded as deferred', () => r.deferred.some(d => /refuted/.test(d.what) && /plan claim X/.test(d.detail.join())))
  const two = await runWorkhorse({ args: baseArgs({ maxPlanRounds: 2 }), agentFn: overriding(refutedClaim) })
  await t('on an earlier round the refuted claim goes back to the planner, who may rebut it',
    () => /plan:r2/.test(two.calls.map(c => c.opts.label).join()) && /does not make a claim/.test(promptFor(two, 'plan:r2')))
  const gone = await runWorkhorse({ args: baseArgs({ maxPlanRounds: 1 }), agentFn: overriding({ ...refutedClaim,
    'quotes:plan': () => ({ missing: ['X is so'] }) }) })
  await t('a claim whose quote is not in the saved file is dropped before any refuter runs',
    () => !gone.calls.some(c => c.opts.label.startsWith('refute:') && c.prompt.includes('plan claim X')))
  const unquoted = await runWorkhorse({ args: baseArgs({ maxPlanRounds: 1 }), agentFn: overriding({ ...refutedClaim,
    'claims:plan': () => ({ claims: [{ claim: 'plan claim X', whyLoadBearing: 'w', blastRadius: 'total' }] }) }) })
  await t('claims returned without quotes are named as unadjudicated and block the merge',
    () => unquoted.mergeBlockedBy.some(b => /plan: 1 claim\(s\) had no quote/.test(b)))
  await t('the extractor is pointed at the saved file', () => promptFor(r, 'claims:plan').includes('docs/plan.md'))
}

console.log('\nspec skill and chronicle:')
{
  const r = await runWorkhorse({ args: baseArgs({ startedAt: '07-20 09:30' }), agentFn: mkAgent() })
  await t('the spec phase does not call the missing to-spec skill', () => !promptFor(r, 'spec').includes('to-spec') && promptFor(r, 'spec').includes('to-prd'))
  await t('every chronicle rule opens a section for this dispatch',
    () => r.calls.filter(c => c.prompt.includes('Keep a chronicle')).every(c => c.prompt.includes('## Dispatch 07-20 09:30')))
}

console.log('\na local-model session never fans agents out:')
{
  let dispatched = 0, refusal = null
  try { await runWorkhorse({ args: baseArgs({ local: true }), agentFn: async (p, o) => { dispatched++; return mkAgent()(p, o) } }) } catch (e) { refusal = e }
  await t('args.local refuses before any agent runs', () => refusal && /local-model session/.test(refusal.message) && dispatched === 0)
  process.env.CLAUDE_LOCAL = '1'
  refusal = null
  try { await runWorkhorse({ args: baseArgs(), agentFn: mkAgent() }) } catch (e) { refusal = e }
  delete process.env.CLAUDE_LOCAL
  await t('CLAUDE_LOCAL=1 refuses too', () => refusal && /local-model session/.test(refusal.message))
}

console.log('\nmergeBlockedBy tells the truth about the document phase:')
{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: overriding({ document: () => null }) })
  await t('a dead Document agent is named', () => r.mergeReady === false && r.mergeBlockedBy.some(b => /document/.test(b)))
  const r2 = await runWorkhorse({ args: baseArgs(), agentFn: overriding({
    document: () => ({ docsChanged: [], baselineStillGreen: false, baselineOutput: 'red' }) }) })
  await t('a regressed baseline is listed once',
    () => r2.mergeBlockedBy.filter(b => /baseline regressed/.test(b)).length === 1)
}

console.log('\nevery agent is told the lines it must not cross:')
{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: mkAgent() })
  const WRITERS = /^(baseline|spec|grill:|plan:|plan-review:|slice|red:|green:|document|retro)/
  const READERS = /^(claims:|refute:|red-check:|review:)/
  await t('every agent that writes is told never to push, open a PR or merge', () =>
    r.calls.filter(c => WRITERS.test(c.opts.label)).every(c => /never push/i.test(c.prompt)))
  await t('every checker is told the tree is read-only and which git commands are forbidden', () =>
    r.calls.filter(c => READERS.test(c.opts.label)).every(c => /read-only/i.test(c.prompt) && /git stash/.test(c.prompt)))
}

// ---------------------------------------------------------------------------
// An agent() without `effort` inherits the LAUNCHING SESSION's effort: from an xhigh session the
// spec and every refuter ran at xhigh, from a low one the plan review would run at low, and
// nothing said so. So every dispatch must name both. The run below can only vouch for the call sites
// it reaches, so the `agent(` call sites in the source are also counted against the kinds the run
// reaches. The count relies on one call site per kind: a new kind gets its own call site, and the run
// is taught to reach it.
// ---------------------------------------------------------------------------
console.log('\nevery dispatch names its model and effort — nothing inherits the launching session:')
{
  const everyKind = (args) => runWorkhorse({ args, agentFn: overriding({
    'plan:': () => ({ approach: 'a', components: ['c'], failureModes: [{ failure: 'f', blockedBy: 'b' }],
      alternativesRejected: [{ alternative: 'x', whyRejected: 'y' }], testStrategy: 't', planPath: 'docs/plan.md' }),
    'claims:plan': () => ({ claims: [{ claim: 'p', quote: 'q', whyLoadBearing: 'w', blastRadius: 'total' }] }),
    'claims:': () => ({ claims: [{ claim: 'c', quote: 'q', whyLoadBearing: 'w', blastRadius: 'total' }] }),
    'quotes:': () => ({ missing: [] }),
    'refute:': p => p.includes('ANSWER-EVIDENCE') ? undefined
      : /Claim: (p|the atom holds)\n/.test(p) ? { status: 'unverifiable', evidence: 'no runtime here' } : undefined,
    'answer': () => ({ answers: [{ id: 'C1', action: 'answered', evidence: 'ANSWER-EVIDENCE ran it' }] }),
  }, mkAgent({ reviews: { _single: [finding()] } })) })
  const kindOf = c => c.opts.label.split(':')[0]
  const effortsByKind = r => {
    const m = {}
    for (const c of r.calls) (m[kindOf(c)] ||= new Set()).add(c.opts.effort)
    return Object.fromEntries(Object.entries(m).sort().map(([k, s]) => [k, [...s].join('|')]))
  }
  const r = await everyKind(baseArgs())
  const KINDS = ['baseline', 'spec', 'grill', 'plan', 'plan-review', 'claims', 'quotes', 'refute', 'slice',
    'red', 'red-check', 'green', 'review', 'document', 'retro', 'decompose', 'split-check', 'answer', 'record', 'workspace', 'guard']
  await t('the run reaches every kind of step', () => KINDS.every(k => r.calls.some(c => kindOf(c) === k)))
  const callSites = (SRC.match(/\bagent\((?!\))/g) || []).length
  await t(`...and the script has no agent() call site beyond those kinds (${callSites} call sites, ${KINDS.length} kinds)`,
    () => callSites === KINDS.length)
  await t('every dispatched agent sets an explicit model and effort', () => {
    const bare = r.calls.filter(c => !c.opts.model || !c.opts.effort).map(c => c.opts.label)
    if (bare.length) console.log('      no model or effort: ' + [...new Set(bare)].join(', '))
    return !bare.length
  })
  await t('defaults: planning, review and verification high; claims medium; quotes low; build at the slice effort',
    () => JSON.stringify(effortsByKind(r)) === JSON.stringify(Object.fromEntries(Object.entries({
      workspace: 'low', guard: 'low', baseline: 'low', spec: 'high', claims: 'medium', quotes: 'low', refute: 'high', grill: 'high', plan: 'high',
      'plan-review': 'high', slice: 'medium', red: 'low', 'red-check': 'high', green: 'low', review: 'high',
      document: 'medium', retro: 'medium', decompose: 'high', 'split-check': 'high', answer: 'high', record: 'low' }).sort())))
  const o = effortsByKind(await everyKind(baseArgs({ efforts: { review: 'max', verify: 'xhigh', quotes: 'medium', plan: 'max' } })))
  await t('cfg.efforts overrides a phase and leaves the rest at their defaults',
    () => o.review === 'max' && o.refute === 'xhigh' && o['red-check'] === 'xhigh' && o.quotes === 'medium' && o.spec === 'high' &&
      o.decompose === 'xhigh' && o['split-check'] === 'xhigh' && o.answer === 'max')
  await t('an unknown effort value throws', () => rejects(baseArgs({ efforts: { plan: 'extreme' } }), /efforts\.plan is 'extreme'/))
}

console.log('\none run worktree — every agent is told where to work, and a slice whose commits land elsewhere fails:')
{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: mkAgent({ reviews: { _single: [finding()] } }) })
  const others = r.calls.filter(c => c.opts.label !== 'workspace')
  const first = r.calls[0]
  await t('the workspace step is the first dispatch', () => first.opts.label === 'workspace')
  await t('...and no agent runs before the worktree is known', () => r.calls.indexOf(first) === 0 && others.length === r.calls.length - 1)
  await t('every later prompt names the run worktree and its branch',
    () => others.every(c => c.prompt.includes(WORKSPACE.path) && c.prompt.includes(WORKSPACE.branch)))
  await t('...and the builders are told to commit', () => /commit the test/i.test(promptFor(r, 'red:s1')) && /Commit the change/.test(promptFor(r, 'green:s1')))
  await t('no prompt tells an agent to commit on "the branch you were started on"', () => !r.calls.some(c => /started on/.test(c.prompt)))
  await t('a guard follows the red step and the green step of the slice',
    () => ['guard:s1:red', 'guard:s1:green'].every(l => r.calls.some(c => c.opts.label === l)))
  await t('the green guard is told the branch head the red step left', () => /h1/.test(promptFor(r, 'guard:s1:green')))
  await t('the guard checks the slice commits against the main checkout, not a snapshot of its head', () => {
    const p = promptFor(r, 'guard:s1:green')
    return p.includes('merge-base --is-ancestor') && p.includes(`git -C ${WORKSPACE.mainPath} rev-list`) &&
      p.includes('--not HEAD refs/heads/master') && !p.includes(WORKSPACE.mainHead) && !/must print m\d/.test(p)
  })
  await t('the result names the worktree and branch, so the dispatcher can open the PR', () => r.compact.worktree === WORKSPACE.path && r.compact.branch === WORKSPACE.branch)
  await t('the dispatcher can name the worktree and branch', async () => {
    const named = await runWorkhorse({ args: baseArgs({ worktree: '/w/x', branch: 'feat/x' }), agentFn: mkAgent() })
    return /\/w\/x/.test(promptFor(named, 'workspace')) && /feat\/x/.test(promptFor(named, 'workspace'))
  })

  const stray = (step) => async (p, o) => o.label === `guard:s1:${step}`
    ? { ok: false, runHead: 'h0', problems: ['git -C /repo rev-parse HEAD printed e6822a75, expected m0'] } : mkAgent()(p, o)
  const redStray = await runWorkhorse({ args: baseArgs(), agentFn: stray('red') })
  await t('red commits that land in the main checkout skip the slice, name the cause, and stop the merge',
    () => redStray.slices[0].skipped.includes('did not land only on') && redStray.slices[0].skipped.includes('e6822a75') &&
      redStray.mergeReady === false && !redStray.calls.some(c => c.opts.label === 'green:s1'))
  const greenStray = await runWorkhorse({ args: baseArgs(), agentFn: stray('green') })
  await t('green commits that land elsewhere fail the slice even though its test passed',
    () => greenStray.slices[0].green === false && /did not land only on/.test(greenStray.slices[0].skipped) && greenStray.mergeReady === false)
  const noGuard = await runWorkhorse({ args: baseArgs(), agentFn: async (p, o) => o.label.startsWith('guard:') ? null : mkAgent()(p, o) })
  await t('a guard that returns nothing fails the slice rather than passing it', () => noGuard.slices[0].skipped && noGuard.mergeReady === false)

  const died = await runWorkhorse({ args: baseArgs(), agentFn: async (p, o) => o.label === 'workspace' ? { ...WORKSPACE, path: '' } : mkAgent()(p, o) }).then(() => null, e => e)
  await t('no worktree: the run throws before building anything', () => died && /no run worktree/.test(died.message))
  const inMain = await runWorkhorse({ args: baseArgs(), agentFn: async (p, o) => o.label === 'workspace' ? { ...WORKSPACE, path: WORKSPACE.mainPath } : mkAgent()(p, o) }).then(() => null, e => e)
  await t('a worktree that is the main checkout is refused', () => inMain && /Refusing to build there/.test(inMain.message))
  const onDefault = await runWorkhorse({ args: baseArgs(), agentFn: async (p, o) => o.label === 'workspace' ? { ...WORKSPACE, branch: 'master' } : mkAgent()(p, o) }).then(() => null, e => e)
  await t('a run branch that is the default branch is refused', () => onDefault && /Refusing to build there/.test(onDefault.message))
}

console.log('\nrun checkout choices — in place, cloud, resume, commit range, unrelated movement:')
{
  const inPlaceWs = { ...WORKSPACE, path: '/clone', mainPath: '/clone', branch: 'claude/session-x', mainBranch: 'claude/session-x' }
  const withWs = ws => async (p, o) => o.label === 'workspace' ? ws : mkAgent()(p, o)
  const ran = (args, ws) => runWorkhorse({ args, agentFn: withWs(ws) }).then(r => ({ r }), e => ({ e }))
  const plain = await runWorkhorse({ args: baseArgs(), agentFn: mkAgent() })
  const namedRun = await runWorkhorse({ args: baseArgs({ worktree: '/w/x', branch: 'feat/x' }), agentFn: mkAgent() })

  const inPlace = await ran(baseArgs({ inPlace: true }), inPlaceWs)
  await t('F1: inPlace runs in the dispatcher\'s own checkout on its own branch',
    () => inPlace.r && inPlace.r.compact.worktree === '/clone' && inPlace.r.compact.branch === 'claude/session-x')
  await t('F1: ...the workspace step is told to create neither a worktree nor a branch', () => {
    const p = promptFor(inPlace.r, 'workspace')
    return /do not create a worktree or a branch/i.test(p) && !/worktree add/.test(p)
  })
  await t('F1: ...and the guard drops the main-checkout check but keeps the default-branch one', () => {
    const p = promptFor(inPlace.r, 'guard:s1:green')
    return !p.includes('--not HEAD') && p.includes('--not refs/heads/master') && p.includes('merge-base --is-ancestor')
  })
  await t('F1: without the flag the workspace step still makes a worktree', () => /worktree add/.test(promptFor(plain, 'workspace')))
  const onDefault = await ran(baseArgs({ inPlace: true }), { ...inPlaceWs, branch: 'master', mainBranch: 'master' })
  await t('F1: in place on the default branch is still refused', () => onDefault.e && /Refusing to build there/.test(onDefault.e.message))
  const detached = await ran(baseArgs({ inPlace: true }), { ...inPlaceWs, branch: '' })
  await t('F1: in place on a detached HEAD is refused', () => detached.e && /no run worktree/.test(detached.e.message))
  const viaPath = await ran(baseArgs({ worktree: '/clone' }), inPlaceWs)
  await t('F1: a dispatcher that names the main checkout as the worktree is accepted', () => viaPath.r && viaPath.r.compact.worktree === '/clone')
  const stranger = await ran(baseArgs(), inPlaceWs)
  await t('F1: without the flag or a cloud session, the main checkout is still refused',
    () => stranger.e && /Refusing to build there/.test(stranger.e.message))
  process.env.CLAUDE_CODE_REMOTE = 'true'
  const cloud = await ran(baseArgs(), inPlaceWs)
  delete process.env.CLAUDE_CODE_REMOTE
  await t('F1: a cloud session (CLAUDE_CODE_REMOTE=true) runs in place with no args',
    () => cloud.r && cloud.r.compact.branch === 'claude/session-x')

  const p0 = promptFor(plain, 'workspace')
  await t('F2: a re-run adopts the worktree that already exists at the default path',
    () => /already exists/.test(p0) && /adopt/i.test(p0) && /clean/.test(p0))
  await t('F2: ...and does not make it a second time', () => /do not run .git worktree add. again/i.test(p0))
  await t('F2: ...the same adoption step is given when the dispatcher names the worktree',
    () => /already exists/.test(promptFor(namedRun, 'workspace')) && /adopt/i.test(promptFor(namedRun, 'workspace')))

  const rangeRun = await runWorkhorse({ args: baseArgs(), agentFn: mkAgent({ reviews: { _single: [finding({ severity: 'blocker' })] } }) })
  const rangeHead = 'h' + heads
  const RANGE = `${WORKSPACE.runHead}..${rangeHead}`
  await t('Q2: the review prompt names the slice\'s exact commit range',
    () => promptFor(rangeRun, 'review:s1').includes(RANGE) && promptFor(rangeRun, 'review:s1').includes(`git -C ${WORKSPACE.path} diff ${WORKSPACE.runHead} ${rangeHead}`))
  const refuters = rangeRun.calls.filter(c => /^refute:/.test(c.opts.label))
  await t('Q2: the run reaches the refuters, so the check below cannot pass on an empty list', () => refuters.length > 0)
  await t('Q2: every refuter prompt names the same range', () => refuters.every(c => c.prompt.includes(RANGE)))
  const base = mkAgent()
  const two = await runWorkhorse({ args: baseArgs(), agentFn: async (p, o) => o.label === 'slice'
    ? { slices: [{ id: 's1', title: 'S1', acceptanceCriterion: 'A1', effort: 'low' }, { id: 's2', title: 'S2', acceptanceCriterion: 'A2', effort: 'low' }] }
    : base(p, o) })
  const range = label => (promptFor(two, label).match(/(\w+)\.\.(\w+)/) || [])
  await t('Q2: the second slice is reviewed against its own range, which starts where the first ended',
    () => range('review:s1')[1] === WORKSPACE.runHead && range('review:s2')[1] === range('review:s1')[2] && range('review:s2')[2] !== range('review:s1')[2])

  await t('Q1: the guard stores no head of the main checkout, so another session moving master cannot trip it', () => {
    const p = promptFor(plain, 'guard:s1:red')
    return !p.includes(WORKSPACE.mainHead) && !/must print m\d/.test(p)
  })
  await t('Q1: ...it asks that none of the slice commits is reachable from the main checkout HEAD or the default branch',
    () => promptFor(plain, 'guard:s1:red').includes('rev-list h0..<new head> --not HEAD refs/heads/master'))
}

console.log('\nF3 — in place the prompts name the run checkout, and never forbid it; in a worktree they still forbid the main one:')
{
  const inPlaceWs = { ...WORKSPACE, path: '/clone', mainPath: '/clone', branch: 'claude/session-x', mainBranch: 'claude/session-x', reflogCount: 0 }
  const ran = async args => runWorkhorse({ args, agentFn: async (p, o) => o.label === 'workspace' ? inPlaceWs : mkAgent({ reviews: { _single: [finding()] } })(p, o) })
  const place = await ran(baseArgs({ inPlace: true }))
  const worktree = await runWorkhorse({ args: baseArgs(), agentFn: mkAgent({ reviews: { _single: [finding()] } }) })
  const builders = ['red:s1', 'green:s1', 'review:s1', 'guard:s1:green']
  await t('F3: in place, no builder, reviewer or guard prompt calls /clone "the main checkout" or says it is not theirs',
    () => builders.every(l => promptFor(place, l).length > 0 && !/main checkout/.test(promptFor(place, l)) && !/not yours/.test(promptFor(place, l))))
  await t('F3: ...every prompt after the workspace step carries no such prohibition',
    () => place.calls.filter(c => c.opts.label !== 'workspace' && /\/clone/.test(c.prompt)).every(c => !/never edit, build, test or commit there/.test(c.prompt) && !/not in the main checkout/.test(c.prompt)))
  await t('F3: ...the builders are told to work in the run checkout and never to commit on the default branch',
    () => /run's checkout \/clone/.test(promptFor(place, 'red:s1')) && /never commit on master/i.test(promptFor(place, 'red:s1')) && /never commit on master/i.test(promptFor(place, 'green:s1')))
  await t('F3: ...the workspace step does not tell the agent to avoid the checkout it reports',
    () => !/do NOT fall back to the main checkout/.test(promptFor(place, 'workspace')))
  await t('F3: in a worktree, builders are still told never to commit in the main checkout',
    () => ['red:s1', 'green:s1'].every(l => /main checkout \/repo: it is not yours, so never edit, build, test or commit there/.test(promptFor(worktree, l))))
  await t('F3: ...and the reviewer is still told to read the code in the worktree, not the main checkout',
    () => /not in the main checkout \/repo/.test(promptFor(worktree, 'review:s1')))
}

console.log('\nQ3 — stray commits into the main checkout are caught by new commit entries in its HEAD reflog:')
{
  const REFLOG = "reflog --format='%H %gs' HEAD"
  const plain = await runWorkhorse({ args: baseArgs(), agentFn: mkAgent() })
  const inPlaceWs = { ...WORKSPACE, path: '/clone', mainPath: '/clone', branch: 'claude/session-x', mainBranch: 'claude/session-x' }
  const place = await runWorkhorse({ args: baseArgs({ inPlace: true }), agentFn: async (p, o) => o.label === 'workspace' ? inPlaceWs : mkAgent()(p, o) })
  await t('Q3: the workspace step records the length of the main checkout\'s HEAD reflog', () => promptFor(plain, 'workspace').includes(REFLOG) && /reflogCount/.test(promptFor(plain, 'workspace')))
  await t('Q3: each guard lists the entries added since, from the same command', () => ['red', 'green'].every(s => promptFor(plain, 'guard:s1:' + s).includes(REFLOG)))
  await t('Q3: the guard prompt says exactly what is caught: new commit entries, not pulls, rebases, checkouts or resets', () => {
    const p = promptFor(plain, 'guard:s1:red')
    return /subject starts with commit/.test(p) && /pull, rebase, checkout, reset and merge entries are not strays/.test(p) && !/--remotes/.test(p)
  })
  await t('Q3: in place there is no separate main checkout, so neither prompt asks', () => !promptFor(place, 'workspace').includes('reflog --format') && !promptFor(place, 'guard:s1:red').includes('reflog --format'))
  const G = 'abc1234'
  const guardSays = (step, reflog, count) => async (p, o) => o.label === 'guard:s1:' + step
    ? { ok: true, runHead: 'h' + (++heads), problems: [], ...(reflog ? { reflog, reflogCount: count === undefined ? 7 + reflog.length : count } : {}) } : mkAgent()(p, o)
  const quiet = await runWorkhorse({ args: baseArgs(), agentFn: guardSays('red', []) })
  await t('Q3: no new reflog entry does not trip the guard', () => !quiet.slices[0].skipped && quiet.calls.some(c => c.opts.label === 'green:s1'))
  for (const [name, entries] of [
    ['a pull --rebase', [G + ' pull --rebase (finish): returning to refs/heads/master', G + ' pull --rebase (pick): wip', G + ' pull --rebase (start): checkout abc']],
    ['a switch to a local-only branch', [G + ' checkout: moving from master to feat']],
    ['a pull --no-rebase', [G + " pull --no-rebase: Merge made by the 'ort' strategy."]],
    ['a fast-forward pull', [G + ' pull: Fast-forward']],
    ['a reset', [G + ' reset: moving to HEAD~1']]]) {
    const r = await runWorkhorse({ args: baseArgs(), agentFn: async (p, o) => o.label === 'guard:s1:green'
      ? { ok: true, runHead: 'h' + (++heads), problems: [], reflogCount: 7 + entries.length, reflog: [], changes: [], testExitCode: 0 } : guardSays('red', entries)(p, o) })
    await t('Q3/F4: ' + name + ' in the main checkout does not trip the guard', () => !r.slices[0].skipped && r.calls.some(c => c.opts.label === 'green:s1'))
  }
  for (const subject of ['commit: stray', 'commit (amend): stray', 'commit (merge): stray', 'commit (initial): stray']) {
    const r = await runWorkhorse({ args: baseArgs(), agentFn: guardSays('red', [G + ' ' + subject]) })
    await t('Q3: a new "' + subject.split(':')[0] + '" entry skips the slice, names it, and stops the merge',
      () => /did not land only on/.test(r.slices[0].skipped) && r.slices[0].skipped.includes(subject) && r.mergeReady === false && !r.calls.some(c => c.opts.label === 'green:s1'))
  }
  const mixed = await runWorkhorse({ args: baseArgs(), agentFn: guardSays('green', [G + ' commit: stray', G + ' pull: Fast-forward']) })
  await t('Q3: ...in the green step too, among entries that are not strays', () => /commit: stray/.test(mixed.slices[0].skipped) && !/Fast-forward/.test(mixed.slices[0].skipped) && mixed.mergeReady === false)
  const twoSteps = await runWorkhorse({ args: baseArgs(), agentFn: async (p, o) => o.label === 'guard:s1:red' ? { ok: true, runHead: 'h' + (++heads), problems: [], reflogCount: 8, reflog: [G + ' pull: Fast-forward'] }
    : o.label === 'guard:s1:green' ? { ok: true, runHead: 'h' + (++heads), problems: [], reflogCount: 8, reflog: [], changes: [], testExitCode: 0 } : mkAgent()(p, o) })
  await t('Q3: each guard counts from the length the previous one reported', () => !twoSteps.slices[0].skipped)
  const silent = await runWorkhorse({ args: baseArgs(), agentFn: guardSays('red', null) })
  await t('Q3: a guard that does not report the reflog fails the slice rather than passing it', () => !!silent.slices[0].skipped && silent.mergeReady === false)
  const odd = await runWorkhorse({ args: baseArgs(), agentFn: guardSays('red', [], 9) })
  await t('Q3: a guard whose count and entries disagree fails the slice', () => !!odd.slices[0].skipped && odd.mergeReady === false)
  const noBase = await runWorkhorse({ args: baseArgs(), agentFn: async (p, o) => o.label === 'workspace' ? { ...WORKSPACE, reflogCount: undefined } : mkAgent()(p, o) }).then(() => null, e => e)
  await t('Q3: a workspace step that does not report the reflog length throws before building', () => noBase && /reflogCount/.test(noBase.message))
  const placeNone = await runWorkhorse({ args: baseArgs({ inPlace: true }), agentFn: async (p, o) => o.label === 'workspace' ? inPlaceWs : guardSays('red', null)(p, o) })
  await t('Q3: in place the reflog is not needed', () => !placeNone.slices[0].skipped)
}

console.log('\nGREEN keeps the RED test — the script judges the changes since RED and a rerun, not the builder\'s claim:')
{
  const RED_HEAD = 'hRED'
  const RED = { testPath: 't.js', testCommand: 'node t.js --slice s1', output: 'FAIL', failedForTheRightReason: true }
  const keeps = (guard, red = {}, ws = WORKSPACE) => async (p, o) =>
    o.label === 'workspace' ? ws
    : o.label === 'red:s1' ? { ...RED, ...red }
    : o.label === 'guard:s1:red' ? { ok: true, runHead: RED_HEAD, problems: [], reflogCount: 7, reflog: [] }
    : o.label === 'guard:s1:green' ? { ok: true, runHead: 'h' + (++heads), problems: [], reflogCount: 7, reflog: [], changes: [], testExitCode: 0, testOutput: 'PASS', ...guard }
    : mkAgent()(p, o)
  const run = (...a) => runWorkhorse({ args: baseArgs(), agentFn: keeps(...a) })
  const kept = r => !r.slices[0].skipped && r.slices[0].green === true && r.calls.some(c => c.opts.label === 'review:s1')
  const broken = (r, text) => !!r.slices[0].skipped && r.slices[0].skipped.includes(text) && !/did not land only on/.test(r.slices[0].skipped) &&
    r.slices[0].green === false && r.mergeReady === false && !r.calls.some(c => c.opts.label === 'review:s1')

  const plain = await run({})
  const p = promptFor(plain, 'guard:s1:green')
  await t('the green guard lists every change since the RED commit, committed or not, with non-ASCII names unquoted',
    () => p.includes(`git -c core.quotePath=false -C ${WORKSPACE.path} diff --name-status --no-renames ${RED_HEAD}\``))
  await t('...and reruns the RED test command', () => p.includes(RED.testCommand))
  await t('the red guard reruns nothing: the test is meant to fail there', () => !promptFor(plain, 'guard:s1:red').includes(RED.testCommand))
  await t('a GREEN that keeps the test passes', () => kept(plain))
  await t('a GREEN that changes code, deletes a non-test file and edits another test passes',
    async () => kept(await run({ changes: ['M\tsrc/a.js', 'A\tsrc/b.js', 'D\tsrc/latest.js', 'M\ttests/other.test.js'] })))
  await t('a GREEN that changes only the root file the RED test is named after passes',
    async () => kept(await run({ changes: ['M\tindex.js'] }, { testPath: 'test/index.js' })))
  for (const [how, testPath, line, ws] of [
    ['as given', 't.js', 'M\tt.js'],
    ['as an absolute path', `${WORKSPACE.path}/t.js`, 'M\tt.js'],
    ['with a ./ prefix', './t.js', 'M\tt.js'],
    ['relative to its package', 'tests/a.test.js', 'M\tpkg/tests/a.test.js'],
    ['with a test name after ::', 'test_x.py::test_y', 'M\ttest_x.py'],
    ['with backslashes', 'tests\\a.test.js', 'M\ttests/a.test.js'],
    ['as an absolute Windows path', 'C:\\repo\\tests\\a.test.js', 'M\ttests/a.test.js', { ...WORKSPACE, path: 'C:\\repo' }],
    ['with a non-ASCII name', 'tests/café.test.js', 'M\ttests/café.test.js'],
    ['deleted outright', 't.js', 'D\tt.js']]) {
    const r = await run({ changes: ['M\tsrc/a.js', line] }, { testPath }, ws)
    await t(`a GREEN that changes the RED test (path ${how}) fails the slice though it reported a pass`, () => broken(r, line))
  }
  for (const f of ['tests/other.js', 'src/__tests__/a.js', 'src/b.test.ts', 'pkg/foo_test.go', 'test_foo.py', 'Foo.Tests/BarTests.cs', 'spec/a_spec.rb']) {
    const r = await run({ changes: ['M\tsrc/a.js', 'D\t' + f] })
    await t(`a GREEN that deletes the test file ${f} fails the slice`, () => broken(r, f))
  }
  const rerun = await run({ testExitCode: 1, testOutput: 'expected 2, got 1' })
  await t('a rerun that fails fails the slice though GREEN reported a pass',
    () => broken(rerun, 'exited 1') && rerun.slices[0].skipped.includes('expected 2, got 1'))
  for (const [what, gap] of [['the changes', { changes: undefined }], ['the rerun', { testExitCode: undefined }]]) {
    const r = await run(gap)
    await t(`a guard that does not report ${what} fails the slice and says so`, () => broken(r, 'did not report the changes since the RED commit'))
  }
  const inPlaceWs = { ...WORKSPACE, path: '/clone', mainPath: '/clone', branch: 'claude/session-x', mainBranch: 'claude/session-x', reflogCount: 0 }
  const place = await runWorkhorse({ args: baseArgs({ inPlace: true }), agentFn: keeps({ changes: ['M\tt.js'] }, {}, inPlaceWs) })
  await t('in place too, a GREEN that changes the RED test fails the slice', () => broken(place, 'M\tt.js'))

  for (const [how, testPath, ws = WORKSPACE] of [
    ['under the main checkout', `${WORKSPACE.mainPath}/tests/a.test.js`],
    ['in Git Bash form', '/c/repo/tests/a.test.js', { ...WORKSPACE, path: 'C:\\repo' }],
    ['on another drive', 'D:\\repo\\tests\\a.test.js', { ...WORKSPACE, path: 'C:\\repo' }],
    ['above the worktree', '../tests/a.test.js']]) {
    const r = await run({ changes: ['M\tsrc/a.js', 'M\ttests/a.test.js'] }, { testPath }, ws)
    await t(`a RED test path ${how}, outside the run worktree, fails the slice and names both paths`,
      () => broken(r, testPath) && r.slices[0].skipped.includes(ws.path))
  }

  const MODEL = { testPath: 'specs/Lease.tla', testCommand: 'tlc -config specs/Lease.cfg specs/Lease.tla' }
  const CHECKS = ['INVARIANT AtMostOneHolder']
  const INV = 'AtMostOneHolder == Cardinality({w \\in Workers : pc[w] = "holding"}) <= 1'
  const LEASE = ['---- MODULE Lease ----', 'EXTENDS FiniteSets', 'CONSTANTS Workers, NoOne', 'VARIABLES owner, pc', '',
    'Take(w) == pc[w] = "checked" /\\ owner\' = w /\\ pc\' = [pc EXCEPT ![w] = "holding"]', '', INV, '====']
  // What git diff -U99999 prints for a changed file, seen with git 2.56.1: the whole file in one hunk.
  const whole = (path, body) => [`diff --git a/${path} b/${path}`, 'index 6ad4eee..a9f6189 100644', `--- a/${path}`, `+++ b/${path}`,
    `@@ -1,${body.filter(l => l[0] !== '+').length} +1,${body.filter(l => l[0] !== '-').length} @@`, ...body]
  const lease = (i, ...edit) => whole('specs/Lease.tla', [...LEASE.slice(0, i).map(l => ' ' + l), ...edit, ...LEASE.slice(i + 1).map(l => ' ' + l)])
  const ACTIONS = lease(5, '-' + LEASE[5], '+Take(w) == pc[w] = "checked" /\\ owner = NoOne /\\ owner\' = w /\\ pc\' = [pc EXCEPT ![w] = "holding"] \\* src/lease.js:12')
  const model = (modelDiff, guard = {}, red = MODEL) =>
    run({ changes: ['M\tsrc/lease.js', 'M\t' + red.testPath], modelDiff, modelChecks: CHECKS, ...guard }, red)
  const modelRun = await model(ACTIONS)
  const mp = promptFor(modelRun, 'guard:s1:green')
  await t('for a model, the green guard lists each changed model file whole',
    () => mp.includes(`git -c core.quotePath=false -C ${WORKSPACE.path} diff -U99999 --no-renames ${RED_HEAD} -- '*.tla' '*.cfg'\``))
  await t('...and the lines of the RED configs that name invariants and properties',
    () => mp.includes(`git -C ${WORKSPACE.path} grep -h -E 'INVARIANT|PROPERT' ${RED_HEAD} -- '*.cfg'\``))
  await t('for a test that is not a model, the green guard is not asked for model lines', () => !p.includes("'*.tla'"))
  await t('a GREEN that rewrites the actions in the RED model passes, as v2 rule 4 says', () => kept(modelRun))
  for (const [what, added] of [['a definition', '+Spare == TRUE'], ['a blank line', '+']]) {
    await t(`...and so does one that adds ${what} right below the invariant`, async () => kept(await model(lease(7, ' ' + INV, added))))
  }
  await t('...and so does one whose guard reports blank context lines without their leading space',
    async () => kept(await model(ACTIONS.map(l => l === ' ' ? '' : l))))
  await t('...and so does one that also edits the RED config outside the line naming the invariant',
    async () => kept(await model([...ACTIONS, ...whole('specs/Lease.cfg', [' CONSTANTS', '-  Workers = {w1, w2}', '+  Workers = {w1, w2, w3}', ' INVARIANT AtMostOneHolder'])],
      {}, { ...MODEL, testPath: 'specs/Lease.cfg' })))
  for (const [what, diff, gone, checks = CHECKS] of [
    ['the invariant definition', lease(7, '-' + INV, '+AtMostOneHolder == TRUE'), INV],
    ['the invariant by adding an indented line below its unchanged first line', lease(7, ' ' + INV, '+  \\/ TRUE'), INV],
    ['the invariant by adding a line at column 0 below its unchanged first line', lease(7, ' ' + INV, '+\\/ TRUE'), INV],
    ['the config line that names the invariant', whole('specs/Lease.cfg', [' INIT Init', '-INVARIANT AtMostOneHolder', '+INVARIANT TypeOK']), 'INVARIANT AtMostOneHolder'],
    ['a property definition', lease(7, '-EventuallyFree(x) == <>(owner = NoOne)', '+EventuallyFree(x) == TRUE'), 'EventuallyFree(x) ==', ['PROPERTY EventuallyFree']],
    ['one of two invariants named on one line', lease(7, '-TypeOK == owner \\in Workers \\cup {NoOne}', '+TypeOK == TRUE'), 'TypeOK == owner', ['INVARIANTS TypeOK, AtMostOneHolder']]]) {
    const r = await model([...ACTIONS, ...diff], { modelChecks: checks })
    await t(`a GREEN that changes ${what} in the RED model fails the slice`, () => broken(r, gone))
  }
  await t('a GREEN that deletes the RED model fails the slice',
    async () => broken(await run({ changes: ['D\tspecs/Lease.tla'], modelDiff: [], modelChecks: CHECKS }, MODEL), 'D\tspecs/Lease.tla'))
  for (const [what, gap] of [['the model lines', { modelDiff: undefined }], ['the config lines', { modelChecks: undefined }]]) {
    await t(`a guard that does not report ${what} fails a model slice and says so`, async () => broken(await model(ACTIONS, gap), 'with the model lines'))
  }
  for (const [what, diff] of [
    ['without context, so it shows only the added line', ['diff --git a/specs/Lease.tla b/specs/Lease.tla', '--- a/specs/Lease.tla', '+++ b/specs/Lease.tla',
      `@@ -8,0 +9 @@ ${INV}`, '+  \\/ TRUE']],
    ['whole but missing a line', lease(7, ' ' + INV, '+  \\/ TRUE').filter(l => l !== ' ' + INV)]]) {
    await t(`a guard whose model diff is ${what} fails a model slice and says so`, async () => broken(await model(diff), 'whole files'))
  }
  await t('a model whose RED configs name no invariant or property fails the slice and says so',
    async () => broken(await model(ACTIONS, { modelChecks: [] }), 'no INVARIANT or PROPERTY'))
}

console.log('\nthis repo is public — no bare issue numbers from elsewhere:')
await t('the script holds no bare #<number> reference', () => !/(^|[^\w/])#\d+/m.test(SRC))

// ---------------------------------------------------------------------------
console.log('')
console.log('stamped output — every line says which run it belongs to:')
{
  const r = await runWorkhorse({ args: baseArgs({ tiers: { plan: 'haiku' }, startedAt: '07-20 09:30' }),
    agentFn: mkAgent() })
  await t('every logged line is prefixed with the run stamp',
    () => r.logs.length > 0 && r.logs.every(m => m.startsWith('[07-20 09:30] ')))
  await t('...and the stamp is not the whole line (the message survives)',
    () => r.logs.every(m => m.replace('[07-20 09:30] ', '').trim().length > 0))
}
{
  const r2 = await runWorkhorse({ args: baseArgs({ tiers: { plan: 'haiku' } }), agentFn: mkAgent() })
  await t('with NO stamp supplied, lines are unprefixed — never "[undefined]"',
    () => r2.logs.length > 0 && r2.logs.every(m => !m.startsWith('[')))
}

console.log('\nan unsettled plan claim carries its whole evidence into the blocker and the retro:')
{
  const claim = 'the queue drains before shutdown'
  const pad = s => s + ' ' + 'x'.repeat(160)
  const votes = {
    'refute:1': { status: 'unverifiable', evidence: pad('UNVERIFIABLE-EVIDENCE needs a live broker') + ' END-UNVERIFIABLE' },
  }
  const r = await runWorkhorse({ args: baseArgs(), agentFn: overriding({
    'claims:plan': () => ({ claims: [{ claim, whyLoadBearing: 'load-bearing', blastRadius: 'total' }] }),
    'refute:': (p, o) => (p.includes(`Claim: ${claim}\n`) ? votes[o.label] : undefined),
    'plan-review:': () => ({ verdict: 'revise', findings: [] }),
  }) })
  const blocker = (r.blockers || []).find(b => JSON.stringify(b).includes(claim)) || {}
  const detail = JSON.stringify(blocker.detail || '')
  const whole = s => s.includes('unsettled') && Object.values(votes).every(v => s.includes(`vote ${v.status}: ${v.evidence}`))
  await t('the blocker detail names the claim status and the vote paired with its own full evidence', () => whole(detail))
  await t('...and the retrospective prompt carries it uncut by the 300-character limit, on one line',
    () => promptFor(r, 'retro').split('\n').some(line => line.includes(claim) && whole(line)))
}

{
  const LONG = 'LONG-FINDING ' + 'y'.repeat(400)
  const r = await runWorkhorse({ args: baseArgs({ maxPlanRounds: 1 }), agentFn: overriding({
    'plan-review:': () => ({ verdict: 'revise', findings: [{ category: 'coupling', concern: LONG, mustFix: true }] }) }) })
  const line = promptFor(r, 'retro').split('\n').find(l => l.startsWith('- plan unapproved')) || ''
  await t('a blocker that is not a plan claim keeps its 300-character cut in the retrospective',
    () => line.includes('LONG-FINDING') && !line.includes('y'.repeat(400)))
}

console.log('\nan unsettled plan claim on an approved last round blocks the merge; a refuted one is deferred:')
{
  const unsettled = 'the cache survives a restart ' + 'and every later write is still readable '.repeat(9)
  const refutedClaim = 'the index is rebuilt on every write'
  const claims = [unsettled, refutedClaim].map(claim => ({ claim, whyLoadBearing: 'load-bearing', blastRadius: 'total' }))
  const run = verdict => runWorkhorse({ args: baseArgs({ maxPlanRounds: 1 }), agentFn: overriding({
    'claims:plan': () => ({ claims }),
    'refute:': p => p.includes(`Claim: ${unsettled}\n`) ? { status: 'unverifiable', evidence: 'split' }
      : p.includes(`Claim: ${refutedClaim}\n`) ? { status: 'refuted', evidence: 'writes skip the index' } : undefined,
    'split-check': () => ({ status: 'refuted', evidence: 'the atoms miss a restart mid-write' }),
    'plan-review:': () => ({ verdict, findings: [] }),
  }) })
  const names = (list, claim) => (list || []).some(x => JSON.stringify(x).includes(claim))
  const r = await run('approved')
  await t('the run stops at the plan review and is not merge-ready',
    () => r.stoppedAt === 'Plan review' && r.mergeReady === false)
  await t('...mergeBlockedBy names the unsettled claim', () => names(r.mergeBlockedBy, unsettled))
  await t('...and the refuted claim is deferred, the unsettled one is not',
    () => names(r.deferred, refutedClaim) && !names(r.deferred, unsettled))
  await t('...and a long entry comes back uncut', () => r.compact.mergeBlockedBy.some(x => x.includes(unsettled)))
  for (const verdict of ['revise', 'reopens-requirements']) {
    const s = await run(verdict)
    await t(`a ${verdict} stop on the last round names each bad claim in mergeBlockedBy`,
      () => names(s.mergeBlockedBy, unsettled) && names(s.mergeBlockedBy, refutedClaim))
  }
}

console.log('\nan unsettled plan claim whose atoms confirm it is built on, with no answer round:')
{
  const root = 'the retry loop is bounded'
  const atoms = ['the loop counter starts at zero', 'the loop exits when the counter reaches the limit']
  const r = await runWorkhorse({ args: baseArgs({ tiers: { verify: 'sonnet', plan: 'haiku' } }), agentFn: overriding({
    'claims:plan': () => ({ claims: [{ claim: root, whyLoadBearing: 'load-bearing', blastRadius: 'total' }] }),
    'refute:': p => p.includes(`Claim: ${root}\n`) ? { status: 'unverifiable', evidence: 'no runtime to try it' }
      : atoms.some(a => p.includes(`Claim: ${a}\n`)) ? { status: 'confirmed', evidence: 'ran it' } : undefined,
    'decompose': () => ({ split: 'all', nodes: atoms.map((text, i) =>
      ({ id: `A${i + 1}`, parent: 'root', text, settle: `node a${i + 1}.js` })) }),
  }) })
  const labelled = l => r.calls.filter(c => c.opts.label === l)
  const atomChecks = a => r.calls.map((c, i) => [c, i])
    .filter(([c]) => c.opts.label.startsWith('refute:') && c.prompt.includes(`Claim: ${a}\n`)).map(([, i]) => i)
  const named = list => (list || []).some(x => JSON.stringify(x).includes(root))
  await t('one decomposer and one split checker run, both at tiers.verify',
    () => ['decompose', 'split-check'].every(l => labelled(l).length === 1 && labelled(l)[0].opts.model === 'sonnet'))
  await t('...each atom gets one refuter, all of the first atom\'s before any of the second\'s',
    () => atoms.every(a => atomChecks(a).length === 1) && Math.max(...atomChecks(atoms[0])) < Math.min(...atomChecks(atoms[1])))
  await t('...no answer agent runs', () => labelled('answer').length === 0)
  await t('...the run reaches Slice', () => r.stoppedAt === undefined && labelled('slice').length === 1)
  await t('...and the claim is in neither blockers nor deferred', () => !named(r.blockers) && !named(r.deferred))
}

console.log('\na plan claim refuted by an atom goes back on an earlier round and blocks on the last; cached verdicts hold:')
{
  const firstCheck = (text, round1, later) => {
    let n = 0
    return p => p.includes(`Claim: ${text}\n`) ? (++n <= 1 ? round1 : later) : undefined
  }
  const openAtFirst = null
  const atomVote = (text, vote) => p => p.includes(`Claim: ${text}\n`) ? vote : undefined
  const tree = atomsOf => p => {
    const [, atoms] = Object.entries(atomsOf).find(([claim]) => p.includes(claim)) || []
    return atoms && { split: 'all', nodes: atoms.map((text, i) => ({ id: `A${i + 1}`, parent: 'root', text, settle: `node a${i + 1}.js` })) }
  }
  const chain = (...fns) => async (p, o) => { for (const f of fns) { const v = await f(p, o); if (v !== undefined) return v } }
  const named = (list, claim) => (list || []).some(x => JSON.stringify(x).includes(claim))
  const labelled = (r, l) => r.calls.filter(c => c.opts.label === l)
  const claimsOf = (...texts) => () => ({ claims: texts.map(claim => ({ claim, whyLoadBearing: 'load-bearing', blastRadius: 'total' })) })

  const root = 'the lock is released on every error path'
  const [a1, a2] = ['the finally block calls release()', 'release() is idempotent']
  const atomEvidence = 'ATOM-EVIDENCE the early return at lock.js:42 skips the finally block'
  const r = await runWorkhorse({ args: baseArgs({ maxPlanRounds: 2 }), agentFn: overriding({
    'claims:plan': claimsOf(root),
    'refute:': chain(firstCheck(root, openAtFirst, { status: 'confirmed', evidence: 'fresh refuters ran it' }),
      atomVote(a1, { status: 'refuted', evidence: atomEvidence }), atomVote(a2, { status: 'confirmed', evidence: 'ran it' })),
    'decompose': tree({ [root]: [a1, a2] }),
  }) })
  const refuterFor = text => r.calls.filter(c => c.opts.label.startsWith('refute:') && c.prompt.includes(`Claim: ${text}\n`))
  await t('an atom refuted under all sends the plan back with the atom evidence, with no answer round',
    () => promptFor(r, 'plan:r2').includes(root) && promptFor(r, 'plan:r2').includes(atomEvidence) && !labelled(r, 'answer').length)
  await t('...the atom after the refuted one gets no refuter', () => refuterFor(a1).length === 1 && !refuterFor(a2).length)
  await t('...the claim is decomposed once in the run', () => labelled(r, 'decompose').length === 1)
  await t('...and when round 2\'s fresh refuters confirm it, the cached refuted still blocks it on the last round',
    () => (r.blockers || []).some(b => b.claim === root && /refuted/.test(b.what) && JSON.stringify(b.detail).includes(atomEvidence)) &&
      !named(r.deferred, root) && r.stoppedAt === 'Plan review' && r.mergeReady === false && !labelled(r, 'slice').length)

  const A = 'the cache is warmed before traffic arrives'
  const B = 'the worker restarts within one second'
  const [aAtom, bAtom] = ['the warm-up job runs at boot', 'the supervisor polls every 100 ms']
  const aRefuted = { status: 'refuted', evidence: 'A-ROUND2-EVIDENCE traffic is admitted before warm-up ends' }
  const cached = (rounds, aAtomVote) => runWorkhorse({ args: baseArgs({ maxPlanRounds: rounds }), agentFn: overriding({
    'claims:plan': claimsOf(A, B),
    'refute:': chain(firstCheck(A, openAtFirst, aRefuted),
      atomVote(B, { status: 'unverifiable', evidence: 'no supervisor here' }),
      atomVote(aAtom, aAtomVote), atomVote(bAtom, { status: 'refuted', evidence: 'the supervisor polls every 5 s' })),
    'decompose': tree({ [A]: [aAtom], [B]: [bAtom] }),
  }) })
  const c11 = await cached(3, { status: 'confirmed', evidence: 'ran it' })
  await t('a cached confirmed does not clear a claim refuted at its first check: plan:r3 carries it',
    () => promptFor(c11, 'plan:r3').includes(A) && promptFor(c11, 'plan:r3').includes(aRefuted.evidence))
  const c12 = await cached(2, { status: 'unverifiable', evidence: 'needs a boot' })
  await t('a cached unsettled does not relabel a claim refuted at its first check: it is deferred, with no answer round',
    () => named(c12.deferred, A) && !labelled(c12, 'answer').length && named(c12.blockers, B))
}

console.log('\natoms are checked in order up to a cap of 3, and a failed decomposition leaves the claim unsettled:')
{
  const root = 'the migration is reversible'
  const run = overrides => runWorkhorse({ args: baseArgs({ maxPlanRounds: 1 }), agentFn: overriding({
    'claims:plan': () => ({ claims: [{ claim: root, whyLoadBearing: 'load-bearing', blastRadius: 'total' }] }),
    'refute:': p => p.includes(`Claim: ${root}\n`) ? { status: 'unverifiable', evidence: 'no database here' }
      : { status: 'confirmed', evidence: 'ran it' },
    ...overrides,
  }) })
  const atomChecks = (r, text) => r.calls.map((c, i) => [c, i])
    .filter(([c]) => c.opts.label.startsWith('refute:') && c.prompt.includes(`Claim: ${text}\n`)).map(([, i]) => i)
  const atomRefuters = r => r.calls.filter(c => c.opts.label.startsWith('refute:') && !c.prompt.includes(`Claim: ${root}\n`))
  const unsettledBlocker = r => (r.blockers || []).find(b => b.claim === root && /unsettled/.test(b.what))
  const atom = (id, parent, text) => ({ id, parent, text, settle: `node ${id}.js` })

  const four = ['the down step drops the new column', 'the down step restores the old index',
    'no row is written between up and down', 'the down step runs in one transaction']
  const cap = await run({ 'decompose': () => ({ split: 'all', nodes: four.map((text, i) => atom(`A${i + 1}`, 'root', text)) }) })
  await t('atoms are checked one at a time in list order, one refuter each',
    () => four.slice(0, 3).every(a => atomChecks(cap, a).length === 1) &&
      Math.max(...atomChecks(cap, four[0])) < Math.min(...atomChecks(cap, four[1])) &&
      Math.max(...atomChecks(cap, four[1])) < Math.min(...atomChecks(cap, four[2])))
  await t('...at most 3 are checked: the fourth gets no refuter and the log names it not checked',
    () => !atomChecks(cap, four[3]).length && cap.logs.some(m => m.includes('A4') && /not checked/.test(m)))
  await t('...and the blocker trail says the fourth was not checked because of the cap',
    () => (unsettledBlocker(cap) || {}).detail.includes('atom A4 not checked: the cap of 3 atoms was reached'))
  await t('...so the claim is not confirmed by three of four atoms: it blocks as unsettled',
    () => !!unsettledBlocker(cap) && cap.stoppedAt === 'Plan review' && !cap.calls.some(c => c.opts.label === 'slice'))

  const [b1, b2, cText] = ['the backup is taken first', 'the down step is generated', 'the schema diff is empty after down']
  const nested = await run({ 'decompose': () => ({ split: 'all', nodes: [
    { id: 'B', parent: 'root', text: 'the old state can be restored', split: 'any' },
    atom('B1', 'B', b1), atom('B2', 'B', b2), atom('C', 'root', cText)] }) })
  await t('checking stops under a fixed parent: B2 gets no refuter and the log names B1 as the atom that decided it',
    () => !atomChecks(nested, b2).length && atomChecks(nested, cText).length === 1 &&
      nested.logs.some(m => m.includes('B2') && /not checked/.test(m) && m.includes('B1')))
  await t('...and the nested verdicts carry up to a confirmed root: the run reaches Slice',
    () => nested.stoppedAt === undefined && nested.calls.some(c => c.opts.label === 'slice'))

  const [d1, e1, d2] = ['the dump is written', 'the empty table is dropped', 'the dump is replayed']
  const between = await run({ 'decompose': () => ({ split: 'all', nodes: [
    { id: 'D', parent: 'root', text: 'the data comes back', split: 'any' },
    { id: 'E', parent: 'root', text: 'the table goes away', split: 'any' },
    atom('D1', 'D', d1), atom('E1', 'E', e1), atom('D2', 'D', d2)] }) })
  await t('an atom skipped under a fixed parent names the atom that fixed THAT parent, not the last one checked',
    () => !atomChecks(between, d2).length && between.logs.some(m => m.includes('atom D2 of') && m.includes('not checked: D was decided by atom D1')))

  const [f1, f2, f3, g, h] = ['the log is kept', 'the log is copied', 'the log is mirrored', 'the lock is taken', 'the lock is freed']
  const skipped = await run({ 'decompose': () => ({ split: 'all', nodes: [
    { id: 'F', parent: 'root', text: 'the log survives', split: 'any' },
    atom('F1', 'F', f1), atom('F2', 'F', f2), atom('F3', 'F', f3), atom('G', 'root', g), atom('H', 'root', h)] }) })
  await t('atoms skipped under a decided parent do not count toward the cap: G and H are checked and the root confirms',
    () => atomChecks(skipped, h).length === 1 && skipped.calls.some(c => c.opts.label === 'slice'))

  const carry = (split, votes) => run({
    'decompose': () => ({ split, nodes: votes.map((_, i) => atom(`K${i + 1}`, 'root', `atom K${i + 1} holds`)) }),
    'refute:': p => p.includes(`Claim: ${root}\n`) ? { status: 'unverifiable', evidence: 'no database here' }
      : { status: votes[Number(p.match(/Claim: atom K(\d) holds\n/)[1]) - 1], evidence: 'ran it' } })
  const rootVerdict = r => r.calls.some(c => c.opts.label === 'slice') ? 'confirmed'
    : ((r.blockers || []).find(b => b.claim === root) || { what: 'none' }).what.split(/ |:/)[2]
  for (const [split, votes, expected] of [
    ['all', ['confirmed', 'refuted'], 'refuted'], ['all', ['confirmed', 'unverifiable'], 'unsettled'],
    ['any', ['refuted', 'confirmed'], 'confirmed'], ['any', ['refuted', 'unverifiable'], 'unsettled']]) {
    const r = await carry(split, votes)
    await t(`under "${split}", atoms ${votes.join(' and ')} carry up to a ${expected} root`, () => rootVerdict(r) === expected)
  }

  const malformed = {
    'a parent listed after its child': [atom('A1', 'B', 'x holds'), { id: 'B', parent: 'root', text: 'b', split: 'all' }],
    'a parent cycle with an atom below it': [{ id: 'X', parent: 'Y', text: 'x', split: 'all' },
      { id: 'Y', parent: 'X', text: 'y', split: 'all' }, atom('A1', 'X', 'x holds')],
    'a repeated id': [atom('A1', 'root', 'x holds'), atom('A1', 'root', 'y holds')],
    'an id of root': [{ ...atom('root', 'root', 'x holds'), split: 'all' }],
    'a parent with no split': [{ id: 'B', parent: 'root', text: 'b' }, atom('A1', 'B', 'x holds')],
    'no nodes': [],
  }
  const failures = {
    'the split checker rejects the split': { 'split-check': () => ({ status: 'refuted', evidence: 'SPLIT-EVIDENCE the atoms miss a partial write' }) },
    'the decomposer returns null': { 'decompose': () => null },
    'the split checker returns null': { 'split-check': () => null },
    'the decomposer throws': { 'decompose': () => { throw new Error('subagent stalled') } },
    'the split checker throws': { 'split-check': () => { throw new Error('subagent stalled') } },
    ...Object.fromEntries(Object.entries(malformed).map(([k, nodes]) => [`the tree has ${k}`, { 'decompose': () => ({ split: 'all', nodes }) }])),
    'the tree has a root split of neither all nor any': { 'decompose': () => ({ split: 'every', nodes: [atom('A1', 'root', 'x holds')] }) },
    'the tree has a parent split of neither all nor any': { 'decompose': () => ({ split: 'all', nodes: [
      { id: 'B', parent: 'root', text: 'b', split: 'some' }, atom('A1', 'B', 'x holds')] }) },
  }
  for (const [name, overrides] of Object.entries(failures)) {
    const r = await run(overrides)
    await t(`${name}: no atom refuter runs and the claim blocks as unsettled`,
      () => !atomRefuters(r).length && !!unsettledBlocker(r) && r.stoppedAt === 'Plan review')
    if (name.startsWith('the tree has')) {
      await t(`...and when ${name}, no split checker runs`, () => !r.calls.some(c => c.opts.label === 'split-check'))
    }
  }
  const rejected = await run(failures['the split checker rejects the split'])
  await t('a rejected split puts the checker\'s evidence in the blocker',
    () => JSON.stringify(unsettledBlocker(rejected) || {}).includes('SPLIT-EVIDENCE'))
  for (const [name, reason] of [['the decomposer throws', 'did not finish'], ['the split checker throws', 'did not finish'],
    ['the decomposer returns null', 'the decomposer returned nothing'], ['the split checker returns null', 'the checker returned nothing'],
    ['the tree has a repeated id', 'the decomposer returned a malformed tree']]) {
    const r = await run(failures[name])
    await t(`when ${name}, the blocker says why: "${reason}"`, () => JSON.stringify(unsettledBlocker(r) || {}).includes(reason))
  }
}

console.log('\none answer round per run settles what the atoms left open, and every outcome reaches the builders:')
{
  const [X, W, O, R, N] = ['the scheduler skips a paused job', 'the export streams rows in order',
    'the importer rejects a duplicate key', 'the webhook retries on a 503', 'the audit log is append-only']
  const ADDED = 'ADDED-EVIDENCE tick() returns early when job.paused is set'
  const R_ADDED = 'R-ADDED-EVIDENCE the client retries every 5xx'
  const REASON = 'WITHDRAWN-REASON the plan no longer needs ordered rows'
  // The answer prompt names each open claim on one line with its id (such as C1).
  const idOf = (p, claim) => ((p.split('\n').find(l => l.includes(claim)) || '').match(/\b[A-Z]+\d+\b/) || [])[0]
  const run = (texts, answer, rounds = 3) => runWorkhorse({
    args: baseArgs({ maxPlanRounds: rounds, tiers: { verify: 'sonnet', plan: 'haiku' } }), agentFn: overriding({
      'claims:plan': () => ({ claims: texts.map(claim => ({ claim, whyLoadBearing: 'load-bearing', blastRadius: 'total' })) }),
      'refute:': p => p.includes(ADDED) ? { status: 'confirmed', evidence: 'ran it with the added evidence' }
        : p.includes(R_ADDED) ? { status: 'refuted', evidence: 'RECHECK-REFUTED the client gives up after one 503' }
        : texts.some(c => p.includes(`Claim: ${c}\n`)) ? { status: 'unverifiable', evidence: 'no runtime here' } : undefined,
      'split-check': () => ({ status: 'refuted', evidence: 'the atoms miss a case' }),
      'answer': answer,
    }) })
  const labelled = (r, l) => r.calls.filter(c => c.opts.label === l)
  const refutersFor = (r, text) => r.calls.filter(c => c.opts.label.startsWith('refute:') && c.prompt.includes(`Claim: ${text}\n`))
  const named = (list, claim) => (list || []).some(x => JSON.stringify(x).includes(claim))
  const blockerFor = (r, claim) => (r.blockers || []).find(b => b.claim === claim)
  const oneAnswerAtPlanTier = r => labelled(r, 'answer').length === 1 && labelled(r, 'answer')[0].opts.model === 'opus'

  const a = await run([X, W], p => ({ answers: [
    { id: idOf(p, X), action: 'answered', evidence: ADDED },
    { id: idOf(p, W), action: 'withdrawn', reason: REASON }] }))
  await t('exactly one answer agent runs, at tiers.plan (floored to opus) rather than tiers.verify', () => oneAnswerAtPlanTier(a))
  await t('...an answered claim with unchanged text gets one fresh refuter carrying the added evidence',
    () => refutersFor(a, X).length === 2 && refutersFor(a, X).filter(c => c.prompt.includes(ADDED)).length === 1)
  await t('...and clears when they confirm: the run reaches Slice and no blocker or deferral names it',
    () => a.stoppedAt === undefined && labelled(a, 'slice').length === 1 &&
      !named(a.blockers, X) && !named(a.mergeBlockedBy, X) && !named(a.deferred, X))
  await t('...a withdrawn claim gets no refuter after its first check and is reported as withdrawn, with its reason',
    () => refutersFor(a, W).length === 1 && !named(a.blockers, W) && (a.planClaims || []).some(p =>
      JSON.stringify(p).includes(W) && /withdrawn/.test(JSON.stringify(p)) && JSON.stringify(p).includes(REASON)))
  await t('...the slicer, red, green and document prompts carry each outcome',
    () => ['slice', 'red:s1', 'green:s1', 'document'].every(l => {
      const p = promptFor(a, l)
      return p.includes(X) && p.includes(W) && p.includes(REASON) && /withdrawn/i.test(p)
    }))
  await t('...and no VERIFIED PREMISE block holds these claims', () => a.calls.every(c => {
    const at = c.prompt.indexOf('VERIFIED PREMISE')
    if (at < 0) return true
    const end = c.prompt.indexOf('\n\n', at)
    const block = c.prompt.slice(at, end < 0 ? undefined : end)
    return !block.includes(X) && !block.includes(W)
  }))

  const b = await run([O, R], p => ({ answers: [{ id: idOf(p, R), action: 'answered', evidence: R_ADDED }] }))
  await t('an omitted claim and one refuted on its re-check each land in the blocker, after one answer round and no second plan round',
    () => oneAnswerAtPlanTier(b) && !labelled(b, 'plan:r2').length &&
      refutersFor(b, R).filter(c => c.prompt.includes(R_ADDED)).length === 1 &&
      !!blockerFor(b, O) && JSON.stringify((blockerFor(b, R) || {}).detail || '').includes('RECHECK-REFUTED') &&
      b.stoppedAt === 'Plan review' && b.mergeReady === false)
  for (const [how, answer] of [['returns null', () => null], ['throws', () => { throw new Error('subagent stalled') }]]) {
    const r = await run([N], answer, 1)
    await t(`when the answer agent ${how}, its claim lands in the blocker and the run stops at the plan review`,
      () => oneAnswerAtPlanTier(r) && !!blockerFor(r, N) && r.stoppedAt === 'Plan review' && r.mergeReady === false)
  }
}

console.log('\na claim settled by test X goes to the build as its first test, and stays a blocker until that test is green:')
{
  const U = 'the rate limiter refills tokens at the boundary'
  const TEST_X = 'tests/limiter.test.js: refills exactly at the window boundary'
  const GHOST = 'tests/ghost.test.js: a claim nobody gave the answer agent'
  const idOf = (p, claim) => ((p.split('\n').find(l => l.includes(claim)) || '').match(/\b[A-Z]+\d+\b/) || [])[0]
  const testIdOf = p => ((p.split('\n').find(l => l.includes(TEST_X)) || '').match(/\bT\d+\b/) || ['T1'])[0]
  const run = ({ carried, maxSlices, greenS2 = true, claimNeedsS3 = false }) => runWorkhorse({
    args: baseArgs({ maxPlanRounds: 1, ...(maxSlices ? { maxSlices } : {}) }), agentFn: overriding({
      'claims:plan': () => ({ claims: [{ claim: U, whyLoadBearing: 'load-bearing', blastRadius: 'total' }] }),
      'refute:': p => p.includes(`Claim: ${U}\n`) ? { status: 'unverifiable', evidence: 'no clock to try it' } : undefined,
      'split-check': () => ({ status: 'refuted', evidence: 'the atoms miss the boundary tick' }),
      'answer': p => ({ answers: [{ id: idOf(p, U), action: 'settled-by-test', test: TEST_X },
        { id: 'C9', action: 'settled-by-test', test: GHOST }] }),
      'slice': p => ({ slices: [{ id: 's1', title: 'S1', acceptanceCriterion: 'AC1', effort: 'low' },
        { id: 's2', title: 'S2', acceptanceCriterion: 'AC2', effort: 'low', ...(carried ? { claimTest: testIdOf(p) } : {}),
          ...(claimNeedsS3 ? { dependsOn: ['s3'] } : {}) },
        ...(claimNeedsS3 ? [{ id: 's3', title: 'S3', acceptanceCriterion: 'AC3', effort: 'low' }] : [])] }),
      'green:s2': () => greenS2 ? undefined : { passed: false, output: 'FAIL boundary', summary: 'not green' },
    }) })
  const reds = r => r.calls.filter(c => c.opts.label.startsWith('red:'))
  const testEntry = r => (r.planClaims || []).find(p => JSON.stringify(p).includes(TEST_X)) || {}

  const capped = await run({ carried: true, maxSlices: 1 })
  await t('a still-unsettled claim marked settled by test X does not stop the run at the plan review',
    () => capped.stoppedAt === undefined && capped.calls.some(c => c.opts.label === 'slice'))
  await t('...its carrying slice moves to the front before the maxSlices cap: the first red: is red:s2, naming the claim and test X',
    () => reds(capped).length === 1 && reds(capped)[0].opts.label === 'red:s2' &&
      reds(capped)[0].prompt.includes(U) && reds(capped)[0].prompt.includes(TEST_X))
  const needy = await run({ carried: true, maxSlices: 2, claimNeedsS3: true })
  await t('a claim slice that depends on an ordinary slice is built first, with that slice, ahead of the cap',
    () => reds(needy).map(c => c.opts.label).join() === 'red:s3,red:s2')
  const red = await run({ carried: true, greenS2: false })
  await t('a carrying slice that does not go green keeps mergeReady false, and planClaims says test X was not green',
    () => red.mergeReady === false && testEntry(red).slice === 's2' && /not green/.test(JSON.stringify(testEntry(red))))
  const orphan = await run({ carried: false })
  await t('a test no slice carries is named, with its claim, in mergeBlockedBy',
    () => orphan.mergeReady === false && (orphan.mergeBlockedBy || []).some(m => m.includes(U) && m.includes(TEST_X)))
  const MUST_FAIL = /must fail before the change exists/
  await t('the answer prompt says a test that settles a claim must fail before the change exists',
    () => MUST_FAIL.test(promptFor(capped, 'answer')))
  await t('...and so does the carrying slice\'s red line, which names test X and the claim',
    () => reds(capped)[0].prompt.split('\n').some(l => l.includes(`Your test is ${TEST_X}.`) && MUST_FAIL.test(l) && l.includes(U)))
  await t('a carrying slice that goes green records test X as green, with its slice',
    () => testEntry(capped).slice === 's2' && testEntry(capped).result === 'green')
  await t('...and a mark on a claim the answer agent was not given is ignored',
    () => [capped, red, orphan].every(r => !JSON.stringify(r.planClaims || []).includes(GHOST) &&
      !JSON.stringify(r.mergeBlockedBy || []).includes(GHOST) && !reds(r).some(c => c.prompt.includes(GHOST))))
}

const planIdOf = (p, claim) => ((p.split('\n').find(l => l.includes(claim)) || '').match(/\b[A-Z]+\d+\b/) || [])[0]
const unsettledAnswered = ({ claims, answer, refute = () => undefined, rounds = 1, extra = {} }) => runWorkhorse({
  args: baseArgs({ maxPlanRounds: rounds, maxClaimsPerGate: 5 }), agentFn: overriding({
    'claims:plan': () => ({ claims: claims.map(claim => ({ claim, whyLoadBearing: 'load-bearing', blastRadius: 'total' })) }),
    'refute:': async (p, o) => (await refute(p, o)) ??
      (claims.some(c => p.includes(`Claim: ${c}\n`)) ? { status: 'unverifiable', evidence: 'no runtime here' } : undefined),
    'split-check': () => ({ status: 'refuted', evidence: 'the atoms miss a case' }),
    'answer': answer,
    ...extra,
  }) })
const UNDEFINED_ANYWHERE = r => r.calls.some(c => c.prompt.includes('undefined')) ||
  JSON.stringify([r.blockers, r.planClaims, r.mergeBlockedBy, r.deferred]).includes('undefined')

console.log('\nan answer that lacks the field its action needs is no answer: the claim stays unsettled and blocks:')
{
  const U = 'the flush completes before exit'
  for (const answer of [{ action: 'settled-by-test' }, { action: 'settled-by-test', test: '  ' },
    { action: 'answered' }, { action: 'answered', evidence: '' }, { action: 'withdrawn' }, { action: 'withdrawn', reason: ' ' }]) {
    const r = await unsettledAnswered({ claims: [U], answer: p => ({ answers: [{ id: planIdOf(p, U), ...answer }] }) })
    const blocker = (r.blockers || []).find(b => b.claim === U && /unsettled/.test(b.what))
    await t(`${JSON.stringify(answer)}: the run stops at the plan review, the blocker's trail names the answer, no "undefined" anywhere`,
      () => r.mergeReady === false && r.stoppedAt === 'Plan review' && !!blocker &&
        blocker.detail.includes(answer.action) && !UNDEFINED_ANYWHERE(r))
  }
}

const DEFAULT_REFUTED = /Default to "refuted"/
const EVEN = /otherwise answer "unverifiable"/

console.log('\natom checks and the answer re-check are even-handed and fresh, like the first check:')
{
  const root = 'the socket is closed on timeout'
  const atom = 'the timer handler calls close()'
  const ADDED = 'ADDED-EVIDENCE close() runs in the timer callback'
  const r = await unsettledAnswered({ claims: [root],
    refute: p => p.includes(ADDED) ? { status: 'confirmed', evidence: 'ran it' }
      : p.includes(`Claim: ${atom}\n`) ? { status: 'unverifiable', evidence: 'no socket here' } : undefined,
    answer: p => ({ answers: [{ id: planIdOf(p, root), action: 'answered', evidence: ADDED }] }),
    extra: { 'split-check': () => undefined,
      'decompose': () => ({ split: 'all', nodes: [{ id: 'A1', parent: 'root', text: atom, settle: 'node a1.js' }] }) } })
  const refuters = pred => r.calls.filter(c => c.opts.label.startsWith('refute:') && pred(c.prompt))
  const atomRefuters = refuters(p => p.includes(`Claim: ${atom}\n`))
  const recheck = refuters(p => p.includes(ADDED))
  const firstChecks = refuters(p => p.includes(`Claim: ${root}\n`) && !p.includes(ADDED))
  await t('an atom whose refuter answers unverifiable leaves the claim unsettled, so it reaches the answer round',
    () => atomRefuters.length === 1 && r.calls.filter(c => c.opts.label === 'answer').length === 1)
  await t('...the atom refuters carry the even-handed line and not the default-to-refuted one',
    () => atomRefuters.every(c => EVEN.test(c.prompt) && !DEFAULT_REFUTED.test(c.prompt)))
  await t('...so do the re-check refuters', () => recheck.length === 1 &&
    recheck.every(c => EVEN.test(c.prompt) && !DEFAULT_REFUTED.test(c.prompt)))
  await t('...and so do the first-check refuters',
    () => firstChecks.length === 1 && firstChecks.every(c => EVEN.test(c.prompt) && !DEFAULT_REFUTED.test(c.prompt)))

  const proved = 'the pool size is read from config'
  const m = await unsettledAnswered({ claims: [root, proved],
    refute: p => p.includes(`Claim: ${proved}\n`) ? { status: 'confirmed', evidence: 'ran it' } : undefined,
    answer: () => ({ answers: [] }),
    extra: { 'split-check': () => undefined,
      'decompose': () => ({ split: 'all', nodes: [{ id: 'A1', parent: 'root', text: proved, settle: 'node a1.js' }] }) } })
  await t('an atom whose text a first check proved earlier in the run still gets one fresh refuter',
    () => m.calls.filter(c => c.opts.label.startsWith('refute:') && c.prompt.includes(`Claim: ${proved}\n`)).length === 2)
}

console.log('\nevery first check is even-handed, and a claim nobody can settle is still not held:')
{
  const spec = 'the spec claim nobody can run'
  const sharp = 'the sharpened claim nobody can run'
  const planned = 'the plan claim nobody can run'
  const nit = finding({ summary: 'a variable name is vague', severity: 'nit' })
  const open = [spec, sharp, planned, blockerFinding.summary, nit.summary]
  const asClaims = claim => () => ({ claims: [{ claim, whyLoadBearing: 'load-bearing', blastRadius: 'total' }] })
  const r = await runWorkhorse({ args: baseArgs({ maxPlanRounds: 1 }), agentFn: overriding({
    'claims:spec': asClaims(spec), 'claims:sharpened spec': asClaims(sharp), 'claims:plan': asClaims(planned),
    'refute:': p => open.some(c => p.includes(`Claim: ${c}\n`)) ? { status: 'unverifiable', evidence: 'no runtime here' } : undefined,
  }, mkAgent({ reviews: { _single: [blockerFinding, nit] } })) })
  const refutersOf = c => r.calls.filter(x => x.opts.label.startsWith('refute:') && x.prompt.includes(`Claim: ${c}\n`))
  await t('the spec, sharpened spec, plan and review-finding refuters carry the even-handed line, not the default-to-refuted one',
    () => open.every(c => refutersOf(c).length === 1 && refutersOf(c).every(x => EVEN.test(x.prompt) && !DEFAULT_REFUTED.test(x.prompt))))
  await t('...the plan claim reaches the decomposer on the approved last round',
    () => promptFor(r, 'decompose').includes(planned))
  await t('...the blocker finding blocks the merge as unadjudicated, the nit does not',
    () => r.mergeReady === false && r.mergeBlockedBy.some(b => /\b1 finding\(s\) unadjudicated/.test(b)))
}

console.log('\na reworded claim reaches the builders in the wording that was confirmed, naming the claim it replaces:')
{
  const orig = 'the cache is never stale'
  const reworded = 'the cache is at most one second stale'
  const ADDED = 'ADDED-EVIDENCE the TTL is 1000 ms'
  const r = await unsettledAnswered({ claims: [orig], rounds: 3,
    refute: p => p.includes(ADDED) ? { status: 'confirmed', evidence: 'ran it' } : undefined,
    answer: p => ({ answers: [{ id: planIdOf(p, orig), action: 'answered', claim: reworded, evidence: ADDED }] }) })
  await t('the re-check refuters check the rewording',
    () => r.calls.filter(c => c.opts.label.startsWith('refute:') && c.prompt.includes(`Claim: ${reworded}\n`)).length === 1)
  await t('...planClaims records the confirmed wording and the claim it replaces',
    () => (r.planClaims || []).some(p => p.claim === reworded && p.replaces === orig))
  await t('...and the slicer, red, green and document prompts carry the confirmed wording on one line with the original',
    () => ['slice', 'red:s1', 'green:s1', 'document'].every(l => promptFor(r, l).split('\n').some(line =>
      /confirmed/.test(line) && line.includes(reworded) && line.includes(orig) && /replaces/.test(line))))
}

console.log('\nthe builders\' note follows claim order, not the order the re-check refuters finished in:')
{
  const [P, Q] = ['the parser rejects a trailing comma', 'the printer keeps key order']
  const [EP, EQ] = ['P-EVIDENCE parse("[1,]") throws', 'Q-EVIDENCE print() walks Object.keys']
  const later = ms => new Promise(res => setTimeout(res, ms))
  const r = await unsettledAnswered({ claims: [P, Q], rounds: 3,
    refute: async p => p.includes(EP) ? (await later(20), { status: 'confirmed', evidence: 'ran it' })
      : p.includes(EQ) ? { status: 'confirmed', evidence: 'ran it' } : undefined,
    answer: p => ({ answers: [{ id: planIdOf(p, P), action: 'answered', evidence: EP },
      { id: planIdOf(p, Q), action: 'answered', evidence: EQ }] }) })
  await t('planClaims lists the first claim first although its refuters finished last',
    () => JSON.stringify((r.planClaims || []).map(p => p.claim)) === JSON.stringify([P, Q]))
  await t('...and so does the slicer prompt', () => {
    const p = promptFor(r, 'slice')
    return p.includes(P) && p.indexOf(P) < p.indexOf(Q)
  })
}

console.log('\nthe fallbacks wait while a claim refuted at its first check sends an approved plan back:')
{
  const [refutedClaim, unsettled] = ['the job queue is FIFO', 'the job queue survives a crash']
  const r = await unsettledAnswered({ claims: [refutedClaim, unsettled], rounds: 2,
    refute: p => p.includes(`Claim: ${refutedClaim}\n`) ? { status: 'refuted', evidence: 'REFUTED-EVIDENCE it is a heap' } : undefined,
    answer: () => ({ answers: [] }) })
  const at = label => r.calls.findIndex(c => c.opts.label === label)
  await t('on an earlier round no decomposer runs before the plan goes back',
    () => at('plan:r2') > 0 && !r.calls.slice(0, at('plan:r2')).some(c => c.opts.label === 'decompose'))
  await t('...and the plan goes back with both claims',
    () => promptFor(r, 'plan:r2').includes(refutedClaim) && promptFor(r, 'plan:r2').includes(unsettled))
}

console.log('\nthe round note counts refuted and unsettled claims apart:')
{
  const [refutedClaim, unsettled] = ['the index is rebuilt on every write', 'the cache survives a restart']
  const r = await unsettledAnswered({ claims: [refutedClaim, unsettled],
    refute: p => p.includes(`Claim: ${refutedClaim}\n`) ? { status: 'refuted', evidence: 'writes skip the index' } : undefined,
    answer: () => ({ answers: [] }), extra: { 'plan-review:': () => ({ verdict: 'revise', findings: [] }) } })
  await t('the note says 1 refuted and 1 unsettled', () => r.logs.some(m => /round 1: .*\b1 refuted\b.*\b1 unsettled\b/.test(m)))
}

console.log('\nthe claim extractor cannot set the script\'s verdict fields:')
{
  const C = 'the lock file is removed on exit'
  const r = await runWorkhorse({ args: baseArgs({ maxPlanRounds: 1 }), agentFn: overriding({
    'claims:plan': () => ({ claims: [{ claim: C, whyLoadBearing: 'load-bearing', blastRadius: 'total',
      status: 'confirmed', trail: ['STRAY-TRAIL the extractor says so'] }] }),
    'refute:': p => p.includes(`Claim: ${C}\n`) ? { status: 'refuted', evidence: 'exit() skips the cleanup' } : undefined,
  }) })
  await t('a claim the refuters refuted is deferred, not built on as confirmed, and the stray trail goes nowhere',
    () => (r.deferred || []).some(d => JSON.stringify(d).includes(C)) &&
      !r.calls.some(c => c.prompt.includes('STRAY-TRAIL')) && !JSON.stringify(r.blockers || []).includes('STRAY-TRAIL'))
}

console.log('\ncached decompositions across rounds: the go-back keeps only what is still open, and a dead decomposer ends no run:')
{
  const [A, B] = ['the retry budget is shared', 'the breaker opens after five failures']
  const [aAtom, bAtom] = ['the budget is one counter', 'the breaker counts consecutive failures']
  const R = 'the breaker resets after a minute'
  const run = ({ claimsByRound = [[A, B]], reviews = {}, decomposeB, rounds }) => {
    let extracted = 0
    return runWorkhorse({ args: baseArgs({ maxPlanRounds: rounds }), agentFn: overriding({
      'claims:plan': () => ({ claims: claimsByRound[Math.min(extracted++, claimsByRound.length - 1)]
        .map(claim => ({ claim, whyLoadBearing: 'load-bearing', blastRadius: 'total' })) }),
      'plan-review:': (p, o) => ({ verdict: reviews[o.label] || 'approved', findings: [] }),
      'refute:': p => [A, B, R].some(c => p.includes(`Claim: ${c}\n`)) ? { status: 'unverifiable', evidence: 'no runtime here' }
        : p.includes(`Claim: ${aAtom}\n`) ? { status: 'confirmed', evidence: 'A-ATOM-EVIDENCE ran it' }
        : p.includes(`Claim: ${bAtom}\n`) ? { status: 'refuted', evidence: 'B-ATOM-EVIDENCE it resets on success' } : undefined,
      'decompose': p => {
        const isB = p.includes(`claim: ${B}\n`)
        if (isB && decomposeB) return decomposeB()
        return { split: 'all', nodes: [{ id: 'A1', parent: 'root', text: p.includes(`claim: ${A}\n`) ? aAtom : bAtom, settle: 'node a1.js' }] }
      },
      'answer': () => ({ answers: [] }),
    }) })
  }
  const labelled = (r, l) => r.calls.filter(c => c.opts.label === l)
  const blockerFor = (r, claim) => (r.blockers || []).find(b => b.claim === claim)

  const back = await run({ rounds: 3, claimsByRound: [[A, B], [A, B], [A]], reviews: { 'plan-review:r2': 'revise' } })
  await t('a claim confirmed by its atoms does not go back with one refuted by its atoms',
    () => promptFor(back, 'plan:r2').includes(B) && !promptFor(back, 'plan:r2').includes(A))
  await t('...on a later round whose first check is again unverified, its cached confirmed applies: plan:r3 does not name it',
    () => promptFor(back, 'plan:r3').includes(B) && !promptFor(back, 'plan:r3').includes(A))
  await t('...and once the plan is approved it is in planClaims as confirmed by its atoms, and so is the slicer\'s note',
    () => (back.planClaims || []).some(p => p.claim === A && /confirmed by its atoms/.test(p.outcome)) &&
      promptFor(back, 'slice').split('\n').some(l => l.includes(A) && /confirmed by its atoms/.test(l) && l.includes('A-ATOM-EVIDENCE')))

  const dies = () => { throw new Error('subagent stalled') }
  for (const verdict of ['approved', 'revise']) {
    let r = null, error = null
    try {
      r = await run({ rounds: 2, decomposeB: dies, claimsByRound: [[A, B, R], [A, B]],
        reviews: { 'plan-review:r2': verdict } })
    } catch (e) { error = e }
    if (verdict === 'approved') {
      await t('a decomposer that throws on a round that sends the plan back does not end the run', () => !error && !!r)
    }
    await t(`...on a ${verdict} round 2 its cached unsettled verdict applies, so the blocker says the decomposition did not finish`,
      () => JSON.stringify(blockerFor(r, B) || {}).includes('did not finish'))
    if (verdict === 'approved') {
      await t('...and exactly one answer agent runs across both rounds', () => labelled(r, 'answer').length === 1)
    }
  }
}

console.log('\nthe plan-claim fallback agents get the read-only rule, and an atom without "settle" puts no "undefined" anywhere:')
{
  const U = 'the spool is flushed on rotate'
  const r = await unsettledAnswered({ claims: [U], answer: () => ({ answers: [] }),
    refute: p => p.includes('Claim: the spool is written\n') ? { status: 'unverifiable', evidence: 'no disk here' } : undefined,
    extra: { 'split-check': () => undefined,
      'decompose': () => ({ split: 'all', nodes: [{ id: 'A1', parent: 'root', text: 'the spool is written' }] }) } })
  const fallbacks = r.calls.filter(c => /^(decompose|split-check|answer)$/.test(c.opts.label))
  await t('the decomposer, the split checker and the answer agent are told the tree is read-only',
    () => fallbacks.length === 3 && fallbacks.every(c => /read-only/i.test(c.prompt) && /git stash/.test(c.prompt)))
  await t('...and no prompt or report says "undefined" for the missing settle',
    () => r.calls.some(c => c.prompt.includes('Claim: the spool is written\n')) && !UNDEFINED_ANYWHERE(r))
}

console.log('\nan answer whose rewording is blank is no rewording:')
{
  const U = 'the token is refreshed before it expires'
  const ADDED = 'ADDED-EVIDENCE refresh() runs at 90% of the TTL'
  const r = await unsettledAnswered({ claims: [U],
    refute: p => p.includes(ADDED) ? { status: 'confirmed', evidence: 'ran it' } : undefined,
    answer: p => ({ answers: [{ id: planIdOf(p, U), action: 'answered', claim: '   ', evidence: ADDED }] }) })
  const recheck = r.calls.filter(c => c.opts.label.startsWith('refute:') && c.prompt.includes(ADDED))
  await t('the re-check refuters check the original wording, and planClaims names no claim it replaces',
    () => recheck.length === 1 && recheck.every(c => c.prompt.includes(`Claim: ${U}\n`) && !/original wording/.test(c.prompt)) &&
      (r.planClaims || []).some(p => p.claim === U && !('replaces' in p)))
}

console.log('\ntwo claims with the same text are answered once:')
{
  const U = 'the outbox is drained in order'
  const ADDED = 'ADDED-EVIDENCE drain() reads by sequence number'
  const r = await unsettledAnswered({ claims: [U, U],
    refute: p => p.includes(ADDED) ? { status: 'confirmed', evidence: 'ran it' } : undefined,
    answer: p => ({ answers: [{ id: planIdOf(p, U), action: 'answered', evidence: ADDED }] }) })
  await t('the answer prompt lists the claim once, and its answer settles both copies: the run reaches Slice',
    () => promptFor(r, 'answer').split(`claim: ${U}\n`).length === 2 && r.stoppedAt === undefined &&
      !JSON.stringify(r.blockers || []).includes(U) && (r.planClaims || []).filter(p => p.claim === U).length === 1)
  await t('...and the two copies share one decomposer', () => r.calls.filter(c => c.opts.label === 'decompose').length === 1)
}

console.log('\nthe fallback summary counts each outcome as what it is:')
{
  const [X, W, T, O] = ['the job id is unique', 'the report is sorted', 'the retry waits a second', 'the queue is bounded']
  const ADDED = 'ADDED-EVIDENCE ids come from a sequence'
  const r = await unsettledAnswered({ claims: [X, W, T, O],
    refute: p => p.includes(ADDED) ? { status: 'confirmed', evidence: 'ran it' } : undefined,
    answer: p => ({ answers: [{ id: planIdOf(p, X), action: 'answered', evidence: ADDED },
      { id: planIdOf(p, W), action: 'withdrawn', reason: 'not needed' },
      { id: planIdOf(p, T), action: 'settled-by-test', test: 'tests/retry.test.js: waits a second' }] }) })
  const line = r.logs.find(m => /withdrawn/.test(m) && /marked for a test/.test(m)) || ''
  await t('the line says 1 confirmed, 1 withdrawn, 1 marked for a test, 1 left open, and that the run stops at the plan review',
    () => /1 confirmed, 1 withdrawn, 1 marked for a test/.test(line) && /1 left open/.test(line) && /stops at the plan review/.test(line))
  await t('...and no log line says "block the merge"', () => !r.logs.some(m => /block the merge/.test(m)))
}

console.log('\na claim refuted at its first check on an approved last round is deferred with its vote:')
{
  const C = 'the cron runs in UTC'
  const vote = { status: 'refuted', evidence: 'R1 the tz is local' }
  const r = await unsettledAnswered({ claims: [C], refute: p => p.includes(`Claim: ${C}\n`) ? vote : undefined })
  const deferred = JSON.stringify((r.deferred || []).find(d => JSON.stringify(d).includes(C)) || {})
  await t('the deferred detail pairs the vote with its own evidence',
    () => deferred.includes(`vote ${vote.status}: ${vote.evidence}`))
}

console.log('\none claim text listed twice gets one verdict, the worse of its copies:')
{
  const X = 'the cache is invalidated on every write'
  const ATOM = 'the write path calls invalidate()'
  const twice = extra => {
    let n = 0
    return unsettledAnswered({ claims: [X, X], refute: p => p.includes(`Claim: ${X}\n`)
      ? (++n <= 1 ? { status: 'refuted', evidence: 'FRESH-REFUTED bulk writes skip invalidate()' } : { status: 'unverifiable', evidence: 'no runtime' })
      : p.includes(`Claim: ${ATOM}\n`) ? { status: 'confirmed', evidence: 'ran it' } : undefined,
    answer: p => ({ answers: [{ id: planIdOf(p, X), action: 'settled-by-test', test: 'tests/cache.test.js: invalidates' }] }), extra })
  }
  const builtOn = r => r.calls.some(c => /^(slice|red:|green:|document)/.test(c.opts.label) && c.prompt.includes(X))
  const byAtoms = await twice({ 'split-check': () => ({ status: 'confirmed', evidence: 'enough and needed' }),
    decompose: () => ({ split: 'any', nodes: [{ id: 'A1', parent: 'root', text: ATOM, settle: 'node a.js' }] }) })
  await t('a copy refuted at its first check outweighs a copy its atoms would confirm: deferred, never decomposed, not built on',
    () => (byAtoms.deferred || []).some(d => JSON.stringify(d).includes(X)) && !(byAtoms.planClaims || []).some(p => p.claim === X) &&
      !byAtoms.calls.some(c => c.opts.label === 'decompose') && !builtOn(byAtoms))
  const byTest = await twice({})
  await t('...and one an answer would mark for a test: deferred, never answered, not built on',
    () => (byTest.deferred || []).some(d => JSON.stringify(d).includes(X)) && !(byTest.planClaims || []).some(p => p.claim === X) &&
      !byTest.calls.some(c => c.opts.label === 'answer') && !builtOn(byTest))
}

console.log('\ntwo copies of one claim give one record:')
{
  const U = 'the outbox is drained in order'
  const open = await unsettledAnswered({ claims: [U, U], answer: () => ({ answers: [] }) })
  await t('two unsettled copies give one blocker', () => (open.blockers || []).filter(b => b.claim === U).length === 1)
  const atoms = await unsettledAnswered({ claims: [U, U], answer: () => ({ answers: [] }),
    extra: { 'split-check': () => ({ status: 'confirmed', evidence: 'enough and needed' }) } })
  await t('two copies confirmed by their atoms give one planClaims entry',
    () => (atoms.planClaims || []).filter(p => p.claim === U).length === 1)
}

console.log('\nonly the script\'s own checks count as votes:')
{
  const C = 'the lock file is removed on exit'
  const r = await runWorkhorse({ args: baseArgs({ maxPlanRounds: 1 }), agentFn: overriding({
    'claims:plan': () => ({ claims: [{ claim: C, whyLoadBearing: 'lb', blastRadius: 'total',
      votes: [{ status: 'confirmed', evidence: 'STRAY-VOTE the extractor ran it' }] }] }),
    'refute:': p => p.includes(`Claim: ${C}\n`) ? null : undefined,
    'split-check': () => ({ status: 'refuted', evidence: 'bad split' }),
  }) })
  await t('votes the extractor sends reach no blocker, decomposer or answer prompt',
    () => !JSON.stringify(r.blockers || []).includes('STRAY-VOTE') &&
      !['decompose', 'answer'].some(l => promptFor(r, l).includes('STRAY-VOTE')))
}

console.log('\nplanClaims keeps claim order across claims confirmed by atoms and by an answer:')
{
  const [A, B] = ['A: the parser rejects a trailing comma', 'B: the printer keeps key order']
  const [aAtom, bAtom] = ['a-atom holds', 'b-atom holds']
  const ADDED = 'ADDED-EVIDENCE for A'
  const r = await runWorkhorse({ args: baseArgs({ maxPlanRounds: 1 }), agentFn: overriding({
    'claims:plan': () => ({ claims: [A, B].map(claim => ({ claim, whyLoadBearing: 'lb', blastRadius: 'total' })) }),
    'refute:': p => p.includes(ADDED) ? { status: 'confirmed', evidence: 'ran it' }
      : p.includes(`Claim: ${bAtom}\n`) ? { status: 'confirmed', evidence: 'ran it' }
      : { status: 'unverifiable', evidence: 'no runtime' },
    'decompose': p => ({ split: 'all', nodes: [{ id: 'A1', parent: 'root', text: p.includes(`claim: ${A}\n`) ? aAtom : bAtom }] }),
    'answer': p => ({ answers: [{ id: planIdOf(p, A), action: 'answered', evidence: ADDED }] }),
  }) })
  await t('A, answered, comes before B, confirmed by its atoms',
    () => JSON.stringify((r.planClaims || []).map(p => p.claim)) === JSON.stringify([A, B]))
}

console.log('\nthe review prompt names the one human gate code-review-grill still has (Step 7) and no second one:')
{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: mkAgent() })
  const p = promptFor(r, 'review:s1')
  await t('says Step 0 is decided by the script, and Step 7 is the gate', () => /Step 0/.test(p) && /Step 7/.test(p))
  await t('...and does not claim two human gates', () => !/two (human|ALWAYS-ASK) gates/i.test(p))
  await t('...the script source no longer says "two ALWAYS-ASK gates" anywhere', () => !/two ALWAYS-ASK/i.test(SRC) && !/two human gates/i.test(SRC))
}

console.log('\nthe Document prompt asks for the signal that operates the change (observability):')
{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: mkAgent() })
  const p = promptFor(r, 'document')
  await t('names logging of the new failure path and reporting success and failure', () => /observab/i.test(p) && /log/i.test(p) && /success and failure/i.test(p))
  await t('...and nothing swallowed silently', () => /swallow/i.test(p))
  const gaps = await runWorkhorse({ args: baseArgs(), agentFn: async (pr, o) => o.label === 'document'
    ? { docsChanged: ['README.md'], observabilityGaps: ['a.js: the new catch swallows the error'], baselineStillGreen: true, baselineOutput: 'ok' }
    : mkAgent()(pr, o) })
  await t('a gap the agent lists reaches the report as a deferred item',
    () => (gaps.deferred || []).some(d => /observability/i.test(d.what) && JSON.stringify(d.detail).includes('swallows the error')))
  await t('...and an empty list defers nothing', () => !(r.deferred || []).some(d => /observability/i.test(d.what)))
}

console.log('\nonly its two owners may start it:')
{
  const start = async dispatchedBy => {
    const prompts = []
    const stub = mkAgent()
    const error = await runWorkhorse({ args: baseArgs({ dispatchedBy }), agentFn: (p, o) => { prompts.push(p); return stub(p, o) } })
      .then(() => null, e => e.message)
    return { error, agents: prompts.length }
  }
  const direct = await start(undefined)
  await t('a direct start is refused before any agent runs', () => direct.error && direct.agents === 0)
  await t('...and the refusal names the skill to use instead', () => /invoke the sdlc-old-fashioned skill/i.test(direct.error))
  const stranger = await start('manager')
  await t('any other caller is refused too', () => stranger.error && stranger.agents === 0)
  for (const owner of ['sdlc-old-fashioned', 'nights-watch']) {
    const r = await start(owner)
    await t(`${owner} may start it`, () => r.error === null && r.agents > 0)
  }
}

console.log('\nthe default state paths:')
{
  const noPaths = o => ({ dispatchedBy: 'sdlc-old-fashioned', goal: 'build the thing', ...o })
  const a = await runWorkhorse({ args: noPaths({ startedAt: '11-20 09:13' }), agentFn: mkAgent() })
  const pa = promptFor(a, 'slice')
  await t('use <repo-slug>, not the old <repo dir name> placeholder', () => /<repo-slug>/.test(pa) && !/repo dir name/.test(pa + SRC))
  await t('...with a run id taken from startedAt', () => pa.includes('/sdlc-workhorse/11-20-09-13-'))
  const b = await runWorkhorse({ args: noPaths({ goal: 'a different thing', startedAt: '11-20 09:13' }), agentFn: mkAgent() })
  const pathOf = (r, label) => (promptFor(r, label).match(/\$HOME\/\.agent-state\/[^\s`'"]*backlog\.md/) || [''])[0]
  await t('two goals dispatched in the same minute get two paths', () => pathOf(a, 'slice') && pathOf(a, 'slice') !== pathOf(b, 'slice'))
  const a2 = await runWorkhorse({ args: noPaths({ startedAt: '11-20 09:13' }), agentFn: mkAgent() })
  await t('the same goal and stamp get the same path (a resumed run finds its files)', () => pathOf(a, 'slice') === pathOf(a2, 'slice'))
  const e1 = await runWorkhorse({ args: noPaths({ goal: 'first goal' }), agentFn: mkAgent() })
  const e2 = await runWorkhorse({ args: noPaths({ goal: 'second goal' }), agentFn: mkAgent() })
  await t('with no startedAt the run id comes from the goal', () => pathOf(e1, 'slice').includes('first-goal') && pathOf(e1, 'slice') !== pathOf(e2, 'slice'))
  const chron = promptFor(a, 'baseline').match(/\$HOME\/\.agent-state\/\S*chronicles/)
  await t('the chronicle folder sits under the same run id', () => chron && chron[0].includes('11-20-09-13-'))
  const long = await runWorkhorse({ args: noPaths({ startedAt: 'x'.repeat(500) }), agentFn: mkAgent() })
  await t('a very long startedAt still gives a short folder name', () => (pathOf(long, 'slice').split('/sdlc-workhorse/')[1] || '').split('/')[0].length <= 60)
  const explicit = await runWorkhorse({ args: noPaths({ backlogPath: '/x/b.md', chronicleDir: '/x/c' }), agentFn: mkAgent() })
  await t('an explicit path is used as given', () => promptFor(explicit, 'slice').includes('/x/b.md') && !promptFor(explicit, 'slice').includes('<repo-slug>'))
}

console.log('\nslices build in dependsOn order:')
{
  const base = mkAgent()
  const sliceOf = id => ({ id, title: id, acceptanceCriterion: 'AC ' + id, effort: 'low' })
  const withSlices = slices => async (prompt, opts) => opts.label === 'slice' ? { slices } : base(prompt, opts)
  const at = (r, label) => r.calls.findIndex(c => c.opts.label === label)
  const r = await runWorkhorse({ args: baseArgs(), agentFn: withSlices([
    { ...sliceOf('s1'), dependsOn: ['s2'] }, { ...sliceOf('s2'), dependsOn: ['s3'] }, sliceOf('s3')]) })
  await t('a slice waits for the slices it depends on', () => at(r, 'red:s3') < at(r, 'red:s2') && at(r, 'red:s2') < at(r, 'red:s1'))
  const free = await runWorkhorse({ args: baseArgs(), agentFn: withSlices([sliceOf('s1'), sliceOf('s2'), sliceOf('s3')]) })
  await t('slices with no dependsOn keep the order the slicer gave', () => at(free, 'red:s1') < at(free, 'red:s2') && at(free, 'red:s2') < at(free, 'red:s3'))
  const tied = await runWorkhorse({ args: baseArgs(), agentFn: withSlices([
    { ...sliceOf('s1'), dependsOn: ['s3'] }, sliceOf('s2'), sliceOf('s3')]) })
  await t('...and a free slice keeps its place relative to the others', () => at(tied, 'red:s2') < at(tied, 'red:s3') && at(tied, 'red:s3') < at(tied, 'red:s1'))
  const outcome = async slices => { try { await runWorkhorse({ args: baseArgs(), agentFn: withSlices(slices) }); return null } catch (e) { return e } }
  const cycle = await outcome([{ ...sliceOf('s1'), dependsOn: ['s2'] }, { ...sliceOf('s2'), dependsOn: ['s1'] }])
  await t('a cycle stops the run with an error that names it', () => cycle && /cycle/i.test(cycle.message) && /s1/.test(cycle.message))
  const self = await outcome([{ ...sliceOf('s1'), dependsOn: ['s1'] }])
  await t('a slice that depends on itself is a cycle', () => self && /cycle/i.test(self.message))
  const unknown = await outcome([{ ...sliceOf('s1'), dependsOn: ['nope'] }])
  await t('an unknown id stops the run with an error that names it', () => unknown && /unknown/i.test(unknown.message) && /nope/.test(unknown.message))
  const emptyUnknown = await outcome([{ ...sliceOf('s1'), dependsOn: [''] }])
  await t('an empty unknown id is quoted in the error, so it can be seen', () => emptyUnknown && /unknown/i.test(emptyUnknown.message) && /""/.test(emptyUnknown.message))
  const emptyCycle = await outcome([{ ...sliceOf(''), dependsOn: [''] }])
  await t('an empty id in a cycle is quoted in the error', () => emptyCycle && /cycle/i.test(emptyCycle.message) && /""/.test(emptyCycle.message))
  let built = 0
  const early = await (async () => { try { await runWorkhorse({ args: baseArgs(), agentFn: async (p, o) => { if (o.label.startsWith('red:')) built++; return withSlices([{ ...sliceOf('s1'), dependsOn: ['nope'] }])(p, o) } }) } catch { } return built })()
  await t('...before any slice is built', () => early === 0)
  const dup = await outcome([sliceOf('s1'), sliceOf('s1'), sliceOf('s2')])
  await t('a duplicate slice id stops the run with an error that says so, not a cycle', () => dup && /duplicate/i.test(dup.message) && /s1/.test(dup.message) && !/cycle/i.test(dup.message))
  const emptyIds = await outcome([sliceOf(''), sliceOf(''), sliceOf('s2')])
  await t('a duplicate empty id is quoted in the error, so it can be seen', () => emptyIds && /duplicate/i.test(emptyIds.message) && /""/.test(emptyIds.message))
  const capped = await runWorkhorse({ args: baseArgs({ maxSlices: 1 }), agentFn: withSlices([
    { ...sliceOf('s1'), dependsOn: ['s2'] }, sliceOf('s2')]) })
  await t('the cap drops a dependent, never the slice it needs', () => at(capped, 'red:s2') >= 0 && at(capped, 'red:s1') < 0)
}

console.log('\nthe retrospective is posted by the dispatcher, not committed as a file:')
{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: mkAgent() })
  const p = promptFor(r, 'retro')
  await t('the reflection is returned for the dispatcher to post on the PR', () => /dispatcher posts it on the PR/i.test(p))
  await t('...and is not committed to the repo', () => !/committed to the repo/i.test(p))
  await t('...while lessons for this repo are still committed on the run branch', () => /on this run's branch/.test(p))
}

console.log('\nevery review finding gets one refuter, whatever its severity:')
{
  const refutersFor = async sev => (await runWorkhorse({ args: baseArgs(),
    agentFn: mkAgent({ reviews: { _single: [finding({ severity: sev })] } }) }))
    .calls.filter(c => c.opts.label.startsWith('refute:') && c.opts.phase === 'Review').length
  await t('a blocker dispatches exactly one refuter', async () => await refutersFor('blocker') === 1)
  await t('a major dispatches exactly one refuter', async () => await refutersFor('major') === 1)
  await t('a minor dispatches exactly one refuter', async () => await refutersFor('minor') === 1)
  await t('a nit dispatches exactly one refuter', async () => await refutersFor('nit') === 1)
  const r = await runWorkhorse({ args: baseArgs(), agentFn: nitOn('no-comment') })
  await t('a quality nit, which blocks merge, gets exactly one refuter',
    () => r.calls.filter(c => c.opts.label.startsWith('refute:') && c.opts.phase === 'Review').length === 1)
  const one = await runWorkhorse({ args: baseArgs(), agentFn: async (p, o) => o.label.startsWith('refute:') && o.phase === 'Review'
    ? { status: 'refuted', evidence: 'not real' } : mkAgent({ reviews: { _single: [finding()] } })(p, o) })
  await t('the single refuter decides a finding alone', () => findingsOf(one).length === 0)
  await t('...and is not told it is one vote of several', () => !/one vote of/.test(promptFor(one, 'refute:1')))
}

console.log('\nsliceReview turns per-slice review down:')
{
  const mixed = [finding({ severity: 'major', summary: 'real bug' }), finding({ severity: 'minor', summary: 'style' })]
  const run = (sliceReview, extra) => runWorkhorse({ args: baseArgs({ sliceReview, ...extra }),
    agentFn: mkAgent({ reviews: { _single: mixed, security: mixed, tests: mixed } }) })
  const refutes = r => r.calls.filter(c => c.opts.label.startsWith('refute:') && c.opts.phase === 'Review').length
  const full = await run('full')
  await t('full: one reviewer, both findings refuted, one refuter each', () => reviewCalls(full).length === 1 && refutes(full) === 2)
  await t('full: the reviewer is not told to hold back', () => !/Report only findings that block merge/.test(promptFor(full, 'review:s1')))
  const dflt = await runWorkhorse({ args: baseArgs(), agentFn: mkAgent({ reviews: { _single: mixed } }) })
  await t('the default is full', () => refutes(dflt) === 2 && findingsOf(dflt).length === 2)
  const bo = await run('blockers-only')
  await t('blockers-only: one reviewer, told to report only blocking findings',
    () => reviewCalls(bo).length === 1 && /Report only findings that block merge/.test(promptFor(bo, 'review:s1')))
  await t('...a minor the reviewer still returns is dropped before it is refuted',
    () => refutes(bo) === 1 && findingsOf(bo).length === 1 && findingsOf(bo)[0].summary === 'real bug')
  const boq = await run('blockers-only', { reviewStance: 'quorum', reviewConcerns: ['security', 'tests'] })
  await t('blockers-only keeps the quorum fan-out', () => reviewCalls(boq).length === 3)
  const off = await run('off')
  await t('off: no review agent and no review refuter is dispatched', () => reviewCalls(off).length === 0 && refutes(off) === 0)
  await t('...and the slice still builds and the run reports no findings',
    () => off.calls.some(c => c.opts.label === 'green:s1') && findingsOf(off).length === 0)
  let msg = ''
  try { await run('sometimes') } catch (e) { msg = e.message }
  await t('an unknown value throws', () => /sliceReview must be/.test(msg))
}

console.log('\nminor and nit findings are counted, not filed (issue 440):')
{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: mkAgent() })
  const RULE = /Minor and nit findings are counted in the review summary, not filed/
  await t('the review prompt says so', () => RULE.test(promptFor(r, 'review:s1')))
  await t('...and names what a ticket is still for', () => /behaviour, data, rollback or gate risk, or a vulnerability/.test(promptFor(r, 'review:s1')))
  const root = path.join(__dirname, '../..')
  for (const f of ['code-review-grill/REFERENCE.md', 'manager/SKILL.md']) {
    await t(`${f} states the same rule`, () => RULE.test(fs.readFileSync(path.join(root, f), 'utf8')))
  }
}

console.log('\nrm targets must be guarded (the built-in check prompts on a bare variable or glob):')
{
  const r = await runWorkhorse({ args: baseArgs(), agentFn: mkAgent() })
  const RULE = /Never write an rm whose target is a bare variable or an open glob.*"\$\{dir:\?\}"/
  await t('the dispatched spec prompt carries the rm rule', () => RULE.test(promptFor(r, 'spec')))
  const root = path.join(__dirname, '../..')
  for (const l of ['baseline', 'document', 'red:s1', 'red-check:s1', 'review:s1', 'green:s1'])
    await t(`the ${l} prompt carries the rm rule`, () => RULE.test(promptFor(r, l)))
  const withClaims = await runWorkhorse({ args: baseArgs(),
    agentFn: mkClaimAgent({ claims: ['the API returns 404 on missing'], verdicts: {} }) })
  const refuters = withClaims.calls.filter(c => /^refute:/.test(c.opts.label))
  await t('the run reaches a claim verifier, so the check below cannot pass on an empty list', () => refuters.length > 0)
  await t('a claim verifier prompt carries the rm rule', () => refuters.every(c => RULE.test(c.prompt)))
  await t('templates/CLAUDE.md holds the full rule', () => /rm -rf "\$\{root:\?\}\/\$\{sub:\?\}"/.test(fs.readFileSync(path.join(root, 'templates/CLAUDE.md'), 'utf8')))
}

console.log(`\n${pass} passed, ${fail} failed`)
process.exit(fail ? 1 : 0)
})()
