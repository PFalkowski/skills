import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, mkdirSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { execFileSync } from 'node:child_process';

const MINER = join(import.meta.dirname, 'mine-skill-usage.mjs');

const modelCall = (id, skill) => ({
  type: 'assistant',
  message: { role: 'assistant', content: [{ type: 'tool_use', id, name: 'Skill', input: { skill, args: '' } }] },
});

const commandText = (name) =>
  `<command-name>/${name}</command-name>\n<command-message>${name}</command-message>\n<command-args></command-args>`;

const typed = (uuid, name) => ({ type: 'user', uuid, message: { role: 'user', content: commandText(name) } });

function run(transcripts, ...flags) {
  const dir = mkdtempSync(join(tmpdir(), 'skill-usage-'));
  try {
    for (const [path, records] of Object.entries(transcripts)) {
      mkdirSync(dirname(join(dir, path)), { recursive: true });
      writeFileSync(join(dir, path), records.map((r) => JSON.stringify(r)).join('\n') + '\n');
    }
    return execFileSync('node', [MINER, '--dir', dir, ...flags], { encoding: 'utf8' });
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

const mine = (transcripts) =>
  Object.fromEntries(
    JSON.parse(run(transcripts, '--json')).rows.map((r) => [r.skill, { model: r.model, typed: r.typed }]),
  );

test('counts model calls and typed slash commands per skill', () => {
  const usage = mine({
    'p/a.jsonl': [
      modelCall('t1', 'alpha'),
      modelCall('t2', 'alpha'),
      typed('u1', 'alpha'),
      typed('u2', 'beta'),
      modelCall('t3', 'gamma'),
    ],
  });
  assert.deepEqual(usage, {
    alpha: { model: 2, typed: 1 },
    beta: { model: 0, typed: 1 },
    gamma: { model: 1, typed: 0 },
  });
});

test('a record copied into a resumed session counts once', () => {
  const records = [modelCall('t1', 'alpha'), typed('u1', 'beta')];
  const usage = mine({ 'p/a.jsonl': records, 'p/b.jsonl': records });
  assert.deepEqual(usage, { alpha: { model: 1, typed: 0 }, beta: { model: 0, typed: 1 } });
});

test('subagent transcripts in nested folders are read', () => {
  const usage = mine({ 'p/session/subagents/agent-1.jsonl': [modelCall('t1', 'alpha')] });
  assert.deepEqual(usage, { alpha: { model: 1, typed: 0 } });
});

test('quoted lookalikes are not counted', () => {
  const quoted = JSON.stringify([modelCall('t9', 'alpha'), typed('u9', 'alpha')]);
  const usage = mine({
    'p/a.jsonl': [
      { type: 'user', uuid: 'u1', message: { role: 'user', content: [{ type: 'tool_result', tool_use_id: 'x', content: quoted }] } },
      { type: 'attachment', uuid: 'u2', message: { role: 'user', content: commandText('alpha') } },
      { type: 'api-request-blob', message: { role: 'user', content: modelCall('t2', 'alpha').message.content } },
      { type: 'assistant', message: { role: 'assistant', content: [{ type: 'text', text: commandText('alpha') }] } },
    ],
  });
  assert.deepEqual(usage, {});
});

test('a typed command counts only when its tags open the record', () => {
  const relay = `The harness relays the request:\n  ${commandText('alpha')}\nDo step 2.`;
  const messageFirst = '<command-message>beta</command-message>\n<command-name>/beta</command-name>';
  const usage = mine({
    'p/s/subagents/agent-1.jsonl': [{ type: 'user', isSidechain: true, uuid: 'u1', message: { role: 'user', content: relay } }],
    'p/s.jsonl': [{ type: 'user', uuid: 'u2', message: { role: 'user', content: messageFirst } }],
  });
  assert.deepEqual(usage, { beta: { model: 0, typed: 1 } });
});

test('only the Skill call of parallel tool calls counts', () => {
  const read = { type: 'tool_use', id: 't1', name: 'Read', input: { skill: 'alpha' } };
  const call = modelCall('t2', 'beta');
  call.message.content.unshift(read);
  assert.deepEqual(mine({ 'p/a.jsonl': [call] }), { beta: { model: 1, typed: 0 } });
});

test('prints a table without --json', () => {
  const out = run({ 'p/a.jsonl': [modelCall('t1', 'alpha'), typed('u1', 'beta')] });
  assert.match(out, /^\s+1\s+0\s+alpha$/m);
  assert.match(out, /^\s+0\s+1\s+beta$/m);
});
