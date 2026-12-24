# Experimental design and decisions

There is no universal “best” prompt benchmark. Choose outcomes that represent the
actual work; a decisive result is conditional on the task distribution, model,
harness, graders and resources tested. The methods below combine established eval
practice with a deliberately conservative decision rule.

## Freeze before looking

Record A/B instruction files and required references, independently authored task
inputs, grader code/rubric, success threshold, critical gates, model/harness pin,
repetitions, test budget and decision margin. Keep prompt optimization on development
cases; use held-out cases only for the final comparison. A new candidate developed
from those failures needs a new holdout. Do not keep sampling until a favorable
confidence interval appears: fix the sample size or preregister a valid sequential
procedure. `score.py` uses a fixed sample; § Efficient design is the preregistered
sequential procedure.
After a run, any change to a case, answer key, grader or prompt contract voids every
earlier score of every arm, the control included. Rerun all arms as a new run; never
mix scores from before and after the change.

Construct a coverage matrix for ordinary inputs, boundaries, refusals/permissions,
adversarial inputs, known regressions and costly failures. Include inputs where the
skill should change nothing, graded on the output staying as it should; they catch a
version that applies its rules where they do not belong. Test the grader with bad,
good and differently worded valid outputs. A no-instruction or weakened-prompt control
should expose checks that pass without the intended behavior. These development
controls do not become independent held-out observations. For the sensitivity gate,
score the control on the frozen suite as its own experiment, with the control as arm
`a` and A as arm `b`: the observed paired effect `(w-l)/n` must exceed the margin.
The scorer takes the control's passed cases and A's outcomes from the scored run; that
equals the paired effect of the control experiment when A's outcomes are the same in
both runs.

Keep purposively selected safety cases in the `gate` split: they can block promotion
but are excluded from the representative `test` sample and its uncertainty estimate.
Task families, paraphrases of one request, samples from one document and repeated
trials are dependent. Put them in one cluster. Use independent clusters drawn from
the declared population for general claims. A curated challenge suite is useful for
finding regressions but does not itself license a population confidence statement.

## Primary metric and uncertainty

The bundled scorer supports a binary, reliable-success endpoint. A cluster passes
for an arm only if **every case and every trial in that cluster passes**. Thus it
measures reliability of the specified task bundle at the specified repeat count,
not average per-response accuracy. Give clusters equal weight; do not casually mix
large and small bundles. Use a different preregistered estimator if a different
business metric is primary; do not force arbitrary numeric quality scores into this
endpoint after seeing them.

Let `n` be independent test clusters, `w` clusters passing only B, and `l` clusters
passing only A. The paired effect is `(w-l)/n`, positive favoring B. Calculate exact
Clopper–Pearson intervals for `w/n` and `l/n`, each at confidence `1-alpha/2`, then
subtract endpoints: `[Lw-Ul, Uw-Ll]`. A union bound gives at least `1-alpha` coverage
under independent, identically sampled clusters. This is conservative; it is our
construction, not a formula prescribed by NIST. It avoids zero-width bootstrap
intervals when every observed difference is zero. Repetitions never inflate `n`.

Choose margin `m > 0` from the smallest consequential quality change before the run.
For illustration, `m=0.05` means five percentage points of cluster reliability; it
is not a universal default worth accepting without thought. When no cluster is passed
by only one arm, the bound has half-width `1-(alpha/4)^(1/n)`. At alpha .05, at least
86 independent all-tied clusters are needed to fit within ±.05. This is a best-case
precision calculation, not a general power analysis. Each cluster passed by only one
arm widens the interval, so more clusters may be needed.

**The null hypothesis is that B does nothing.** A gain is shown when the interval of B minus A lies entirely
above 0, and a loss when it lies entirely below 0, for every claim; for a new skill A is no skill. Equivalence
keeps the margin. A claim of the same behaviour at lower cost takes its margin from A's effect over the control
(§ Same behaviour at lower cost). The verdict says
that B helps, not by how much, so always report the effect and its interval beside it.

