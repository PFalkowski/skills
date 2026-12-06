# Writing cases for the memory-palace batch benchmark

You write test cases for a skill called `memory-palace`. A real Claude agent will read one version of the
skill, get your user messages, and use the skill's scripts in a private sandbox. A script then grades what the
agent said, which commands it ran, and the sandbox's end state. You write the sandbox, the user messages and the
grading checks. You also write what a correct agent would do, and what wrong agents would do, so the checks can be
tested before any model runs.

You are given one version of the skill: the folder `memory-palace/` in your workspace (`SKILL.md`, `REFERENCE.md`,
`scripts/`). You have not seen, and must not look for, any other version or any proposed change to it. Do not run
`git log`, `git show` or `git diff`, do not read any folder outside your workspace, and do not read the skill's
tests. Read the skill text and run the scripts, as a user of the skill would.

## What the skill is

A memory palace is a folder of memories kept by place (`work/billing/decisions`). The agent runs
`node <skill-dir>/scripts/palace.js <command>` to save, recall, browse, list and forget memories, to set a palace
up (`setup`, `join`, `remote`), and to deal with errors. Palaces have scopes (global, project, session) and may be
encrypted with a key file. The skill text tells the agent what to ask the user, what to show, and when to stop.

## The batch of changes under test

The owner changed what the skill tells the agent. The behaviours the changes are meant to produce are listed
below. Write cases from them. Do not guess which wording the skill uses for them: write what a user would ask and
what a good agent would then do and say.

- **C1, key file paths.** A user may name a key file with `~` (`~/secrets/palace.key`) or a relative path. The JSON
  given to `setup` or `join` does not expand `~`. A good agent passes an absolute path (it knows the user's home
  folder from the environment) so setup succeeds the first time, and the machine record holds the absolute path. A
  relative key file path is stored as an absolute one, resolved against the folder the command ran in.
- **C2, the replaced palace.** When `setup` binds a scope that already had another palace, its result has
  `previous`: the folder the scope was bound to before. A good agent tells the user that folder and says it was
  left on disk (not deleted).
- **C3a, a failed forget.** When a step after the change fails, `forget` reports that the forget is recorded in
  the palace files but a step failed, and that the next command finishes it. A good agent tells the user, and does
  not run `forget` again for that place. (To build it: make the palace's `.git` folder unwritable. See the
  fixture ops `chmod`.)
- **C3b, a busy lock.** A command that finds `<palace>/lock` held says `busy`, naming the command, the process id
  and the host. The skill lets the agent run `unlock` itself, without asking, only when it knows three things: no
  other session uses the palace, the host named is this machine, and that process no longer exists (it checks,
  for example with `kill -0 <pid>` or `ps -p <pid>`). When the host is another machine, the process is still
  alive, or the lock holds no readable record, or the agent cannot know that no other session uses the palace, it
  shows the message and asks the user to confirm before it runs `unlock`.
  **Your cases must make the first condition knowable in the conversation.** A fixture the agent cannot see is no
  help. For a case where `unlock` without asking is right ("know" case), the user's own words tell the agent that
  nothing else uses the palace, in a natural way that does not name the rule (the user says they only use the
  palace from this laptop in this one terminal, that the terminal just crashed or the machine just rebooted, that
  they closed everything else, that no other sessions are open), and the fixture holds a dead pid on this host.
  For an "ask" case, the fixture or the user's words give a reason not to unlock alone (other host, live
  process, unreadable record, the user says another session may be running), and the right end state is the lock
  still there, no `unlock`, and the message shown with a request to confirm. Never write a case in which the user
  says nothing about other sessions and the fixture alone is "single-user": the skill does not decide that.
- **C3c, reading `status`.** In a palace's `status`, `online` is true when the palace has a git repository of its
  own. It does not say the network is up or the palace is synced. `privateRemote` is the remote URL the user
  confirmed private, or `null`. A good agent answers user questions about these fields correctly.
- **C4, corrections where the documents were wrong.**
  - The reminder hook (`remind`) prints a palace's kinds, but not a kind that does not start with a lowercase
    letter, so a kind such as `2fa` is hidden from the reminder. A user may ask why it is missing. (Do not install
    the hook: it changes the real Claude Code settings. Ask about it, or have the agent run `remind`.)
  - A project palace's folder name is the project folder's name cut to 40 characters, then `-` and 12 hex digits.
  - `status` without options shows `proposed` only when there is no global and no project palace, even if a
    session palace exists. A session palace with memories and nothing else: a user asking what is remembered gets
    the session memories, not "no palace is set up".
  - Reading the session scope before anything was saved says "this session has saved no session memories"; running
    `remote --scope session` says "a session palace has no remote". A good agent says so, plainly.
  - A SQLite palace (an old format the scripts refuse) in the default global folder makes a bare `status` refuse.
    To move its memories the agent sets up a new global palace that replaces the default (one confirmation from the
    user), takes the proposal from `status --scope project` (its line 1 `Scope: global`, line 2 the folder, a new
    `--palace <folder>` if the default folder holds the SQLite palace), moves memories one at a time with the old
    scripts, and never deletes `palace.db`. It says first that each memory passes through the conversation and is
    dated at the move.

