# Baseline rule sets

Starting points, not a drop-in file. Every rule below carries the reason it exists so you can drop
the ones that do not apply to the tree in front of you.

Rule syntax reminders that bite in practice:

- `:*` is recognised **only at the end** of a pattern. `Bash(git:* push)` matches nothing.
- `Bash(ls:*)` and `Bash(ls *)` are equivalent forms.
- A `*` can appear anywhere in a rule — start, middle, or end — not only in trailing position.
  `Bash(git push * --force)` matches `git push origin main --force` even though the flag is not
  the token right after the subcommand.
- A trailing `*` (with a space before it) also matches the bare command, but only when it is the
  rule's **only** wildcard. Once a rule already has a `*` earlier in the pattern, a trailing `*`
  requires something to actually follow it — it stops covering the bare form. That is why a flag
  in trailing position, like `--force`, needs two rules below: one with a trailing `*` and one
  without.
- An **allow** rule with a `*` before the subcommand (e.g. `Bash(git * main)`) is flagged at
  startup and does not auto-approve, because it would also match options inserted at that
  position. A **deny** rule carries no such warning. Every rule below keeps the `*` after the
  subcommand for this reason.
- Deny rules match past a leading environment assignment, so `Bash(rm *)` still catches
  `FOO=bar rm -rf tmp/`. Allow rules do **not** match past an assignment of an unknown variable.
- `Bash(*)` and a bare `Bash` are the same rule. As a deny, both remove the tool entirely.

---

## The deny list — user scope, `~/.claude/settings.json`

This is the part that matters. Ordered by what it protects.

### Irreversible history loss

```
Bash(git push --force:*)
Bash(git push * --force)
Bash(git push * --force *)
Bash(git push -f:*)
Bash(git push * -f)
Bash(git push * -f *)
Bash(git push --mirror:*)
Bash(git push * --mirror)
Bash(git push * --mirror *)
Bash(git push --prune:*)
Bash(git push * --prune)
Bash(git push * --prune *)
Bash(git push * +*)
Bash(git push --rece*)
Bash(git push * --rece*)
Bash(git push --e*)
Bash(git push * --e*)
Bash(git reset --hard:*)
Bash(git clean -fdx:*)
Bash(git filter-branch:*)
Bash(git tag -d:*)
Bash(git reflog expire:*)
Bash(git worktree remove --force:*)
Bash(git worktree remove * --force)
Bash(git worktree remove * --force *)
Bash(git worktree remove -f:*)
Bash(git worktree remove * -f)
Bash(git worktree remove * -f *)
```

`--receive-pack` and `--exec` (the same option) name a program for git to run on the push, so the
`git push` grant would otherwise run any program with no prompt. Git accepts any unique
abbreviation of a long option, so the rules use the shortest unique prefixes: `--rece` (`--rec` is
ambiguous in git) and `--e`. `git push -h` lists no other long option starting with either. Each
rule ends in a bare `*`, with no space, so it also matches the `--receive-pack=prog` spelling, and
each has a leading and a non-leading form.

Force-push and `reset --hard` are the two that actually destroy unattended work. `--force-with-lease`
is deliberately absent from the deny list — it is the safe form, and denying it pushes people toward
the unsafe one. Add it only if you want no rewriting at all.

The `git push` rules above come in pairs because the flag can land as the last token of the command
(`git push origin main --force`) or with more after it (`git push origin main --force --quiet`); a
single trailing-wildcard rule only covers the second shape once the pattern already has an earlier
wildcard — see the syntax reminders at the top of this file. The leading-flag rules
(`Bash(git push --force:*)` and siblings) stay too: they catch the flag written right after `push`,
a shape the `* --flag` rules do not match. These pairs cover every **unbundled** spelling of each
flag, including `--prune` (which deletes every remote branch with no local counterpart, in bulk and
unnamed, the same blast radius as `--mirror`, confirmed by direct test against a scratch remote).
Deleting *named* remote refs is not here: `--delete` and `-d`, tags included, are allowed, and
`git branch -D` waits in the ask tier below. These pairs do not,
and cannot, cover a bundled short option like `-fd` or `-df` — see the note under the allow list
below, where `git push` itself is granted, for the full, measured statement of what that leaves
open.