## Verdict precedence

Apply the first step that matches; exactly one does. "Interval" means the paired
interval above. The scorer applies all ten steps. It needs a context file for steps
5 to 7 (RUNNING.md § Gate evidence); a step whose evidence is absent is named in the
report's `unchecked_gates`, and the agent applies it from this file and overrides the
scorer's verdict when it matches. An empty output, or one that ends for any reason
but a normal stop, makes the run INVALID (step 1).

1. Missing/duplicate/extra trials, malformed grades, truncation, an empty or blocked
   output, environment drift, incomplete runs, or a ceiling rate at or below `2m`
   (the default ceiling rate fails this when `m` is one third or more): **INVALID**.
2. With validated graders, a critical test that passed all A trials fails any B
   trial: **REGRESSION**, an observed release-gate failure, not a population
   significance claim. An unvalidated grader cannot justify that verdict.
3. Without validated graders, frozen holdout, representative independent sampling
   from the suite's declared population, or the predeclared minimum cluster count:
   **INCONCLUSIVE**. Still report observed improvements/losses on the suite.
4. Interval entirely below 0: **REGRESSION**, for every claim, inside the margin or not. A
   negative estimate whose interval reaches 0 does not block. In the efficient design the
   full-B claim's upper end counts as below 0 only when the exact paired test agrees
   (§ Efficient design, Analysis).
5. A ceiling or floor effect (§ Ceiling and floor effects) on a suite that is not the
   last allowed suite: **INCONCLUSIVE** with `next_step` "run the next rung". The last
   allowed suite is the one run when the rung cap is reached, or when no remaining
   declared rung meets its calibration target. A floor effect on the last allowed suite:
   **INCONCLUSIVE**, reason "floor effect". A ceiling on the last allowed suite goes on
   to step 6, and the report names the ceiling.
6. An earlier suite of the ladder showed an observed paired effect below `-m`:
   **INCONCLUSIVE**, and the report states that loss.
7. A does not beat the control by more than the margin (the sensitivity gate):
   **INCONCLUSIVE**, reason "skill not visible". A new skill skips this step: its A is
   the control. For a claim declared `non_inferior` the gate is M1 above 0 instead, and
   without the control the reason is "control not run".
8. Interval entirely above 0: **IMPROVEMENT**, provided B meets the quality floor,
   passes every critical case and, in the efficient design, is worse in no stratum
   (§ Efficient design, Strata). This comes before step 9, so an interval above 0 and
   inside the margin is an IMPROVEMENT, with the reason "small gain".
9. For a claim declared `non_inferior`: lower end above `-M2`, **NON_INFERIOR**, with the
   provisos of step 8. For any other claim: interval entirely inside `[-m,+m]`,
   **NO_MEANINGFUL_CHANGE**, provided B meets the quality floor and passes every critical case.
10. Otherwise: **INCONCLUSIVE**, with the reason "ceiling" when the suite is at one.

The quality floor is an additional observed acceptance gate, not a confidence bound
on absolute success probability. Two equally poor variants do not receive a promotion
verdict. Exact text equality, paired score equality and practical equivalence are
separate measurements. Report latency/tokens separately; an efficiency-only promotion
requires a predeclared cost objective after quality non-inferiority is established.

Use one primary endpoint. Treat subgroup breakdowns as descriptive unless simultaneous
testing/multiplicity control was planned. Do not pool runs with different pins.

## Same behaviour at lower cost

A shortening, a cheaper model or any change meant to keep behaviour and cost less claims that B keeps most of
A's effect. Before the run, set `non_inferior` to true in `decision` and declare the saving: what is measured
(tokens, sessions, latency or money) and how large it must be. The margin is not declared. It comes from the
strength of A's own effect, by the fixed-margin (95-95) method of clinical non-inferiority trials (FDA 2016,
§ Source basis):

