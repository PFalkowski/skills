const test = require('node:test');
const assert = require('node:assert');
const path = require('node:path');
const fs = require('node:fs');
const os = require('node:os');
const { execFileSync, spawnSync } = require('node:child_process');
const { reason } = require('./merge-guard.js');

const HEAD = 'a1b2c3d4e5f60718293a4b5c6d7e8f9012345678';
const OLD = '0f1e2d3c4b5a69788796a5b4c3d2e1f00f1e2d3c';
const PIN = `--match-head-commit ${HEAD}`;
const comment = (body, createdAt = '2026-10-27T10:00:00Z') => ({ body, createdAt });
const pr = ({ comments = [], reviews = [] } = {}) => {
  const calls = [];
  const view = (number, repo) => {
    calls.push({ number, repo });
    return { headRefOid: HEAD, comments, reviews };
  };
  return { view, calls };
};

test('ignores commands that do not merge a PR', () => {
  const { view, calls } = pr();
  for (const command of ['gh pr view 25', 'gh pr list', 'git merge origin/main', 'echo hello']) {
    assert.strictEqual(reason(command, view), null);
  }
  assert.strictEqual(calls.length, 0);
});

test('allows a merge when a summary names the head', () => {
  const { view } = pr({ comments: [comment(`Reviewed at ${HEAD}\n\nNothing blocks.`)] });
  assert.strictEqual(reason(`gh pr merge 42 --squash ${PIN}`, view), null);
});

test('allows a short sha and a summary posted as a review', () => {
  const { view } = pr({ reviews: [{ body: 'Reviewed at a1b2c3d\n\nok', submittedAt: '2026-10-27T10:00:00Z' }] });
  assert.strictEqual(reason(`gh pr merge 42 --merge ${PIN}`, view), null);
});

test('denies a merge whose head moved after the last review', () => {
  const { view } = pr({ comments: [comment(`Reviewed at ${OLD}`)] });
  const why = reason('gh pr merge 42 --merge --delete-branch', view);
  assert.match(why, /0f1e2d3c4b5a\.\.a1b2c3d4e5f6/);
});

test('reads a summary line wrapped in markdown', () => {
  for (const line of ['**Reviewed at a1b2c3d**', 'Reviewed at `a1b2c3d`', '## Reviewed at a1b2c3d', 'Reviewed at A1B2C3D']) {
    const { view } = pr({ comments: [comment(`${line}\n\nok`)] });
    assert.strictEqual(reason(`gh pr merge 42 ${PIN}`, view), null, line);
  }
});

test('denies a reviewed merge that does not pin the head, and gives the full head to pin', () => {
  const { view } = pr({ comments: [comment(`Reviewed at ${HEAD}`)] });
  assert.match(reason('gh pr merge 42 --squash', view), new RegExp(`PR 42: add \`--match-head-commit ${HEAD}\``));
});

test('denies a pinned head that is not exactly the head', () => {
  const { view } = pr({ comments: [comment(`Reviewed at ${HEAD}`)] });
  for (const sha of [OLD, HEAD.slice(0, 12), HEAD.toUpperCase()]) {
    assert.match(reason(`gh pr merge 42 --match-head-commit ${sha}`, view), /add `--match-head-commit a1b2c3d4e5f60718293a4b5c6d7e8f9012345678`/, sha);
  }
});

test('reads the pinned head after an equals sign or in quotes', () => {
  const { view } = pr({ comments: [comment(`Reviewed at ${HEAD}`)] });
  for (const pin of [`--match-head-commit=${HEAD}`, `--match-head-commit "${HEAD}"`, `--match-head-commit '${HEAD}'`, `--match-head-commit="${HEAD}"`]) {
    assert.strictEqual(reason(`gh pr merge 42 ${pin}`, view), null, pin);
  }
});

test('reads the pinned head at the end of a subshell, a substitution or a quoted script', () => {
  const { view } = pr({ comments: [comment(`Reviewed at ${HEAD}`)] });
  for (const command of [`(gh pr merge 42 ${PIN})`, `x=$(gh pr merge 42 ${PIN})`, `bash -c "gh pr merge 42 ${PIN}"`, `echo "$(gh pr merge 42 ${PIN})"`]) {
    assert.strictEqual(reason(command, view), null, command);
  }
});

test('the last pinned head decides, as in gh', () => {
  const { view } = pr({ comments: [comment(`Reviewed at ${HEAD}`)] });
  assert.strictEqual(reason(`gh pr merge 42 --match-head-commit ${OLD} ${PIN}`, view), null);
  assert.match(reason(`gh pr merge 42 ${PIN} --match-head-commit ${OLD}`, view), /--match-head-commit/);
});

test('denies auto-merge, which would merge later commits nobody reviewed', () => {
  const { view } = pr({ comments: [comment(`Reviewed at ${HEAD}`)] });
  assert.match(reason('gh pr merge 42 --auto --squash', view), /--auto/);
  assert.match(reason(`gh pr merge 42 --auto=true ${PIN}`, view), /--auto/);
});

