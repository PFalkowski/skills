// PreToolUse(Bash|PowerShell) guard: `gh pr merge` runs only once a code review has seen the PR's head, pinned with `--match-head-commit`.
// code-review-grill opens each summary with `Reviewed at <sha>`; a commit after it needs a re-review of its delta.
const { execFileSync } = require('node:child_process');

const GAP = String.raw`(?:\s|[\\\x60]\r?\n)+`;
const REPO = String.raw`((?:${GAP}(?:--repo|-R)\s*\S+)*)`;
const MERGE = new RegExp(String.raw`(?=(\bgh(?:\.exe)?${REPO}${GAP}pr${REPO}${GAP}merge\b([^;&|\n]*)))`, 'g');
const SPLIT = /[\\`]\r?(?:\n|$)/;
const VALUED = new Set(['-A', '--author-email', '-b', '--body', '-F', '--body-file', '-t', '--subject']);
const REVIEWED = /^[#>*\s]*Reviewed at\s+`?([0-9a-f]{7,40})\b/im;
const GH_TIMEOUT_MS = Number(process.env.MERGE_GUARD_GH_TIMEOUT_MS) || 20000;
const PROSE = ' If this text is prose rather than a command, pass it through a file instead.';

const unquote = (word) => word.replace(/^(["'])(.*)\1$/s, '$2');

function target(args) {
  const words = (args.match(/"[^"]*"|'[^']*'|\S+/g) ?? []).map(unquote);
  let number, repo, match;
  for (let i = 0; i < words.length; i++) {
    const [flag, value] = words[i].replace(/^-R(?=[^=])/, '-R=').split(/=(.*)/s);
    if (flag === '-R' || flag === '--repo') repo = unquote(value ?? words[++i] ?? '');
    else if (flag === '--match-head-commit') match = unquote(value ?? words[++i] ?? '').replace(/[)"']+$/, '');
    else if (VALUED.has(flag)) { if (value === undefined) i++; }
    else if (!flag.startsWith('-') && !/^\d*[<>]/.test(flag)) number ??= words[i].replace(/[)"']+$/, '');
  }
  return { number, repo, match, auto: words.some((word) => /^--auto(=|$)/.test(word)) };
}

function reason(command, view) {
  for (const [, text, ...parts] of command.matchAll(MERGE)) {
    if (SPLIT.test(text)) return 'merge-guard: write `gh pr merge` on one line. The guard does not read a merge command with a line that ends in a backslash or a backtick.' + PROSE;
    const { number, repo, match, auto } = target(parts.join(''));
    if (!number || number.startsWith('$')) return 'merge-guard: name the PR literally (`gh pr merge <number|url>`), so the guard can check that its head was reviewed.' + PROSE;
    if (auto) return 'merge-guard: `--auto` would also merge commits pushed after the review. Merge without it once the review of the final head is in.' + PROSE;
    let pr;
    try { pr = view(number, repo); } catch (error) { return `merge-guard could not read PR ${number}: ${error.message}`; }
    const reviewed = [...pr.comments.map((c) => [c.createdAt, c.body]), ...pr.reviews.map((r) => [r.submittedAt, r.body])]
      .sort(([a], [b]) => (a ?? '').localeCompare(b ?? ''))
      .map(([, body]) => REVIEWED.exec(body ?? '')?.[1].toLowerCase())
      .filter(Boolean);
    if (reviewed.some((sha) => pr.headRefOid.startsWith(sha))) {
      if (match === pr.headRefOid) continue;
      return `PR ${number}: add \`--match-head-commit ${pr.headRefOid}\` right after the PR number, and remove any other \`--match-head-commit\`. GitHub then refuses the merge if a commit lands after this check.` + PROSE;
    }
    const head = pr.headRefOid.slice(0, 12);
    if (!reviewed.length) return `PR ${number} has no "Reviewed at <sha>" summary. Run code-review-grill on head ${head} and post its summary before merging.` + PROSE;
    const last = reviewed.at(-1).slice(0, 12);
    return `PR ${number} was last reviewed at ${last}, but its head is ${head}. A verdict covers only the head it reviewed: ` +
      `re-review ${last}..${head} with code-review-grill, post its summary, then merge.` + PROSE;
  }
  return null;
}

const view = (number, repo) => {
  const pr = JSON.parse(execFileSync('gh',
    ['pr', 'view', number, ...(repo ? ['--repo', repo] : []), '--json', 'headRefOid,comments,reviews'],
    { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'], timeout: GH_TIMEOUT_MS, killSignal: 'SIGKILL' }));
  if (typeof pr?.headRefOid !== 'string' || !Array.isArray(pr.comments) || !Array.isArray(pr.reviews)) throw new Error('gh returned no PR data');
  return pr;
};

if (require.main === module) {
  let raw = '';
  process.stdin.on('data', (chunk) => (raw += chunk));
  process.stdin.on('end', () => {
    let command;
    try { command = JSON.parse(raw).tool_input?.command ?? ''; } catch { return; }
    let why;
    try { why = reason(command, view); } catch (error) { why = `merge-guard failed: ${error.message}`; }
    if (why) process.stdout.write(JSON.stringify({
      hookSpecificOutput: { hookEventName: 'PreToolUse', permissionDecision: 'deny', permissionDecisionReason: why },
    }));
  });
}

module.exports = { reason };