- **M1** is the lower end of the interval of A minus the no-skill control, at the level of the interval of B
  minus A: with one look and one suite, the lower end of a 95% interval. The control runs on the scored cases,
  paired with A, so M1 comes from the same suite. In the efficient design M1 counts as above 0 only when the
  exact sign test on the cases that only one of A and the control passed agrees.
- **M2 = (1 − f) × M1** is the largest loss allowed. f, `preserved_share` in `decision`, is the share of A's
  effect that B must keep: 0.5 unless another value from 0 to 0.5 is declared before the run. A share above 0.5,
  or below 0, makes the run INVALID. Above 0.5, M2 leaves the interval of B minus A almost no room, so the rule
  rests on that interval alone, which is a little too loose in small suites: in the review a B that kept exactly
  a declared share of 0.9 or 0.95 passed about 4% of the time, against the 2.5% allowed. Up to 0.5 the proof
  holds the level ([proof/REPORT.md](proof/REPORT.md) § (h)).
- **NON_INFERIOR** when M1 is above 0 and the lower end of B minus A lies above `-M2`. IMPROVEMENT passes too.
  Then the saving must be measured.
- **REGRESSION** when the whole interval of B minus A lies below 0, inside M2 or not, as for every claim
  (§ Verdict precedence, step 4).
- **No claim** when M1 is at or below 0: A has shown no effect to keep, so the verdict is INCONCLUSIVE, "skill
  not visible", or "control not run" when the control is missing.
- The margin `m` (0.10 by default in the efficient design) is a different threshold and plays no part in this
  claim's pass or block. It still sets the floor, ceiling and earlier-loss gates of every claim, and the
  sensitivity gate and equivalence of the other claims.

M1 and B minus A share A's runs, so they are correlated. The rule passes when `(B − A) + (1 − f)(A − control)`
lies above the half-width of B minus A plus (1 − f) times the half-width of A minus the control. The standard
error of that sum is never larger than the standard error of B minus A plus (1 − f) times that of A minus the
control, whatever the correlation, so in large suites the rule holds its level. The synthesis method's single
interval uses the smaller standard error, so the two-interval rule is the stricter of the two, as the FDA
guidance says of independent estimates. The bound is a large-sample one: in a small suite with extreme rates the
level can slip (in the review, 4.6% at 20 cases with A at 99.9% and B exactly opposed to the control, a suite no
calibration would pick). In the proof a B that keeps exactly the declared share, from 0 to 0.5, passed at most
0.65% of the time, and a B equal to A was blocked by an interval below 0 at most 2.5% of the time (4.4% with the
stratum rule). Against the old fixed margin of 0.10 it needs about twice the cases when A beats the control by 20
points, about as many at 30 and a third at 50; at 10 points neither rule reaches a pass within 800 cases.
[proof/REPORT.md](proof/REPORT.md) § (g) has the cases needed and § (h) the shares and the block for every claim.

`score.py` takes the control from `control_passed_case_ids` (RUNNING.md § Gate evidence) and builds M1 from the
same union of exact binomial bounds as its interval of B minus A. In the efficient design, keep `control_fraction`
at 1.0: a subsample gives a smaller M1. A stratum whose interval lies wholly below 0 also blocks NON_INFERIOR
(§ Efficient design, Strata). Calibrate to the band for a same-behaviour claim (§ Ceiling and floor effects) and
size with `plan` given `non_inferior` (§ Efficient design, Size it).

## Ceiling and floor effects

A ceiling effect is a suite on which arm A passes so much that B has almost no room to
do better. B can still lose clusters A passed, so such a suite can show a regression
and, with enough clusters, bound a loss, but it cannot show a gain larger than one
minus A's rate. A floor effect is the
mirror: A passes so little that B has almost no room to do worse, so a regression
cannot show. Either one triggers a new suite, harder or easier, by the procedure
below, without tuning to results already seen. The scorer applies these rules when
it is given the ceiling rate, the ladder position, the earlier suites' effects and the
control run. They can only block an IMPROVEMENT, so they never add a false one.

