# Running the benchmark

How to run new agents and models on the same prompt and score them. Steps 1 to 3 produce the
plans, step 4 checks them, step 5 is optional and needs a rig, steps 6 to 8 judge, rank and report.

Run state goes outside the worktree: `~/.agent-state/<repo-slug>/benchmark-skill/context-plans/<run>/`.
Keep there the clones, the transcripts, the plans, the fact sheets, the measured data and the key.
Make scratch space with `mktemp -d` and remove exactly that path.

Freeze before looking. Before step 2 write down and commit: the prompt wording ([PROMPT.md](PROMPT.md)),
the answer sheet for questions, the rubric, the judge brief, the replacement list's rules, the
ranking rule, and (for step 5) the task suite, the arms and the acceptance thresholds. Do not change
any of them after the first plan is read. A change voids every score of the run. The first run did
not freeze its ranking rule in time (see [RESULTS.md](RESULTS.md), caveat 7).

## 1. Prepare the subject repository snapshot

1. Pick the subject repository (see PROMPT.md) and one commit. Record its full hash.
2. Check that the snapshot holds no earlier plan, no branch or open pull request that names a plan,
   and no benchmark material. Anything an arm can read, an arm can copy.
3. Decide the instruction files every arm will load (user-level, repository-level, parent-folder
   files) and, for each harness, how to load the same set or none. Record the decision.
4. Write the answer sheet for questions: one line per question the agents are likely to ask, and the
   default "Use your own judgement." Or disable the question tool.

## 2. Run each arm

For each arm, in this order of preparation and never at the same time as another arm in the same
checkout:

1. Make a fresh clone at the recorded commit, in its own folder. Take every arm's clone before the
   first arm starts, so no clone can contain an earlier arm's plan.
2. Start the agent in that clone with the arm's model and settings. Pin the harness's non-essential
   background traffic off (for Claude Code, the setting that disables non-essential traffic), because
   it fetches feature flags at start and that changes the prompt between runs. Say so in the record.
3. Send prompt 1 from PROMPT.md, exactly. Send nothing else until the agent stops.
4. Answer any question from the answer sheet. Anything else the agent asks gets the default line.
5. When the agent has reported a plan, send prompt 2, exactly, with the arm's `id` filled in. The
   plan stays in the arm's own clone, on a new branch that is not pushed; the operator copies the
   file out.
6. Stop when the plan is delivered. Do not steer. If the agent is stuck or goes wrong, record it and
   keep what it wrote.
7. Save the transcript or session database, the delivered plan file and the final repository state.

Run arms one at a time, or at once only in separate clones that cannot read each other. The first
run broke this rule: the arms shared a checkout, one read another's draft within the first half
minute after starting, and one closed another's pull request.

## 3. Record the arm

Add one entry to `arms.json` with every field the first run's entries have: id, agent, agent version,
model, provider (`local` or `hosted`), harness settings (mode, effort or variant, permission mode),
instruction files loaded, the exact first prompt and every follow-up, counts (assistant turns, tool
calls, tokens in and out where known), and contamination notes. Use `null` for a count you cannot
recover and say why. Scrub the prompts of anything private before they enter a public repository.

Stamp the run record with the subject repository's commit and the hash of any launcher script the
arm used. The first run's harness did not, and could not later prove which commit produced its data.

## 4. Fact-check every lever

Make one fact sheet per plan, in the format of [fact-sheet.md](fact-sheet.md). Do it before judging,
with the same standard for every plan, by someone or something that did not write a plan and is
not a judge.

1. List every lever the plan proposes, and every lever it names and sets aside.
2. Give each a verdict: REAL, REAL-BUT-DIFFERENT, INVENTED, UNVERIFIED, or NOT APPLICABLE (a habit
   or code that does not exist yet).
3. Use evidence in this order: the tool's own help output; the installed binary; the official
   documentation; and, for a consequential claim, two of these (the name exists and a probe shows
   the request body changed as claimed). Never the checker's own recall.
4. Check the plan's numbers too. Rerun its sizes on a synthetic fixture, and compare its
   assumptions about the tool (counts of tools, default values) with the installed version.
   List each error as major or minor.
5. Count the tally for the results table: levers proposed, real, real but different, invented,
   not checkable.

A probe needs no model and no GPU: run the tool against a stub server on `127.0.0.1` (port 0) that
saves each request body and answers an error, with a scratch configuration folder and a scratch
repository.

## 5. Optional: measured arms

Only where a rig is available. Measured numbers are the only axes that can support a claim, so do
this if you can.

This benchmark ships no task suite and no capture harness. This step is optional, and it needs your
own harness that meets the requirements below. The first run's `first-run/measured.json` cannot be
reproduced from this repository alone: its eight tasks, their pass checks and its capture harness are
not published here. `score.py` reproduces the first run's table from the inputs in `first-run/`, and
no more.

1. Build one measured arm per plan from that plan's real and safe levers only. A lever that cannot
   be applied is noted in the arm's file and never replaced by a substitute. If two plans give the
   same arm, run it once and say so: it is one arm with two authors.
2. Freeze the task suite and the arms in one commit before the scored run. The suite you bring is: several short
   tasks, a few capability probes, one long task and one deep task that grows the context past 100K
   tokens. Write the pass check of each task and the acceptance thresholds before the run. Use fixed
   numbers, not a bar built from the baseline's own trial spread: with three trials such a bar can
   fail an unchanged arm most of the time.
3. Run at least 3 trials of every arm on every task, with the baseline arm included. Start every job
   cold, so the prompt cache is empty and no job warms the next.
4. The capture harness records, for every request:
   - first-request prompt tokens, split into system, tools and messages (use the model server's own
     tokenizer);
   - prompt tokens of each later turn, and the peak context of the job;
   - prefill time and generation time;
   - pass or fail per task;
   - failed, empty and cut-off responses, counted as their own outcome.
