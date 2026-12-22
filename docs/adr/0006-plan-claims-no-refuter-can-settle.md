# ADR-0006: A plan claim no refuter can settle is decomposed, answered once, then blocked or tested

- **Status:** Accepted
- **Date:** 2026-11-19
- **Deciders:** repo owner, on issue #275 (decision recorded 2026-11-18)

## Context

At the plan gate of `workflows/sdlc-workhorse.js`, three refuters judged each load-bearing plan claim (see the amendment of 2026-12-09: one refuter now). A claim counted as proven only when a majority confirmed it. A claim with no majority either way (votes of "unverifiable", or a split) was treated like one refuted with evidence. The planner had no bounded way to answer it, and the blocker did not say what the verifiers found. The rule "unprovable = false" stays: such a claim must never enter the `VERIFIED PREMISE`.

## Decision

A claim that no refuter can settle goes through four steps, in this order.

1. **Decompose.** The script dispatches a `decompose` agent that builds an atom tree with the `atomic-decomposition` skill, and a separate `split-check` agent that must return "confirmed" before any atom is checked. At most 3 atoms are checked, one after another, in the skill's order. An atom under a branch that an earlier atom already decided is skipped and the trail names the deciding atom. A refuted atom refutes its branch; an unsettled atom is kept and reported, never dropped. A malformed tree (a root or parent `split` other than "all" or "any" included), a rejected split, a null reply or a throw leaves the claim unsettled with the reason in its trail. Each claim text is decomposed once per run. Atom refuters get an even-handed opening, as the `atomic-decomposition` skill asks: answer "refuted" or "confirmed" only on a run with its output, a quoted source or two independent sources, otherwise "unverifiable". They skip the memo of first-check verdicts.
2. **One answer round.** One `answer` agent, at the plan tier, sees every claim still unsettled and, per claim, answers it with evidence, withdraws it with a reason, or marks it "settled by test X". A claim text listed twice is answered once. An answer that lacks the field its action needs (evidence, reason or test) is no answer. Answers are re-checked by fresh refuters (three when this was written, one since the amendment) with the even-handed opening, skipping the memo. A rewording is checked, and reported to the builders, in its new wording beside the claim it replaces. A re-check that does not confirm leaves the claim unsettled or refuted. There is exactly one round per run: the branch that runs it always ends the plan loop.
3. **Evidence in the blocker.** Each claim left unsettled or refuted becomes its own blocker, `plan claim <status>: <claim>`, whose detail holds every vote, every atom and the answer. This holds on a reopens-requirements stop and on an unapproved last round too.
4. **Settled by test, last.** A claim marked "settled by test X" gets an id (T1, T2, ...), in claim order. The answer prompt and the red step both say the test must fail before the change exists. The slicer names the slice that writes it, that slice is built first, and its red step names the test. After the build the report shows `green` or `not green`. A planned test no slice carries goes to `mergeBlockedBy`.

The fallbacks run only on an approved review with no must-fix finding, and either on the last round or when no claim was refuted at its first check. Otherwise the plan is redesigned anyway and the fallbacks would be wasted. On an earlier round, a claim refuted by its atoms sends the plan back with the atom evidence, with no answer round.

Cost bounds: at most 3 atom checks per claim (each with one refuter since the amendment, three when this was written), plus one decomposer, one split checker, and one answer agent with one re-check refuter per answered claim (three when this was written). Every agent sets its model from `tiers`: the decomposer and split checker at the verify tier, the answerer at the plan tier.

## Rules that keep the gate honest

- A cached decomposition result is reused for the same claim text. A cached "refuted" always applies. A cached "confirmed" or "unsettled" applies only when this round's first check was also unverified, so it never overrides a fresh majority.
- Only a claim that stayed unsettled may be marked "settled by test". A claim refuted with evidence never takes that route.
- A claim confirmed by its atoms, confirmed after the answer round, withdrawn or marked for a test goes to `planClaims` and the builders' note, in claim order, never to a `VERIFIED PREMISE` block.
- A claim refuted at its first check on an approved last round is still deferred, as before. A gate that did not run still blocks `mergeReady`.