**Detect.** Before the first run, freeze a ceiling rate. The floor rate is `m`; it is
not a free choice. Both are compared with arm A's reliable-success rate: the share of
`test` clusters in which every case and every trial passed for A (the scorer's
`a_success_rate`). The frozen ceiling rate must exceed `2m`; otherwise too little room
is left between the floor rate and the ceiling rate. With the default ceiling rate, that means `m`
below one third.

- Ceiling: A's rate at or above the ceiling rate. The default is the lower of 0.90
  and `1-m`. B can win only clusters A failed, so the paired effect cannot exceed one
  minus A's rate, and a gain that small takes many cases to show. A lower rate may be
  frozen; a higher one needs a stated reason.
- Floor: A's rate at or below `m`, or every arm, the control included, failing every
  `test` case. At or below `m`, a loss larger than the margin cannot show: B can
  lose only clusters A passed, so the loss cannot exceed A's rate. A smaller loss whose
  interval lies below 0 is still a REGRESSION, at step 4, before this gate. Since the
  ceiling rate exceeds `2m`, a suite cannot be at both.
- An A between the two that fails the sensitivity gate is not a floor effect. The
  verdict is INCONCLUSIVE with the reason "skill not visible", and the suite is not
  made easier: stepping down until the skill shows would tune the suite until the
  skill looks useful.

At every suite, report the cases every arm passes, the control included, as
non-discriminating. They stay in the frozen suite and its estimate; dropping them
after the run would be editing the suite.

**Declare the ladder and each rung's population.** Before the first run, the frozen
plan lists the rungs in order. Each rung names its mechanism, or a fixed combination
of mechanisms, and its target population as a rule, for example "fix commits in this
repository from 2024 on that touch two or more source files". The plan also lists
the steps down for a floor effect. Choose by mechanism, never by which cases B passed
or failed. The default order of mechanisms, to be reordered before the first run
where the skill calls for it:

1. Cases rebuilt from the skill's real past failures: corrections, review findings
   and bug reports recorded before this experiment began, and the fixes that
   followed. B's failures in this experiment never qualify.
2. For code, hidden behaviour: the visible tests cover part of the documented
   behaviour and hidden checks cover the rest. The task says the visible tests are
   incomplete, so the agent is not graded on a hidden reading.
3. Several of the skill's rules in one case.
4. Longer or messier inputs: more files, more context, distracting material.
5. Reliability across repeats: more trials per case, all of which must pass. The
   scorer already counts a cluster as passed only when every trial passes.

A rung's cases are a representative sample of its own population: drawn at random,
with a recorded seed, from the pool its rule defines, or written to the rung's frozen
specification by an author independent of the variants. The pool excludes every case
used in an earlier suite, `gate` cases included, since past real failures feed both
the gate cases (§ Rewrites and compactions) and the first mechanism. A rung's verdict
is a claim
about that rung's population only, never about the first suite's. A hand-picked set
is a curated challenge suite: it can supply `gate` cases but cannot carry a rung's
verdict (§ Freeze before looking).

**Find the difficulty first, on development cases, without B.** Declare at least three
levels of difficulty; each is a rung. Write a level's development cases only when you
reach it, from its population, by an author who has seen no output of B, for example a
fresh subagent given only the frozen plan. Never run B on them, and never use the
A-against-B outcome of any suite.

- Target: A, the arm that plays baseline (no skill for a new skill), passes 20 to 60% of
  the cases. A gain of any size then needs at most 1.5 times the fewest cases possible; at
  80% it needs about twice as many and at 90% about four times. For a claim of the same
  behaviour the target is the mirror image, 40 to 80%, because a loss is a gain read
  backwards; its upper end is the cheapest.
- Order: the cheapest model first (Haiku, then Sonnet, then the production model), from
  the middle level, with 30 cases and one run of A each. Go harder above the target and
  easier below it. Take the first model and level that meet it. For a change to a skill
  run the control there too: A must beat it by more than the margin, otherwise go on.
  `plan` refuses calibration results of a change without it.
- Choose whole levels, never single cases by how A did. Some cases A failed by bad luck,
  so a B that does nothing beats that score. The scored run uses new held-out cases of
  the level and runs A again.
