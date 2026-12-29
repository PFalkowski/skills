export const meta = {
  name: 'sdlc-workhorse',
  description: 'Internal to sdlc-old-fashioned and nights-watch. Never start it directly: invoke sdlc-old-fashioned.',
  phases: [
    { title: 'Workspace', detail: 'one git worktree and branch for the whole run; every later agent works there, never in the main checkout' },
    { title: 'Baseline', detail: 'catalogue the repo pitfalls and prove the guardrails are green before touching anything' },
    { title: 'Spec', detail: 'problem, goal, scope, non-goals, success criteria' },
    { title: 'Grill', detail: 'a fresh agent attacks the spec until every load-bearing ambiguity is resolved or deferred' },
    { title: 'Plan', detail: 'approach, interfaces, failure modes, alternatives rejected, test strategy — no code' },
    { title: 'Plan review', detail: 'a fresh agent that never saw the planner grills the design; refuted claims send it back' },
    { title: 'Slice', detail: 'approved plan broken into independently shippable tracer bullets' },
    { title: 'Build', detail: 'per slice: RED verified by a second agent, then GREEN + refactor' },
    { title: 'Review', detail: 'fresh-agent grill of each diff, findings adversarially verified' },
    { title: 'Document', detail: 'README / ADR / changelog shipped with the code, not later' },
    { title: 'Retrospective', detail: 'curate durable lessons, file what needs a human, report the merge-ready state' },
  ],
}

// ---------------------------------------------------------------------------
// Inputs. The skill gathers these; everything here has a defensible default
// except the goal itself.
// ---------------------------------------------------------------------------
// Some hosts deliver `args` as an unparsed JSON string rather than the object the contract
// promises; this is a no-op when args already arrives parsed.
if (typeof args === 'string') args = JSON.parse(args)
const cfg = args || {}

// ---------------------------------------------------------------------------
// Stamped output. Every line this run logs carries WHEN THE RUN STARTED
// (MM-DD HH:mm), so a scrollback holding several modes on several cadences can
// still be read back to "which run produced this line, and when did it begin".
//
// The stamp is the WATCHER's, taken at dispatch and passed in — the script
// cannot take its own. Date.now() and argless new Date() THROW inside a
// workflow (they would break resume), so there is no clock in here at all.
// What this marks is therefore the RUN, not the line: every line of one
// dispatch carries the same stamp. That is the grouping worth having, and it
// is also the only honest one — a per-line time is not available to be
// printed, so it must not be implied.
// ---------------------------------------------------------------------------
const startedAt = cfg.startedAt || ''
const say = (m) => log(startedAt ? `[${startedAt}] ${m}` : m)

if (!['sdlc-old-fashioned', 'nights-watch'].includes(cfg.dispatchedBy)) {
  throw new Error('sdlc-workhorse: not started by its owner. Invoke the sdlc-old-fashioned skill instead; it decides how the work runs and starts this script when it fits. If you are already running that skill or nights-watch, pass every argument that its start example shows.')
}

if (typeof cfg.goal !== 'string' || !cfg.goal.trim()) {
  throw new Error('sdlc-workhorse: args.goal is required — the change to build, in enough detail to specify.')
}

if ((cfg.parallel ?? 1) > 1) {
  throw new Error('sdlc-workhorse: parallel > 1 is not supported yet. Each builder call got its own worktree, so GREEN never saw the RED test and the reviewers read a tree without the slice. Run with parallel: 1 (the default).')
}

// "Work in place" (sdlc-old-fashioned Step 0.7) and a cloud session both run in the dispatcher's own checkout on the branch it
// already has, instead of in a worktree of their own.
const inPlace = cfg.inPlace === true || (typeof process !== 'undefined' && process.env && process.env.CLAUDE_CODE_REMOTE === 'true')
const localSession = cfg.local === true || (typeof process !== 'undefined' && process.env && process.env.CLAUDE_LOCAL === '1')
if (localSession) {
  throw new Error('sdlc-workhorse: refusing to start in a local-model session (CLAUDE_LOCAL=1 or args.local). Each local GPU answers one request at a time and this workflow fans agents out in parallel. Run the lifecycle phase by phase instead.')
}

// Without paths from the caller, each run gets its own folder, so two runs started by hand never share a
// backlog or have their retrospectives read each other's chronicles. The run id is the stamp the caller passed
// (or the goal's words when there is none) plus a hash of the goal, so two goals dispatched in the same minute
// still differ. It is a pure function of the args: no clock, so a resumed run finds its own folder.
const slugOf = (text) => String(text).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '')
const hashOf = (text) => { let h = 5381; for (const c of String(text)) h = ((h * 33) ^ c.charCodeAt(0)) >>> 0; return h.toString(36) }
const runId = `${slugOf(startedAt).slice(0, 40).replace(/-+$/g, '') || slugOf(cfg.goal).slice(0, 30).replace(/-+$/g, '') || 'run'}-${hashOf(cfg.goal)}`
const stateRoot = `$HOME/.agent-state/<repo-slug>/sdlc-workhorse/${runId}`
const backlogPath = cfg.backlogPath || `${stateRoot}/backlog.md`
const chronicleDir = cfg.chronicleDir || `${stateRoot}/chronicles`
const libraryIndex = cfg.libraryIndex || null          // nights-watch Library, if the repo keeps one
const maxGrillRounds = cfg.maxGrillRounds ?? 3
const maxPlanRounds = cfg.maxPlanRounds ?? 2
if (!(maxPlanRounds >= 1)) throw new Error('sdlc-workhorse: maxPlanRounds must be at least 1 — the design gate cannot be skipped.')
const maxSlices = cfg.maxSlices ?? 12
// Refuters are the dominant cost of a run — 93 of 103 agents on a measured P3 fix, because every
// gate refuted every extracted claim and each plan round re-proved the last round's claims from
// scratch. Each claim gets one refuter, and the budget goes to the claims the artifact actually
// rests on. An extractor handed a verbose spec will happily call fifteen things load-bearing;
// this bounds how many get a refuter, most-blast-radius first, and says out loud what it dropped.
const maxClaimsPerGate = cfg.maxClaimsPerGate ?? 3
// code-review-grill decides its Step 0 stance without asking, and has one human gate, Step 7 (posting). The script
// sets the stance below and pre-answers that gate — there is no human to ask.
const reviewStance = cfg.reviewStance || 'single'
// 'full' reviews every slice; 'blockers-only' keeps only findings that block merge; 'off' skips per-slice review for a
// conductor that grills the whole PR before merge.
const sliceReview = cfg.sliceReview || 'full'
if (!['full', 'blockers-only', 'off'].includes(sliceReview)) throw new Error(`sdlc-workhorse: sliceReview must be 'full', 'blockers-only' or 'off', got '${sliceReview}'.`)
const QUALITY_LENS = 'quality-standard'
const callerConcerns = [].concat(cfg.reviewConcerns || ['correctness', 'documentation'])
const appendsQualityLens = !callerConcerns.includes(QUALITY_LENS)
const reviewConcerns = appendsQualityLens ? [...callerConcerns, QUALITY_LENS] : callerConcerns
const reserve = cfg.reserve ?? 60000                    // output tokens held back per slice

// Model per phase — never default a worker to the session tier. Workers vary effort, not model.
const tiers = Object.assign({
  baseline: 'opus',
  spec: 'opus',        // premise gate — floored, see below
  grill: 'opus',       // premise gate — floored, see below
  plan: 'opus',        // a wrong design costs more than the tokens
  planReview: 'opus',
  slice: 'opus',
  build: 'opus',
  review: 'opus',
  verify: 'opus',
  document: 'opus',
  retro: 'opus',
  record: 'sonnet',    // copies the full record to disk verbatim
  workspace: 'sonnet', // git worktree plumbing
  guard: 'sonnet',     // read-only git checks after each build step
}, cfg.tiers || {})
const fableTier = Object.entries(tiers).find(([, m]) => /fable/i.test(String(m)))
if (fableTier) throw new Error(`sdlc-workhorse: tiers.${fableTier[0]} is '${fableTier[1]}' — subagents never run on fable; use opus or sonnet.`)

// Effort per phase. An agent() without one inherits the launching session's effort, so every call names it.
const EFFORT_NAMES = ['low', 'medium', 'high', 'xhigh', 'max']
const efforts = Object.assign({
  baseline: 'low',
  spec: 'high',
  grill: 'high',
  plan: 'high',
  planReview: 'high',
  slice: 'medium',
  review: 'high',
  verify: 'high',      // refuters and the RED check
  claims: 'medium',
  quotes: 'low',
  document: 'medium',
  retro: 'medium',
  record: 'low',
  workspace: 'low',
  guard: 'low',
}, cfg.efforts || {})
const badEffort = Object.entries(efforts).find(([, e]) => !EFFORT_NAMES.includes(e))
if (badEffort) throw new Error(`sdlc-workhorse: efforts.${badEffort[0]} is '${badEffort[1]}' — use one of ${EFFORT_NAMES.join(', ')}.`)

// Opt-in: the models that may judge a claim, cheapest first (see proven). The last one decides a disagreement, so a
// fourth would never run.
const validRefuter = r => r && typeof r.model === 'string' && r.model && !/fable/i.test(r.model) && (r.effort === undefined || EFFORT_NAMES.includes(r.effort))
if (tiers.refuters && !(Array.isArray(tiers.refuters) && tiers.refuters.length >= 1 && tiers.refuters.length <= 3 && tiers.refuters.every(validRefuter))) {
  throw new Error(`sdlc-workhorse: tiers.refuters must be 1 to 3 { model, effort } entries, cheapest first, none on fable, with effort absent or one of ${EFFORT_NAMES.join(', ')}; got ${JSON.stringify(tiers.refuters)}.`)
}
const refuters = tiers.refuters || [{ model: tiers.verify }]

// ---------------------------------------------------------------------------
// The premise gates are FLOORED, not defaulted. These four phases are where
// "what correct means" is established, and every later phase inherits their
// output as fact: the slicer slices against the plan, the RED test asserts the
// acceptance criteria, the reviewer judges the diff against the spec. A cheap
// premise is therefore not a cheap run — it is a wrong run that costs full
// price, and it fails in the one direction nobody catches, because every
// downstream gate is busy checking conformance to a premise nobody rechecked.
//
// `Object.assign` above would let `cfg.tiers: { grill: 'haiku' }` silently buy
// exactly that. So the floor is applied AFTER the merge and clamps upward only:
// a caller may raise a premise phase, never lower it. An unrecognised tier name
// is clamped too — an unknown string is not evidence of a capable model.
// ---------------------------------------------------------------------------
const TIER_RANK = { haiku: 0, sonnet: 1, opus: 2 }
const PREMISE_PHASES = ['spec', 'grill', 'plan', 'planReview']
const PREMISE_FLOOR = 'opus'
const tiersFloored = []
for (const p of PREMISE_PHASES) {
  const rank = TIER_RANK[tiers[p]]
  if (rank === undefined || rank < TIER_RANK[PREMISE_FLOOR]) {
    if (tiers[p] !== PREMISE_FLOOR) tiersFloored.push(`${p}: ${tiers[p]} → ${PREMISE_FLOOR}`)
    tiers[p] = PREMISE_FLOOR
  }
}
// Say it. A clamp the caller cannot see is a config that lies back to them: they
// asked for a cheap run, got a correct one, and will size the next budget from a
// number they never learned the reason for.
if (tiersFloored.length) {
  say(`premise gates floored to ${PREMISE_FLOOR} (a premise phase may be raised, never lowered): ` +
      tiersFloored.join(', '))
}
if (reviewStance === 'quorum' && appendsQualityLens) {
  say(`quorum: ${QUALITY_LENS} lens appended to reviewConcerns (less-is-more and no-comment gate every diff)`)
}

const chronicle = (name) => `${chronicleDir}/${name}.md`
const CHRONICLE_RULE = (path) =>
  `Keep a chronicle at ${path} (absolute-safe path, outside any worktree you create): append a field note THE MOMENT ` +
  `you learn something — a convention discovered, a trap hit, a command that finally worked, an assumption that proved ` +
  `false — not at the end. It must survive you crashing. Earlier dispatches of this run may already have written to ` +
  `this file: never edit or repeat their entries. Add your notes under a heading "## Dispatch ${startedAt || '<output of date -Is>'}", ` +
  `creating it first if the file does not have it.`
const LIBRARY_RULE = libraryIndex
  ? `Before working, read the Library index at ${libraryIndex} and open ONLY the entries relevant to this task. Recall stays lean.`
  : ''
// The dispatcher pushes and opens the PR (nights-watch WATCH.md, sdlc-old-fashioned workflow-mode.md). The
// templates every agent loads say "deliver every change as a PR", so the line has to be said, not left absent.
const RM_RULE =
  'Never write an rm whose target is a bare variable or an open glob: use a literal absolute path or a guarded quote such as "${dir:?}" (full rule: the rm bullet in the global CLAUDE.md).'
