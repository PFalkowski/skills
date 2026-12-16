import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, realpathSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { spawnSync } from 'node:child_process';

const SKILL = join(import.meta.dirname, '..');
const WEEKLY = join(SKILL, 'scripts', 'weekly.sh');
const which = (name) => spawnSync('bash', ['-c', `command -v ${name}`], { encoding: 'utf8' }).stdout.trim();
const BASH = which('bash');
const NODE = process.execPath;

function setup({ skill = true, notify = true } = {}) {
  const root = realpathSync(mkdtempSync(join(tmpdir(), 'dream-weekly-')));
  const home = join(root, 'home');
  const bin = join(root, 'bin');
  mkdirSync(bin, { recursive: true });
  for (const tool of ['git', 'date', 'mkdir', 'dirname', 'basename', 'rm', 'cat']) symlinkSync(which(tool), join(bin, tool));
  symlinkSync(NODE, join(bin, 'node'));
  const fake = (name) => writeFileSync(join(bin, name), `#!${BASH}\nprintf '%s\\n' "$*" >> "${root}/${name}.log"\n`, { mode: 0o755 });
  fake('systemctl');
  fake('claude');
  if (notify) fake('notify-send');

  const git = (cwd, ...args) => {
    const r = spawnSync('git', ['-c', 'user.name=t', '-c', 'user.email=t@example.invalid', ...args], { cwd, encoding: 'utf8' });
    assert.equal(r.status, 0, r.stderr);
  };
  const repo = join(root, 'repo');
  mkdirSync(join(repo, 'alpha'), { recursive: true });
  writeFileSync(join(repo, 'alpha', 'SKILL.md'), '---\nname: alpha\n---\n');
  git(root, 'init', '-q', repo);
  git(repo, 'commit', '-q', '--allow-empty', '-m', 'init');
  git(repo, 'worktree', 'add', '-q', join(root, 'wt'));

  mkdirSync(join(home, '.claude', 'skills'), { recursive: true });
  if (skill) symlinkSync(SKILL, join(home, '.claude', 'skills', 'dream'));
  const projects = join(home, '.claude', 'projects', 'proj');
  mkdirSync(projects, { recursive: true });
  writeFileSync(join(projects, '11111111-1111-4111-8111-111111111111.jsonl'), JSON.stringify({
    type: 'assistant',
    timestamp: '2026-11-01T10:00:00.000Z',
    message: { id: 'm1', stop_reason: 'end_turn', usage: { input_tokens: 1, output_tokens: 2, cache_creation_input_tokens: 3, cache_read_input_tokens: 4 } },
  }) + '\n');

  const env = { PATH: bin, HOME: home, XDG_CONFIG_HOME: join(root, 'config'), ...(process.env.TZ ? { TZ: process.env.TZ } : {}) };
  const weekly = (cwd, args, extra = {}) => spawnSync(BASH, [WEEKLY, ...args], { cwd, env: { ...env, ...extra }, encoding: 'utf8' });
  const log = (name) => (existsSync(join(root, `${name}.log`)) ? readFileSync(join(root, `${name}.log`), 'utf8') : '');
  const units = join(root, 'config', 'systemd', 'user');
  const done = () => rmSync(root, { recursive: true, force: true });
  return { root, home, repo, wt: join(root, 'wt'), units, weekly, log, done };
}

const today = () => spawnSync('date', ['+%F'], { encoding: 'utf8' }).stdout.trim();

test('install refuses when the dream skill is not installed, and touches nothing', () => {
  const s = setup({ skill: false });
  try {
    const r = s.weekly(s.repo, ['install']);
    assert.equal(r.status, 1);
    assert.match(r.stderr, /\.claude\/skills\/dream/);
    assert.ok(!existsSync(s.units));
    assert.equal(s.log('systemctl'), '');
  } finally {
    s.done();
  }
});