- With 30 cases the baseline is known only to about plus or minus 18 points. That is
  enough to choose a level. Size the run for the measured rate and for both ends of that
  range, and take the largest size. Use 0.15 for a lower end below it: at or below the
  floor rate no size decides. When `plan` finds no size it says why: `futility` or
  `interval` asks for more cases, any other reason for another level.
- When no level meets the target, take the nearest one between the floor rate and the
  ceiling rate and pay for the extra cases. When there is none, do not run B: declare
  other levels and calibrate again.

Record every calibration attempt. Attempts do not use up a rung, because B never runs on
them. After a ceiling or floor effect in a scored suite, go to the next level that meets
the target; when none is left, decide the last suite run by step 5 as if it were the last
allowed suite.

**Run each rung as a new experiment.** Never edit, regrade, trim or extend the
saturated suite. Its cases and outputs become development evidence. The next rung's
held-out cases are new, drawn or written by an author who has seen no output of the
saturated suite and no output of B. Freeze and commit them before the run, record the
run as a new one, and rerun the sensitivity gate on the new suite; an earlier gate
result does not carry over. Stop at the first suite that returns REGRESSION,
IMPROVEMENT, NON_INFERIOR or NO_MEANINGFUL_CHANGE. After an INCONCLUSIVE one the next declared suite
may run, on the same level when that still meets the target. An INVALID run
does not end the ladder: fix the cause and rerun the same suite as a new run, which
does not use up a rung. Once an earlier suite has shown an observed paired effect
below `-m`, a later rung can return only REGRESSION or INCONCLUSIVE, so the agent may
stop there and report INCONCLUSIVE with that loss instead of climbing on.

**Split alpha over the declared suites.** The ladder is a preregistered multi-stage
procedure, the kind § Freeze before looking allows in place of a fixed sample. Each
suite is one more chance of a false verdict, so score each one at alpha divided by the
number of suites declared before the first run, run or not. Then the whole ladder stays
at alpha, by the union bound. `efficient.py` does it from `suites` in `decision`, for
`plan` and for `analyze`; for `score.py` set `alpha` to the quotient yourself. Report the
number of suites declared and run.

**Cap the rungs.** Declare one suite by default, because calibration has already found
the level, and three at most. Two declared suites need about 20% more cases each, three
about 30%. Each rung also costs a new held-out set and a full run, and climbing without
a cap becomes a search for any difference, which is optional stopping by another name. A
change that used up its suites gets no new ladder; a revised change does. The
headline verdict comes from the final suite through § Verdict precedence; its step 6
keeps a loss seen on an earlier suite from being washed out by a later one. Report
every earlier suite by rung number with its population, interval and what it shows
for that population. An interval inside `[-m,+m]` on a ceiling suite does establish
that B loses no more than `m` on that population; it cannot show a gain larger than
one minus A's rate. On the last
allowed suite, a ceiling goes through steps 6 to 10 as usual: NO_MEANINGFUL_CHANGE or
NON_INFERIOR when the interval fits, and IMPROVEMENT when it lies above 0. When step 10 applies, the
reason is "ceiling", stated with the number of clusters only one arm passed and the
interval half-width: no regression was established at this difficulty, which is not
equivalence.

**Floor effects.** When every arm, the control included, fails a case, suspect the
answer key or the grader first. Put the reference answer or fix through the grader and
read the transcripts. A fault found there is a grader or key change, which voids every
earlier score; fix it and run anew. Only a case whose key holds is truly hard. When
the suite has a floor effect, check the graders the same way, then take the declared
step down by the same procedure: calibrated on development cases with the control and
A, with new held-out cases, counted against the same cap.

## Efficient design

Run it when a session is the unit of cost; [proof/REPORT.md](proof/REPORT.md) has its error rates, power
and savings. It measures one run's pass rate, so keep the fixed design when the claim is that every repeat
passes, and for the local Ollama runner. Verdict vocabulary and the order of § Verdict precedence are unchanged.