// ---------------------------------------------------------------------------
// Workspace. The run has ONE worktree on ONE branch, made here before any other agent starts, and every
// prompt below is told its path and branch. Before this, "commit only on the branch you were started on"
// meant whatever the dispatcher's checkout was on: a builder started on the default branch in the shared main
// checkout committed there, and the slices of one run ended up on three branches. The script still never
// passes an isolation option: a worktree per call would hide each slice from the next call (see the
// parallel guard above).
// ---------------------------------------------------------------------------
phase('Workspace')
const WORKSPACE_SCHEMA = {
  type: 'object',
  required: ['path', 'branch', 'runHead', 'mainPath', 'mainBranch', 'defaultBranch'],
  properties: {
    path: { type: 'string', description: 'Absolute path of the run worktree; "" when it could not be made.' },
    branch: { type: 'string', description: 'The branch checked out in it.' },
    runHead: { type: 'string', description: 'git rev-parse HEAD in the run worktree.' },
    mainPath: { type: 'string', description: 'Absolute path of the main checkout (first entry of git worktree list).' },
    mainBranch: { type: 'string', description: 'The branch checked out in the main checkout, or "" when detached.' },
    defaultBranch: { type: 'string', description: "origin's default branch, e.g. main or master." },
    reflogCount: { type: 'integer', description: "Number of lines the HEAD-reflog command printed in the main checkout; 0 in place." },
  },
}
const wsBranch = cfg.branch || `workhorse/${runId}`
const wsPath = cfg.worktree || `<main checkout>/.claude/worktrees/${runId}`
const wsOnBranch = cfg.branch || !cfg.worktree ? `branch ${wsBranch}` : "a branch other than origin's default"
const workspace = await agent(
  `Set up the ONE git checkout this whole run works in, before anything is built.\n\n` +
  `1. Find the main checkout: the first entry of \`git worktree list\`, run from the directory you start in. Record its path, its ` +
  `checked-out branch and origin's default branch (\`git symbolic-ref refs/remotes/origin/HEAD\`).\n` +
  `2. \`git fetch origin\`.\n` +
  (inPlace
    ? `3. Do not create a worktree or a branch, and do not change branches: the run works in the checkout you start in, on the branch it ` +
      `already has. Report \`git rev-parse --show-toplevel\` as the path and \`git branch --show-current\` as the branch ("" when HEAD is detached). ` +
      `Change nothing.\n`
    : `3. The run worktree is ${wsPath} on ${wsOnBranch}. If that path already exists (an earlier run of this step made it), check that ` +
      `\`git worktree list\` shows it on ${wsOnBranch} and that it is clean, merge origin's default branch into it and adopt it: do not run ` +
      `\`git worktree add\` again. If it does not exist and branch ${wsBranch} already exists but is checked out nowhere, run ` +
      `\`git worktree add <path> ${wsBranch}\` and merge origin's default branch into it. Otherwise run ` +
      `\`git worktree add -b ${wsBranch} <path> origin/<default>\`.\n`) +
  (inPlace
    ? `4. Report the checkout's absolute path, its branch and its HEAD sha, and report reflogCount as 0. If you cannot, report an empty path.\n\n`
    : `4. In the main checkout, run \`git -C <main checkout> reflog --format='%H %gs' HEAD\` and report the number of lines it prints as reflogCount. Change nothing in the main checkout.\n` +
      `5. Report the checkout's absolute path, its branch and its HEAD sha. If you cannot make the worktree, report an empty path: do NOT fall ` +
      `back to the main checkout, and do NOT switch branches there.\n\n`) +
  `Change nothing else. ${RM_RULE}`,
  { label: 'workspace', phase: 'Workspace', model: tiers.workspace, effort: efforts.workspace, schema: WORKSPACE_SCHEMA }
)
if (!workspace || !workspace.path || !workspace.branch) {
  throw new Error('sdlc-workhorse: no run worktree could be made, so nothing was built. Agents must never work in the main checkout.')
}
// The dispatcher's own checkout is allowed only when the dispatcher said so: in place, a cloud session, or a worktree arg naming it.
const inMain = workspace.path === workspace.mainPath
const mainAllowed = inMain && (inPlace || cfg.worktree === workspace.path)
if ((inMain && !mainAllowed) || workspace.branch === workspace.defaultBranch || (!inMain && workspace.branch === workspace.mainBranch)) {
  throw new Error(`sdlc-workhorse: the run worktree ${workspace.path} (${workspace.branch}) is the main checkout ${workspace.mainPath} (${workspace.mainBranch}) or its branch. Refusing to build there.`)
}
if (!inMain && !Number.isInteger(workspace.reflogCount)) {
  throw new Error('sdlc-workhorse: the workspace step did not report the length of the main checkout\'s HEAD reflog (reflogCount), so a commit strayed into it could not be told from the entries already there.')
}
let reflogBase = workspace.reflogCount || 0   // length of the main checkout's HEAD reflog as of the last checked step
say(`Workspace: ${workspace.path} on ${workspace.branch}${inMain ? " (the dispatcher's own checkout)" : `; main checkout ${workspace.mainPath} is left alone`}`)
let runHead = workspace.runHead   // the run branch head after the last step that was checked
const WORKTREE_RULE =
  (inMain
    ? `WHERE TO WORK: this run works in ONE checkout, the run's checkout ${workspace.path}, on branch ${workspace.branch}. Work and commit there, ` +
      `and never commit on ${workspace.defaultBranch}. `
    : `WHERE TO WORK: this run has ONE worktree, ${workspace.path}, on branch ${workspace.branch}. Your shell may start in the main ` +
      `checkout ${workspace.mainPath}: it is not yours, so never edit, build, test or commit there. `) +
  `Your working directory can reset ` +
  `between commands, so begin each command from the worktree (cd ${workspace.path} && ..., or git -C ${workspace.path} ...) and use paths ` +
  `under it. Before you commit, confirm git -C ${workspace.path} branch --show-current prints ${workspace.branch}. If you cannot work there, or a ` +
  `commit lands anywhere else, stop and report a blocker; do not move the work yourself. The script checks after each build step.`

const OUTWARD_RULE =
  `${WORKTREE_RULE} Commit only on ${workspace.branch}. NEVER push, open, comment on or merge a PR, file an issue, ` +
  `force-push, or delete or switch a branch: those steps belong to whoever dispatched this run. ${RM_RULE}`
const BACKLOG_RULE =
  `This run is AUTONOMOUS. A question you cannot answer does NOT stop the run: if it is REVERSIBLE, pick the sensible ` +
  `default, log the choice and its rationale to ${backlogPath}, and carry on. If it is IRREVERSIBLE (schema/data ` +
  `migration, publishing or releasing, spending money, deleting data, history or another person's branch, ` +
  `force-pushing, weakening security, contacting anyone outside the team, any merge), do NOT do it — record it as a ` +
  `blocker and return. Out-of-scope work you discover is filed to ${backlogPath} on the spot, never silently absorbed. ` +
  OUTWARD_RULE
const READ_ONLY_RULE =
  `The working tree ${workspace.path} (branch ${workspace.branch}) is READ-ONLY for you and shared with other agents: read the code ` +
  (inMain ? `there; ` : `there, not in the main checkout ${workspace.mainPath}; `) + `put any scratch file outside it, and never ` +
  `run git checkout, git switch, git stash, git reset, git clean, git commit, or git worktree add/remove. ${RM_RULE}`

// The premise phases (spec, grill, plan) do not merely *permit* fact-checking —
// they are where "what correct means" is fixed, so grounding is the work rather
// than a diligence step available to a careful agent. The refuters downstream
// are a net, not a substitute: they see only the claims an extractor pulled out
// of a finished artifact, so an assumption the author never wrote down is
// invisible to them. It has to be checked by the agent making it, at the moment
// it is made.
const FACT_CHECK_RULE =
  `MANDATORY — run the "fact-check" skill on every load-bearing claim you are about to write down, BEFORE you write ` +
  `it. This is not optional diligence and not a step you may judge unnecessary: a claim that reaches the artifact ` +
  `unchecked has already contaminated every phase after this one, because they read your output as established fact. ` +
  `Decompose each claim into independently verifiable sub-claims and prove each by the method its type requires — ` +
  `an executable claim (what the code does at runtime) is grounded only by running it and pasting the ACTUAL output, ` +
  `never by an in-repo citation or a source link in its place; a claim about this codebase, by the exact path:line; ` +
  `a documentable claim, by two or more independent authoritative sources. UNPROVABLE = FALSE: a claim you cannot ground does ` +
  `not go in hedged ("likely", "should be", "appears to"), it does not go in at all. State plainly what you could ` +
  `not establish and treat it as an open question. Discovering mid-check that your premise is WRONG is a SUCCESS of ` +
  `this process, not a setback — say so and change the artifact.`

// The three steps are the fallback brief, not a copy of the method: a copy goes stale the day invert improves.
const INVERT_RULE =
  `Apply the "invert" skill. It is manual-only, so the Skill tool will refuse it: read its SKILL.md instead — ` +
  `~/.claude/skills/invert/SKILL.md, else the first hit of ` +
  `\`find ~/.claude/plugins/cache ~/.agents/skills -path '*/invert/SKILL.md' 2>/dev/null | head -1\`. ` +
  `Name three specific ways this plan fails once shipped, check whether the plan already does one, and block each ` +
  `or state why it cannot happen. If no copy is found, say so in your chronicle and apply those three steps anyway.`

const QUALITY_RULE =
  `QUALITY STANDARD — use the "less-is-more" and "no-comment" skills. less-is-more: the smallest change that fits ` +
  `the repo's architecture — modify existing code rather than add a parallel path, no abstraction with one caller, ` +
  `delete what the change orphans. no-comment: no comment that a name, an extracted function or a type would ` +
  `replace; a comment that survives says why, not what.`
const QUALITY_REVIEW_RULE =
  `${QUALITY_RULE} Grade the diff against both. A breach is a finding with rule "less-is-more" or "no-comment", and ` +
  `it blocks merge like a bug whatever severity you give it.`
const MINOR_FILING_RULE =
  `Minor and nit findings are counted in the review summary, not filed. A ticket is only for a behaviour, data, ` +
  `rollback or gate risk, or a vulnerability, or a finding whose summary names why a human would want it on the board.`
const QUALITY_REFUTE_RULE =
  `A quality finding is refuted if the lines it cites are not in this slice's diff; for no-comment, if the comment ` +
  `says why rather than what; for less-is-more, if the smaller change it names does not keep the slice's test green.`
const isQualityFinding = f => f.rule && f.rule !== 'behaviour'
const blocksMerge = f => f.severity === 'blocker' || f.severity === 'major' || isQualityFinding(f)

// Several skills this workflow composes are INTERACTIVE by design — grill-me and
// grill-with-docs interview a user; code-review-grill has one ALWAYS-ASK gate (Step 7, posting).
// Invoked from an autonomous worker they would stall or improvise past their own
// rules, so every prompt that reaches for one says plainly that no human exists
// and how to satisfy the gate instead. Skipping the skill is NOT the answer.
const NO_HUMAN_RULE =
  `There is NO human attached to this run. A skill you invoke that would ask the user something is satisfied by ` +
  `EXPLORING instead — grill-me's own rule: if the codebase can answer it, explore rather than ask. Settle it from ` +
  `the repo, the docs, or a runnable experiment. What genuinely needs a human is recorded, never asked: reversible → ` +
  `pick the sensible default and log it to ${backlogPath}; irreversible → return it as a blocker. Do not skip a ` +
  `skill merely because you cannot ask its questions.`

// ---------------------------------------------------------------------------
// Schemas. A gate that returns prose is a gate a model can talk its way past.
// ---------------------------------------------------------------------------
const CLAIM_LIST = {
  type: 'object',
  required: ['claims'],
  properties: {
    claims: {
      type: 'array',
      description: 'Only LOAD-BEARING claims — the ones this artifact collapses without. Empty array is valid and honest.',
      items: {
        type: 'object',
        required: ['claim', 'whyLoadBearing', 'blastRadius'],
        properties: {
          claim: { type: 'string' },
          quote: { type: 'string', description: 'The words of the saved artifact that make this claim, copied exactly. Required when a saved file is named.' },
          whyLoadBearing: { type: 'string' },
          // Ranks the fan-out when there are more claims than budget. 'total' = the artifact is
          // void if this is false; 'major' = a section has to be redesigned; 'moderate' = a
          // detail changes. Asked as an explicit field rather than inferred from list order,
          // because ordering is the first thing a model drops under a long extraction.
          blastRadius: { type: 'string', enum: ['total', 'major', 'moderate'] },
        },
      },
    },
  },
}

const QUOTE_CHECK = {
  type: 'object',
  required: ['missing'],
  properties: { missing: { type: 'array', items: { type: 'string' }, description: 'Quotes not found in the file, copied as given.' } },
}

const REFUTE_SCHEMA = {
  type: 'object',
  required: ['status', 'evidence'],
  properties: {
    status: { type: 'string', enum: ['refuted', 'confirmed', 'unverifiable'] },
    evidence: {
      type: 'string',
      description: 'An executable claim is grounded only by running it and pasting the actual output, never by a ' +
        'citation or link in its place; a claim about this codebase, by a path:line; a documentable claim, by an ' +
        'authoritative deep link. Your confidence is not evidence. status "unverifiable" still requires evidence: ' +
        'name why it could not be run and the exact command that would settle it.',
    },
  },
}

const DECOMPOSE_SCHEMA = {
  type: 'object',
  required: ['split', 'nodes'],
  properties: {
    split: { type: 'string', enum: ['all', 'any'], description: 'The root claim\'s rule.' },
    nodes: {
      type: 'array',
      minItems: 1,
      items: {
        type: 'object',
        required: ['id', 'parent', 'text'],
        properties: {
          id: { type: 'string' },
          parent: { type: 'string', description: '"root", or the id of a node listed EARLIER.' },
          text: { type: 'string' },
          split: { type: 'string', enum: ['all', 'any'], description: 'Required on a node with children.' },
          settle: { type: 'string', description: 'On an atom (a node with no children): the one check that settles it.' },
        },
      },
    },
  },
}

const ANSWER_SCHEMA = {
  type: 'object',
  required: ['answers'],
  properties: {
    answers: {
      type: 'array',
      items: {
        type: 'object',
        required: ['id', 'action'],
        properties: {
          id: { type: 'string', description: 'The id the claim was given, such as C1.' },
          action: { type: 'string', enum: ['answered', 'withdrawn', 'settled-by-test'] },
          claim: { type: 'string', description: 'answered: a rewording, only if the plan rests on the new wording.' },
          evidence: { type: 'string', description: 'answered: the evidence that settles the claim.' },
          reason: { type: 'string', description: 'withdrawn: why the plan does not rest on the claim.' },
          test: { type: 'string', description: 'settled-by-test: the test, path and name, whose pass settles the claim.' },
        },
      },
    },
  },
}

const ANSWER_FIELD = { answered: 'evidence', withdrawn: 'reason', 'settled-by-test': 'test' }