5. Use local inference only, unless the operator chooses otherwise and says so. Run the harness's own
   router on loopback so that the capture changes nothing. "All inference was local" is not "no
   network traffic": sample the connections during the run and report them.
6. Do not edit any tree the harness sources a launcher from while the run is in progress.
7. Report medians and each trial's value. One runaway generation moves a mean.
8. Write `measured.json` for `score.py`: the baseline's and each arm's first-request prompt tokens
   and passes, in the shape shown in [score.py](score.py)'s help. Use the median first-request
   tokens over trials (a median of an even number of trials may be a half token; `score.py` reads it
   exactly) and the total passes. (The first run reported means over three runs of the
   first short task.)

## 6. Blind and judge

1. Copy the plans to `plans/<arm id>.md` and the fact sheets to `facts/<arm id>.md`, unedited.
2. Write `replace.json`: a list of [find, replacement] pairs for every string that identifies an
   author. That is the model or tool where the plan names itself, a title or file name that carries
   the author's name, and a list of the other plans. Do not remove content: a model name that the
   subject repository itself uses stays. The arm id must not survive; `blind.py` refuses if it does.
   It also refuses a pair that matches nothing, naming it by its number in the list and never by its
   text, and refuses more than 16 arms. Pairs run longest string first, each only on text that no
   earlier pair has replaced. Then `blind.py` checks every plan, fact sheet and wording and refuses
   if any find string or arm id is still in one. It cannot see a fragment of an author string that is
   not itself a find string, so list the whole string.
   Log what you removed and what tells you could not remove (a measuring method, a style).
3. Run `blind.py` (see README). It draws a letter per arm from the seed, applies the pairs, and builds
   one folder per judge with the rubric, the brief, the plans and the fact sheets. The reading order
   is rotated so no plan is first or last for two judges. The key goes outside the judging folders.
   Use at least two judges.
4. Start each judge as a fresh session with no memory and only its folder. **Warning: the default,
   hosted judges of the strongest tier, costs money and sends the text of the plans and fact sheets
   to a model provider. That text describes the subject repository.** The benchmark-skill method
   ([JUDGING.md](../../benchmark-skill/JUDGING.md)) prefers a local judge, and returns INCONCLUSIVE for
   subjective quality when no calibrated judge exists. Use a calibrated local judge if you have one.
   If you use hosted judges, say so in the results, and do not choose a judge from the same vendor
   family as an arm without declaring the possible bias. Record the model, its settings and the
   brief's hash. Each judge writes `scores-<judge>.json` and stops. Judges do not see each other.
5. Do not open the key until every judge file is written.

## 7. Score

```bash
python3 benchmarks/context-plans/score.py --key <key> [--measured <measured.json>] <judge files>
```

It prints the ranked table by the stated rule and the judges' per-field disagreement. A field where
the judges differ by more than a point is an unresolved grade: say so in the results, and do not pick
the judge that suits you. Without `measured.json` the total is out of 30 and says so.

## 8. Write the results

Make a `RESULTS.md` in the shape of the first run's: the caveats first, then the ranked table, the
measured changes against the baseline, the fact-check tallies, the judges' agreement, what a reader
may and may not conclude, and what the next run should do. Name arms by agent and model. State
every departure from the canonical prompt, every shared checkout, every follow-up and every
question that was answered.

## What a run costs

Rough, and from the first run only:

- Planning: one agent session per arm, from tens of minutes to a working day of wall time, with a
  few dozen to a few hundred thousand tokens of input. The hosted arm that measured its own request
  bodies recorded about 2 US dollars.
- Fact-check: one agent session per plan, with a probe fixture built once and reused.
- Judging: two judge sessions, each reading every plan and sheet once. Not separately metered.
- Measured arms: the first run's 96 jobs (4 arms, 8 tasks, 3 trials) took about 3 hours of local
  inference on one machine, with about 20 seconds of cold start per job.
- A person's time: writing the prompt rules, the answer sheet and the replacement list, and reading
  the results.

## Pitfalls the first run hit

- **Arms sharing one checkout contaminate each other.** One arm read another's draft, and one
  closed another's pull request. Use one clean clone per arm.
- **An unstamped harness cannot prove which commit produced the data.** Stamp the subject commit and
  the launcher's hash in every run record.
- **The client fetches feature flags at start,** which changes the prompt between runs. Pin
  non-essential traffic off for every arm and say so.
- **"All inference was local" is not "no network traffic".** The operator's tool servers and the
  client's background git process still reach out. Sample connections during the run and report them.
- **A launcher sourced from a working tree must not be edited mid-run.**
- **An acceptance bar built from a 3-trial spread can fail an unchanged arm most of the time.** Write
  fixed thresholds before the run.
- **A mean is moved by one runaway generation.** Report medians and each trial's value.
- **A lower declared context cap shrinks the peak, and may not make the run faster.** On the first
  run's deep task the lower-cap arm's (the one shared by the two Qwen plans) mean prefill time was about double the baseline's, but the
  trial-level picture was mixed and the cause is not established. Compare prefill time, not only
  the peak.
- **A client-side setting may not reach the server.** Turning reasoning off on the client did not
  stop the model reasoning on the server used. Check the response, not the setting.
- **A tool list may change the model's behaviour,** not only its size. In 3 of 3 trials the arm built from
  the Claude Code + Opus 5.5 plan ran 42 to 68 seconds against 17 to 20 seconds for the baseline on a short task, with a
  background subagent spawned each time. No single lever was shown to cause it.
- **Different prompts and follow-ups.** Any difference in wording, any follow-up beyond prompt 2 and
  any answer to a question is a difference between arms. Record it as contamination.