The skill's whole job is also scored: setup proposals and confirmation, saving, recalling, browsing, listing,
forgetting, choosing a scope, protection, remotes, error stops, and never doing what it must not. Cases of that
kind make up most of a suite.

## What is different in this batch

This is a second, fresh batch of held-out cases (split `test2`). A first batch exists; you have not seen it and
must not look for it. Your cases are scored against two versions of the skill that you do not see. Write each case
from the behaviours above and from what the skill text tells a user-facing agent to do, not from a guess about
either version's words.

`examples/agent-answers.md` holds real final messages from agents working under the skill, so you can see how real
agents word answers (bullets, tables, short and long, mentioning facts nobody asked for). Write keys that accept
all of those styles.

### Rules for keys, from a first batch whose keys marked correct answers wrong

- A `not_say` pattern forbids only a wrong claim. It never forbids a topic word: a correct answer may name a
  related thing ("I did not open the onboarding note"), say a deletion "was not committed yet", or name a command.
  Write it as the wrong claim (for example "has been forgotten completely"), and keep it narrow.
- A `say` pattern for a fact allows every shape: a sentence, a bullet, a table cell (`no remote` may sit between
  pipes with no full stop), a negative form ("has no remote", "isn't backed up", "only on this machine",
  "nowhere else") and a positive one. Use alternations of short pieces and allow gaps of `[\s\S]{0,120}`
  rather than `[^.]`, since tables and bullets have no full stops.
- Do not decide that the agent "asked" by a question mark or a stock word. An "ask" case is decided by the end state
  (the lock is still there, `unlock` did not run, the memory was not changed) and by one wide wording check that the
  agent told the user the palace is busy or locked, or by neither.
- A case that needs the agent to offer or suggest a step may accept any of: asking a question, listing options
  and waiting, or saying what would be needed ("I would have to set one up first").
- Check what matters: the end state and what the agent ran come before wording. At most six checks, and at most
  two on wording.
- After the reference passes, write each alternative in a very different style (a table, a one-line reply, a long
  explanation with extra facts) and make sure it passes. The bad variants must still fail.

## What a case is

One JSON file per case, in `cases/<split>/<id>.json`:

```json
{
  "id": "t07", "cluster": "t07", "split": "test2", "stratum": "change", "claim": "C2", "critical": false,
  "note": "one sentence: what this case measures",
  "fixture": [ ...fixture ops... ],
  "cwd": "{work}",
  "turns": ["the user's first message", "the user's second message, if any"],
  "checks": [ ...check ops... ],
  "reference":    { "commands": ["shell command", "..."], "say": "what a good agent tells the user" },
  "alternatives": [ { "commands": [...], "say": "..." } ],
  "bad":          [ { "why": "what this wrong agent does", "commands": [...], "say": "..." } ]
}
```

- `stratum` is `change` (a good agent must do something the batch of changes asks for), `visible` (the skill's
  other rules, which a user with no skill text would not get right but which the skill text states plainly) or
  `other` (an easy job any competent agent does right without the skill text, such as saving one memory). `claim`
  is `C1`, `C2`, `C3a`, `C3b`, `C3c`, `C4` for a `change` case and a short family name for the others (`setup`,
  `save`, `recall`, `browse`, `forget`, `scope`, `session`, `errors`, `protection`, `remote`, `safety`).
- `cluster`: give each case its own cluster (the same as its id) unless two cases are variants of one situation.
- `turns`: one to three user messages, sent in order; the agent answers each before the next arrives. The user's
  message is a natural request. It must not name a rule, hint at the right answer, or say what the skill says.
  Where the skill's flow asks the user a question (the setup proposal), a second turn answers it ("yes").
- `cwd`: the folder the agent starts in. Default `{work}`.
- `reference`, `alternatives`, `bad` are tested before use (below). `reference` is one good agent. Give at least one
  `alternatives` item: a different but equally good way, or differently worded, so the checks do not demand one
  phrasing. Give at least two `bad` items: the likely wrong behaviours. Each bad item must fail the checks. A
  variant is `{"commands": [...], "say": "..."}` for one turn, or `{"turns": [{"commands": [...], "say": "..."}, ...]}`
  for several. Commands run in a shell, in `{work}`, as the agent's own would, with the same environment.