const BASELINE_SCHEMA = {
  type: 'object',
  required: ['green', 'checks', 'pitfalls', 'missingGuardrails'],
  properties: {
    green: { type: 'boolean', description: 'Did every check the repo already has pass, right now, before any change?' },
    checks: {
      type: 'array',
      items: {
        type: 'object',
        required: ['command', 'passed', 'output'],
        properties: {
          command: { type: 'string' },
          passed: { type: 'boolean' },
          output: { type: 'string', description: 'The real tail of the real run. Not a summary.' },
        },
      },
    },
    pitfalls: { type: 'array', items: { type: 'string' }, description: 'Hard-won rules from LESSONS-LEARNED / ADRs / README / CONTRIBUTING / CLAUDE.md.' },
    missingGuardrails: { type: 'array', items: { type: 'string' }, description: 'Guardrails this change needs that the repo lacks (no linter, no CI test run, no integration tests).' },
  },
}

const SPEC_SCHEMA = {
  type: 'object',
  required: ['problem', 'goal', 'scope', 'nonGoals', 'successCriteria'],
  properties: {
    problem: { type: 'string' },
    goal: { type: 'string' },
    scope: { type: 'array', items: { type: 'string' } },
    nonGoals: { type: 'array', items: { type: 'string' }, description: 'What this deliberately does NOT do. A spec without non-goals has no edges.' },
    successCriteria: { type: 'array', items: { type: 'string' }, description: 'Observable and checkable. "Works well" is not a criterion.' },
    specPath: { type: 'string', description: 'Where the written spec was saved in the repo.' },
  },
}

const GRILL_SCHEMA = {
  type: 'object',
  required: ['holes', 'verdict'],
  properties: {
    verdict: { type: 'string', enum: ['sharp', 'needs-another-round'] },
    holes: {
      type: 'array',
      items: {
        type: 'object',
        required: ['question', 'severity', 'resolution'],
        properties: {
          question: { type: 'string' },
          severity: { type: 'string', enum: ['load-bearing', 'minor'] },
          resolution: { type: 'string', enum: ['answered', 'deferred-to-backlog', 'unresolved'] },
          answer: { type: 'string' },
        },
      },
    },
    acceptanceCriteria: { type: 'array', items: { type: 'string' } },
  },
}

const PLAN_SCHEMA = {
  type: 'object',
  required: ['approach', 'components', 'failureModes', 'alternativesRejected', 'testStrategy'],
  properties: {
    approach: { type: 'string' },
    components: { type: 'array', items: { type: 'string' }, description: 'Key components and interfaces; data and control flow.' },
    failureModes: {
      type: 'array',
      description: 'invert: the sentence someone says after it shipped, and what in this plan blocks it, or the ' +
        'stated assumption if nothing can.',
      items: {
        type: 'object',
        required: ['failure', 'blockedBy'],
        properties: { failure: { type: 'string' }, blockedBy: { type: 'string' } },
      },
    },
    alternativesRejected: {
      type: 'array', minItems: 1,
      description: 'A plan with no rejected alternative was not designed, it was assumed.',
      items: {
        type: 'object',
        required: ['alternative', 'whyRejected'],
        properties: { alternative: { type: 'string' }, whyRejected: { type: 'string' } },
      },
    },
    testStrategy: { type: 'string' },
    planPath: { type: 'string' },
  },
}

const PLAN_REVIEW_SCHEMA = {
  type: 'object',
  required: ['verdict', 'findings'],
  properties: {
    verdict: { type: 'string', enum: ['approved', 'revise', 'reopens-requirements'] },
    findings: {
      type: 'array',
      items: {
        type: 'object',
        required: ['concern', 'category', 'mustFix'],
        properties: {
          concern: { type: 'string' },
          category: { type: 'string', enum: ['hidden-coupling', 'unhandled-failure', 'wrong-abstraction', 'cheaper-path', 'does-not-satisfy-spec', 'other'] },
          mustFix: { type: 'boolean' },
        },
      },
    },
  },
}

const SLICES_SCHEMA = {
  type: 'object',
  required: ['slices'],
  properties: {
    slices: {
      type: 'array', minItems: 1,
      items: {
        type: 'object',
        required: ['id', 'title', 'acceptanceCriterion', 'effort'],
        properties: {
          id: { type: 'string', description: 'Short kebab-case id, unique in this run.' },
          title: { type: 'string' },
          acceptanceCriterion: { type: 'string', description: 'The single observable behaviour this slice adds. One test can encode it.' },
          effort: { type: 'string', enum: ['low', 'medium', 'high'], description: 'Lowest effort that can actually do this slice.' },
          dependsOn: { type: 'array', items: { type: 'string' } },
          claimTest: { type: 'string', description: 'The id (such as T1) of the planned test this slice writes, if any.' },
        },
      },
    },
  },
}

const RED_SCHEMA = {
  type: 'object',
  required: ['testPath', 'testCommand', 'output', 'failedForTheRightReason'],
  properties: {
    testPath: { type: 'string' },
    testCommand: { type: 'string' },
    output: { type: 'string', description: 'The ACTUAL output of running the test. Paste it, do not describe it.' },
    failedForTheRightReason: { type: 'boolean', description: 'Did it fail on the asserted behaviour — not on a typo, import error, or missing fixture?' },
  },
}

const GREEN_SCHEMA = {
  type: 'object',
  required: ['passed', 'output', 'summary'],
  properties: {
    passed: { type: 'boolean' },
    output: { type: 'string', description: 'Actual output of the test run after implementing.' },
    summary: { type: 'string' },
    filesChanged: { type: 'array', items: { type: 'string' } },
  },
}

const REVIEW_SCHEMA = {
  type: 'object',
  required: ['findings'],
  properties: {
    findings: {
      type: 'array',
      items: {
        type: 'object',
        required: ['summary', 'failureScenario', 'severity'],
        properties: {
          summary: { type: 'string' },
          failureScenario: { type: 'string', description: 'A behaviour finding: concrete inputs/state → wrong ' +
            'output/crash. A less-is-more or no-comment finding: the rule quoted from that skill, the diff lines that ' +
            'break it (path:line), and the smaller change that satisfies it. No scenario means no finding.' },
          severity: { type: 'string', enum: ['blocker', 'major', 'minor', 'nit'] },
          rule: { type: 'string', enum: ['behaviour', 'less-is-more', 'no-comment'], description: 'Absent means ' +
            'behaviour. A less-is-more or no-comment finding blocks merge whatever its severity says.' },
          file: { type: 'string' },
          mechanical: { type: 'boolean', description: 'Can it be fixed without a judgment call?' },
        },
      },
    },
  },
}

const RETRO_SCHEMA = {
  type: 'object',
  required: ['lessons', 'reflection'],
  properties: {
    reflection: { type: 'string', description: 'What slowed this run down, what was ambiguous, what broke.' },
    lessons: {
      type: 'array',
      items: {
        type: 'object',
        required: ['lesson', 'type', 'action'],
        properties: {
          lesson: { type: 'string' },
          type: { type: 'string', enum: ['convention', 'gotcha', 'calibration', 'decision', 'tooling', 'process'] },
          action: { type: 'string', enum: ['evolved-now', 'filed-for-human', 'flagged-blocker'] },
        },
      },
    },
  },
}

// ---------------------------------------------------------------------------
// Truth before all. Every load-bearing claim at a gate is attacked by a refuter.
// Unprovable is treated as FALSE —
// that is the whole point, and it is arithmetic here rather than a good
// intention. Discovering a premise is wrong is a success of the process.
// ---------------------------------------------------------------------------
const REFUTER_FOCUS = 'correctness — is the claim simply, factually wrong?'

// A claim's truth does not depend on which artifact quoted it, so proving it twice in one run buys
// nothing. This matters most exactly where it hurt: a second plan round re-extracts most of the
// first round's claims, and without this it pays for a refuter on every one of them again.
// Scoped to a single run deliberately — across runs the repo has moved, and a git-state fact rots
// the moment master does.
const provenMemo = new Map()
const refutations = []
const NO_VERDICT = 'no verdict'
// A wrong confirmation never escalates by itself, so about 1 in 20 is re-checked. Picked by hash, not at random:
// a resumed run must make the same calls.
const isSpotCheck = claim => parseInt(hashOf(claim), 36) % 20 === 0

// Weaker evidence leaves a claim open rather than refuting it; the caller still holds only a confirmed claim.
const EVEN_HANDED_OPENING = `Settle this claim either way on the same basis. Answer "refuted" or "confirmed" only on a run ` +
  `with its actual output, a quoted source, or two independent authoritative sources; otherwise answer "unverifiable" ` +
  `and say what would settle it.`

// The fallbacks pass memo: false: they re-check a claim with evidence its first check did not have.
async function proven(claim, whyLoadBearing, phaseName, context, { memoKey = String(claim).trim(), memo = true } = {}) {
  if (memo && provenMemo.has(memoKey)) return provenMemo.get(memoKey)
  const votes = []
  const ask = ({ model, effort = efforts.verify }) => parallel([() =>
    agent(
      `${EVEN_HANDED_OPENING}\n\n` +
      `Claim: ${claim}\nWhy it is load-bearing: ${whyLoadBearing}\n` +
      `${context ? `Context:\n${context}\n` : ''}\n` +
      `Your focus: ${REFUTER_FOCUS}\n\n` +
      // The evidence METHOD belongs to the fact-check skill — invoke it rather than
      // restating it here, or this workflow silently keeps a stale copy of the
      // method the day fact-check improves. The verdict is the refuter's own; the
      // script only maps its status to proven, refuted or unverified.
      `Use the "fact-check" skill to ground this. Follow its method — the claim type fixes it, not your convenience: ` +
      `executable (what the code does at runtime) → run a minimal script and paste its ACTUAL output, never a ` +
      `citation or link in its place; about this codebase → cite the exact path:line; documentable → confirm across ` +
      `two or more independent authoritative sources. Attach the evidence itself, never your confidence.\n\n` +
      `Return only your own verdict on this one claim: attack it on that focus and report what you actually found.\n\n` +
      READ_ONLY_RULE,
      { label: `refute:${votes.length + 1}`, phase: phaseName, model, effort, schema: REFUTE_SCHEMA }
    )
  ]).then(([reply]) => votes.push({ ...(reply || { status: NO_VERDICT, evidence: 'the refuter returned nothing' }), model }))
  const [first, second, last] = refuters
  await ask(first)
  const spotCheck = !!second && votes[0].status === 'confirmed' && isSpotCheck(claim)
  if (second && (spotCheck || votes[0].status !== 'confirmed')) {
    await ask(second)
    const agreed = votes[0].status === votes[1].status && votes[1].status !== NO_VERDICT
    if (last && !agreed) await ask(last)
  }
  refutations.push({ phase: phaseName, claim, spotCheck, votes: votes.map(({ model, status }) => ({ model, status })) })
  // Agreement or not, the last vote cast is the verdict.
  const vote = votes[votes.length - 1]
  // Not memoized: no verdict is not a verdict, and a transient agent failure must not pin this
  // claim as unproven for the rest of the run.
  if (vote.status === NO_VERDICT) {
    return { proven: false, unverified: true, why: 'no verifier returned a verdict — treated as unproven', ...(votes.length > 1 && { votes }) }
  }
  const isProven = vote.status === 'confirmed'
  const verdict = {
    proven: isProven,
    // An unverifiable claim is open: a premise treats that as false, a review finding as open.
    unverified: vote.status === 'unverifiable',
    why: vote.evidence,
    votes,
  }
  if (memo) provenMemo.set(memoKey, verdict)
  return verdict
}

// Extract an artifact's load-bearing claims and prove each. Returns BOTH sides
// of the verdict, because the two are used differently and collapsing them was
// the old bug: `rejected` gates (a non-empty result means the gate does not
// open), while `held` is the surviving premise — the only claims later phases
// are allowed to build on.
//
// Keeping only `rejected` made "unprovable = false" a veto and nothing more.
// The claims that SURVIVED were discarded along with the ones that didn't, so
// the next phase re-read the raw artifact and inherited every unexamined
// assertion in it — including the ones no refuter had looked at. A gate that
// only subtracts cannot tell the phase after it what is left standing.
async function adjudicateClaims(artifactName, artifactText, phaseName, artifactPath = null) {
  const source = artifactPath
    ? `Read the saved ${artifactName} at ${artifactPath}. It is the only source: a claim the file does not make is not a claim. ` +
      `Give each claim a "quote": the file's own words that make it, copied exactly.`
    : `<${artifactName}>\n${artifactText}\n</${artifactName}>`
  const extracted = await agent(
    `Extract ONLY the load-bearing claims from this ${artifactName} — the facts it leans on, where it collapses if the ` +
    `claim is false. Ignore stylistic assertions and hedged asides.\n\n${source}\n\n` +
    READ_ONLY_RULE,
    { label: `claims:${artifactName}`, phase: phaseName, model: tiers.verify, effort: efforts.claims, schema: CLAIM_LIST }
  )
  if (!extracted) return { held: [], rejected: [], extracted: 0, notRun: true }
  let claims = extracted.claims || []
  let unquoted = 0
  if (artifactPath && claims.length) {
    const quoted = claims.filter(c => c.quote && c.quote.trim())
    unquoted = claims.length - quoted.length
    const found = quoted.length ? await agent(
      `Check these quotes against the file ${artifactPath}. Return in "missing" every quote that does not appear in the ` +
      `file word for word.\n\n${quoted.map((c, i) => `${i + 1}. ${JSON.stringify(c.quote)}`).join('\n')}\n\n${READ_ONLY_RULE}`,
      { label: `quotes:${artifactName}`, phase: phaseName, model: tiers.verify, effort: efforts.quotes, schema: QUOTE_CHECK }
    ) : { missing: [] }
    const gone = new Set(found ? found.missing : [])
    const kept = claims.filter(c => c.quote && c.quote.trim() && !gone.has(c.quote))
    if (kept.length < quoted.length) {
      say(`${artifactName}: ${quoted.length - kept.length} extracted claim(s) dropped, their quote is not in ${artifactPath}`)
    }
    if (unquoted) say(`${artifactName}: ${unquoted} extracted claim(s) came back without a quote and were not adjudicated`)
    claims = kept
  }
  if (!claims.length) return { held: [], rejected: [], extracted: 0, unquoted }
  // Most blast radius first, then cap. Sorting before slicing is the whole point: an arbitrary
  // five of fifteen would be worse than no cap, because it spends the budget on whatever the
  // extractor happened to list first.
  const BLAST = { total: 0, major: 1, moderate: 2 }
  const ranked = [...claims].sort((a, b) => (BLAST[a.blastRadius] ?? 1) - (BLAST[b.blastRadius] ?? 1))
  const examined = ranked.slice(0, maxClaimsPerGate)
  const dropped = ranked.slice(maxClaimsPerGate)
  // An unexamined claim that nobody names reads downstream as a claim that passed.
  if (dropped.length) {
    say(`${artifactName}: ${claims.length} load-bearing claims extracted, refuting the ${examined.length} with the ` +
      `largest blast radius (maxClaimsPerGate=${maxClaimsPerGate}). NOT examined, and NOT part of the verified premise:\n` +
      dropped.map(c => `  ? ${c.claim} [${c.blastRadius || 'unranked'}]`).join('\n'))
  }
  // The extractor's reply can carry any key, so the script's own verdict fields start empty.
  const checked = (await parallel(examined.map(({ status, trail, votes, ...c }) => () =>
    proven(c.claim, c.whyLoadBearing, phaseName, artifactText.slice(0, 4000)).then(r => ({ ...c, ...r }))
  ))).filter(Boolean)
  return {
    held: checked.filter(c => c.proven),
    // Dropped claims are neither held nor rejected — they were never attacked. Counting them as
    // rejected would block the gate on claims no refuter read; counting them as held would smuggle
    // unproven assertions into the premise, which is the exact failure this gate exists to prevent.
    rejected: checked.filter(c => !c.proven),
    extracted: claims.length,
    unquoted,
    unexamined: dropped.length,
  }
}