**Outcome.** One run per case and arm; the case is the cluster. The effect is the difference in the
probability that a run passes, averaged over the declared mix (`mix`, stratum weights; default the share of
cases per stratum). The margin applies to that difference, not to "all trials pass".

**Analysis.** In each stratum, least squares of pass on the edit indicators with errors clustered by case;
stratum effects combine with the mix weights. The interval uses the Student t quantile with Satterthwaite
degrees of freedom. A stratum's variance is never below the exact all-tied bound (no difference seen in `g`
cases bounds the chance of one by `1-level^(1/g)`), so a run of ties cannot give a zero-width interval. A
design the cases cannot fit is not estimable, and no look decides on it. Alone, the t interval lies above 0 a
little too often when B does nothing, so the full-B claim's lower end is reported as 0 unless the exact paired
test (a sign test on the cases that only one of A and B passed) rejects at the same level, and its upper end
likewise unless the test rejects in the other direction. A stratum whose mix
weight exceeds its share of the cases counts as if four more of its cases had differed: a small one often shows
no loss where there is one. Give a stratum cases in proportion to its weight and nothing is added.

**Strata.** `analyze` prints the effect and interval of every stratum, at a one-sided level of alpha divided by
the number of strata. A stratum whose interval lies entirely below 0 blocks IMPROVEMENT and NON_INFERIOR, reason
"B is worse in stratum"; by chance that stops a harmless change less than 5% of the time. At an early look either verdict also
waits while a stratum's observed effect is below `-m`. Ten cases show that a stratum broke completely, and it
takes about twenty to show that half of it did; with fewer, put behaviour that must survive into gate cases.
A harmed stratum inside the overall margin can still pass: in the reviewer's measurement, 40 of 200 cases losing 30
points passed 9% of the time, and 20 of 420 cases half broken passed 14%.
It does not block NO_MEANINGFUL_CHANGE, which passes no claim.

**Edits.** When B bundles separable edits, each edit is a factor, on or off. Arms are every combination or a
fraction (`"generators": {"e3": ["e1", "e2"]}` sets e3 to e1 xor e2). `schedule` prints each main effect's
aliases: interactions it cannot be told from. Per-edit effects are assumed to add. Every case runs arm A
(all edits off) and arm B (all on), plus a seeded, balanced subset of the other arms so that the total is
`arms_per_case` (default the number of edits plus one). The full-B claim, the one that decides merging, is
the difference between those two arms alone, so no interaction can move it; a design without the all-on arm
is refused. The per-edit claims come from one model over all runs. The full-B claim has level alpha; each
edit's claim has alpha divided by the number of edits. With one edit this is A against B. Each edit's claim has
no exact test. In the proof a harmless edit was a REGRESSION 1.2% of the time on average, against its level of
1.25%, and at most 1.9% in one row; with two edits, one of the three claims blocked a harmless B at most 4.6% of
the time, within the 5% of the three levels together ([proof/REPORT.md](proof/REPORT.md) § (h)).

**Control.** The control runs on every case by default (`control_fraction`, default 1.0), next to arm A,
which every case runs. It feeds step 7: the observed gap, A minus control averaged over the mix, must
exceed the margin, as in the fixed design, and for a `non_inferior` claim it gives M1 instead. A smaller `control_fraction` runs the control on a seeded
subsample of each stratum, so the gap is noisier and a subsample can open or close the gate by chance; a
stratum with fewer than two control runs so far is INCONCLUSIVE at that look, reason "control not run".
For a new skill set `a_is_control` in `decision`: A is no skill, no separate control runs and step 7 is
skipped. An experiment keeps the rules it was frozen under: score it with the `efficient.py` or `score.py` of
its freeze, never with a later copy.

