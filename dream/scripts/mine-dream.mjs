#!/usr/bin/env node
/**
 * mine-dream.mjs - count what past Claude Code sessions cost and where the user corrected them.
 *
 * Emits names, closed-list categories, counts, token sums, session ids, line numbers and UTC days only.
 * Every skill, workflow and phase name the repo does not define folds to `other`. Definitions:
 * docs/adr/0008-dream-miner-counts.md. No dependencies, Node 18+.
 *
 *   node mine-dream.mjs [--dir <projects-dir>] [--repo <repo-dir>] [--out <file>]
 *
 * Exit 0 on success, 2 when there are no transcripts, 1 on any other error.
 */

import { existsSync, mkdirSync, readdirSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs'
import { open } from 'node:fs/promises'
import { basename, dirname, join, relative, resolve, sep } from 'node:path'
import { homedir } from 'node:os'

const argv = process.argv.slice(2)
const flag = (name, fallback) => {
  const i = argv.indexOf(`--${name}`)
  return i === -1 ? fallback : argv[i + 1]
}
const DIR = resolve(flag('dir', join(homedir(), '.claude', 'projects')))
const REPO = resolve(flag('repo', process.cwd()))
const OUT = flag('out', null)

const TOP_SESSIONS = 20
const MAX_CORRECTIONS = 100
const PROPOSABLE_DAYS = 3
const CONTEXT_NAMES = new Set(['other', 'unknown', 'unattributed'])
const SESSION_ID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i
const SKILL_NAME = /^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$/
const COMMAND_NAME = /<command-name>\/?([^<\s]+)<\/command-name>/
const PHRASE = /^(?:no|nope|stop|wrong|do not|don['\u2019]?t|i said|not that|undo|revert)\b/i
const REJECTED = "The user doesn't want to proceed with this tool use"
const INTERRUPT = '[Request interrupted'
const TOOL_INTERRUPT = '[Request interrupted by user for tool use'
const VERIFIER = /verif|refut/i
const CHANGING = new Set(['revise', 'reopens-requirements', 'needs-another-round', 'refuted'])
const NOT_CHANGING = new Set(['approved', 'sharp', 'confirmed'])
const STATUSES = ['completed', 'failed', 'killed']

const repoWorkflows = new Map()
const repoSkills = new Map()
let pluginPrefix = null

function readRepo() {
  const manifest = readJson(join(REPO, '.claude-plugin', 'plugin.json'))
  if (typeof manifest?.name === 'string') pluginPrefix = `${manifest.name}:`
  let files = []
  try {
    files = readdirSync(join(REPO, 'workflows')).filter((f) => f.endsWith('.js')).sort()
  } catch {}
  for (const f of files) {
    const src = readFileSync(join(REPO, 'workflows', f), 'utf8')
    const m = /^ {2}name: '([^']+)',$/m.exec(src)
    if (m) repoWorkflows.set(m[1], src)
  }
}

function skillName(raw) {
  if (raw == null) return 'unattributed'
  let name = raw.replace(/^\//, '')
  if (pluginPrefix && name.startsWith(pluginPrefix)) name = name.slice(pluginPrefix.length)
  if (!repoSkills.has(name)) repoSkills.set(name, SKILL_NAME.test(name) && existsSync(join(REPO, name, 'SKILL.md')))
  return repoSkills.get(name) ? name : 'other'
}

const workflowName = (raw) => (typeof raw !== 'string' ? 'unknown' : repoWorkflows.has(raw) ? raw : 'other')

function phaseName(workflow, raw) {
  const src = repoWorkflows.get(workflow)
  if (typeof raw !== 'string' || !src || raw.length > 64) return 'other'
  return src.includes(`'${raw}'`) || src.includes(`"${raw}"`) ? raw : 'other'
}

function list(dir) {
  const out = []
  const visit = (d) => {
    let entries
    try {
      entries = readdirSync(d, { withFileTypes: true })
    } catch (e) {
      if (e.code === 'ENOENT') return
      throw e
    }
    for (const e of entries) {
      const full = join(d, e.name)
      if (e.isDirectory()) visit(full)
      else out.push(relative(dir, full))
    }
  }
  visit(dir)
  return out.sort()
}

function classify(rel) {
  const p = rel.split(sep)
  const session = (id) => (SESSION_ID.test(id) ? id : 'unknown')
  const last = p[p.length - 1]
  if (p.length === 4 && p[2] === 'workflows' && /^wf_.*\.json$/.test(last)) return { kind: 'summary' }
  if (!last.endsWith('.jsonl')) return null
  if (p.length === 2 && SESSION_ID.test(last.slice(0, -6))) return { kind: 'main', session: last.slice(0, -6) }
  if (p.length === 6 && p[2] === 'subagents' && p[3] === 'workflows') {
    if (last === 'journal.jsonl') return { kind: 'journal', runId: p[4] }
    if (last.startsWith('agent-')) return { kind: 'agent', session: session(p[1]), runId: p[4], agentId: last.slice(6, -6) }
  }
  if (p.length >= 4 && p[2] === 'subagents') return { kind: 'subagent', session: session(p[1]) }
  return { kind: 'other', session: 'unknown' }
}

let skippedLines = 0
let skippedFiles = 0

async function* lines(file) {
  let fh
  try {
    fh = await open(file)
  } catch (e) {
    if (e.code === 'ENOENT') {
      skippedFiles++
      return
    }
    throw e
  }
  for await (const text of fh.readLines()) {
    let o
    try {
      o = JSON.parse(text)
    } catch {
      skippedLines++
      yield null
      continue
    }
    yield o && typeof o === 'object' ? o : null
  }
}

function readJson(file) {
  try {
    return JSON.parse(readFileSync(file, 'utf8'))
  } catch (e) {
    if (e.code && e.code !== 'ENOENT') throw e
    return null
  }
}

const zero = () => [0, 0, 0, 0]
const add = (a, b) => {
  for (let i = 0; i < 4; i++) a[i] += b[i]
}
const total4 = (u) => u[0] + u[1] + u[2] + u[3]
const usageOf = (u) => ({ input: u[0], output: u[1], cache_creation: u[2], cache_read: u[3] })
const cmp = (a, b) => (a < b ? -1 : a > b ? 1 : 0)
const getOr = (map, key, make) => map.get(key) ?? map.set(key, make()).get(key)

const runs = new Map()
const agents = new Map()
const flowStats = new Map()
const phaseStats = new Map()
const messages = new Map()
const modelCalls = new Map()
const typedCommands = new Map()
const seenCorrections = new Set()
const corrections = new Map()
let first = null
let last = null
let files = 0

const outcome = () => ({ agents: 0, verifier_agents: 0, results: 0, verdicts: { changing: 0, not_changing: 0, unclassified: 0 } })
const flow = (name) =>
  getOr(flowStats, name, () => ({ runs: { completed: 0, failed: 0, killed: 0, other: 0 }, failed_killed: zero(), ...outcome() }))
const phase = (workflow, name) => getOr(phaseStats, `${workflow}\0${name}`, outcome)

function readSummary(file) {
  const o = readJson(file)
  if (!o || typeof o !== 'object') return
  const runId = typeof o.runId === 'string' ? o.runId : basename(file, '.json')
  const status = STATUSES.includes(o.status) ? o.status : 'other'
  const workflow = workflowName(o.workflowName)
  runs.set(runId, { workflow, status })
  flow(workflow).runs[status]++
}

async function readJournal(file, runId) {
  const workflow = runs.get(runId)?.workflow ?? 'unknown'
  for await (const r of lines(file)) {
    if (r?.type === 'started') {
      const name = phaseName(workflow, r.phase)
      const verifier = VERIFIER.test(String(r.label ?? '')) || VERIFIER.test(String(r.phase ?? ''))
      agents.set(`${runId}/${r.agentId}`, name)
      for (const s of [flow(workflow), phase(workflow, name)]) {
        s.agents++
        if (verifier) s.verifier_agents++
      }
    } else if (r?.type === 'result') {
      const name = agents.get(`${runId}/${r.agentId}`) ?? 'other'
      const refuted = r.result?.refuted
      const verdict = typeof refuted === 'boolean' ? (refuted ? 'refuted' : 'confirmed') : (r.result?.verdict ?? r.result?.status)
      for (const s of [flow(workflow), phase(workflow, name)]) {
        s.results++
        if (typeof verdict !== 'string') continue
        const v = verdict.toLowerCase()
        s.verdicts[CHANGING.has(v) ? 'changing' : NOT_CHANGING.has(v) ? 'not_changing' : 'unclassified']++
      }
    }
  }
}

function utcDay(ts) {
  const t = typeof ts === 'string' ? Date.parse(ts) : NaN
  return Number.isNaN(t) ? null : new Date(t).toISOString().slice(0, 10)
}

function textOf(content) {
  if (typeof content === 'string') return content
  if (!Array.isArray(content)) return ''
  return content.filter((b) => b?.type === 'text' && typeof b.text === 'string').map((b) => b.text).join('\n')
}

function correctionOf(o, previous) {
  if (o.entrypoint !== 'cli' || o.isSidechain === true) return null
  const content = o.message?.content
  const text = textOf(content)
  if (text.startsWith(INTERRUPT)) return text.startsWith(TOOL_INTERRUPT) ? null : 'interrupt'
  const results = Array.isArray(content) ? content.filter((b) => b?.type === 'tool_result') : []
  if (results.some((b) => b.is_error === true && textOf(b.content).startsWith(REJECTED))) return 'rejected-tool'
  if (results.length || o.isMeta === true || previous !== 'assistant') return null
  const t = text.trim()
  return !t.startsWith('<') && PHRASE.test(t) ? 'phrase' : null
}

function countTokens(o, where) {
  const m = o.message
  if (typeof m?.id !== 'string' || !m.usage || typeof m.usage !== 'object') return
  const stopped = m.stop_reason != null
  if (messages.get(m.id)?.stopped && !stopped) return
  const u = m.usage
  const usage = [u.input_tokens, u.output_tokens, u.cache_creation_input_tokens, u.cache_read_input_tokens].map((n) =>
    Number.isFinite(n) ? n : 0,
  )
  messages.set(m.id, { usage, stopped, skill: skillName(typeof o.attributionSkill === 'string' ? o.attributionSkill : null), ...where })
}

async function readTranscript(file, c) {
  const run = c.kind === 'agent' ? runs.get(c.runId) : null
  const where = {
    session: c.session,
    workflow: c.kind === 'agent' ? (run?.workflow ?? 'unknown') : null,
    phase: c.kind === 'agent' ? (agents.get(`${c.runId}/${c.agentId}`) ?? 'other') : null,
    failed: run?.status === 'failed' || run?.status === 'killed',
  }
  let line = 0
  let previous = null
  let active = null
  const skippedBefore = skippedFiles
  for await (const o of lines(file)) {
    line++
    if (o?.type !== 'user' && o?.type !== 'assistant') continue
    const day = utcDay(o.timestamp)
    if (day) {
      if (first === null || day < first) first = day
      if (last === null || day > last) last = day
    }
    const content = o.message?.content
    if (o.type === 'assistant') {
      countTokens(o, where)
      for (const b of Array.isArray(content) ? content : []) {
        if (b?.type === 'tool_use' && b.name === 'Skill' && typeof b.input?.skill === 'string') {
          modelCalls.set(b.id, b.input.skill)
          active = b.input.skill
        }
      }
    } else {
      if (typeof content === 'string' && content.startsWith('<command-')) {
        const m = COMMAND_NAME.exec(content)
        if (m) {
          typedCommands.set(o.uuid, m[1])
          active = m[1]
        }
      }
      const category = c.kind === 'main' && day ? correctionOf(o, previous) : null
      if (category && !(o.uuid && seenCorrections.has(o.uuid))) {
        if (o.uuid) seenCorrections.add(o.uuid)
        const key = `${c.session}\0${day}\0${category}\0${active ?? ''}`
        if (!corrections.has(key)) corrections.set(key, { session: c.session, line, day, category, raw: active })
      }
    }
    previous = o.type
  }
  if (skippedFiles === skippedBefore) files++
}

function tokenRows(map, label) {
  return [...map]
    .map(([key, u]) => ({ ...label(key), ...usageOf(u), _sum: total4(u), _key: key }))
    .sort((a, b) => b._sum - a._sum || cmp(a._key, b._key))
    .map(({ _sum, _key, ...row }) => row)
}

function report() {
  const total = zero()
  const bySkill = new Map()
  const byFlow = new Map()
  const byPhase = new Map()
  const bySession = new Map()
  for (const e of messages.values()) {
    add(total, e.usage)
    add(getOr(bySkill, e.skill, zero), e.usage)
    add(getOr(bySession, e.session, zero), e.usage)
    if (e.workflow) {
      add(getOr(byFlow, e.workflow, zero), e.usage)
      add(getOr(byPhase, `${e.workflow}\0${e.phase}`, zero), e.usage)
      if (e.failed) add(flow(e.workflow).failed_killed, e.usage)
    }
  }
  const flowTokens = (name) => total4(byFlow.get(name) ?? zero())
  const phaseTokens = (key) => total4(byPhase.get(key) ?? zero())

  const skills = new Map()
  for (const raw of modelCalls.values()) getOr(skills, skillName(raw), () => ({ model: 0, typed: 0 })).model++
  for (const raw of typedCommands.values()) getOr(skills, skillName(raw), () => ({ model: 0, typed: 0 })).typed++

  const pairDays = new Map()
  for (const c of corrections.values()) getOr(pairDays, `${c.raw ?? ''}\0${c.category}`, () => new Set()).add(c.day)
  const patterns = new Map()
  for (const [key, days] of pairDays) {
    const [raw, category] = key.split('\0')
    const skill = skillName(raw === '' ? null : raw)
    const row = getOr(patterns, `${skill}\0${category}`, () => ({ skill, category, days: new Set() }))
    for (const d of days) row.days.add(d)
  }

  const sessions = tokenRows(bySession, (session) => ({ session }))
  const rest = zero()
  for (const s of sessions.slice(TOP_SESSIONS)) add(rest, [s.input, s.output, s.cache_creation, s.cache_read])
  const kept = [...corrections.values()].sort(
    (a, b) => cmp(b.day, a.day) || cmp(a.session, b.session) || a.line - b.line || cmp(a.category, b.category),
  )

  return {
    version: 1,
    window: { first, last },
    files,
    skipped_lines: skippedLines,
    skipped_files: skippedFiles,
    total: usageOf(total),
    by_skill: tokenRows(bySkill, (skill) => ({ skill })),
    by_workflow: tokenRows(byFlow, (workflow) => ({ workflow })),
    by_phase: tokenRows(byPhase, (key) => {
      const [workflow, phase] = key.split('\0')
      return { workflow, phase }
    }),
    workflows: [...flowStats]
      .sort(([a], [b]) => flowTokens(b) - flowTokens(a) || cmp(a, b))
      .map(([workflow, s]) => ({ workflow, ...s, failed_killed: usageOf(s.failed_killed) })),
    phases: [...phaseStats]
      .sort(([a], [b]) => phaseTokens(b) - phaseTokens(a) || cmp(a, b))
      .map(([key, s]) => {
        const [workflow, phase] = key.split('\0')
        return { workflow, phase, ...s }
      }),
    patterns: [...patterns.values()]
      .map((p) => ({
        skill: p.skill,
        category: p.category,
        days: p.days.size,
        proposable: p.days.size >= PROPOSABLE_DAYS && !CONTEXT_NAMES.has(p.skill),
      }))
      .sort((a, b) => b.days - a.days || cmp(a.skill, b.skill) || cmp(a.category, b.category)),
    skills: [...skills]
      .map(([skill, n]) => ({ skill, ...n }))
      .sort((a, b) => b.model + b.typed - (a.model + a.typed) || cmp(a.skill, b.skill)),
    top_sessions: sessions.slice(0, TOP_SESSIONS),
    other_sessions: { sessions: Math.max(0, sessions.length - TOP_SESSIONS), ...usageOf(rest) },
    corrections: kept.slice(0, MAX_CORRECTIONS).map(({ raw, ...c }) => ({ ...c, skill: skillName(raw) })),
    other_corrections: Math.max(0, kept.length - MAX_CORRECTIONS),
  }
}

function render(doc) {
  const keys = Object.keys(doc)
  const out = ['{']
  keys.forEach((k, i) => {
    const v = doc[k]
    const comma = i < keys.length - 1 ? ',' : ''
    if (Array.isArray(v) && v.length) {
      out.push(`  ${JSON.stringify(k)}: [`)
      v.forEach((row, j) => out.push(`    ${JSON.stringify(row)}${j < v.length - 1 ? ',' : ''}`))
      out.push(`  ]${comma}`)
    } else {
      out.push(`  ${JSON.stringify(k)}: ${JSON.stringify(v)}${comma}`)
    }
  })
  out.push('}')
  return out.join('\n') + '\n'
}

function write(text) {
  if (!OUT) return process.stdout.write(text)
  mkdirSync(dirname(resolve(OUT)), { recursive: true })
  const tmp = `${OUT}.${process.pid}.tmp`
  try {
    writeFileSync(tmp, text)
    renameSync(tmp, OUT)
  } catch (e) {
    rmSync(tmp, { force: true })
    throw e
  }
}

async function main() {
  const paths = existsSync(DIR) ? list(DIR) : []
  const classified = paths.map((rel) => ({ rel, c: classify(rel) })).filter((x) => x.c)
  if (!classified.some((x) => x.c.kind !== 'summary' && x.c.kind !== 'journal')) {
    console.error('no transcripts found')
    process.exit(2)
  }
  readRepo()
  for (const { rel, c } of classified) if (c.kind === 'summary') readSummary(join(DIR, rel))
  for (const { rel, c } of classified) if (c.kind === 'journal') await readJournal(join(DIR, rel), c.runId)
  for (const { rel, c } of classified) {
    if (c.kind !== 'summary' && c.kind !== 'journal') await readTranscript(join(DIR, rel), c)
  }
  write(render(report()))
}

main().catch((e) => {
  console.error(`mine-dream: ${e.code ?? e.message}`)
  process.exit(1)
})