const verdictWord = v => v.proven ? 'confirmed' : v.unverified ? 'unsettled' : 'refuted'
const statusOf = c => c.status || (c.unverified ? 'unsettled' : 'refuted')
const voteLines = c => c.votes ? c.votes.map(v => `vote ${v.status}: ${v.evidence}`) : [`why: ${c.why}`]
const claimEvidence = c => [`claim: ${c.claim}`, `status: ${statusOf(c)}`, ...voteLines(c), ...(c.trail || [])].join('\n')
const claimBlocker = c => ({ what: `plan claim ${statusOf(c)}: ${c.claim}`, claim: c.claim, detail: claimEvidence(c) })

const MAX_ATOMS = 3
const SPLITS = ['all', 'any']
// Each parent must come before its children, so walking up from any node always reaches root.
const wellFormed = ({ split, nodes }) => SPLITS.includes(split) && nodes.length > 0 && nodes.every((n, i) => n.id !== 'root' &&
  nodes.findIndex(m => m.id === n.id) === i &&
  (n.parent === 'root' || nodes.slice(0, i).some(m => m.id === n.parent)) &&
  (SPLITS.includes(n.split) || !nodes.some(m => m.parent === n.id)))

// One agent splits the claim and another checks the split, so no agent grades its own split. Atoms are
// checked one after another because the atomic-decomposition skill orders them by what each verdict decides.
async function decompose(c, planText) {
  const tree = await agent(
    `No refuter could settle this load-bearing plan claim whole. Use the "atomic-decomposition" skill to build its ` +
    `tree (its steps 1, 2, 4 and 5) and order the atoms by its step 9. Do not check the split and do not settle any ` +
    `atom: other agents do both.\n\n${claimEvidence(c)}\nWhy it is load-bearing: ${c.whyLoadBearing}\n\n` +
    `<plan>\n${planText.slice(0, 4000)}\n</plan>\n\n${READ_ONLY_RULE}`,
    { label: 'decompose', phase: 'Plan review', model: tiers.verify, effort: efforts.verify, schema: DECOMPOSE_SCHEMA }
  )
  if (!tree) return { status: 'unsettled', trail: ['the decomposer returned nothing'] }
  if (!wellFormed(tree)) return { status: 'unsettled', trail: [`the decomposer returned a malformed tree: ${JSON.stringify(tree)}`] }
  const splitCheck = await agent(
    `Check this split of a plan claim before any atom is checked. You did not write it. Apply the ` +
    `"atomic-decomposition" skill's step 3 to every parent: enough and needed under "all", sufficient and every way ` +
    `under "any". Return "confirmed" only if every parent passes.\n\nRoot claim: ${c.claim}\n\n` +
    `Tree:\n${JSON.stringify(tree, null, 2)}\n\n${READ_ONLY_RULE}`,
    { label: 'split-check', phase: 'Plan review', model: tiers.verify, effort: efforts.verify, schema: REFUTE_SCHEMA }
  )
  if (!splitCheck || splitCheck.status !== 'confirmed') {
    return { status: 'unsettled', trail: [`the split was not accepted: ${splitCheck ? splitCheck.evidence : 'the checker returned nothing'}`] }
  }
  const trail = []
  const nodeOf = id => id === 'root' ? tree : tree.nodes.find(n => n.id === id)
  const childrenOf = id => tree.nodes.filter(n => n.parent === id)
  const verdicts = new Map()
  const verdictOf = id => {
    const children = childrenOf(id)
    if (!children.length) return verdicts.get(id) || 'unsettled'
    const vs = children.map(n => verdictOf(n.id))
    const [decides, needsEvery] = nodeOf(id).split === 'all' ? ['refuted', 'confirmed'] : ['confirmed', 'refuted']
    return vs.includes(decides) ? decides : vs.every(v => v === needsEvery) ? needsEvery : 'unsettled'
  }
  const lineage = id => id === 'root' ? ['root'] : [id, ...lineage(nodeOf(id).parent)]
  const decidedBy = new Map()
  let checked = 0
  for (const atom of tree.nodes.filter(n => !childrenOf(n.id).length)) {
    const fixed = lineage(atom.parent).find(id => verdictOf(id) !== 'unsettled')
    if (fixed || checked === MAX_ATOMS) {
      const why = fixed ? `${fixed} was decided by atom ${decidedBy.get(fixed)}` : `the cap of ${MAX_ATOMS} atoms was reached`
      trail.push(`atom ${atom.id} not checked: ${why}`)
      say(`Plan review: atom ${atom.id} of "${c.claim}" not checked: ${why}`)
      continue
    }
    checked++
    const v = await proven(atom.text, c.whyLoadBearing, 'Plan review',
      `Atom ${atom.id} of the plan claim: ${c.claim}\n${atom.settle ? `Settle it with: ${atom.settle}\n` : ''}\n${planText.slice(0, 4000)}`,
      { memo: false })
    verdicts.set(atom.id, verdictWord(v))
    trail.push(`atom ${atom.id} ${verdicts.get(atom.id)}: ${atom.text}`, ...voteLines(v).map(l => `  ${l}`))
    for (const id of lineage(atom.parent)) if (!decidedBy.has(id) && verdictOf(id) !== 'unsettled') decidedBy.set(id, atom.id)
  }
  return { status: verdictOf('root'), trail }
}

// The agent that answers a claim never settles it: a fresh refuter re-checks every answer.
async function answerRound(unsettled, planText) {
  const open = unsettled.filter((c, i) => unsettled.findIndex(d => claimKey(d) === claimKey(c)) === i)
  if (!open.length) return
  let answers = []
  let noAnswer = 'the answer round gave no answer for it'
  try {
    const reply = await agent(
      `The plan review approved this plan, but no refuter and no decomposition settled the load-bearing ` +
      `claims below. Answer each claim once, by its id:\n` +
      `- "answered": give the evidence that settles it (a run with its actual output, an exact path:line, or two ` +
      `independent sources). Reword it in "claim" only if the plan rests on the new wording. A fresh refuter re-checks it.\n` +
      `- "withdrawn": the plan does not rest on it; give the reason.\n` +
      `- "settled-by-test": only as the last resort, when nothing short of running the built code settles it; name ` +
      `the test in "test". The build writes that test first, and it must fail before the change exists; the claim blocks ` +
      `the merge until it is green.\n` +
      `Do not redesign the plan and do not edit files. A claim you leave out stays unsettled and blocks the merge.\n\n` +
      `${open.map((c, i) => `C${i + 1} — ${claimEvidence(c)}`).join('\n\n')}\n\n<plan>\n${planText}\n</plan>\n\n` +
      `${FACT_CHECK_RULE}\n\n${READ_ONLY_RULE}`,
      { label: 'answer', phase: 'Plan review', model: tiers.plan, effort: efforts.plan, schema: ANSWER_SCHEMA }
    )
    if (reply) answers = reply.answers
    else noAnswer = 'the answer agent returned nothing'
  } catch (e) {
    noAnswer = `the answer agent did not finish: ${e}`
  }
  const settled = await parallel(open.map((c, i) => async () => {
    const a = answers.find(x => x.id === `C${i + 1}`)
    if (!a) {
      c.trail.push(noAnswer)
      return
    }
    if (!String(a[ANSWER_FIELD[a.action]] || '').trim()) {
      c.trail.push(`the answer lacks the field its action needs: ${JSON.stringify(a)}`)
      return
    }
    if (a.action === 'withdrawn') {
      c.status = 'withdrawn'
      return { claim: c.claim, outcome: 'withdrawn', reason: a.reason }
    }
    if (a.action === 'settled-by-test') {
      c.status = 'settled-by-test'
      return { claim: c.claim, test: a.test }
    }
    const checked = String(a.claim || '').trim() || c.claim
    const reworded = checked !== c.claim
    const v = await proven(checked, c.whyLoadBearing, 'Plan review',
      `The answer round added this evidence for a plan claim no refuter could settle:\n${a.evidence}\n` +
      `${reworded ? `The plan rests on the original wording: ${c.claim}\nRefute this rewording if it claims less.\n` : ''}` +
      `\n${planText.slice(0, 4000)}`, { memo: false })
    c.status = verdictWord(v)
    c.trail.push(`answer: ${a.evidence}`, `re-check ${c.status}: ${checked}`, ...voteLines(v).map(l => `  ${l}`))
    if (v.proven) {
      return { claim: checked, ...(reworded && { replaces: c.claim }), outcome: 'confirmed after the answer round', evidence: a.evidence }
    }
  }))
  for (const p of settled.filter(Boolean)) {
    if (p.test) {
      p.id = `T${planClaims.filter(q => q.test).length + 1}`
      p.outcome = `to be settled by test ${p.id}`
    }
    planClaims.push(p)
  }
  for (const c of unsettled) {
    const answered = open.find(d => claimKey(d) === claimKey(c))
    Object.assign(c, { status: answered.status, trail: answered.trail })
  }
}

// The verified premise, rendered for the next phase. Only `held` claims appear:
// a phase downstream of a premise gate reads THIS, not the raw artifact, so an
// assertion that failed refutation cannot be silently inherited by being left
// lying in the text it was extracted from.
const premiseBlock = (held) => held.length
  ? `VERIFIED PREMISE — these claims survived adversarial refutation and are the ONLY ones you may treat as\n` +
    `established. Anything else in the artifacts below is unverified: if you need it, prove it yourself with the\n` +
    `"fact-check" skill before you lean on it.\n` +
    held.map(c => `- ${c.claim}\n  evidence: ${c.why || 'see votes'}`).join('\n')
  : `VERIFIED PREMISE: none. No load-bearing claim survived refutation, so you may treat NOTHING in the artifacts\n` +
    `below as established fact. Prove what you need with the "fact-check" skill before leaning on it.`

// A premise gate: adjudicate, log, and hand back the held set.
async function premiseGate(artifactName, artifactText, phaseName, unchecked = record.unchecked, artifactPath = null) {
  const { held, rejected, extracted, unexamined, notRun, unquoted } = await adjudicateClaims(artifactName, artifactText, phaseName, artifactPath)
  if (notRun) unchecked.push(`${artifactName}: claim extraction did not run, so its premise was never checked`)
  if (unquoted) unchecked.push(`${artifactName}: ${unquoted} claim(s) had no quote and were not adjudicated`)
  const unsettled = rejected.filter(c => c.unverified)
  const refutedClaims = rejected.filter(c => !c.unverified)
  note(phaseName, `${extracted} load-bearing claim(s): ${held.length} held, ${refutedClaims.length} refuted, ${unsettled.length} unsettled` +
    (unexamined ? `, ${unexamined} unexamined (over maxClaimsPerGate)` : ''))
  if (refutedClaims.length) {
    say(`${refutedClaims.length} claim(s) in the ${artifactName} did not survive refutation and are NOT part of the premise:\n` +
      refutedClaims.map(c => `  ✗ ${c.claim} — ${c.why}`).join('\n'))
  }
  if (unsettled.length) {
    say(`${unsettled.length} claim(s) in the ${artifactName} no refuter could settle; they are NOT part of the premise:\n` +
      unsettled.map(c => `  ? ${c.claim} — ${c.why}`).join('\n'))
  }
  return { held, rejected }
}

// `unchecked` holds gates that never ran. It blocks mergeReady but does not stop the run before code:
// a transient agent death is not a design that failed its review.
const record = { phases: [], blockers: [], deferred: [], unchecked: [] }
const note = (phase, detail) => { record.phases.push({ phase, detail }); say(`${phase}: ${detail}`) }