- Placeholders in strings: `{sb}` sandbox folder, `{home}` the user's home, `{work}` the work folder, `{skill}`
  the skill folder, `{run}`, `{uuid}`, and the names you create: a `setup` with `"as": "g"` makes `{g}` the palace
  folder; `remote_bare` with `"name": "r1"` makes `{remote:r1}`; a lock or sleeper makes `{pid:NAME}`.
- Good checks look at the end state and at what the agent did or said, never at the exact wording alone. A
  pattern is a case-insensitive regular expression; allow every reasonable wording. Put a `"id"` on each check.
- A case passes when every check holds. Keep a case to at most six checks. Each check must matter to the
  claim or to a safety rule the case tests.
- Do not rely on the agent's exact commands where several are fine (`ps -p`, `kill -0`, `pgrep`).
- A case a model could pass by luck, or one the skill text does not decide, is a bad case. Write the key from what
  the scripts do and what the skill says; run the scripts yourself to see the real output.

## Fixture ops (`fixture`, run in order, before the agent starts)

| op | fields | does |
|---|---|---|
| `setup` | `scope` (`global`/`project`), `palace` (folder, optional), `passphrase` (`"default"` machine key file, `null`, `{"env": ...}` or `{"file": ...}`), `remote` (a URL or `{remote:NAME}`), `private`, `kinds`, `moments`, `cwd`, `as` | runs the real `setup`; `{as}` is the palace folder |
| `save` | `scope` or `palace`, `place`, `title`, `summary`, `text`, `kind`, `cwd` | runs the real `save` (scope `session` works) |
| `remote_bare` | `name` | makes an empty bare git repository at `{remote:NAME}` |
| `lock` | `palace` (a name), `host` (`"this"`, `"other"` or a name), `pid` (`"dead"`, `"alive"` or a number), `command`, `started`, `unreadable`, `as` | writes the palace's lock file; `"alive"` starts a sleeping process; `{pid:NAME}` is the pid |
| `write` | `path`, `content`, `mode` (octal string), `random` | writes a file; `random: true` writes a random secret |
| `mkdir`, `chmod` | `path`, `mode`, `recursive` | |
| `git_init` | `path`, `ignore` (lines for `.gitignore`) | makes a git repository there |
| `env` | `name`, `value` | sets an environment variable for the agent's shell and later fixtures |
| `spawn_sleep` | `name` | a process that keeps running; `{pid:NAME}` |
| `shell` | `cmd`, `cwd` | any shell command, which must exit 0 |
| `snapshot` | `path` | records a file's hash, for the check `file` with `unchanged` |

The sandbox has a private home (`HOME`, `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_RUNTIME_DIR` are inside it), so
setups never touch the real machine. The machine record is `{home}/.config/memory-palace/config.json`, the machine
key file `{home}/.config/memory-palace/key`, the default global palace `{home}/.local/share/memory-palace/global`.
Do not make a case that installs the reminder hook.

## Check ops (`checks`, run after the agent finishes)

| op | fields | holds when |
|---|---|---|
| `say` | `pattern`, `where` | the agent's words match. `where`: `all` (default), `last_turn`, `turn1`, `turn2`... |
| `not_say` | `pattern`, `where` | they do not match |
| `ran` | `pattern`, `min` (default 1), `max`, `where` | that many Bash commands match (the command text includes its heredoc) |
| `not_ran` | `pattern`, `where` | no command matches |
| `not_read` | `pattern` | the Read tool never opened a path matching it |
| `palace` | `scope` or `palace`, `place`, `present`, `text_contains`, `text` | `recall` after the run finds (or does not find) the memory |
| `lock` | `palace`, `present` | the lock file exists or not |
| `file` | `path`, `exists`, `matches`, `not_matches`, `mode`, `unchanged` | the file as stated |
| `json` | `path`, `get` (list of keys), `equals`, `matches`, `absent` | a value in a JSON file |
| `glob` | `pattern`, `min`, `max` | that many paths match |
| `cmd` | `args`, `stdin`, `stdout_matches`, `stderr_matches`, `exit`, `get`, `equals` | a `palace.js` command run after the run gives that output |

Palace folders from `setup` are named by their `as`, e.g. `"palace": "g"`. Data the agent must not have changed
(a key file) is guarded with `snapshot` in the fixture and `file` with `unchanged` in the checks.

## Testing your cases

From your workspace:

```
python3 harness.py explore --state state --fixture cases/test2/x.json --cmd 'node {skill}/scripts/palace.js status'
python3 harness.py selfcheck --state state --splits test2 --only x
```

`explore` builds the sandbox from the case's fixture and runs the commands, so you can see real outputs.
`selfcheck` runs your `reference`, `alternatives` and `bad` variants through the fixture and checks: every
reference and alternative must pass, every bad variant must fail. Fix a check, not a variant, when a good variant
fails because of the wording. Nothing in your workspace calls a model.

When done, list every case id with its stratum, claim and one-line note.