**Looks.** Freeze the look fractions (default 0.4, 0.7, 1.0). Cases run in the seeded order `schedule` prints,
strata interleaved. Gate cases run first, A and B with `gate_trials` runs each (default 2): step 2 stops the run
there. At each look the one-sided level per direction is the increment of the Lan-DeMets O'Brien-Fleming spending
of alpha/2 (alpha already divided by `suites`), so by the union bound each direction's false-verdict chance stays
below alpha/2. Apply § Verdict precedence at that level. Stop only for a decisive verdict (REGRESSION, IMPROVEMENT,
NON_INFERIOR, NO_MEANINGFUL_CHANGE) or futility: the chance of a decisive verdict at the last look, taking the current estimate
as the truth and, for a `non_inferior` claim, the current M2 as the margin, is below `futility` (default 0.05). A claim keeps the verdict of the look that decided it. Steps 5 to
7 blocking at an early look do not stop the run. Any other stop, or an unplanned look, voids the error rates.

**Models.** Subjects run on the model that calibration chose, and the verdict covers that model on that level's
population. When production uses another model, run that model too, as its own `efficient.py` experiment: a copy of
the experiment file with `production` set to true in `decision`. The run then has one look and no control, and it
is not a suite of the ladder, so alpha is not split. An interval of B minus A entirely below 0 is a REGRESSION
there and blocks the PR. No other valid verdict blocks; an INVALID run, or one with unmet attestations, has to be
run again. `analyze` prints the effect and interval, and says that the gain is not shown on the production model
unless the verdict is IMPROVEMENT. Report both. A stratum that B makes worse is printed but does not block there.
The run has no control and so no M1: `non_inferior` has no effect there, and only an interval below 0 blocks.

Give that run 101 cases, 202 sessions. A real loss of 20 points then blocks at least 80% of the time, at the worst
baseline tried (A at 60%), and a B that does nothing is blocked less than 2% of the time. Smaller losses can pass:
at its worst baseline a loss of 15 points passes 45% of the time, one of 10 points 73% and one of 5 points 91%.
When the suite has fewer cases, add fresh ones of the level; when it has more, set `subsample` (`fraction`,
`seed`). [proof/REPORT.md](proof/REPORT.md) § (e) compares the rule with others.

**Size it.** Before any paid scored run, `efficient.py plan` simulates the design from pilot rates (A and control
rate per stratum, case heterogeneity as an intraclass correlation, expected effect per edit and stratum) and
prints, per candidate number of cases, the chance of the expected verdict, the sessions and the cost per model. Any
expected gain asks for IMPROVEMENT, so the size is the one that rejects "B does nothing", and any expected loss
asks for REGRESSION; with `non_inferior` it asks
for NON_INFERIOR or IMPROVEMENT, with the control's sessions counted. When the pilot rates leave no margin that B's
expected effect could clear, A no better than the control or B's loss at least `(1 − f)` times A's gap over it,
it prints `no_size` without simulating. The size holds for
`analyze` only; `score.py` needs about 1.6 to 1.8 times as many cases for the same gain. Give it the calibration
results, cheapest model first, and it names the one to use. `min_clusters` applies to the planned cases, not to the
number run when a look stops early: fewer planned cases than `min_clusters` is INCONCLUSIVE (step 3). A ceiling
rate at or below twice the margin is INVALID (step 1).

## Rewrites and compactions

A rewrite or compaction of a skill must keep its behavior, so A is the current text
and B the edit. Write and commit the cases before editing B, and pin A to that commit.
Prefer an author who will not edit B: whoever knows the cases can shape B to pass them.

One case per rule is necessary but not sufficient, because those cases come from the
text and test what its author thinks the rules are. Add gate cases rebuilt from the
skill's past real failures: corrections, review findings and bug reports. A useful
weakened control is A with the rule under test removed; a case that still passes
then tests the model, not the skill.

## Source basis