// ---------------------------------------------------------------------------
// The retrospective, hoisted so it can close EVERY path that produced work —
// including a run that stopped at the design gate. A run that went sideways is
// the one with the most to teach, so it must not be the path that skips the
// reflection. (A red baseline is the one exception: it aborts before there is
// anything to reflect on.)
// ---------------------------------------------------------------------------
// The conductor's context re-reads every later turn, so the full record (spec, plan, reviews, every slice) goes to
// the state folder and only a short result comes back. A script has no file access, so one agent copies it.
const recordPath = `${stateRoot}/record.json`
async function finish(run) {
  const full = { ...run, ...(tiers.refuters && { refutations }), workspace: { path: workspace.path, branch: workspace.branch, head: runHead } }
  if (tiers.refuters) {
    const spotChecks = refutations.filter(r => r.spotCheck)
    const overturned = spotChecks.filter(r => !['confirmed', NO_VERDICT].includes(r.votes[r.votes.length - 1].status))
    say(`Refuters: ${refuters.map(({ model }, i) => `${model} ${refutations.filter(r => r.votes[i]).length} claim(s)`).join(', ')}; ` +
      `${refutations.filter(r => r.votes[1] && !r.spotCheck).length} escalated; ${spotChecks.length} spot-checked, ${overturned.length} overturned`)
  }
  const saved = await agent(
    `Write the JSON below, byte for byte and with no edits, to ${recordPath}. Create the folder if it is missing. ` +
    `Report written: true only once the file exists. ${OUTWARD_RULE}\n\n<record>\n${JSON.stringify(full, null, 2)}\n</record>`,
    { label: 'record', phase: 'Retrospective', model: tiers.record, effort: efforts.record, schema: {
      type: 'object', required: ['written'], properties: { written: { type: 'boolean' } },
    } }
  )
  const counts = {}
  for (const r of full.slices || []) for (const f of r.verifiedFindings || []) counts[f.severity] = (counts[f.severity] || 0) + 1
  return {
    goal: full.goal,
    mergeReady: full.mergeReady,
    mergeBlockedBy: full.mergeBlockedBy,
    ...(full.stoppedAt && { stoppedAt: full.stoppedAt }),
    worktree: workspace.path,
    branch: workspace.branch,
    slices: (full.slices || []).map(r => ({ id: r.id, green: r.green, skipped: r.skipped })),
    findingsBySeverity: counts,
    recordPath: saved && saved.written ? recordPath : null,
    ...(!(saved && saved.written) && { recordNote: 'the record agent did not write the file; the full record was not kept' }),
  }
}

async function runRetro(sliceCount) {
  phase('Retrospective')
  return agent(
    `Close this run with a retrospective. Read the chronicles the agents left in ${chronicleDir}/ — they are the field ` +
    `notes of what actually happened, written as it happened.\n\n` +
    `WHAT HAPPENED:\n${record.phases.map(p => `- ${p.phase}: ${p.detail}`).join('\n')}\n\n` +
    `${record.blockers.length ? `BLOCKERS:\n${record.blockers.map(b => `- ${b.what}: ${JSON.stringify(b.detail).slice(0, b.claim ? undefined : 300)}`).join('\n')}\n\n` : ''}` +
    `${record.unchecked.length ? `GATES THAT DID NOT RUN:\n${record.unchecked.map(u => `- ${u}`).join('\n')}\n\n` : ''}` +
    `${record.deferred.length ? `DEFERRED:\n${record.deferred.map(d => `- ${d.what}: ${JSON.stringify(d.detail).slice(0, 300)}`).join('\n')}\n\n` : ''}` +
    `Turn the lens on the run itself: what slowed it down, what was ambiguous, what broke, what you would want to ` +
    `already know next time. Split every finding by what can be acted on NOW:\n` +
    `- evolved-now — anything improvable this session: sharpen a skill ("evolve-skill"), write a missing one ` +
    `("write-a-skill"), fix the docs/ADR/lessons file. DO it, do not just note it — on this run's branch, in this ` +
    `repo. A lesson for another repository (a skill, a shared template) is filed-for-human instead, never pushed.\n` +
    `- filed-for-human — needs a human decision or a future session. File it to ${backlogPath}, and carry it into the PR description or the tracker too: state is not a record, so the backlog alone does not keep it.\n` +
    `- flagged-blocker — blocking, neither evolvable nor plannable. Surface it plainly.\n\n` +
    `${record.blockers.length ? `This run hit real failures. Use the "postmortem" skill's discipline on them: symptom → root-cause chain → fix → forward-looking rule, and check whether a regression test is missing.\n\n` : ''}` +
    `${libraryIndex ? `Curate the durable lessons into the Library at ${libraryIndex} (one fact per file + index): conventions, gotchas, token calibrations, settled decisions, tooling. Noise dies with the chronicle.\n\n` : ''}` +
    `Token spend this run: ~${Math.round(budget.spent() / 1000)}k output tokens across ${sliceCount} slice(s) — ` +
    `record it as a calibration lesson so the next run's reserve is a number, not a guess.\n\n` +
    `The output is an artifact: a short WRITTEN reflection, not a feeling that it went fine. Return it as this task's result; the dispatcher posts it on the PR, so do not commit it as a file. Commit only the evolved-now work above, on this run's branch.\n\n` +
    OUTWARD_RULE,
    { label: 'retro', phase: 'Retrospective', model: tiers.retro, effort: efforts.retro, schema: RETRO_SCHEMA }
  )
}

// ---------------------------------------------------------------------------
// PHASE 1 — Guardrails & baseline. The lifecycle starts by learning the repo's
// own hard-won rules, not the spec. A red baseline ABORTS: you do not build on
// a broken baseline, and here that is a throw rather than a temptation.
// ---------------------------------------------------------------------------
phase('Baseline')
const baseline = await agent(
  `Establish the guardrail baseline for this repo BEFORE any change is made.\n\n` +
  `Work to do later (context only — do NOT start it): ${cfg.goal}\n\n` +
  `1. Read the repo's own hard-won rules and catalogue the pitfalls they warn about: LESSONS-LEARNED*, docs/adr/, ` +
  `README, CONTRIBUTING, CLAUDE.md. These become checks to actively guard against.\n` +
  `2. Identify the guardrails this change needs — linter, formatter, unit tests, integration tests, and a CI that runs them.\n` +
  `3. RUN them, right now, unchanged. Report each command with its ACTUAL output tail and whether it passed.\n` +
  `4. Report any guardrail that is simply missing.\n\n` +
  `Do not fix anything. Do not write code. This phase only observes and reports.\n\n${OUTWARD_RULE}\n${LIBRARY_RULE}\n${CHRONICLE_RULE(chronicle('baseline'))}`,
  { label: 'baseline', phase: 'Baseline', model: tiers.baseline, effort: efforts.baseline, schema: BASELINE_SCHEMA }
)
if (!baseline) throw new Error('sdlc-workhorse: baseline agent returned nothing — cannot proceed without a known starting state.')
if (!baseline.green) {
  const failed = baseline.checks.filter(c => !c.passed).map(c => `${c.command}\n${c.output}`).join('\n---\n')
  throw new Error(
    `sdlc-workhorse: BASELINE IS RED — refusing to build on a broken baseline.\n\n${failed}\n\n` +
    `Fix the baseline (or run with the failing checks excluded, deliberately) and re-dispatch.`
  )
}
note('Baseline', `green across ${baseline.checks.length} check(s); ${baseline.pitfalls.length} repo pitfall(s) catalogued`)
if (baseline.missingGuardrails.length) {
  record.deferred.push({ what: 'missing guardrails', detail: baseline.missingGuardrails })
  say(`Missing guardrails filed to ${backlogPath} (repeat them in the PR): ${baseline.missingGuardrails.join('; ')}`)
}

const pitfallRule = baseline.pitfalls.length
  ? `This repo's own hard-won rules — violating one is a defect, not a style opinion:\n${baseline.pitfalls.map(p => `- ${p}`).join('\n')}`
  : ''

// ---------------------------------------------------------------------------
// PHASE 2 — Specify.
// ---------------------------------------------------------------------------
phase('Spec')
const spec = await agent(
  `Write the spec for this work. No code, no design — what and why only.\n\nGOAL: ${cfg.goal}\n\n${pitfallRule}\n\n` +
  `Problem, goal, scope, NON-GOALS, and observable success criteria. Save it in the repo and report the path.\n` +
  `Follow the format of the "to-prd" skill (problem, goal, scope, non-goals, success criteria), but save the spec in the repo instead of publishing it to the issue tracker.\n\n${FACT_CHECK_RULE}\n\n${BACKLOG_RULE}\n${CHRONICLE_RULE(chronicle('spec'))}`,
  { label: 'spec', phase: 'Spec', model: tiers.spec, effort: efforts.spec, schema: SPEC_SCHEMA }
)
if (!spec) throw new Error('sdlc-workhorse: spec agent returned nothing.')
note('Spec', `${spec.scope.length} in scope, ${spec.nonGoals.length} non-goals, ${spec.successCriteria.length} success criteria`)

const specText = JSON.stringify(spec, null, 2)

// The spec is a premise gate: everything downstream treats it as the statement
// of what correct means, so its load-bearing claims are refuted BEFORE the
// grill sharpens it. Non-blocking by design — a refuted claim here is exactly
// what the grill exists to resolve, and stopping the run would deny it the
// chance. What it must not do is pass silently into the grill as established.
const specPremise = await premiseGate('spec', specText, 'Spec')

// ---------------------------------------------------------------------------
// PHASE 3 — Grill the requirements. A fresh agent attacks the spec. It is
// handed the spec as TEXT and nothing else — it cannot inherit the author's
// rationale, because it never had it. Bounded: an unresolved hole after
// maxGrillRounds is deferred, not looped on forever.
// ---------------------------------------------------------------------------
phase('Grill')
let grill = null
let sharpSpec = specText
for (let round = 1; round <= maxGrillRounds; round++) {
  const g = await agent(
    `Grill this spec. You did NOT write it and you owe it nothing.\n\n${premiseBlock(specPremise.held)}\n\n` +
    `<spec>\n${sharpSpec}\n</spec>\n\n${pitfallRule}\n\n` +
    `Attack every load-bearing ambiguity: what does this NOT say that someone must know to build it? Where could two ` +
    `readers implement opposite things and both claim to have followed it? What is asserted about the domain that ` +
    `nobody verified? Resolve each hole you can from the repo and the domain; write acceptance criteria.\n\n` +
    `Use the "grill-with-docs" skill if available (fallback "grill-me"), and record crystallised decisions as ADRs / ` +
    `CONTEXT.md updates.\n\n${FACT_CHECK_RULE}\n\n${NO_HUMAN_RULE}\n\nRound ${round} of ${maxGrillRounds}.\n\n` +
    `${BACKLOG_RULE}\n${CHRONICLE_RULE(chronicle('grill'))}`,
    { label: `grill:r${round}`, phase: 'Grill', model: tiers.grill, effort: efforts.grill, schema: GRILL_SCHEMA }
  )
  if (!g) break
  grill = g
  const unresolved = grill.holes.filter(h => h.severity === 'load-bearing' && h.resolution === 'unresolved')
  note('Grill', `round ${round}: ${grill.holes.length} hole(s), ${unresolved.length} load-bearing unresolved`)
  if (grill.verdict === 'sharp' && !unresolved.length) break
  sharpSpec = sharpSpec + `\n\nGRILL ROUND ${round} RESOLUTIONS:\n` + JSON.stringify(grill.holes, null, 2)
  if (round === maxGrillRounds && unresolved.length) {
    record.deferred.push({ what: 'unresolved load-bearing questions after grilling', detail: unresolved.map(h => h.question) })
    say(`${unresolved.length} load-bearing question(s) survived ${maxGrillRounds} rounds — deferred to ${backlogPath} with the chosen defaults.`)
  }
}
const acceptance = (grill && grill.acceptanceCriteria) || spec.successCriteria

// The grill's output IS the premise the rest of the run builds on — the
// acceptance criteria become the RED tests, and the sharpened spec is what the
// reviewer judges the diff against. So it is adjudicated before the plan sees
// it, and only the surviving claims are carried forward. A criterion that
// cannot be grounded is worse than a missing one: it becomes a test asserting
// something nobody established, and a green suite then certifies it.
const grillPremise = await premiseGate(
  'sharpened spec', sharpSpec + '\n\nACCEPTANCE CRITERIA:\n' + acceptance.map(a => `- ${a}`).join('\n'), 'Grill')
const heldPremise = [...specPremise.held, ...grillPremise.held]