## Alternatives rejected

- **Apply the cache to rejected claims only.** A claim re-proved by fresh refuters can be held and never meet the cache, so a run builds on a claim its atoms refuted.
- **Apply cached results unconditionally.** A cached "confirmed" would override a fresh majority that refuted the claim.
- **Run the answer round as a new plan round.** That is a full redesign, review and extraction while the memo still replays the old verdict.
- **Let the decomposer settle its own atoms, or let the answer agent edit the saved plan.** The first has the split's author grade it. The second changes nothing the builders read, because they read the plan agent's returned JSON.
- **Run the fallbacks on every plan round.** It spends agents on a plan that is being redesigned anyway.
- **Tell the red-check agent the claim for the carrying slice.** It changes the RED gate, which stays unchanged for every slice.
- **Catch a spent token budget in the fallbacks.** Every later `agent()` call throws, including the retrospective's, so the extra code could not return anything.

## Consequences and residuals

- The decomposer and split checker share a tier and may share a blind spot.
- Since issue #361, every first check uses the same even-handed opening, so a plan claim nobody can check reaches the fallbacks instead of being refuted. Only a confirmed majority is held, so "unprovable = false" is unchanged. A blocking review finding (blocker, major or quality-standard) nobody can check blocks the merge as unadjudicated.
- The script does not compare the test the red step wrote with the test the claim named.
- A claim about behaviour that already exists can be marked for a test that passes at once; the prompts forbid it, but nothing checks it (issue #353 covers the RED gate).

## Amendment, 2026-12-09: one refuter per claim

`workflows/sdlc-workhorse.js` now gives every claim one refuter, on the correctness focus, instead of three refuters and a majority. This covers the first check, the atom checks and the answer-round re-checks described above. The rest of this record is unchanged and still describes the decomposition, the answer round and the blocker evidence.

- **Why:** cost. A re-score of 304 past claims that had three votes found that the first refuter alone reached the same outcome as the majority on 299, and it saves about two thirds of the refuter spend on those claims.
- **Known cost:** one refuter can confirm an overstated claim that the majority would have refuted. In the re-score, two of the 13 claims the majority refuted were confirmed by the first refuter alone. In both, its own evidence text said the claim overstated, but its status said confirmed. The "unprovable = false" rule is unchanged, but a claim with false wording can now be held as proven more often than before.
- **Evidence:** the pull request that made the change holds the re-score and what it did not measure, including that the changed refuter prompt has not been run.

## Amendment, 2026-12-19: the refuter judges the claim as worded

The refuter prompt now says to judge the claim as worded, not only the part its load-bearing reason needs. A claim that holds only once narrowed is refuted, even when the narrower version would be enough for the plan. The refuter returns two optional fields beside `status` and `evidence`: `wordingIssue`, the words that overstate, and `narrowedClaim`, the strongest version that does hold (empty when none does). It reads the claim as an ordinary reader would: a claim that is true on that reading stays confirmed, and loose phrasing that misleads nobody is ignored. The instruction was written by an agent that had seen none of the benchmark claims. The owner decided this on 2026-12-19: "refute as worded and return the narrowed claim".

- **Why:** the prompt never said whether to judge the wording or the purpose, and replays of past claims drifted between the two. This closes the known cost of the previous amendment, a one-refuter run holding an overstated claim.
- **How the narrowed claim travels:** the verdict carries it, and the vote lines (so the plan feedback, the atom trail, the blocker detail and the answer round's claim text) print it. The plan feedback tells the planner to restate a claim as its narrowed claim where the plan rests on it, and the next plan round extracts and re-proves it with no new loop. The spec and grill gates have no later round, so their log line names the narrowed claim and nothing else changes.
- **One added call:** a review finding refuted for its wording is re-proven once as its narrowed claim. Without it the finding would be dropped, because no later round restates it, and an overstated but real defect would be lost. The finding survives under the narrowed claim only if that is confirmed; `wordedAs` keeps the original words.
- **Evidence:** the pull request that made the change. Merging it waits for its benchmark.