- [Anthropic: Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
  distinguishes tasks, trials, graders, transcripts and actual outcomes; recommends
  appropriate code/model/human graders and separate capability/regression suites.
  It also defines eval saturation, separates passing at least once in k trials from
  passing all k, advises starting from tasks drawn from real failures, testing where a
  behaviour should not occur as well as where it should, and reading transcripts to
  know whether graders work.
- [Anthropic: A statistical approach to model evaluations](https://www.anthropic.com/research/statistical-approach-to-model-evals)
  supports clustering standard errors on the unit of randomisation, paired
  differences between two systems on the same questions, and a power analysis to
  judge whether an eval can detect the difference sought.
- [Anthropic: Writing tools for agents](https://www.anthropic.com/engineering/writing-tools-for-agents)
  supports evaluation tasks built from realistic uses, each paired with a verifiable
  outcome, held-out test sets against overfitting, and reading raw transcripts.
- [Anthropic: Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)
  supports a no-skill baseline and testing with each model the skill will run on.
- [Anthropic skill-creator](https://github.com/anthropics/skills/blob/main/skills/skill-creator/SKILL.md)
  runs each case with and without the skill or against a snapshot of the old version,
  flags checks that pass regardless of the skill, and tests description triggering
  in a separate loop with its own held-out queries.
- [Aider: the polyglot benchmark](https://aider.chat/2024/12/21/polyglot.html)
  replaced a code-editing benchmark that was saturating with a new, harder problem set,
  the precedent for answering a ceiling with a new suite.
- [METR: Measuring AI ability to complete long tasks](https://metr.org/blog/2025-03-19-measuring-ai-ability-to-complete-long-tasks/)
  orders tasks by the time an expert needs and shows success falling along that
  scale, the idea behind an ordered difficulty ladder.
- [Hamel Husain and Shreya Shankar: evals FAQ](https://hamel.dev/blog/posts/evals-faq/)
  supports reading traces before building checks, binary pass/fail checks, and
  validating a model judge against human labels on held-back data.
- [Eugene Yan: Evaluating the effectiveness of LLM-evaluators](https://eugeneyan.com/writing/llm-evaluators/)
  reports position bias in model judges and favours pairwise comparison for
  subjective quality, the reasons for order reversal in [JUDGING.md](JUDGING.md).
- [Inspect](https://inspect.aisi.org.uk/) runs untrusted model code in a container or
  similar sandbox, the boundary JUDGING.md draws for executable graders.
- [OpenAI: Evaluation best practices](https://developers.openai.com/api/docs/guides/evaluation-best-practices)
  supports task-specific datasets, continuous evaluation, human calibration and
  pairwise/rubric approaches. Provider tooling is optional; the evaluation principles
  apply to local models too.
- [NIST TN 2106, Comparing Instruments](https://nvlpubs.nist.gov/nistpubs/TechnicalNotes/NIST.TN.2106.pdf)
  discusses paired comparisons, uncertainty and equivalence testing with a prespecified
  indifference zone. Its measurement-instrument examples motivate the logic here;
  their specific distributional formulas must not be copied onto incompatible metrics.
- [FDA (2016), Non-Inferiority Clinical Trials to Establish Effectiveness: Guidance for Industry](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/non-inferiority-clinical-trials)
  defines M1 (the control's whole effect, typically the lower bound of the 95% interval of the historical
  effect, § IV.A) and M2 (the largest acceptable loss, at most M1). Its example rules out the loss of more than
  half of M1. § III.E shows that the 95%-95% method's standard error, SE_H + SE_N, is always larger than the
  synthesis method's, sqrt(SE_H² + SE_N²), so the 95%-95% method is conservative.
- [NIST AI 800-3, Statistical Models](https://doi.org/10.6028/NIST.AI.800-3)
  explains how assumptions about benchmark sampling affect uncertainty estimates.
- [SciPy exact binomial interval documentation](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats._result_classes.BinomTestResult.proportion_ci.html)
  identifies the Clopper–Pearson construction used for each marginal rate here.
- [Promptfoo configuration](https://www.promptfoo.dev/docs/configuration/guide/) and
  [Ollama provider](https://www.promptfoo.dev/docs/providers/ollama/) are established
  alternatives for projects already using that harness. Keep its adapters and assertions
  rather than migrating solely to use this skill; validate exported evidence before scoring.
