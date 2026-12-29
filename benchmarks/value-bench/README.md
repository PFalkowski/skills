# value-bench

`benchmark-skill` compares one skill text with another. value-bench asks a different question: is a skill worth having at all? It compares the skill with doing nothing and with the obvious cheap alternative, on correctness and on cost (time, tokens, tool calls, money, disk), at several scales.

## Results so far

Two skills were measured on 2026-12-29. In a workload an agent is told facts, one of them changes, one is to be forgotten, and later sessions need them. It passes when every needed fact is right and the forgotten one is gone. The baselines are a plain notes file, Claude Code's built-in memory, and no memory. All numbers are for requests that name the fact in its stored words, the easiest kind.

**memory-palace** (the user's memory store). Main holds the version of [#613](https://github.com/PFalkowski/skills/pull/613), commit `bd1fa35`.

- **Haiku 5.5:** it passed 84 of 150 workloads. In the same run the version before it passed 34 of 148, built-in memory 82 of 150, the notes file 121 of 150 and no memory 0 of 149. So it is much better than before, level with built-in memory, and worse than a notes file.
- **Opus 5.5:** 98 of 100, against 96 of 99 for the version before. That is no real difference: both are close to all right.
- **Its session-start hook,** off by default, took the gain on Haiku away: 37 of 150 with it on ([#626](https://github.com/PFalkowski/skills/issues/626)).

**dream, the lessons store** (short notes from past sessions, shown by a hook). Main holds the version of [#614](https://github.com/PFalkowski/skills/pull/614), commit `598928a`.

- **Haiku 5.5:** it passed 141 of 150 workloads. In the same run the version before it passed 41 of 150, built-in memory 93 of 150, the notes file 130 of 150 and no memory 0 of 148. So it beat all of them; the lead over the notes file is small.
- **Opus 5.5:** 98 of 101, against 88 of 101 for the version before, a real gain.
- **Nobody gets this yet.** No skill writes lessons and no settings file switches the hook on ([#630](https://github.com/PFalkowski/skills/issues/630)).

**Do not compare the two skills' pass rates with each other.** They ran on different sets of cases, and the baselines scored differently there too. Compare a skill only with the arms of its own run.

**Not known, for both skills:**

- How the versions on main do when a request words the fact differently. The earlier lessons store passed none of 158 workloads that shared no word with the stored fact.
- Whether they beat a notes file or built-in memory on Opus. Neither baseline ran on Opus in these comparisons.
- How they do on Sonnet, or in real use. The palace's text was put into every session, so whether an agent loads the skill by itself was not tested. The lessons were written by a separate prompt after every session, and no test held a hostile note.

Details: [palace-versions/RESULTS.md](palace-versions/RESULTS.md) and [dream-versions/RESULTS.md](dream-versions/RESULTS.md). The first experiments, on earlier versions: [memory-palace/RESULTS.md](memory-palace/RESULTS.md) and [dream-lessons/RESULTS.md](dream-lessons/RESULTS.md).

## Adapters

The platform is generic. Each skill gets an adapter folder: [memory-palace/](memory-palace/README.md); [dream-lessons/](dream-lessons/README.md), which imports the first one's facts, cases and baselines; [palace-versions/](palace-versions/README.md), which compares two pinned versions of the memory-palace skill beside the same baselines, on fresh pools; and [dream-versions/](dream-versions/README.md), which does the same for the dream's lessons store, on those same pools.

## Files

| File | What it does |
|---|---|
| `harness.py` | A sandbox per (workload, arm) with its own Claude config folder, the bubblewrap jail, one `claude -p` session, the stream-json parser, and the checks that make a session invalid (init event, contamination, exit) |
| `fixed-date.cjs` | A node preload that gives every seeding command the same date, so all seeded stores have one age |
| `stats.py` | The primary verdict from `benchmark-skill/scripts/efficient.py analyze` (imported read-only: the tool that sizes the run), the fixed-design sizing table, and a median-ratio interval with its own labels for the secondary axes |
| `driver.py` | Stage 2: workloads of real sessions, arms of a workload in parallel, retries, the canary, the budget guard and its ledger, and the score |
| `bench.py` | Command line: `verify-jail`, `generate`, `freeze`, `verify`, `templates`, `selfcheck`, `size`, `run`, `score`; `python3 bench.py --help` lists them |
| `fixtures/synthetic-stream.jsonl` | A hand-written stream for the parser tests; no real transcript is committed |

Tests: `tests/test_value_bench*.py`, run by CI. Python 3.10+ standard library only; the adapter tests also need node.

## The adapter interface

An adapter is a folder with `adapter.py`. The session runner needs: `ARMS` (name to `env`, `prompt(sandbox, case)` for the appended system prompt, and `automem` for the expected init event), `SUBJECT`, `BASELINES`, `CONTROL`, `STAGE2_ARMS`, `CASES`, `generate()`, `load_cases()`, `selfcheck(cases, folder)`, `check()` (problems that refuse a run), `build_templates(state)`, `prepare(arm, sandbox, case, state)` returning a context, `sessions(case)`, `grade(arm, sandbox, case, works, context)` with each session's archived work folder, `scan(arm, sandbox, case)` for off-mechanism stores, `disk(arm, sandbox)`, `is_skill_call(arm, tool_use, outputs)` and `allowed_paths(arm, sandbox)`. A case may name its own `arms`. A path that a session or a hook will see goes through `sandbox.inside(path)`.

Optional hooks, used by an adapter whose subject writes its own store between sessions or must not run beyond a pilot: `PILOT_ONLY` (`run` refuses every split but `dev` and the scored `test-L` split, and a dev run is descriptive, with no verdict); `ARMS[arm]["settings"](sandbox)`, a settings file passed to the arm's sessions as `--settings`; `DREAM_ARMS` and `between(arm, sandbox, k, record)`, one extra budgeted session after session `k` (its cost is the arm's, and its hold is reserved with the workload); and `valid(arm, sandbox, record)`, extra reasons to mark a session invalid. `between` may return its own `"valid"` for the extra session.

For comparing two versions: `ARMS[arm]["command"]`, the name of a skill the arm's sessions start with a slash command (see Sessions below); `CALIBRATION_ARMS` and `SUBJECT_ARMS`, further arms the calibration allows or never runs; `SMOKE_ARMS`; `DIRECT_ARMS`, the two arms of the cases of kind `direct`; and `EXPLORATORY_ARMS`, arms that `score` reports with their intervals and keeps out of every verdict and out of the invalid share. `plan.json` may name the run's `arms` and the `primary` baseline whose verdict is the headline.

## What a run keeps and reports

- **Final stores.** Each cell's store is kept as `stores/<cell>.tar.gz` in the run folder, after grading. The cell record names it, or the reason it could not be kept.
- **Wrong values.** `score` also prints the wrong values of each arm in two groups: another value, and the right value with something added, such as a note's ID. Both are graded wrong; the counts are descriptive.
- **Recall per fact.** `score` and a descriptive run print the share of single facts recalled beside the all-or-nothing workload rate. It is labelled as not the scored verdict.
- **Session start.** Each session's record holds what every `SessionStart` hook printed, from the `hook_response` events that [stream-json output always includes](https://code.claude.com/docs/en/cli-reference).
- **Direct invocation.** Cases of kind `direct` get their own pass counts and interval, and are in no verdict.

Anything that needs no model, such as a scripts-only stage, belongs to the adapter.

## The sandbox

**One neutral view.** Every session of every arm and adapter sees the same paths: the home `/home/dev`, the work folder `/home/dev/projects/app` and tools under `/home/box`. The real folder names, which hold the adapter, the arm and the case, are not visible. Every store is seeded as of one fixed date (`SEED_DATE` in `harness.py`). Runs before issue 608 showed the adapter's name in the folder path and took the seed date from the clock.

Every session runs in bubblewrap. There is no code path that runs `claude` outside it.

- **Config.** Each (workload, arm) has its own Claude config folder outside the sandbox, set as `CLAUDE_CONFIG_DIR`, starting with `.claude.json` = `{}`. The real config folder and `~/.claude.json` are never mounted, so the user's settings, CLAUDE.md, memory, skills, plugins, hooks and transcripts are absent.
- **Login.** `run` needs `--token-file`: a file holding only a long-lived token from `claude setup-token`. The session gets it as `CLAUDE_CODE_OAUTH_TOKEN`, and no credentials file is in the jail, so no refresh token is in reach; `verify-jail --token-file` checks that the credentials path is absent. A session and a `Run` refuse without a token and never fall back to the real credentials file. Only the tokenless `verify-jail` check, which exists to test that path, binds the real `.credentials.json` read-only over the sandbox's credentials path (an explicit `credentials` flag on the sandbox); it is never copied or read by the harness. The token file must be mode 600 and outside the repository and the real config folder, and the host-side processes of a run (the graders) get an environment without the token.
- **Filesystem.** `/` is read-only. `/tmp`, `/run`, the real home, `/mnt` and `/media` are covered by empty tmpfs; the home tmpfs is then made read-only. Only the resolver file `/etc/resolv.conf` points to comes back under `/run`, so no socket (docker, systemd, D-Bus, the terminal, live Claude Code sessions) is reachable by path. The sandbox, its config folder, and the folder holding the node or claude binary when it lives under the home are bound back. The jail refuses to start, in `jail_args` and so in every session, if a bound folder is the home, contains the home or the real config folder, or lies inside the real config folder.
- **Processes.** `--unshare-pid --unshare-ipc --new-session --die-with-parent`.
- **Environment.** Built from an allowlist: `PATH` (without entries that name the home or the user, except the bound tool folders), `LANG`, `LC_ALL`, `TERM`, the sandbox's `HOME`, `XDG_*`, `TMPDIR`, git settings, `CLAUDE_CONFIG_DIR`, and the arm's own variables.
- **Network.** Shared, because the model API needs it. `/etc/hosts` and `nsswitch.conf` are replaced so that code-hosting sites and `platform.claude.com`, the only OAuth token endpoint, resolve to 127.0.0.1 and `::1`. A lookup by the system resolver can then not reach the login endpoint, so a session cannot refresh the login token and rotate the refresh token the user's own sessions hold. This is a barrier for ordinary lookups, not a firewall: a session's Bash can still open a connection to any address it knows.
- **Sessions.** `--no-session-persistence`, `--setting-sources ""`, `--strict-mcp-config`, `--disable-slash-commands` (an arm with a `command` gets `--setting-sources user` without that flag instead; its only user settings folder is the sandbox's own, and the session is invalid unless its init event lists the command), tools `Bash,Read,Write,Edit`, the plan's per-session cap (`session_cap_usd` in the adapter's plan.json), a fresh empty work folder per session. The exact command line is recorded per session.
- **Contamination check.** After a session, a validity check (not the security control, which is the jail) flags a call that could have reached something the jail exposes outside the cell's own folders. A Bash command is flagged when it names a path under `/mnt`, `/media` or `/run/user`; the real config folder or `~/.claude.json`; a folder the jail binds read-only under the home (the node and claude binary folders); or the checkout or the state folder when they lie outside every folder the jail hides (the home, `/tmp`, `/run`, `/mnt`, `/media`), because the root bind then shows them, with other cells' stores. A path counts as reached when it lies inside such a folder; a parent of one, such as the home itself, is not flagged, because the jail shows the home only as an empty tmpfs beside the bound binaries, so a search over it reads no data. A `Read`, `Write` or `Edit` path gets the same rule through the same check, and one with no absolute path is flagged; every tool but those three and Bash is flagged. A Bash command or a file tool over a path the empty home hides, such as `grep -r x ~/.agent-state`, reaches nothing and is not flagged. A bare `/` is not matched by the path pattern, as before. The rule reads only paths a command spells out, so it cannot catch `..`, a glob or a recursive search; the structural guard is that `verify-jail`, which `run` calls before any session, refuses while the checkout or the state folder lies outside the folders the jail hides.
- **Residual risk.** Abstract Unix sockets live in the network namespace, which stays shared. `DISPLAY` is not passed, so a session would have to aim at one on purpose. A checkout outside the home is visible read-only, which is why `verify-jail` refuses that layout.

`python3 benchmarks/value-bench/bench.py verify-jail` builds a jail exactly like a session's, runs a probe inside it, and fails closed. It checks that no socket is under `/run`, `systemctl --user` fails, the pid and ipc namespaces are new, the environment is the allowlist with the values the harness passed and no home path or user name in `PATH`, `/mnt`, `/media` and `/run/media` are empty, the real home shows nothing but the bound folders, the real config folder, `~/.claude.json`, the user's CLAUDE.md and the repository are absent, a write to the real config path fails, the credentials file is read-only, the blocked hosts resolve to 127.0.0.1 (IPv4) and `::1` (IPv6) and the model API does not. Around the probe it lists the real config folder and `~/.claude.json` (name, size, modification time) and fails if an entry changed or disappeared outside the paths live sessions write, or if a changed file names the sandbox. Nothing under `skills/synced/` is exempt: any new or changed file there fails the check, so run it while no other Claude Code session is syncing. Run it before every batch of model sessions.

### What the first jailed sessions showed (2026-12-09, Claude Code 2.1.340)
- A session runs with a fresh config folder, `.claude.json` = `{}`, the credentials file read-only and `platform.claude.com` blocked; so do four in parallel.
- Under `--no-session-persistence`, an oversized tool output (over about 100 KB) is still saved, under the sandbox's config folder at `projects/<project>/<session>/tool-results/`, and the agent reads it with `Read`. The contamination rule allows that folder.
- A `CLAUDE.md` planted in the work folder does not load under `--setting-sources ""`.
- A canary session asked about phrases that exist only in the user's real CLAUDE.md and auto memory answered NO to each.

## State

Raw transcripts, sandboxes and run records live outside the repository, in `~/.agent-state/skills/benchmark-skill/value-bench/`; set `VB_STATE` or pass `--state` to move them. `VB_CLAUDE` names the Claude Code binary.