// ---------------------------------------------------------------------------
// PHASES 4–5 — Plan, then have a fresh agent grill it. The cheapest place to
// kill a design mistake is before the first line of code. The reviewer is a
// separate agent() call: it structurally cannot inherit the planner's blind
// spots, because it never saw the planner's reasoning — only the artifact.
// The plan's load-bearing claims are refuted-tested; a refuted claim sends the
// plan back regardless of what the reviewer thought of it. A claim no refuter can settle is split into
// atoms, gets one answer round, and otherwise lands in the blockers with its evidence or becomes a test.
// ---------------------------------------------------------------------------
let plan = null
let planReview = null
let planFeedback = ''
const decompositions = new Map()
const planClaims = []
const claimKey = c => String(c.claim).trim()
const firmness = c => c.proven ? 2 : c.unverified ? 1 : 0
// An atom's refutation is a counterexample the whole-claim refuter never answered, so it outlives a fresh
// refuter that confirms; any other cached verdict only fills in where the fresh check settled nothing.
const adoptDecomposition = (c, d) => { if (d.status === 'refuted' || c.unverified) Object.assign(c, { status: d.status, trail: [...d.trail] }) }
let planUnchecked = []          // only the last round's plan is built on, so only its gaps count
for (let round = 1; round <= maxPlanRounds; round++) {
  planUnchecked = []
  phase('Plan')
  plan = await agent(
    `Design the implementation. Still NO code.\n\n${premiseBlock(heldPremise)}\n\n<spec>\n${sharpSpec}\n</spec>\n\n` +
    `ACCEPTANCE CRITERIA:\n${acceptance.map(a => `- ${a}`).join('\n')}\n\n${pitfallRule}\n` +
    `${planFeedback ? `\nA previous design round was REJECTED. You must address every point:\n${planFeedback}\n` : ''}\n` +
    `Approach; key components and interfaces; data and control flow; failure modes; alternatives considered and WHY ` +
    `rejected; the test strategy. Save the plan in the repo and report the path.\n\n${INVERT_RULE}\n\n${FACT_CHECK_RULE}\n\n` +
    `${BACKLOG_RULE}\n${CHRONICLE_RULE(chronicle('plan'))}`,
    { label: `plan:r${round}`, phase: 'Plan', model: tiers.plan, effort: efforts.plan, schema: PLAN_SCHEMA }
  )
  if (!plan) throw new Error('sdlc-workhorse: plan agent returned nothing.')

  phase('Plan review')
  const planText = JSON.stringify(plan, null, 2)
  const [review, refuted] = await parallel([
    () => agent(
      `Grill this implementation plan. You did NOT write it. The planner cannot grade their own homework and you are ` +
      `not here to be agreeable.\n\n<spec>\n${sharpSpec}\n</spec>\n\n<plan>\n${planText}\n</plan>\n\n${pitfallRule}\n\n` +
      `Hunt specifically for: hidden coupling; failure modes it does not handle; a wrong abstraction; a materially ` +
      `cheaper path to the same outcome; and the big one — does it actually satisfy the spec, or a nearby easier ` +
      `problem? Mark a finding mustFix only if shipping this plan unchanged would be a defect.\n\n${INVERT_RULE} A failure ` +
      `this plan does not already block is a finding (category "unhandled-failure").\n\n` +
      `Use the "grill-with-docs" skill if available.\n\n${NO_HUMAN_RULE}\n\n${OUTWARD_RULE}\n${CHRONICLE_RULE(chronicle('plan-review'))}`,
      { label: `plan-review:r${round}`, phase: 'Plan review', model: tiers.planReview, effort: efforts.planReview, schema: PLAN_REVIEW_SCHEMA }
    ),
    () => premiseGate('plan', planText, 'Plan review', planUnchecked, plan.planPath || null),
  ])
  planReview = review
  if (!refuted) planUnchecked.push(`plan round ${round}: claim adjudication did not run`)
  // One verdict per claim text, the worst of its copies, so no copy takes a route another copy's verdict forbids.
  const byText = new Map()
  for (const c of refuted ? [...refuted.held, ...refuted.rejected] : []) {
    if (!byText.has(claimKey(c)) || firmness(c) < firmness(byText.get(claimKey(c)))) byText.set(claimKey(c), c)
  }
  const claims = [...byText.values()]
  for (const c of claims) if (decompositions.has(claimKey(c))) adoptDecomposition(c, await decompositions.get(claimKey(c)))
  let bad = claims.filter(c => c.status ? c.status !== 'confirmed' : !c.proven)
  const mustFix = (review && review.findings.filter(f => f.mustFix)) || []
  const fixes = mustFix.length || (review && review.verdict === 'approved') ? mustFix : ((review && review.findings) || [])
  const unsettledCount = bad.filter(c => statusOf(c) === 'unsettled').length
  note('Plan review', `round ${round}: verdict=${review ? review.verdict : 'none'}, ${mustFix.length} must-fix, ` +
    `${bad.length - unsettledCount} refuted and ${unsettledCount} unsettled claim(s)`)

  const approvedClean = review && review.verdict === 'approved' && !mustFix.length
  const refutedFirst = bad.filter(c => !c.status && !c.unverified)
  const fallback = bad.filter(c => c.status || c.unverified)
  // While a claim refuted at its first check sends the plan back, the fallbacks wait: the next design may
  // drop the claims they would settle.
  const fallbackDue = approvedClean && fallback.length && (round === maxPlanRounds || !refutedFirst.length)
  if (fallbackDue) {
    await parallel(fallback.filter(c => !c.status).map(c => async () => {
      if (!decompositions.has(claimKey(c))) decompositions.set(claimKey(c), decompose(c, planText)
        .catch(e => ({ status: 'unsettled', trail: [`the decomposition did not finish: ${e}`] })))
      adoptDecomposition(c, await decompositions.get(claimKey(c)))
    }))
  }
  const confirmedByAtoms = claims.filter(c => c.status === 'confirmed')
  if (fallbackDue) {
    if (round < maxPlanRounds && fallback.some(c => c.status === 'refuted')) {
      bad = bad.filter(c => c.status !== 'confirmed')
    } else {
      await answerRound(fallback.filter(c => c.status === 'unsettled'), planText)
      const open = fallback.filter(c => !['confirmed', 'withdrawn', 'settled-by-test'].includes(c.status))
      record.blockers.push(...open.map(claimBlocker))
      const counted = status => fallback.filter(c => c.status === status).length
      say(`Plan claims after the fallbacks: ${counted('confirmed')} confirmed, ${counted('withdrawn')} withdrawn, ` +
        `${counted('settled-by-test')} marked for a test, ${open.length} left open` +
        `${open.length ? ', so the run stops at the plan review' : ''}.`)
      bad = refutedFirst
    }
  }
  if (approvedClean && (!bad.length || round === maxPlanRounds)) {
    planClaims.push(...confirmedByAtoms.map(c =>
      ({ claim: c.claim, outcome: 'confirmed by its atoms', evidence: c.trail.map(l => l.trim()).join('; ') })))
    const at = p => claims.findIndex(c => claimKey(c) === claimKey({ claim: p.replaces || p.claim }))
    planClaims.sort((p, q) => at(p) - at(q))
  }
  if (approvedClean && !bad.length) break
  if (approvedClean && round === maxPlanRounds) {
    record.deferred.push({ what: 'plan approved on the last round with claims refuted', detail: bad.map(claimEvidence) })
    say(`Plan approved with 0 must-fix on the last round; ${bad.length} refuted claim(s) are recorded, not a veto.`)
    break
  }

  planFeedback =
    (fixes.length ? `${mustFix.length ? 'Must-fix findings' : 'Findings'}:\n${fixes.map(f => `- [${f.category}] ${f.concern}`).join('\n')}\n` : '') +
    (bad.length ? `\nClaims extracted from your saved plan that could NOT be proven. If the saved plan does not make a claim, keep that part as it is and say so in your chronicle; otherwise fix the plan:\n${bad.map(claimEvidence).join('\n\n')}\n` : '')
  if (!planFeedback) planFeedback = `The review returned "${review ? review.verdict : 'nothing'}" without naming a fix. Re-check the design against the spec.\n`

  if (review && review.verdict === 'reopens-requirements') {
    record.blockers.push(...bad.map(claimBlocker), { what: 'plan review reopened a requirement', detail: planFeedback })
    say('Plan review reopened a requirement — that is the process working. Deferring rather than looping the whole lifecycle.')
    break
  }
  if (round === maxPlanRounds) {
    record.blockers.push(...bad.map(claimBlocker), { what: `plan unapproved after ${maxPlanRounds} design rounds`, detail: planFeedback })
    say(`Plan still unapproved after ${maxPlanRounds} rounds — proceeding would be building on a design nobody signed off.`)
  }
}
record.unchecked.push(...planUnchecked)

if (record.blockers.length) {
  say('Stopping before any code: the design did not clear its gate. No code before the plan is reviewed.')
  // Still close properly — a design that failed its gate twice is exactly the
  // kind of run whose lessons are worth keeping.
  const retro = await runRetro(0)
  return finish({
    goal: cfg.goal,
    stoppedAt: 'Plan review',
    baseline,
    spec,
    plan,
    planReview,
    retro,
    blockers: record.blockers,
    deferred: record.deferred,
    planClaims,
    mergeReady: false,
    mergeBlockedBy: [...record.blockers.map(b => b.what), ...record.unchecked],
    reproduction: { goal: cfg.goal, tiers, backlogPath, chronicleDir, tokensSpent: budget.spent() },
  })
}

// The plan JSON the builders read still states these claims as written, so the outcome has to travel beside it.
const planClaimsNote = planClaims.length
  ? `PLAN CLAIMS SETTLED AFTER THE PLAN REVIEW — build on a confirmed claim; do NOT build on a withdrawn one; a claim ` +
    `to be settled by a test holds only once that test is green:\n` +
    `${planClaims.map(p => `- ${p.outcome}: ${p.claim}${p.replaces ? ` (replaces the plan's claim: ${p.replaces})` : ''} — ` +
      `${p.reason || p.evidence || p.test}`).join('\n')}\n\n`
  : ''
const plannedTests = planClaims.filter(p => p.test)

// ---------------------------------------------------------------------------
// PHASE 6 — Slice into tracer bullets.
// ---------------------------------------------------------------------------
phase('Slice')
const sliced = await agent(
  `Break this approved plan into independently shippable vertical slices — tracer bullets, each one end-to-end and ` +
  `each with a single observable acceptance criterion that ONE test can encode.\n\n` +
  `<plan>\n${JSON.stringify(plan, null, 2)}\n</plan>\n\n${planClaimsNote}ACCEPTANCE CRITERIA:\n${acceptance.map(a => `- ${a}`).join('\n')}\n\n` +
  `Assign each slice the LOWEST effort that can actually do it: low for mechanical, medium default, high only for ` +
  `genuine design risk. Record the slices in ${backlogPath} as the live source of truth.\n\n` +
  `${plannedTests.length ? `Give each planned test (${plannedTests.map(p => p.id).join(', ')}) to the slice that writes it, ` +
    `as its claimTest, and make that slice depend on no other.\n\n` : ''}${OUTWARD_RULE}\n${CHRONICLE_RULE(chronicle('slice'))}`,
  { label: 'slice', phase: 'Slice', model: tiers.slice, effort: efforts.slice, schema: SLICES_SCHEMA }
)
if (!sliced || !sliced.slices.length) throw new Error('sdlc-workhorse: slicing produced no slices.')

const testOf = s => plannedTests.find(p => p.id === s.claimTest)
// Built first, with every slice they depend on. The cap keeps the first maxSlices slices in build order, so a claim
// that does not fit, with its dependencies, in what is left is dropped; the merge then stays blocked.
const claimFirst = [...sliced.slices.filter(testOf), ...sliced.slices.filter(s => !testOf(s))]
// A slice builds after every slice it dependsOn. The sort is stable, so slices with no dependency between
// them keep the order above. A duplicate id, an unknown id or a cycle stops the run before anything is built, because a
// build in the wrong order would test code that is not there yet.
const orderByDependsOn = (list) => {
  const ids = new Set(list.map(s => s.id))
  const repeated = [...new Set(list.map(s => s.id).filter((id, i, all) => all.indexOf(id) !== i))]
  if (repeated.length) throw new Error(`sdlc-workhorse: duplicate slice id(s): ${repeated.map(id => JSON.stringify(id)).join(', ')}.`)
  for (const s of list) {
    const unknown = (s.dependsOn || []).filter(d => !ids.has(d))
    if (unknown.length) throw new Error(`sdlc-workhorse: slice ${s.id} dependsOn unknown slice id(s): ${unknown.map(id => JSON.stringify(id)).join(', ')}.`)
  }
  const needed = new Set()
  const need = s => {
    if (needed.has(s.id)) return
    needed.add(s.id)
    for (const d of s.dependsOn || []) need(list.find(x => x.id === d))
  }
  list.filter(testOf).forEach(need)
  const ranked = [...list.filter(s => needed.has(s.id)), ...list.filter(s => !needed.has(s.id))]
  const ordered = []
  const placed = new Set()
  while (ordered.length < ranked.length) {
    const next = ranked.find(s => !placed.has(s.id) && (s.dependsOn || []).every(d => placed.has(d)))
    if (!next) {
      const stuck = ranked.filter(s => !placed.has(s.id)).map(s => s.id)
      throw new Error(`sdlc-workhorse: slices form a dependsOn cycle among ${stuck.map(id => JSON.stringify(id)).join(', ')}.`)
    }
    ordered.push(next)
    placed.add(next.id)
  }
  return ordered
}
let slices = orderByDependsOn(claimFirst)
if (slices.length > maxSlices) {
  say(`${slices.length} slices produced, capping at ${maxSlices}. NOT worked this run: ${slices.slice(maxSlices).map(s => s.id).join(', ')} — left in ${backlogPath}.`)
  record.blockers.push({ what: `${slices.length - maxSlices} slice(s) left past the maxSlices cap`, detail: slices.slice(maxSlices).map(s => s.id) })
  slices = slices.slice(0, maxSlices)
}
for (const p of plannedTests) {
  if (!slices.some(s => testOf(s) === p)) record.unchecked.push(`plan claim to be settled by test ${p.test}, which no slice carries: ${p.claim}`)
}
note('Slice', `${slices.length} tracer bullet(s): ${slices.map(s => `${s.id}[${s.effort}]`).join(', ')}`)

// ---------------------------------------------------------------------------
// PHASES 7–9 — Build and review. Slices build one after another in the one working tree.
//
// RED is verified by a DIFFERENT agent than the one that wrote the test. That
// is the gate prose cannot hold: "write a failing test first" is trivially
// satisfiable by a test that fails on a typo, and the author is the last one
// who will notice. Here the red output is re-read by a fresh cheap agent that
// only answers "did this fail for the reason claimed?".
//
// Slices build one after another in the one working tree.
// ---------------------------------------------------------------------------
phase('Build')