test('install from a worktree writes a timer and a service for the main checkout, and enables the timer', () => {
  const s = setup();
  try {
    assert.ok(!existsSync(s.units));
    const r = s.weekly(s.wt, ['install']);
    assert.equal(r.status, 0, r.stderr);
    assert.deepEqual(readdirSync(s.units).sort(), ['dream-repo.service', 'dream-repo.timer']);
    const service = readFileSync(join(s.units, 'dream-repo.service'), 'utf8');
    assert.match(service, /^Type=oneshot$/m);
    assert.match(service, new RegExp(`^WorkingDirectory=${s.repo}$`, 'm'));
    assert.match(service, new RegExp(`^Environment="DREAM_NODE=${join(s.root, 'bin', 'node')}"$`, 'm'));
    assert.match(service, new RegExp(`^ExecStart="${BASH}" "${s.home}/.claude/skills/dream/scripts/weekly.sh" run$`, 'm'));
    const timer = readFileSync(join(s.units, 'dream-repo.timer'), 'utf8');
    assert.match(timer, /^OnCalendar=weekly$/m);
    assert.match(timer, /^Persistent=true$/m);
    assert.match(timer, /^WantedBy=timers.target$/m);
    assert.equal(s.log('systemctl'), '--user daemon-reload\n--user enable --now dream-repo.timer\n');
    assert.equal(s.log('claude'), '');
  } finally {
    s.done();
  }
});

test('remove disables the timer and deletes exactly its two unit files', () => {
  const s = setup();
  try {
    assert.equal(s.weekly(s.repo, ['install']).status, 0);
    writeFileSync(join(s.units, 'unrelated.service'), 'keep');
    const r = s.weekly(s.repo, ['remove']);
    assert.equal(r.status, 0, r.stderr);
    assert.deepEqual(readdirSync(s.units), ['unrelated.service']);
    assert.match(s.log('systemctl'), /--user disable --now dream-repo.timer\n--user daemon-reload\n$/);
  } finally {
    s.done();
  }
});

test('run mines into the day folder, leaves a one-line notice and a desktop notification, and starts no model', () => {
  const s = setup();
  try {
    const r = s.weekly(s.repo, ['run'], { DREAM_NODE: join(s.root, 'bin', 'node') });
    assert.equal(r.status, 0, r.stderr);
    const day = join(s.home, '.agent-state', 'repo', 'dream', today());
    assert.deepEqual(readdirSync(day).sort(), ['READY', 'miner.json']);
    assert.equal(JSON.parse(readFileSync(join(day, 'miner.json'), 'utf8')).total.cache_read, 4);
    const notice = readFileSync(join(day, 'READY'), 'utf8');
    assert.equal(notice.split('\n').length, 2);
    assert.match(notice, /\/dream/);
    assert.equal(s.log('notify-send'), `dream ${notice}`);
    assert.equal(s.log('claude'), '');
    assert.equal(s.log('systemctl'), '');
  } finally {
    s.done();
  }
});

test('run without notify-send still leaves the notice', () => {
  const s = setup({ notify: false });
  try {
    const r = s.weekly(s.repo, ['run']);
    assert.equal(r.status, 0, r.stderr);
    assert.ok(existsSync(join(s.home, '.agent-state', 'repo', 'dream', today(), 'READY')));
  } finally {
    s.done();
  }
});

test('a failing miner fails the run and leaves no notice', () => {
  const s = setup();
  try {
    const broken = join(s.root, 'broken-node');
    writeFileSync(broken, `#!${BASH}\nexit 3\n`, { mode: 0o755 });
    const r = s.weekly(s.repo, ['run'], { DREAM_NODE: broken });
    assert.equal(r.status, 3);
    assert.ok(!existsSync(join(s.home, '.agent-state', 'repo', 'dream', today(), 'READY')));
    assert.equal(s.log('notify-send'), '');
  } finally {
    s.done();
  }
});

test('no transcripts fails the run', () => {
  const s = setup();
  try {
    rmSync(join(s.home, '.claude', 'projects'), { recursive: true });
    const r = s.weekly(s.repo, ['run']);
    assert.equal(r.status, 2);
    assert.match(r.stderr, /no transcripts found/);
  } finally {
    s.done();
  }
});

test('an unknown command prints the usage', () => {
  const s = setup();
  try {
    const r = s.weekly(s.repo, ['start']);
    assert.notEqual(r.status, 0);
    assert.match(r.stderr, /usage: weekly.sh install\|remove\|run/);
  } finally {
    s.done();
  }
});