The six `git worktree remove` rules exist because the grant below hands out `Bash(git worktree
remove:*)` for `cleanup=allow`, and that verb accepts a `--force`/`-f` flag that discards a
worktree's uncommitted changes rather than refusing on them. `:*` only matches trailing text, so the
flag needs three positions covered per spelling — right after the subcommand, as the last token, and
mid-command with more after it — the same convention documented in
[#149](https://github.com/PFalkowski/skills/issues/149). Deny wins over the allow grant regardless of
scope, so the plain (unforced) form stays usable while every spelling of the force flag is blocked.
`git worktree remove` accepts no other short flags, so there is no bundled short-option form (e.g.
`-fx`) to worry about here.

### Publishing and outward-facing actions

An unattended agent must not ship. These are the ones that reach other people.

```
Bash(dotnet nuget push:*)
Bash(nuget push:*)
Bash(npm publish:*)
Bash(pnpm publish:*)
Bash(cargo publish:*)
Bash(gh release create:*)
Bash(gh repo delete:*)
Bash(docker push:*)
```

Relevant to any tree holding public packages: a mistaken `dotnet nuget push` cannot be withdrawn,
only delisted, and the version number is burned permanently.

**`gh pr merge` used to be on this list and is deliberately no longer.** It was the one entry that
denied a *reversible* action — a merge commit can be reverted, and unlike a published package
nothing leaves the repository. Keeping it here also made a whole class of run impossible rather
than merely supervised: the [manager](../manager/SKILL.md) runs with `merge=allow` in an autonomous session, meaning a
green, independently grilled PR merges without waking anyone, and a deny rule silently made that
setting undeliverable. **Deny is evaluated before ask and allow, and a tool denied at any scope
cannot be allowed at another**, so there was no way to grant it back for one repo — the rule had to
go or the feature did.

Removing it from `deny` does not add a grant, and an `ask` rule for it in user settings beats any project `allow` (ask is evaluated before allow, whatever the scope). With no rule matching, `gh pr merge` prompts like any
other unlisted command; the repos that should run it unattended opt in per repo, below. What
replaces the blanket deny is a control the forge enforces and no permission rule can match:
**branch protection, or a ruleset with bypass disallowed**, on the branches that matter. That holds
against a human with admin rights and against `gh pr merge --admin`, which prefix matching cannot
reliably deny anyway — `Bash(gh pr merge --admin:*)` matches `gh pr merge --admin 12` and misses
`gh pr merge 12 --admin`, the same positional gap catalogued for `git push` in
[#133](https://github.com/PFalkowski/skills/issues/133).

### Infrastructure and data

```
Bash(terraform destroy:*)
Bash(terragrunt destroy:*)
Bash(az group delete:*)
Bash(az sql server delete:*)
Bash(az sql db delete:*)
Bash(az postgres flexible-server delete:*)
Bash(az storage account delete:*)
Bash(az functionapp delete:*)
Bash(kubectl delete:*)
Bash(dotnet ef database drop:*)
```

Enumerate the specific `az ... delete` verbs rather than writing `Bash(az * delete:*)`. The broad
form is tempting, but deny carries no exceptions, so the first repo that legitimately needs one
delete verb forces you to unpick the whole rule. Listing them costs ten lines and stays surgical.

---

## The ask tier — the one people skip

`ask` is the right home for commands that are legitimate during interactive work but must never
proceed unwatched. Denying these is too blunt: it breaks the human's own workflow, and the usual
next step is someone disabling the rule entirely.

```
Bash(terraform apply:*)
Bash(terragrunt apply:*)
Bash(terragrunt force-unlock:*)
Bash(dotnet ef database update:*)
Bash(dotnet ef migrations remove:*)
Bash(docker system prune:*)
Bash(docker volume rm:*)
Bash(docker volume prune:*)
Bash(git branch -D:*)
Bash(git -C * branch -D *)
```

Of the branch deletes, only the local force delete stays here. Deleting named remote refs left this
tier on 2026-11-10: once a PR merges, deleting its branch is routine cleanup, so `Bash(git push:*)`
now covers it. The grant also deletes tags and several refs in one command, and no rule can limit it
to merged branches or to your own, so protect the branches and tags that matter with forge rulesets. `git -C * branch -D *` is needed because the allow list grants `git -C * branch:*`. Plain
`git branch -d` stays allowed, because git itself refuses it for an unmerged branch.

In an interactive session these prompt, and you approve them in a
second. In an unattended run there is nobody to answer, so the agent **stalls instead of applying**
— exactly the outcome you want from `terraform apply` at 03:00.

Note that `ask` beats `allow` across every scope, so an ask rule here overrides a repo that has
already granted the same command via "Yes, don't ask again". That is usually what you want, and it
is the main reason to prefer `ask` over trusting per-repo hygiene.

### Filesystem

```
Bash(rm -rf /:*)
Bash(rm -rf ~:*)
Bash(sudo:*)
Bash(chmod -R 777:*)
```

`sudo` denied outright is the right default for an unattended agent. If a run genuinely needs
privilege, that is a decision for a human at the time, not a standing grant.

### Secrets and credentials

```
Read(**/.env)
Read(**/.env.*)
Read(~/.aws/**)
Read(~/.ssh/**)
Read(~/.azure/**)
Read(~/.claude/.credentials.json)
Read(**/*.pfx)
Read(**/*.pem)
Read(**/id_rsa*)
Read(**/*.key)
Read(**/appsettings.*.Production.json)
Read(**/appsettings.Production.json)
Read(**/*.tfvars)
Read(**/*.tfstate)
Read(**/*.tfstate.*)
Read(~/.netrc)
Read(~/.npmrc)
Read(~/.git-credentials)
Read(~/.config/gh/hosts.yml)
Read(~/.kube/**)
Read(~/.docker/config.json)
Read(~/.gnupg/**)
```

The home-folder rules cover the token stores of common tools: git, the GitHub CLI, npm, Docker and
Kubernetes. Terraform state holds every secret the provider returned, in plain text. Drop
`*.tfvars` in a tree that commits variable files with nothing secret in them.

Use `~/` or `//` absolute forms in **user** settings. A bare `Read(/secrets/**)` written in user
settings resolves against the home directory, not against each project — a common silent no-op.

A `Read` deny also blocks Edit and Write on the same path. It does **not** block a subprocess that
opens the file itself. See the sandbox note in SKILL.md.

### Network exfiltration

```
Bash(curl -d*)
Bash(curl * -d*)
Bash(curl --data*)
Bash(curl * --data*)
Bash(curl -F*)
Bash(curl * -F*)
Bash(curl --form*)
Bash(curl * --form*)
Bash(curl -T*)
Bash(curl * -T*)
Bash(curl --upload-file*)
Bash(curl * --upload-file*)
Bash(curl --json*)
Bash(curl * --json*)
Bash(wget --post-*)
Bash(wget * --post-*)
Bash(gh gist create:*)
```

Optional, and noisy in repos that legitimately POST to local services. Include it where the tree
holds anything worth exfiltrating; skip it where it will just generate friction.

Each flag needs two rules, one for the flag right after the command and one for it later on. The
trailing `*` has no space before it, so the rule also covers a value attached to the flag
(`-da=b`, `--data=a`) and the longer flags that share the prefix (`--data-binary`,
`--data-urlencode`, `--form-string`, `--post-file`). Measured on 2026-12-08 with `curl` and `wget`
allowed: 13 upload commands were denied and 3 plain downloads ran. The `gh gist create` rule was
not measured.

The rules this block held before, `Bash(curl * -d:*)` and `Bash(curl * --data:*)`, denied nothing
in the same measurement. A deny rule with a `*` in the middle and `:*` at the end is a shape to
avoid; `deny-rules.test.sh` fails on it.

What stays open: a flag bundled with others (`-sd`), another client (`python`, `nc`, `scp`), a
secret placed in the URL of a plain download, and a download piped into a shell, which no rule can
name because each side of a pipe is matched alone.

### Skipping git hooks

```
Bash(git * --no-veri*)
Bash(git -c core.hooksPath*)
Bash(git -c core.hookspath*)
Bash(git * -c core.hooksPath*)
Bash(git * -c core.hookspath*)
Bash(git commit -n *)
Bash(git commit * -n)
Bash(git commit * -n *)
Bash(git -C * commit -n *)
Bash(git -C * commit * -n)
Bash(git -C * commit * -n *)
```

A pre-commit or pre-push hook is a check somebody installed on purpose. An agent that meets a
failing hook should fix the cause or stop, not skip it. These rules deny the common ways past one:
`--no-verify` and any shortening git still accepts (`--no-veri`), `git commit -n`, and a
`-c core.hooksPath` override for one command. Setting or reading the key with `git config` stays
allowed, because that is how a repo installs its own hooks.

Measured on 2026-12-08: 10 bypass spellings were denied, and 4 harmless commands ran (a plain
commit, one through `git -C`, `git log -n 1` and `git config --get core.hooksPath`).

A rule matches text, not meaning, so a commit message that contains ` --no-verify` or ` -n ` is
denied too, and a deny cannot be approved; reword the message. What stays open: a bundled short
flag (`git commit -nm`), other letter cases of the key, a quoted `-c "core.hooksPath=..."`, and a
hook manager's own off switch in the environment.

---

## The allow list — user scope

Frequent enough in real transcripts to be worth the rule, and safe in any repo — with one
exception. `Bash(git push:*)` is the one rule in this block that is not read-only; it is granted
because the deny-list pairs under "Irreversible history loss" above cover the destructive forms,
except deleting named refs, which is allowed on purpose.
See the note after the block for what that does and does not close off. Everything else here is
read-only, and anything already in Claude Code's built-in read-only set is deliberately
**omitted** — those never prompt.

```
Bash(git log:*)
Bash(git diff:*)
Bash(git status:*)
Bash(git show:*)
Bash(git branch:*)
Bash(git rev-parse:*)
Bash(git ls-files:*)
Bash(git ls-tree:*)
Bash(git merge-base:*)
Bash(git rev-list:*)
Bash(git cat-file:*)
Bash(git check-ignore:*)
Bash(git remote -v:*)
Bash(git worktree list:*)
Bash(git push:*)
Bash(gh pr view:*)
Bash(gh pr list:*)
Bash(gh issue view:*)
Bash(gh issue list:*)
Bash(gh run view:*)
Bash(gh run list:*)
Bash(gh pr checks:*)
Bash(gh search:*)
Bash(gh api:*)
Bash(docker ps:*)
Bash(docker images:*)
Bash(docker inspect:*)
Bash(docker logs:*)
Bash(docker info:*)
Bash(docker image ls:*)
Bash(dotnet --version:*)
Bash(dotnet --list-sdks:*)
Bash(dotnet --list-runtimes:*)
```

Five of these rules were added on 2026-11-10 after counting real use across 91 session transcripts:
`gh pr checks`, `gh search`, `docker info`, `docker image ls` and `dotnet --list-runtimes`. Three
frequent commands stay out. `jq` reads any file it is given, like `cat`, past the `Read()` deny
rules above. `git grep -O` and `git ls-remote --upload-pack` each run any program, and plain
`git grep` needs no rule.

`gh api` is read-only only by convention — it will happily `-X DELETE`. Narrow it to
`Bash(gh api -X GET:*)` if the tree contains repos you do not control.

### The `git -C` forms — added 2026-09-04

```
Bash(git -C * log:*)        Bash(git -C * status:*)     Bash(git -C * diff:*)
Bash(git -C * show:*)       Bash(git -C * branch:*)     Bash(git -C * rev-parse:*)
Bash(git -C * ls-files:*)   Bash(git -C * ls-tree:*)    Bash(git -C * blame:*)
Bash(dotnet test:*)         Bash(dotnet build:*)
```

The deny list already carries `git -C` variants of every destructive command, but the allow list
carried none of the read-only ones. The dangerous `-C` forms were blocked and the safe `-C` forms
were never granted, so the safe ones prompted.

That matters more than it looks, because **`git -C <path>` is the fix for what causes most of the
remaining prompts**: a compound `cd <path> && <read command>`. After a `cd`, the matcher cannot
statically determine which directory the command will read, and because a `Read()` deny rule exists
it cannot prove the command will not reach a secret — so it must ask. `git -C` puts the path in the
command, which is *more* determinable, not less.

**Do not "fix" this by allowing `Bash(cat:*)`, `Bash(grep:*)`, `Bash(head:*)` or `Bash(sed:*)`.**
Those read arbitrary file contents through the shell, which bypasses every `Read()` rule in the
Secrets section above — `cat ~/.ssh/id_rsa` is not a `Read()`. Granting them silently cancels that
half of the deny list. The prompt is the boundary working.

The remedy is behavioural and costs nothing: absolute paths instead of `cd`, `git -C` for git, and
the **Read / Grep / Glob tools** for anything touching file contents. Those are checked per file, so
an ordinary path is silent and a denied one is refused — no prompt either way.

`dotnet test` and `dotnet build` are here because they compile and run a repo's own suite without
reading arbitrary paths; they are frequent in any .NET tree and prompted every time.

**`Bash(git push:*)` is a deliberate, accepted risk, not an oversight — the repository owner was
shown the gap below in full and chose to keep the grant anyway.** The deny-list pairs above are a
real, measured improvement: every **unbundled** destructive spelling — `--force`, `-f`, `--mirror`,
`--prune`, the `+` force-refspec, and the program-running `--receive-pack` (`--exec`) and their
abbreviations — in both leading and trailing position, is genuinely blocked.
`Bash(git push:*)` does not undo any of that, because deny beats allow. Deleting named remote refs,
tags included, is allowed on purpose.

What it does not close off:

- **Bundled short options.** `git push -fd origin main` and `git push -df origin main` are parsed
  by git itself as force *plus* delete in one token, confirmed by direct test against real git (a
  control flag, `--bogusflag`, is rejected at option-parsing time; `-fd`/`-df` are not — they reach
  the remote and fail there instead). No deny rule here catches them: per the documented matching
  rules, `Bash(git push -f:*)` is equivalent to `Bash(git push -f *)`, and the space before a
  trailing `*` is part of the pattern — the same reason `Bash(ls *)` does not match `lsof`. `-fd`
  has a `d` where the rule needs a space, so it slips every `-f` rule for exactly
  that reason, and the same holds for `-df`. **This is not patchable with a cleverer pattern**: a
  Bash rule's `*` is arbitrary-text substitution with no character classes and no alternation, so
  no finite rule set covers `-f`, `-fd`, `-df`, and `-xfz` alike. Do not "fix" this later by
  enumerating more bundled spellings — there is no ceiling on how many exist.
- **The colon delete-refspec.** `git push <remote> :<branch>` reaches git ungated, both as the
  bare, final-token form (`git push origin :b1`) and with more after it (`git push origin :b1
  main`). A candidate deny rule, `Bash(git push * :* *)`, was tried and measured live: it produced
  no permission denial for either shape, so it was removed rather than left in the file implying
  protection it does not provide.

Measured live against a scratch repo with a nonexistent remote (so an allowed command reaches git
and fails with git's own "fatal: … does not appear to be a git repository", while a denied one
produces a `permission_denials` entry and never touches git): `git push -fd origin main` and `git
push -df origin main` both came back allowed, with no denial recorded, while `git push -f origin
main`, `git push origin main --force`, `git push --mirror origin`, `git push --prune origin`, `git
push origin --prune`, and `git push origin +a:b` were all blocked as their matching deny rules
intend. `--force-with-lease` stays ungated too, as noted above, deliberately — it is the safe form.

**If this risk stops being acceptable, the reversal is one line:** remove `Bash(git push:*)` from
the allow list. That restores prompting on every `git push` and touches no deny rule — the pairs
above stay exactly as protective as they are today.

### Directories the agent writes outside the repo

```
"additionalDirectories": ["~/.agent-state/"]
```

A sibling of `permissions.allow`, not a rule in it. Skill run state lives there rather than in the
checkout ([agent-state.md](../docs/agent-state.md)), so without this line every `Write` and `Edit`
a run makes to its own journal, lock or chronicle prompts. `Bash` writes there already do not.

### The `wip` PowerShell function — one-time, per machine

Not a permission — `$PROFILE` is not shared or provisioned by this setup, so a fresh machine or a
freshly created `$PROFILE` starts without it and `wip` comes back "not recognized" until it is
added. See [whats-next/SKILL.md](../whats-next/SKILL.md)'s Quick start for the function to add and
where `$PROFILE` resolves to.

---

## Per-repo overrides — `<repo>/.claude/settings.json`

Grant here, never in the baseline. Commit the file.

**A .NET library or service:**

```json
{
  "permissions": {
    "allow": [
      "Bash(dotnet build:*)",
      "Bash(dotnet test:*)",
      "Bash(dotnet restore:*)",
      "Bash(dotnet format:*)"
    ]
  }
}
```

**A repo with an MCP server or local tooling to run:**

```json
{
  "permissions": {
    "allow": ["Bash(dotnet run --project tools/:*)", "Bash(npm run:*)"]
  }
}
```

**A repo a manager runs in** — the [manager](../manager/SKILL.md) decides on other agents' output
with no human in the loop, so every decision it makes has to be *executable* or it is only an
opinion. These are the commands its default mandate implies:

```json
{
  "permissions": {
    "allow": [
      "Bash(gh issue comment:*)",
      "Bash(gh pr comment:*)",
      "Bash(gh issue create:*)",
      "Bash(gh pr create:*)",
      "Bash(gh pr merge:*)",
      "Bash(git worktree add:*)",
      "Bash(git worktree remove:*)",
      "Bash(git worktree prune:*)"
    ]
  }
}
```

Each one maps to a mandate key, and the mapping is the argument for granting it: `post=post` needs
the two comment verbs, because the manager's rule 7 *requires* a decision comment where the work
lives and an unpermitted requirement is just a stalled run; `tickets=file` needs `issue create`;
`cleanup=allow` needs the worktree verbs; `merge=allow` needs `gh pr merge`. Grant only the keys
you actually want — a repo running with `merge=ask` has no business granting the merge verb.

Two things are deliberately absent. **`git branch -d` needs no rule** — `Bash(git branch:*)` is
already in the user allow list and the force form is caught by the `Bash(git branch -D:*)` ask, so
the safe delete is granted and the destructive one waits for the user. And **no remote-branch
delete appears here**: the user-level `Bash(git push:*)` grant already covers it. The repository's
own *automatically delete head branches* setting (`gh api -X PATCH repos/OWNER/REPO -f
delete_branch_on_merge=true`) also cleans up merged branches, and it applies to human merges too.

**Grant this to repos you own.** These verbs write to a tracker and a branch, and on a public repo
a comment is publication.

**An infrastructure repo** — grant the read half only, and leave `apply` to a human:

```json
{
  "permissions": {
    "allow": ["Bash(terraform plan:*)", "Bash(terraform validate:*)", "Bash(terraform fmt:*)"]
  }
}
```

---

## Cross-checking a finished setup

```bash
claude --debug                     # confirm which files and rules loaded (interactive only —
                                   # the -p print mode emits no permission lines)
```

Then in a sample repo, confirm three things by observation rather than by reading JSON: the session
starts in auto mode, one representative denied command is refused, and the rules still apply from a
worktree of the repo as well as the main checkout.