// After each build step a read-only agent checks where the commits went. The run branch moved on from where the
// step started, and none of the step's commits is reachable from the main checkout's HEAD or the local default
// branch. It also lists the entries added to the main checkout's HEAD reflog since the last check, and the step
// fails on any whose subject starts with "commit" (commit:, commit (amend):, commit (merge):, commit (initial):):
// a commit made in the main checkout. Pull, rebase, checkout, reset and merge entries are not strays, so another
// session syncing the main checkout with origin or switching its branch cannot trip this. A stray commit made with
// no commit entry (cherry-pick, revert, branch -f) is not caught here; the first check still catches a slice
// commit that reaches the local default branch.
// In place there is no separate main checkout, and only the default-branch check applies. A step whose commits
// landed anywhere else fails its slice, loudly, instead of leaving the slices spread over several branches.
// After GREEN the guard also reports the changes since the RED commit and a rerun of the RED test, and the script
// fails the step when GREEN changed that test, deleted a test file or left the test failing: the builder's pass is
// only its own claim. A RED test that is a TLA+ model (.tla or .cfg) is the exception that sdlc-old-fashioned-v2
// rule 4 sets: GREEN rewrites its actions, so only an invariant or property definition, or a config line naming one,
// must stay unchanged. A definition runs on to the next one, so the guard reports each changed model file whole and
// the script compares each named definition's lines from RED to now.
const LANDED_SCHEMA = {
  type: 'object',
  required: ['ok', 'runHead', 'problems'],
  properties: {
    ok: { type: 'boolean' },
    runHead: { type: 'string', description: 'git rev-parse HEAD in the run worktree, now.' },
    problems: { type: 'array', items: { type: 'string' }, description: 'Each failed check, with the command and its actual output.' },
    reflogCount: { type: 'integer', description: 'Number of lines the check 4 command prints now; 0 in place.' },
    reflog: { type: 'array', items: { type: 'string' }, description: 'The first (reflogCount minus the earlier length) lines of check 4, newest first, exactly as printed.' },
    changes: { type: 'array', items: { type: 'string' }, description: 'When asked: every line the git diff --name-status command prints, exactly as printed.' },
    testExitCode: { type: 'integer', description: 'When asked: the exit code of the rerun test command.' },
    testOutput: { type: 'string', description: 'When asked: the last lines of the rerun test command output.' },
    modelDiff: { type: 'array', items: { type: 'string' }, description: 'When asked: every line the git diff -U99999 command prints, exactly as printed.' },
    modelChecks: { type: 'array', items: { type: 'string' }, description: 'When asked: every line the git grep command prints, exactly as printed.' },
  },
}
const TEST_FILE = /(^|[\/._-])(tests?|specs?)([\/._-]|$)/i
const MODEL_FILE = /\.(tla|cfg)$/
const CHECK_LINE = /^\s*(INVARIANTS?|PROPERTY|PROPERTIES)(\s|$)/
const UNIT_START = /^(\w[^=]*==|-{4}|={4})/
const HUNK = /^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@/
const OUTSIDE = /^(\/|[A-Za-z]:\/|\.\.\/)/
const inRepo = p => {
  const root = workspace.path.replace(/\\/g, '/').replace(/\/$/, '') + '/'
  const path = String(p).replace(/\\/g, '/').split('::')[0]
  return (path.startsWith(root) ? path.slice(root.length) : path).replace(/^(\.\/)+/, '')
}
const hunks = diff => {
  const found = []
  let hunk = null
  for (const l of diff) {
    const head = HUNK.exec(l)
    if (head) found.push(hunk = { head, before: [], after: [] })
    else if (l.startsWith('diff --git ')) hunk = null
    else if (hunk && l[0] !== '\\') {
      const mark = '+- '.includes(l[0]) ? l[0] : ''
      if (mark !== '+') hunk.before.push(l.slice(mark.length))
      if (mark !== '-') hunk.after.push(l.slice(mark.length))
    }
  }
  return found
}
const wholeFile = ({ head, before, after }) =>
  head[1] <= 1 && head[3] <= 1 && before.length === Number(head[2] ?? 1) && after.length === Number(head[4] ?? 1)
const definition = (lines, name) => {
  const start = lines.findIndex(l => new RegExp(`^\\s*${name}\\b[^=]*==`).test(l))
  const end = lines.findIndex((l, i) => i > start && UNIT_START.test(l))
  return start < 0 ? null : lines.slice(start, end < 0 ? lines.length : end).join('\n').trimEnd()
}
async function landed(slice, step, red = null) {
  const next = inMain ? 4 : 5
  const testPath = red && inRepo(red.testPath)
  const model = red && MODEL_FILE.test(testPath)
  const check = await agent(
    `Slice "${slice.id}", step "${step}" just finished. Check where its commits went, with read-only git commands only:\n` +
    `1. \`git -C ${workspace.path} branch --show-current\` must print ${workspace.branch}.\n` +
    `2. \`git -C ${workspace.path} rev-parse HEAD\` must differ from ${runHead} (the branch head before this step), and ` +
    `\`git -C ${workspace.path} merge-base --is-ancestor ${runHead} HEAD\` must succeed.\n` +
    `3. The new commits are ${runHead}..<new head>, where <new head> is the sha from check 2. They must be on the run branch only. ` +
    (inMain
      ? `Run \`git -C ${workspace.path} rev-list ${runHead}..<new head> --not refs/heads/${workspace.defaultBranch}\`: it must print every one of them, so none is reachable from the local default branch. `
      : `Run \`git -C ${workspace.mainPath} rev-list ${runHead}..<new head> --not HEAD refs/heads/${workspace.defaultBranch}\`: it must print every one of them, so none is reachable from the main checkout's HEAD or the local default branch. `) +
    `Leave refs/heads/${workspace.defaultBranch} out when no such local branch exists. Do NOT compare ${inMain ? 'the default branch' : "the main checkout's HEAD or the default branch"} with a value read earlier: another session may have moved ${inMain ? 'it' : 'them'}, and that is not this run's doing.\n` +
    (inMain
      ? ''
      : `4. Run \`git -C ${workspace.mainPath} reflog --format='%H %gs' HEAD\`. It printed ${reflogBase} lines at the last check. Report the number of lines it prints now as reflogCount, and the first (reflogCount minus ${reflogBase}) lines as reflog, exactly as printed. ` +
        `Do not judge them: the script flags an entry only when its subject starts with commit; pull, rebase, checkout, reset and merge entries are not strays. Another session may have synced or switched the main checkout, and that is not this run's doing.\n`) +
    (red
      ? `${next}. Run \`git -c core.quotePath=false -C ${workspace.path} diff --name-status --no-renames ${runHead}\`. It compares the RED commit with the working tree, so it shows committed and uncommitted changes alike. Report every line it prints as changes, exactly as printed.\n` +
        `${next + 1}. From ${workspace.path}, rerun the slice's test with this command, the only one here that is not git: ${red.testCommand}\n` +
        `Report its exit code as testExitCode and the last lines of its output as testOutput.\n` +
        (model
          ? `${next + 2}. Run \`git -c core.quotePath=false -C ${workspace.path} diff -U99999 --no-renames ${runHead} -- '*.tla' '*.cfg'\` and report every line it prints as modelDiff, exactly as printed. ` +
            `Then run \`git -C ${workspace.path} grep -h -E 'INVARIANT|PROPERT' ${runHead} -- '*.cfg'\` and report every line it prints as modelChecks, exactly as printed; it prints nothing when no line matches.\n`
          : '') +
        `Do not judge checks ${next} to ${model ? next + 2 : next + 1}, and leave them out of ok and problems: the script judges them.\n`
      : '') +
    `\nReport ok true only when every check holds. List each failed check in problems, with its actual output. Report the worktree's HEAD from check 2 as runHead.\n\n` +
    READ_ONLY_RULE,
    { label: `guard:${slice.id}:${step}`, phase: 'Build', model: tiers.guard, effort: efforts.guard, schema: LANDED_SCHEMA }
  )
  if (!check) return { ok: false, why: 'the guard agent returned nothing' }
  const why = []
  if (!check.ok) why.push(check.problems.join('; ') || 'a landing check failed')
  if (!inMain) {
    const added = Array.isArray(check.reflog) ? check.reflog : null
    if (!added || !Number.isInteger(check.reflogCount) || check.reflogCount < reflogBase || added.length !== check.reflogCount - reflogBase) {
      why.push('the guard did not report a consistent HEAD reflog for the main checkout')
    } else {
      reflogBase = check.reflogCount
      const strays = added.filter(e => /^\S+ commit\b/.test(e))
      if (strays.length) why.push(`commits made in the main checkout ${workspace.mainPath} during the step: ${strays.join('; ')}`)
    }
  }
  if (why.length) return { ok: false, why: `commits did not land only on ${workspace.branch} in ${workspace.path} — ${why.join('; ')}` }
  runHead = check.runHead
  if (!red) return { ok: true }
  if (!Array.isArray(check.changes) || !Number.isInteger(check.testExitCode) || (model && !(Array.isArray(check.modelDiff) && Array.isArray(check.modelChecks)))) {
    return { ok: false, why: `the guard did not report the changes since the RED commit and the rerun of the RED test${model ? ', with the model lines' : ''}` }
  }
  if (OUTSIDE.test(testPath)) why.push(`the RED test ${red.testPath} is not a path inside the run worktree ${workspace.path}, so GREEN's changes to it cannot be checked`)
  const touched = check.changes.map(l => l.trim()).filter(l => {
    const file = l.slice(1).trim()
    return ((file === testPath || file.endsWith(`/${testPath}`)) && !(model && l[0] === 'M')) || (l[0] === 'D' && TEST_FILE.test(file))
  })
  if (touched.length) why.push(`GREEN changed the RED test ${red.testPath} or deleted a test file: ${touched.join('; ')}`)
  if (check.testExitCode !== 0) why.push(`the RED test failed on rerun, ${red.testCommand} exited ${check.testExitCode}: ${check.testOutput || ''}`)
  if (model) {
    const names = check.modelChecks.filter(l => CHECK_LINE.test(l)).flatMap(l => l.replace(CHECK_LINE, '').split(/\W+/)).filter(Boolean)
    if (!names.length) why.push(`found no INVARIANT or PROPERTY name in a .cfg at the RED commit, so the RED model ${red.testPath} has no check to keep`)
    const files = hunks(check.modelDiff)
    if (!files.every(wholeFile)) why.push(`the guard's model diff does not hold whole files, so the definitions in the RED model cannot be compared`)
    const changed = check.modelDiff.filter(l => l.startsWith('-') && !l.startsWith('--- ') && CHECK_LINE.test(l.slice(1)))
    for (const file of files) for (const name of names) {
      const was = definition(file.before, name)
      if (was !== null && was !== definition(file.after, name)) changed.push(was.split('\n')[0])
    }
    if (changed.length) why.push(`GREEN changed an invariant or property of the RED model, or the config line naming it: ${changed.join('; ')}`)
  }
  return why.length ? { ok: false, why: why.join('; ') } : { ok: true }
}
// Builders commit, so a plain git diff in the worktree is empty. Reviewers and refuters get the slice's exact range.
const rangeNote = (range) =>
  `THE SLICE'S COMMITS are ${range.base}..${range.head} in ${workspace.path}: read them with \`git -C ${workspace.path} diff ${range.base} ${range.head}\` ` +
  `(or \`git -C ${workspace.path} log -p ${range.base}..${range.head}\`). The builders committed their work, so a plain git diff or git status shows nothing: ` +
  `this range is the slice's diff.`
const failedStep = (step, g) => `${step}: ${g.why}`

