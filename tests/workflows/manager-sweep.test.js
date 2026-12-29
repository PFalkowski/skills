// Tests for manager-sweep.js — run: node tests/workflows/manager-sweep.test.js
//
// The defects worth guarding, each one a round a hand-written script once lost:
//   1. A head sha that carries extra words must still match the sha the review names, so a
//      ready PR is not called not-ready by comparing unequal strings.
//   2. A reviewer that reviewed another sha must NOT make the PR mergeReady.
//   3. A dead fixer or reviewer must show in `failed`, never as a clean PR.
//   4. The review prompt carries the filing bar and the date rule; the script uses no constant
//      it does not define (it runs here with nothing but its own arguments).
const fs = require('fs')
const path = require('path')

const SRC = fs.readFileSync(path.join(__dirname, '../../workflows', 'manager-sweep.js'), 'utf8')
  .replace(/^export const meta = \{[\s\S]*?^\}$/m, '')

async function run ({ args, agentFn }) {
  const dispatched = []
  const wrapped = async (prompt, opts) => { dispatched.push({ prompt, opts }); return agentFn(prompt, opts) }
  const fn = new Function('args', 'agent', 'pipeline', 'phase', 'log',
    `return (async () => { ${SRC} })()`)
  const pipeline = async (items, ...stages) => Promise.all(items.map(async (item, i) => {
    let v = item
    for (const s of stages) { try { v = await s(v, item, i) } catch { return null } }
    return v
  }))
  const out = await fn(args, wrapped, pipeline, () => {}, () => {})
  return { ...out, dispatched }
}

const H1 = 'a'.repeat(40), H2 = 'b'.repeat(40)
const ticket = { id: 'T1', kind: 'ticket', ticket: 12, instruction: 'fix the typo' }
const mkAgent = ({ fix = { pr: 7, head: H1 }, reviews = [{ head: H1, blockers: 0 }], fixpr = { pr: 7, head: H2 } } = {}) => {
  let n = 0
  return async (prompt, opts) => {
    if (opts.label.startsWith('fixpr:')) return fixpr
    if (opts.label.startsWith('fix:')) return fix
    if (opts.label.startsWith('review:')) return reviews[Math.min(n++, reviews.length - 1)]
    throw new Error('unexpected label ' + opts.label)
  }
}

let pass = 0, fail = 0
const t = async (n, f) => { try { if (await f()) { pass++; console.log('  ok  ' + n) } else { fail++; console.log('FAIL  ' + n) } }
  catch (e) { fail++; console.log('FAIL  ' + n + ': ' + e.message) } }

