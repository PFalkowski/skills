#!/usr/bin/env node
/**
 * mine-skill-usage.mjs - count, per skill, how often the model invoked it and how often the user
 * typed it as a slash command, from Claude Code session transcripts.
 *
 * A skill that only the user types is a candidate for `disable-model-invocation`, which takes its
 * description out of the always-loaded context. Built-in commands such as /clear show as typed too.
 *
 * Cross-platform, no dependencies, Node 18+.
 *
 *   node mine-skill-usage.mjs
 *   node mine-skill-usage.mjs --json > usage.json
 *   node mine-skill-usage.mjs --dir /custom/path/to/projects
 */

import { readdir, stat } from 'node:fs/promises'
import { createReadStream } from 'node:fs'
import { createInterface } from 'node:readline'
import { join, resolve } from 'node:path'
import { homedir } from 'node:os'

const argv = process.argv.slice(2)
const flag = (name, fallback) => {
  const i = argv.indexOf(`--${name}`)
  return i === -1 ? fallback : argv[i + 1]
}
const AS_JSON = argv.includes('--json')
const ROOT = resolve(flag('dir', join(homedir(), '.claude', 'projects')))

const COMMAND_NAME = /<command-name>\/?([^<\s]+)<\/command-name>/

async function* walk(dir) {
  let entries
  try {
    entries = await readdir(dir, { withFileTypes: true })
  } catch {
    return
  }
  for (const e of entries) {
    const full = join(dir, e.name)
    if (e.isDirectory()) yield* walk(full)
    else if (e.name.endsWith('.jsonl')) yield full
  }
}

// A resumed or forked session copies earlier records into a new file, so each call is keyed by
// its tool_use id and each typed command by its record uuid.
const model = new Map()
const typed = new Map()

function record(o) {
  const content = o.message?.content
  if (o.type === 'assistant' && Array.isArray(content)) {
    for (const b of content) {
      if (b.type === 'tool_use' && b.name === 'Skill' && typeof b.input?.skill === 'string') {
        model.set(b.id, b.input.skill.replace(/^\//, ''))
      }
    }
  } else if (o.type === 'user' && typeof content === 'string' && content.startsWith('<command-')) {
    const m = COMMAND_NAME.exec(content)
    if (m) typed.set(o.uuid, m[1])
  }
}

async function scan(file) {
  const rl = createInterface({
    input: createReadStream(file, { encoding: 'utf8' }),
    crlfDelay: Infinity,
  })
  for await (const line of rl) {
    if (!line.includes('"Skill"') && !line.includes('<command-name>')) continue
    try {
      record(JSON.parse(line))
    } catch {}
  }
}

function tally() {
  const rows = new Map()
  const row = (skill) => rows.get(skill) ?? rows.set(skill, { skill, model: 0, typed: 0 }).get(skill)
  for (const skill of model.values()) row(skill).model++
  for (const skill of typed.values()) row(skill).typed++
  return [...rows.values()].sort((a, b) => b.model + b.typed - (a.model + a.typed) || a.skill.localeCompare(b.skill))
}

async function main() {
  try {
    await stat(ROOT)
  } catch {
    console.error(`No transcripts found at ${ROOT}`)
    console.error('Pass --dir if your Claude config lives elsewhere (CLAUDE_CONFIG_DIR).')
    process.exit(1)
  }

  let files = 0
  for await (const f of walk(ROOT)) {
    files++
    await scan(f)
  }
  const rows = tally()

  if (AS_JSON) {
    console.log(JSON.stringify({ root: ROOT, files, rows }, null, 2))
    return
  }

  console.log(`Scanned ${files} transcripts under ${ROOT}\n`)
  console.log(' model  typed  skill')
  for (const r of rows) console.log(`${String(r.model).padStart(6)} ${String(r.typed).padStart(6)}  ${r.skill}`)
  console.log('\nA skill with model 0 is a candidate for disable-model-invocation; built-in commands also appear.')
  console.log('Counts cover this machine only; benchmark any frontmatter change before merging it.')
}

main().catch((e) => {
  console.error(e)
  process.exit(1)
})