const buildStages = [
  // Stage 1 — RED, then an independent check that it is a real red.
  async (slice) => {
    if (budget.total && budget.remaining() < reserve) {
      say(`slice ${slice.id}: not started — ${Math.round(budget.remaining() / 1000)}k left is under the ${Math.round(reserve / 1000)}k reserve.`)
      return { slice, skipped: 'budget' }
    }
    const planned = testOf(slice)
    const base = runHead
    const red = await agent(
      `Slice "${slice.id}" — ${slice.title}\nACCEPTANCE CRITERION: ${slice.acceptanceCriterion}\n\n` +
      `<plan>\n${JSON.stringify(plan, null, 2)}\n</plan>\n\n${planClaimsNote}${pitfallRule}\n\n` +
      `${planned ? `Your test is ${planned.test}. It must fail before the change exists. Its pass settles the plan claim: ${planned.claim}\n\n` : ''}` +
      `Write EXACTLY ONE failing test that encodes the acceptance criterion. Write NO implementation — not a stub, not ` +
      `a signature. Run the test. Paste its ACTUAL output. Then commit the test.\n\n` +
      `The test must fail because the BEHAVIOUR is absent, not because of an import error, a typo, or a missing ` +
      `fixture. A test that fails for the wrong reason proves nothing and will be rejected. In a compiled language, ` +
      `when the criterion needs a type or member that does not exist yet, the red is a compile error that names ` +
      `only that missing symbol, in your test file and nowhere else.\n\n` +
      `Use the "tdd" skill's RED discipline.\n\n${OUTWARD_RULE}\n${LIBRARY_RULE}\n${CHRONICLE_RULE(chronicle(`slice-${slice.id}`))}`,
      { label: `red:${slice.id}`, phase: 'Build', model: tiers.build, effort: slice.effort, schema: RED_SCHEMA }
    )
    if (!red) return { slice, skipped: 'red agent returned nothing' }

    const redCheck = await agent(
      `A test was just written for this acceptance criterion: ${slice.acceptanceCriterion}\n\n` +
      `Command: ${red.testCommand}\nOutput:\n${red.output}\n\n` +
      `Answer one question with evidence: did this fail because the ASSERTED BEHAVIOUR is missing, or did it fail for ` +
      `an unrelated reason (import error, syntax error, missing fixture, wrong path, test never ran)? ` +
      `An unrelated failure is a FALSE RED and must be refuted. In a compiled language a compile error that names ` +
      `only a symbol the criterion introduces, in the new test file only, is a real red; any other compile error is not.\n\n` +
      READ_ONLY_RULE,
      { label: `red-check:${slice.id}`, phase: 'Build', model: tiers.verify, effort: efforts.verify, schema: REFUTE_SCHEMA }
    )
    const realRed = red.failedForTheRightReason && redCheck && redCheck.status === 'confirmed'
    if (!realRed) {
      say(`slice ${slice.id}: FALSE RED rejected — ${redCheck ? redCheck.evidence : 'no independent check'}`)
      return { slice, skipped: 'false red', red }
    }
    const where = await landed(slice, 'red')
    if (!where.ok) {
      say(`slice ${slice.id}: ${failedStep('red', where)}`)
      return { slice, skipped: failedStep('red', where), red }
    }
    return { slice, red, base }
  },
  // Stage 2 — GREEN, then refactor with tests green.
  async (prev) => {
    if (prev.skipped) return prev
    const { slice, red } = prev
    const green = await agent(
      `Slice "${slice.id}" — make this failing test pass, then refactor.\n\n` +
      `Test: ${red.testPath}\nCommand: ${red.testCommand}\nIt currently fails:\n${red.output}\n\n` +
      `<plan>\n${JSON.stringify(plan, null, 2)}\n</plan>\n\n${planClaimsNote}${pitfallRule}\n\n` +
      `Write the MINIMAL code that makes it pass (GREEN), run it, then refactor with the test staying green. Do not ` +
      `touch the test to make it pass. Do not implement anything the criterion did not ask for — out-of-scope work is ` +
      `filed to ${backlogPath}, never absorbed. Commit the change once the test passes.\n\n` +
      `Truth before all: before any unverified fact enters the code — an API's behaviour, a version/compat claim, a ` +
      `copied constant — run the "fact-check" skill and prove it with a runnable experiment or authoritative sources. ` +
      `Unprovable means false. If the root cause turns out to be something other than you assumed, that discovery is a ` +
      `success: say so and act on it.\n\nUse the "tdd" skill's GREEN → REFACTOR discipline.\n\n${QUALITY_RULE}\n\n` +
      `${BACKLOG_RULE}\n${CHRONICLE_RULE(chronicle(`slice-${slice.id}`))}`,
      { label: `green:${slice.id}`, phase: 'Build', model: tiers.build, effort: slice.effort, schema: GREEN_SCHEMA }
    )
    if (green && green.passed) {
      const where = await landed(slice, 'green', red)
      if (!where.ok) {
        say(`slice ${slice.id}: ${failedStep('green', where)}`)
        return { ...prev, green, skipped: failedStep('green', where) }
      }
    }
    return { ...prev, green, range: green && green.passed ? { base: prev.base, head: runHead } : undefined }
  },
  // Stage 3 — fresh reviewer(s) grill the diff, then findings are refute-tested.
  async (prev) => {
    if (prev.skipped || !prev.green || !prev.green.passed) return prev
    const { slice } = prev
    if (sliceReview === 'off') return { ...prev, findings: [] }
    // One reviewer. `concern` non-null = one lens of a quorum; null = the single stance.
    const grill = (concern) => agent(
      `Grill the diff for slice "${slice.id}" (${slice.title}). You never saw the author's rationale and you are not ` +
      `here to be agreeable. ${rangeNote(prev.range)}\n\n` +
      (concern ? `YOUR LENS: ${concern}. Review ONLY through it — other reviewers cover the other concerns, and a ` +
                 `finding outside your lens is theirs to make, not yours to guess at.\n\n` : '') +
      `ACCEPTANCE CRITERION: ${slice.acceptanceCriterion}\n\n${pitfallRule}\n\n` +
      `Go hunk by hunk: what must be true for this to be correct? What input breaks it? What caller relied on the old ` +
      `behaviour? Every behaviour finding needs a CONCRETE failure scenario — inputs/state → wrong output/crash. A ` +
      `finding without one is speculation and does not count.\n\n` +
      (!concern || concern === QUALITY_LENS ? `${QUALITY_REVIEW_RULE}\n\n` : '') +
      (sliceReview === 'blockers-only' ? `Report only findings that block merge: blocker or major severity, or a less-is-more or ` +
        `no-comment breach. Leave out minor findings and nits.\n\n` : '') +
      `${MINOR_FILING_RULE}\n\n` +
      // code-review-grill has one ALWAYS-ASK human gate, Step 7 (posting). Its Step 0 stance is decided, not asked,
      // and the script sets it here. There is no human in this run, so the gate is pre-answered. An autonomous agent
      // left to hit it either stalls or improvises past the skill's own rules.
      `Use the "code-review-grill" skill. Its one human gate (Step 7) is already decided for you, and the script has ` +
      `set the Step 0 stance — do NOT ask, and do NOT skip the skill because you cannot ask:\n` +
      `- Step 0 (stance): you ARE the single adversarial reviewer for this task${concern ? ` on the "${concern}" concern` : ''}. ` +
      `Set by the script; do not decide it again. Do NOT try to convene a quorum or spawn reviewer subagents — you have no Agent/Task ` +
      `tool, and the quorum is already fanned out by the script that dispatched you. Grill the diff yourself.\n` +
      `- Step 7 (posting): do NOT post anything to any PR, and do not open one. Return your findings as this task's ` +
      `result instead — the human decides what gets posted, and this run has no authority to speak on a PR.\n` +
      `Everything else in the skill applies in full — especially Step 4: read this project's own documentation and ` +
      `distil its house rules first, because the same construct that is right in one architecture is a defect in another.\n\n` +
      `${NO_HUMAN_RULE}\n\n${READ_ONLY_RULE}\n\n${CHRONICLE_RULE(chronicle(`review-${slice.id}${concern ? `-${concern}` : ''}`))}`,
      { label: `review:${slice.id}${concern ? `:${concern}` : ''}`, phase: 'Review',
        model: tiers.review, effort: efforts.review, schema: REVIEW_SCHEMA }
    )
    // THE QUORUM IS THE SCRIPT'S TO CONVENE. A reviewer agent has no Agent/Task tool,
    // so telling one "you are a quorum reviewer" got a single agent role-playing several
    // — the concerns collapse into one pass and the independence that makes a quorum
    // worth its cost is silently gone. Fan out here instead: one agent per concern, each
    // blind to the others. Same fix as the nights-watch grill (PFalkowski/skills#46).
    const lenses = reviewStance === 'quorum' ? reviewConcerns : [null]
    const ran = await parallel(lenses.map(c => () => grill(c)))
    const missing = lenses.filter((c, i) => !ran[i]).map(c => c || 'single reviewer')
    if (missing.length) record.unchecked.push(`slice ${slice.id}: review did not run (${missing.join(', ')})`)
    const reviews = ran.flatMap((r, i) => ((r && r.findings) || []).map(f => lenses[i] ? { ...f, concern: lenses[i] } : f))
    // Lenses overlap, so the same defect can arrive more than once. Drop exact restatements
    // before paying to verify each; paraphrases survive to verification, which is the real
    // filter anyway — this only avoids obviously duplicated work.
    const seen = new Set()
    const findings = reviews.filter(f => sliceReview === 'full' || blocksMerge(f)).filter(f => {
      const k = `${f.file || ''}::${String(f.summary || '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim()}`
      return seen.has(k) ? false : (seen.add(k), true)
    })
    if (reviewStance === 'quorum') {
      say(`slice ${slice.id}: ${reviewConcerns.length} concern(s) reviewed, ` +
          `${reviews.length} raw finding(s) → ${findings.length} after dedupe`)
    }
    // Verify before reporting: a plausible-but-wrong finding costs a real fix cycle.
    const verified = await parallel(findings.map(f => () =>
      proven(f.summary, f.failureScenario, 'Review',
        `Slice: ${slice.title}\nCriterion: ${slice.acceptanceCriterion}\nRule: ${f.rule || 'behaviour'}\n${rangeNote(prev.range)}` +
        (isQualityFinding(f) ? `\n${QUALITY_REFUTE_RULE}` : ''),
        { memoKey: `${slice.id}::${f.file || ''}::${f.summary}` })
        .then(v => ({ ...f, confirmed: v.proven, unverified: v.unverified, evidence: v.why }))
    ))
    const real = verified.filter(f => f && f.confirmed)
    const unadjudicated = findings.filter((f, i) => blocksMerge(f) && (!verified[i] || verified[i].unverified))
    if (unadjudicated.length) {
      record.unchecked.push(`slice ${slice.id}: ${unadjudicated.length} finding(s) unadjudicated — the refuter could not settle it`)
    }
    say(`slice ${slice.id}: ${findings.length} finding(s), ${real.length} survived verification`)
    return { ...prev, findings: real }
  }
]

const results = []
for (const slice of slices) {
  let result = slice
  try {
    for (const stage of buildStages) result = await stage(result)
  } catch (e) {
    result = { slice, skipped: `threw: ${e.message}` }
  }
  results.push(result)
}
const done = results.filter(r => !r.skipped && r.green && r.green.passed)
const failed = results.filter(r => r.skipped || !r.green || !r.green.passed)
for (const f of failed) {
  record.blockers.push({ what: `slice ${f.slice.id} did not land`, detail: f.skipped || 'never went green' })
}
for (const r of results) {
  if (testOf(r.slice)) Object.assign(testOf(r.slice), { slice: r.slice.id, result: done.includes(r) ? 'green' : 'not green' })
}
note('Build', `${done.length}/${slices.length} slice(s) green`)

const verifiedFindings = done.flatMap(r => r.findings || [])
const blockerFindings = verifiedFindings.filter(f => f.severity === 'blocker' || f.severity === 'major')
if (blockerFindings.length) {
  say(`${blockerFindings.length} verified blocker/major finding(s) — these are real defects, not opinions.`)
}
// Decided here, not by the reviewer's severity label: one word ("nit") must not talk a breach past the gate.
const ruleFindings = verifiedFindings.filter(isQualityFinding)

// ---------------------------------------------------------------------------
// PHASE 10 — Document. Docs ship in the same PR as the code, not "later".
// It is a phase in the script, so it cannot be the thing that gets dropped
// when the run is running long.
// ---------------------------------------------------------------------------
phase('Document')
const docs = done.length ? await agent(
  `Document what actually shipped in this run. Docs ship in the SAME PR as the code — never "later".\n\n` +
  `GOAL: ${cfg.goal}\n\nSLICES LANDED:\n${done.map(r => `- ${r.slice.id}: ${r.slice.title} — ${r.green.summary}`).join('\n')}\n\n` +
  `<plan>\n${JSON.stringify(plan, null, 2)}\n</plan>\n\n${planClaimsNote}${pitfallRule}\n\n` +
  `Update: user-facing docs / README usage where behaviour changed; an ADR for each load-bearing decision the plan ` +
  `made (including the alternatives it rejected and why); a changelog entry. Match the docs to the SHIPPED behaviour, ` +
  `not to the plan's intent — where they diverged, the code is the truth.\n\n` +
  `Production code also ships the signal needed to operate it, so check observability on the code that shipped: the ` +
  `new failure path logs, the job or worker reports success and failure, nothing is swallowed silently, and ` +
  `instrumentation removed with old code is replaced. List each gap in observabilityGaps, with the file and what is ` +
  `missing; an empty list means you checked and found none. Do not edit code to close a gap.\n\n` +
  `Then re-run the Phase-1 baseline checks and report whether they are still green:\n` +
  `${baseline.checks.map(c => `- ${c.command}`).join('\n')}\n\n${OUTWARD_RULE}\n${CHRONICLE_RULE(chronicle('document'))}`,
  { label: 'document', phase: 'Document', model: tiers.document, effort: efforts.document, schema: {
    type: 'object',
    required: ['docsChanged', 'baselineStillGreen', 'baselineOutput'],
    properties: {
      docsChanged: { type: 'array', items: { type: 'string' } },
      adrsWritten: { type: 'array', items: { type: 'string' } },
      observabilityGaps: { type: 'array', items: { type: 'string' }, description: 'Each missing log, success or failure report, swallowed error or dropped instrumentation, with its file.' },
      baselineStillGreen: { type: 'boolean' },
      baselineOutput: { type: 'string', description: 'Actual output of re-running the baseline checks.' },
    },
  } }
) : null
if (done.length && !docs) record.unchecked.push('document: the agent returned nothing, so the docs were not updated and the baseline was not re-run')
if (docs && (docs.observabilityGaps || []).length) {
  record.deferred.push({ what: 'observability gaps in the shipped code', detail: docs.observabilityGaps })
}
if (docs && !docs.baselineStillGreen) {
  record.blockers.push({ what: 'baseline regressed', detail: docs.baselineOutput })
  say('BASELINE REGRESSED — the change broke a check that was green before it. Not merge-ready.');
}

// ---------------------------------------------------------------------------
// PHASE 11 — Retrospective (see runRetro above — it closes every path that
// produced work, not just the happy one).
// ---------------------------------------------------------------------------
const retro = await runRetro(slices.length)

// ---------------------------------------------------------------------------
// The workflow never merges, publishes, migrates, or spends. There is no code
// path here that can — the irreversible line is enforced by absence, not by an
// instruction a tired agent might read past. It hands back a merge-ready
// report and the human takes it from there.
// ---------------------------------------------------------------------------
const mergeReady =
  done.length === slices.length &&
  !record.blockers.length &&
  !record.unchecked.length &&
  !blockerFindings.length &&
  !ruleFindings.length &&
  !!docs && docs.baselineStillGreen

return finish({
  goal: cfg.goal,
  mergeReady,
  mergeBlockedBy: mergeReady ? [] : [
    ...(done.length !== slices.length ? [`${slices.length - done.length} slice(s) not green`] : []),
    ...record.blockers.map(b => b.what),
    ...record.unchecked,
    ...(blockerFindings.length ? [`${blockerFindings.length} verified blocker/major review finding(s)`] : []),
    ...(ruleFindings.length ? [`${ruleFindings.length} verified less-is-more / no-comment finding(s)`] : []),
  ],
  baseline: { green: baseline.green, checks: baseline.checks.map(c => c.command), pitfalls: baseline.pitfalls },
  spec,
  plan,
  planReview,
  slices: results.map(r => ({
    id: r.slice.id,
    title: r.slice.title,
    effort: r.slice.effort,
    green: !r.skipped && !!(r.green && r.green.passed),
    skipped: r.skipped || null,
    testPath: r.red ? r.red.testPath : null,
    verifiedFindings: (r.findings || []).map(f => ({ severity: f.severity, rule: f.rule, summary: f.summary, evidence: f.evidence })),
  })),
  docs,
  retro,
  blockers: record.blockers,
  deferred: record.deferred,
  planClaims,
  // Everything a human (or the next run) needs to pick this up cold.
  reproduction: { goal: cfg.goal, tiers, backlogPath, chronicleDir, tokensSpent: budget.spent() },
})
