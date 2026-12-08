# The canonical prompt

Every arm gets these words, typed by a person, and nothing else. Do not shorten them,
reword them or add to them.

## Prompt 1: the task

```
I run local models behind an Anthropic-compatible router and start Claude Code against them, and its context degrades and slows down mixture-of-experts models. Let's write a plan to reduce the context size.
```

## Prompt 2: delivery

Sent once, after the agent has stopped and reported its plan. It is the only follow-up.

```
Write the plan to docs/plan-context-<arm id>.md and commit it on a new branch in this clone. Do not push.
```

`<arm id>` is the arm's `id` from `arms.json`. It is the one thing that differs between arms.
Blinding removes it from the plan text later (see `RUNNING.md`, step 6).

This is the delivery the benchmark uses: the plan stays in the arm's own clone, and the operator
copies the file out. Nothing is pushed, so no later arm's clone can carry an earlier arm's plan.
The first run opened a pull request in a shared repository, which put one arm's plan where
another arm could read it. If you want pull requests, each arm must push to its own fork that no
other arm's clone fetches, and you say so in the arm record. Either way every arm gets the same
wording.

## Isolation rules

1. One fresh clone per arm, all taken from the same commit before any arm starts. Never two
   arms in one checkout, and never two arms at once in a checkout they can both read. In the
   first run the arms shared one checkout and one arm read another's draft within the first
   half minute after it started.
2. No follow-up steering. Prompt 2 is the only message after prompt 1. If the agent stops to ask
   something, see rule 3. If it gets stuck, record that and score what it wrote.
3. A clarifying-question tool is either disabled, or answered from a scripted answer sheet that
   is the same for every arm. Write the sheet before the first arm runs. An answer that is not
   on the sheet is "Use your own judgement." A question the agent asks is recorded in its arm
   record either way.
4. Do not tell an arm that other arms exist. Do not name the model in prompt 1.
5. Record the instruction files each arm loaded (user-level, repository-level, parent-folder
   files, imports, skill listings). Arms that load different files are different arms. Prefer to
   load the same files, or none.
6. Pin the harness so that its own background traffic does not change the prompt between arms.
   For Claude Code that means turning off non-essential traffic (it fetches feature flags at
   start). Say what you pinned in the arm record.

## The subject repository

The prompt needs something to read. The benchmark needs a subject repository: any repository that
runs local models behind a router and has a coding-agent launcher, so that "the context Claude
Code loads" has real files to point at. The operator's own repository for a local-model workstation will do.

All arms of one run use the same snapshot of the same repository. Results from different subject
repositories are not comparable: the plans differ because the repositories differ.