;(async () => {
  const clean = await run({ args: { items: [ticket] }, agentFn: mkAgent() })
  const asJson = await run({ args: JSON.stringify({ items: [ticket] }), agentFn: mkAgent() })
  await t('args given as a JSON string still work', () => asJson.prs[0].mergeReady === true)
  const asText = await run({ args: 'fix ticket 12: the typo', agentFn: mkAgent() }).then(() => null, e => e)
  await t('plain-text args fail with a message that names the expected JSON shape',
    () => asText && /JSON object, not plain text/.test(asText.message) && /"items"/.test(asText.message))
  await t('a clean review of the same sha is mergeReady', () => clean.prs[0].mergeReady === true && clean.complete)
  await t('the return is one short line per PR', () => clean.lines.length === 1 && clean.lines[0].length < 80)

  const words = await run({ args: { items: [ticket] },
    agentFn: mkAgent({ fix: { pr: 7, head: `pushed head ${H1.toUpperCase()} to origin` }, reviews: [{ head: `Reviewed at ${H1}`, blockers: 0 }] }) })
  await t('a head with extra words still yields mergeReady when the review names the same sha',
    () => words.prs[0].mergeReady === true && words.prs[0].head === H1)

  const other = await run({ args: { items: [ticket] }, agentFn: mkAgent({ reviews: [{ head: H2, blockers: 0 }] }) })
  await t('a review of a different sha is not mergeReady', () => other.prs[0].mergeReady === false)

  const loop = await run({ args: { items: [ticket] },
    agentFn: mkAgent({ reviews: [{ head: H1, blockers: 2 }, { head: H2, blockers: 0 }] }) })
  await t('blockers send the PR to fix-pr, then a re-review of the new head',
    () => loop.prs[0].mergeReady === true && loop.prs[0].head === H2 &&
          loop.dispatched.some(d => d.opts.label === 'fixpr:T1:1') &&
          /delta since a{40}/.test(loop.dispatched.find(d => d.opts.label === 'review:T1:2').prompt))

  const stuck = await run({ args: { items: [ticket], maxRounds: 2 }, agentFn: mkAgent({ reviews: [{ head: H1, blockers: 1 }] }) })
  await t('rounds are capped and the PR is left not ready', () => stuck.prs[0].mergeReady === false && stuck.prs[0].blockers === 1)

  const deadFix = await run({ args: { items: [ticket] }, agentFn: mkAgent({ fix: null }) })
  await t('a dead fixer is reported in failed, not as a PR', () => deadFix.prs.length === 0 && deadFix.failed.length === 1 && !deadFix.complete)
  const noSha = await run({ args: { items: [ticket] }, agentFn: mkAgent({ fix: { pr: 7, head: 'done' } }) })
  await t('a head with no sha is a failure', () => noSha.failed.length === 1)
  const deadRev = await run({ args: { items: [ticket] }, agentFn: mkAgent({ reviews: [null] }) })
  await t('a dead reviewer is reported in failed', () => deadRev.failed.length === 1 && deadRev.prs.length === 0)

  const conflict = await run({ args: { items: [{ id: 'C1', kind: 'conflict', pr: 40 }] }, agentFn: mkAgent({ fix: { pr: 40, head: H1 } }) })
  await t('a conflict item is resolved on its PR, then reviewed',
    () => /merge origin\/<base>/.test(conflict.dispatched[0].prompt) && conflict.prs[0].pr === 40 && conflict.prs[0].mergeReady)

  const threw = await run({ args: { items: [ticket] }, agentFn: async () => { throw new Error('token budget spent') } })
  await t('an agent that throws is reported in failed, never a complete run',
    () => threw.failed.length === 1 && threw.failed[0].id === 'T1' && !threw.complete)

  const two = [ticket, { id: 'T2', kind: 'ticket', ticket: 13 }]
  let live = 0, peak = 0
  const slow = async (prompt, opts) => {
    live++; peak = Math.max(peak, live)
    await new Promise(r => setTimeout(r, 5))
    live--
    return mkAgent()(prompt, opts)
  }
  await run({ args: { items: two }, agentFn: slow })
  await t('items run concurrently by default', () => peak === 2)
  peak = 0
  const serial = await run({ args: { items: two, local: true }, agentFn: slow })
  await t('args.local runs one agent at a time', () => peak === 1 && serial.prs.length === 2 && serial.complete)
  const serialThrew = await run({ args: { items: two, local: true }, agentFn: async () => { throw new Error('x') } })
  await t('a throw in local mode is reported in failed for every item', () => serialThrew.failed.length === 2)

  const rv = clean.dispatched.find(d => d.opts.label.startsWith('review:')).prompt
  await t('the review prompt carries the filing bar and the date rule',
    () => /minor and nit findings/.test(rv) && /do not file them/.test(rv) && /`date` command/.test(rv))
  await t('every dispatched prompt carries the rm rule',
    () => clean.dispatched.every(d => /Never write an rm whose target is a bare variable/.test(d.prompt)))
  const RM = /Never write an rm whose target is a bare variable or an open glob.*"\$\{dir:\?\}"/
  await t('the conflict prompt carries the rm rule', () => RM.test(conflict.dispatched[0].prompt))
  await t('the fix-pr prompt carries the rm rule', () => RM.test(loop.dispatched.find(d => d.opts.label === 'fixpr:T1:1').prompt))
  const sent = [...clean.dispatched, ...loop.dispatched, ...conflict.dispatched].map(d => d.opts)
  const kind = k => sent.filter(o => o.label.startsWith(k))
  const callSites = (SRC.match(/\bagent\((?!\))/g) || []).length
  await t(`the script has no agent() call beyond fix, review and fixpr (${callSites} calls)`, () => callSites === 3)
  await t('the reviewer runs on the strongest tier at high effort',
    () => kind('review:').length > 0 && kind('review:').every(o => o.model === 'opus' && o.effort === 'high'))
  await t('every fixer runs on the house worker tier, opus at low effort',
    () => ['fix:', 'fixpr:'].every(k => kind(k).length > 0 && kind(k).every(o => o.model === 'opus' && o.effort === 'low')))

  console.log(`\n${pass} passed, ${fail} failed`)
  process.exit(fail ? 1 : 0)
})()