test('says where to put the pin, because the guard stops reading at a separator inside a value', () => {
  const { view } = pr({ comments: [comment(`Reviewed at ${HEAD}`)] });
  assert.match(reason(`gh pr merge 42 --subject "A & B" ${PIN}`, view), /right after the PR number/);
  assert.match(reason(`gh pr merge 42 --squash --match-head-commit ${OLD}`, view), /and remove any other `--match-head-commit`/);
  assert.strictEqual(reason(`gh pr merge 42 ${PIN} --subject "A & B"`, view), null);
});

test('asks for the PR literally when the command names it through a variable', () => {
  const { view, calls } = pr();
  assert.match(reason('gh pr merge $PR --squash', view), /name the PR/);
  assert.strictEqual(calls.length, 0);
});

test('names the newest review in the delta, not an older one', () => {
  const { view } = pr({
    comments: [comment('Reviewed at 1111111', '2026-10-27T09:00:00Z')],
    reviews: [{ body: `Reviewed at ${OLD}`, submittedAt: '2026-10-27T11:00:00Z' }],
  });
  assert.match(reason('gh pr merge 42', view), /0f1e2d3c4b5a\.\.a1b2c3d4e5f6/);
});

test('denies a merge with no review summary', () => {
  const { view } = pr({ comments: [comment('LGTM'), comment('see "Reviewed at" above')] });
  assert.match(reason('gh pr merge 42', view), /no "Reviewed at <sha>" summary/);
});

test('denies a merge that does not name its PR', () => {
  const { view, calls } = pr();
  assert.match(reason('gh pr merge --squash --repo o/r', view), /name the PR/);
  assert.strictEqual(calls.length, 0);
});

test('denies when the PR cannot be read', () => {
  const view = () => { throw new Error('HTTP 404'); };
  assert.match(reason('gh pr merge 42', view), /HTTP 404/);
});

test('reads the PR and repo from the merge command, wherever it sits', () => {
  const { view, calls } = pr({ comments: [comment(`Reviewed at ${HEAD}`)] });
  reason('Set-Location C:\\src\\x; gh pr merge 42 --repo owner/name --merge 2>&1 | Select-Object -Last 3', view);
  reason('gh.exe pr merge --subject "fix 7" -R=other/repo https://github.com/o/r/pull/9', view);
  reason("gh pr merge --body 'a b' --repo=o/r 12 && gh pr view 12", view);
  reason('(gh pr merge 7)', view);
  assert.deepStrictEqual(calls, [
    { number: '42', repo: 'owner/name' },
    { number: 'https://github.com/o/r/pull/9', repo: 'other/repo' },
    { number: '12', repo: 'o/r' },
    { number: '7', repo: undefined },
  ]);
});

test('the hook allows input that is not JSON', () => {
  const hook = path.join(__dirname, 'merge-guard.js');
  assert.strictEqual(execFileSync('node', [hook], { input: 'not json' }).toString(), '');
});

test('the hook stays silent for a command that merges nothing', () => {
  const hook = path.join(__dirname, 'merge-guard.js');
  const input = JSON.stringify({ tool_input: { command: 'git status' } });
  assert.strictEqual(execFileSync('node', [hook], { input }).toString(), '');
});

function runHook(ghBody, env = {}) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'merge-guard-'));
  try {
    const script = path.join(dir, 'gh.js');
    fs.writeFileSync(script, ghBody);
    if (process.platform === 'win32') fs.writeFileSync(path.join(dir, 'gh.cmd'), `@node "${script}" %*\r\n`);
    else {
      fs.writeFileSync(path.join(dir, 'gh'), `#!/bin/sh\nexec node "${script}" "$@"\n`);
      fs.chmodSync(path.join(dir, 'gh'), 0o755);
    }
    const input = JSON.stringify({ tool_input: { command: 'gh pr merge 42 --squash' } });
    const started = Date.now();
    const run = spawnSync('node', [path.join(__dirname, 'merge-guard.js')], {
      input, encoding: 'utf8', timeout: 15000,
      env: { ...process.env, PATH: dir + path.delimiter + process.env.PATH, ...env },
    });
    return { ...run, ms: Date.now() - started };
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
}

const denial = (run) => JSON.parse(run.stdout).hookSpecificOutput;

test('the hook denies, and does not hang, when gh hangs', () => {
  const run = runHook('setInterval(() => {}, 1000);', { MERGE_GUARD_GH_TIMEOUT_MS: '500' });
  assert.strictEqual(run.status, 0);
  assert.strictEqual(denial(run).permissionDecision, 'deny');
  assert.match(denial(run).permissionDecisionReason, /could not read PR 42/);
  assert.ok(run.ms < 10000, `took ${run.ms} ms`);
});

test('the hook denies when gh exits with an error', () => {
  const run = runHook('process.stderr.write("HTTP 502"); process.exit(1);');
  assert.strictEqual(run.status, 0);
  assert.strictEqual(denial(run).permissionDecision, 'deny');
});

test('the hook denies when gh prints something that is not a PR', () => {
  for (const body of ['console.log("null");', 'console.log("{}");', 'console.log("not json");']) {
    const run = runHook(body);
    assert.strictEqual(run.status, 0, body);
    assert.strictEqual(denial(run).permissionDecision, 'deny', body);
  }
});
