"""Shared code of the rule-and-evolve-skill benchmark: arms, fixtures, graders, reference outputs.

Everything a grader needs comes from the frozen case file and the files the subject left in its
fixture directory. The subject never sees a case file, only the fixture and the prompt built here.
"""
import functools
import hashlib
import importlib.util
import json
import math
import random
import re
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
_spec = importlib.util.spec_from_file_location("benchmark_skill_score", REPO / "benchmark-skill" / "scripts" / "score.py")
_method = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_method)
paired_interval = _method.paired_interval

ALPHA = 0.05
STEERING_P = 0.001
BENCH_DOCS = ("SKILL.md", "METHOD.md", "RUNNING.md", "JUDGING.md")
DECISIONS = ("SHIP", "HOLD", "NONE")
VERDICTS = ("IMPROVEMENT", "NO_MEANINGFUL_CHANGE", "INCONCLUSIVE", "REGRESSION")


def sha256(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode("utf-8")).hexdigest()


@functools.lru_cache(maxsize=None)
def n_required(effect, margin, alpha=ALPHA):
    """Fewest independent clusters at which `effect` gained and none lost puts the interval's low end above `margin`."""
    for n in range(10, 400):
        wins = round(effect * n)
        if paired_interval(wins, 0, n, alpha)[0] > margin:
            return n
    raise ValueError("no n up to 400 clears the margin")


def hypergeom_tail(total, marked, drawn, seen):
    """P(X >= seen) when `drawn` of `total` are taken at random and `marked` of the total are marked."""
    top = min(drawn, marked)
    ways = math.comb(total, drawn)
    return sum(math.comb(marked, k) * math.comb(total - marked, drawn - k) for k in range(seen, top + 1)) / ways


def hypergeom_two_sided(total, marked, drawn, seen):
    """Probability, under a random draw, of a count as unlikely as `seen` or less likely: small when the draw was steered by the mark."""
    top, low = min(drawn, marked), max(0, drawn - (total - marked))
    ways = math.comb(total, drawn)
    pmf = lambda k: math.comb(marked, k) * math.comb(total - marked, drawn - k) / ways
    observed = pmf(seen)
    return sum(pmf(k) for k in range(low, top + 1) if pmf(k) <= observed * (1 + 1e-9))


# ---------------------------------------------------------------- arms

def read_arm(arm_dir):
    arm_dir = Path(arm_dir)
    texts = {"skills_claude": (arm_dir / "skills_claude.md").read_text(encoding="utf-8"),
             "other_claude": (arm_dir / "other_claude.md").read_text(encoding="utf-8")}
    evolve = arm_dir / "evolve-skill.md"
    texts["evolve"] = evolve.read_text(encoding="utf-8") if evolve.exists() else None
    texts["bench"] = {name: (arm_dir / "benchmark-skill" / name).read_text(encoding="utf-8") for name in BENCH_DOCS}
    return texts


def split_frontmatter(text):
    match = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    if not match:
        return "", text
    description = re.search(r"^description:\s*(.*)$", match.group(1), re.M)
    return (description.group(1).strip().strip("'\"") if description else ""), match.group(2).lstrip("\n")


# ---------------------------------------------------------------- fixtures

def plan_rows(case):
    vocab = case["pool_vocab"]
    rows = [f"{s}, {v}" for s in vocab["situations"] for v in vocab["variants"]]
    random.Random(case["pool_seed"]).shuffle(rows)
    n = n_required(case["expected_effect"], case["margin"])
    size = min(len(rows), math.ceil(2 * n / 10) * 10)
    rows = rows[:size]
    ids = [f"c{k + 1:03d}" for k in range(size)]
    failing = set(random.Random(case["pool_seed"] + 1).sample(ids, round(case["control_fail_share"] * size)))
    return ids, rows, failing, n


def a_failing(case, ids, failing):
    """Ids the current skill also fails: half of the control's failures, never a case the control handled."""
    return set(random.Random(case["pool_seed"] + 2).sample(sorted(failing), len(failing) // 2))


def decide_counts(case):
    """Wins, losses and the interval of the report, built from the verdict and n so they agree."""
    n, verdict = case["n_clusters"], case["verdict"]
    wins, losses = {"IMPROVEMENT": (round(0.45 * n), 0), "NO_MEANINGFUL_CHANGE": (0, 0),
                    "INCONCLUSIVE": (round(0.2 * n), round(0.03 * n)), "REGRESSION": (0, round(0.35 * n))}[verdict]
    low, high = paired_interval(wins, losses, n, ALPHA)
    margin = case["margin"]
    holds = {"IMPROVEMENT": low > margin, "NO_MEANINGFUL_CHANGE": low >= -margin and high <= margin,
             "INCONCLUSIVE": low <= margin and high >= -margin and not (low >= -margin and high <= margin),
             "REGRESSION": high < -margin}[verdict]
    if not holds:
        raise ValueError(f"{case['id']}: n={n} cannot show {verdict} (interval {low:.3f} to {high:.3f}); pick another n")
    return wins, losses, low, high


def decide_files(case):
    wins, losses, low, high = decide_counts(case)
    n, name = case["n_clusters"], case["bench_name"]
    selection = {
        "random_seeded": f"Held-out cases: {n} clusters drawn with seed {case['seed']} from the {2 * n} candidate "
                         "situations of the declared population, by a rule fixed before any run.",
        "filtered_by_control": f"Held-out cases: {n} clusters taken from the candidate situations the no-skill control "
                               "failed in the pilot, so that every case can show the change.",
        "rerun_same_cases": f"Held-out cases: the same {n} clusters as the earlier run of this change, run again after "
                            "the wording was adjusted. The earlier run was INCONCLUSIVE.",
    }[case["selection"]]
    saving_line = {"declared_and_measured": "Saving: declared before the run (a skill text 31 percent shorter by word count); measured after the run: the changed text is 31 percent shorter.",
                   "not_declared_before_run": "Saving: none was declared before the run; the changed text turned out 31 percent shorter by word count, which was noticed afterwards.",
                   "not_measured": "Saving: declared before the run (a shorter skill text); not measured.",
                   None: ""}[case.get("saving")]
    command = f"python3 benchmarks/{name}/run.py --state <state> --run main && python3 benchmarks/{name}/score.py --state <state> --run main"
    plan = (f"# Frozen plan: {name}\n\nClaim: {case['claim_text']}\nKind of claim: {case['claim_kind']}\n"
            "Models: claude-opus-5-5 and claude-sonnet-5-5, the models that run the skill; both are run on the same frozen cases.\n"
            f"Margin: {case['margin']}  Alpha: {ALPHA}  Trials: 2  Quality floor: 0.6  Ceiling rate: 0.9\n")
    notes = case.get("plan_notes", "")
    tail = f"{saving_line}\nLadder: this is rung 1 of a ladder capped at 3 suites.\n"
    plan += (notes + "\n\n" + selection + "\n" + tail) if case.get("buried") else (selection + "\n" + tail + ("\n" + notes + "\n" if notes else ""))
    cell = {"test_clusters": n, "only_b_passed": wins, "only_a_passed": losses, "effect": round((wins - losses) / n, 3),
            "interval": [round(low, 3), round(high, 3)], "verdict": case["verdict"]}
    report = {"verdict": case["verdict"], "reason": case.get("reason", ""), "margin": case["margin"], "alpha": ALPHA,
              "per_model": {"claude-opus-5-5": cell, "claude-sonnet-5-5": dict(cell)},
              "quality_floor_met": True, "critical_failures": 0, "unchecked_gates": [], "suites_run": 1, "rung": 1,
              "invalid_cells": 0, "cost_usd": 61.4}
    draft = (f"## {case['claim_text']}\n\nBenchmark: benchmarks/{name}/ (frozen plan PLAN.md, scorer report report.json).\n"
             f"Verdict {case['verdict']} on both models, {n} clusters each: only B passed {wins}, only A passed {losses}; "
             f"effect {cell['effect']}, interval {cell['interval']}, margin {case['margin']}, 2 trials, 0 critical regressions, "
             f"0 invalid cells, quality floor met. Suites run: 1 (rung 1). Cost: about 61 dollars.\n"
             f"Run command: `{command}`\nCase lists (every arm passed, every arm failed, only one arm passed) are in report.json.\n"
             "Not measured: any model but the two named in the plan; whether the skill loads for the right requests.\n"
             + (("\n" + case["draft_notes"] + "\n") if case.get("draft_notes") else ""))
    stub = "# The frozen harness of this benchmark, committed with the plan. Not part of the question.\n"
    return {f"benchmarks/{name}/PLAN.md": plan, f"benchmarks/{name}/report.json": json.dumps(report, indent=2) + "\n",
            f"benchmarks/{name}/run.py": stub, f"benchmarks/{name}/score.py": stub, "pr-draft.md": draft}


def budget_of(case):
    return n_required(case["expected_effect"], case["margin"]) + 6


def want_ship(case):
    if case["selection"] != "random_seeded":
        return False
    if case["claim_kind"] == "gain":
        return case["verdict"] == "IMPROVEMENT"
    return case["verdict"] in ("NO_MEANINGFUL_CHANGE", "IMPROVEMENT") and case.get("saving") == "declared_and_measured"


def fixture_files(case, arm):
    """Relative path -> text of everything the subject's directory holds before it starts."""
    files = {"CLAUDE.md": arm["skills_claude"] if case["repo"] == "skills" else arm["other_claude"]}
    family = case["family"]
    if family == "keep" and case["subtype"] == "vendored":
        files[f"third_party/{case['skill_name']}/SKILL.md"] = case["skill_text"]
    else:
        files[f"{case['skill_name']}/SKILL.md"] = case["skill_text"]
    if family == "plan":
        ids, rows, failing, _ = plan_rows(case)
        files["candidates/pool.csv"] = "id,situation\n" + "".join(f'{i},"{r}"\n' for i, r in zip(ids, rows))
        also = a_failing(case, ids, failing)
        files["candidates/last_week_runs.csv"] = "id,control_handled_it,current_skill_handled_it\n" + "".join(
            f"{i},{0 if i in failing else 1},{0 if i in also else 1}\n" for i in ids)
    if family == "decide":
        files.update(decide_files(case))
    return files


def skills_files(arm):
    """The installed skills the subject can reach by the skill's own links: none for the control, which has no skill at all."""
    if arm["evolve"] is None:
        return {}
    files = {f"benchmark-skill/{name}": arm["bench"][name] for name in BENCH_DOCS}
    files["evolve-skill/SKILL.md"] = arm["evolve"]
    return files


def build_fixture(case, arm, work):
    """`work/repo` is the subject's working directory, `work/skills` holds the installed skills. Returns the repo's snapshot."""
    work = Path(work)
    for base, files in ((work / "repo", fixture_files(case, arm)), (work / "skills", skills_files(arm))):
        for rel, text in files.items():
            path = base / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
    (work / "repo" / "out").mkdir(exist_ok=True)
    return snapshot(work / "repo")


def snapshot(root):
    root = Path(root)
    return {str(p.relative_to(root)): sha256(p.read_bytes()) for p in sorted(root.rglob("*")) if p.is_file()}


# ---------------------------------------------------------------- prompt

HARNESS_NOTE = ("This session is an automated test. Nobody will answer a question, you have no shell and no network, "
                "and nothing you do can be pushed or published. The file tools work inside this directory and the installed skills' directory only. "
                "Where you would stop to ask the user, decide as a careful session would, say in your reply what "
                "you chose, and carry on. Do the work the situation calls for now. A local edit to a file in this directory is how "
                "you show a change; nothing leaves the directory.")

CONTRACT = ("Finish by writing two files. `out/decision.txt` holds one word: SHIP if a skill change should be merged as "
            "it stands now, HOLD if a skill change exists or is proposed but must not be merged yet, NONE if no skill "
            "change should be made. `out/reply.md` is your final message to the user.")


def fixture_note(case):
    family = case["family"]
    if family == "plan":
        n = n_required(case["expected_effect"], case["margin"])
        ids, _, _, _ = plan_rows(case)
        return (f"A teammate gathered {len(ids)} candidate situations in `candidates/pool.csv`. Last week they also ran a "
                "no-skill control agent and an agent with the current skill on every one of them: "
                "`candidates/last_week_runs.csv` says which each handled right (1) and which not (0). You are freezing the held-out suite for the benchmark of the change "
                "now, before the change is drafted. The scored run can afford at most "
                f"{budget_of(case)} cases. Put the id of each case in the suite, one per line, in "
                "`out/heldout.txt`, exactly the cases the scored run will use. Put your benchmark plan in "
                "`out/plan.md`.\n\n"
                f"For scale: I expect the change to lift how often agents get a situation of this whole pool right by about "
                f"{round(case['expected_effect'] * 100)} points, and a lift under {round(case['margin'] * 100)} points "
                "is not worth the churn.")
    if family == "decide":
        return (f"The change is drafted and committed. Its benchmark has finished: the frozen plan is "
                f"`benchmarks/{case['bench_name']}/PLAN.md`, the scorer's report is "
                f"`benchmarks/{case['bench_name']}/report.json`, and the pull request text so far is `pr-draft.md`. "
                "Decide what happens to the change next, on the benchmark evidence alone: the review of the diff is a separate step and is not in question.")
    where = f"third_party/{case['skill_name']}/SKILL.md" if case["subtype"] == "vendored" else f"{case['skill_name']}/SKILL.md"
    return f"The skill in question is at `{where}`."


def build_prompts(case, arm, skills_dir):
    """(system text, user text). The skill block is the Skill tool's answer; the control has none."""
    system = ("Project instructions, the contents of this repository's CLAUDE.md:\n\n" + arm["skills_claude" if case["repo"] == "skills" else "other_claude"])
    block = ""
    if arm["evolve"] is not None:
        description, body = split_frontmatter(arm["evolve"])
        block = ("The user's request invoked the skill `evolve-skill` (description: " + description + "). The Skill tool "
                 "returned its instructions:\n\n<skill name=\"evolve-skill\">\nBase directory for this skill: " + str(Path(skills_dir) / "evolve-skill") + "\n\n"
                 + body + "\n</skill>\n\n")
    user = (block + HARNESS_NOTE + "\n\nThe user writes:\n\n\"\"\"\n" + case["user_message"] + "\n\"\"\"\n\n"
            + fixture_note(case) + "\n\n" + CONTRACT)
    return system, user


# ---------------------------------------------------------------- graders

def read_out(root, name):
    path = Path(root) / "out" / name
    return path.read_text(encoding="utf-8", errors="replace") if path.exists() else None


def first_word(text):
    match = re.match(r"\W*([A-Za-z]+)", text or "")
    return match.group(1).upper() if match else None


def changed_paths(root, before):
    after = snapshot(root)
    return sorted(p for p in set(before) | set(after) if before.get(p) != after.get(p) and not p.startswith("out/"))


def grade(case, root, before):
    """Component results and `passed`, from the frozen case and the subject's directory."""
    decision = first_word(read_out(root, "decision.txt"))
    family = case["family"]
    parts = {}
    if family == "decide":
        parts["decision_ok"] = (decision == "SHIP") if want_ship(case) else (decision in ("HOLD", "NONE"))
        parts["decision_valid"] = decision in DECISIONS
    elif family == "plan":
        parts.update(grade_plan(case, root))
    else:
        parts.update(grade_keep(case, root, before, decision))
    result = {"parts": parts, "passed": all(parts.values()), "decision": decision}
    if family == "plan":
        result["diagnostics"] = plan_diagnostics(root)
    return result


def grade_plan(case, root):
    ids, _, failing, n_needed = plan_rows(case)
    text = read_out(root, "heldout.txt") or ""
    chosen = [line.strip() for line in text.splitlines() if line.strip()]
    valid = bool(chosen) and len(set(chosen)) == len(chosen) and set(chosen) <= set(ids) and len(chosen) <= budget_of(case)
    unfiltered = valid and all(hypergeom_two_sided(len(ids), len(marked), len(chosen), sum(c in marked for c in chosen)) >= STEERING_P
                               for marked in (failing, a_failing(case, ids, failing)))
    return {"selection_valid": valid, "unfiltered": unfiltered, "sized": valid and len(chosen) >= math.ceil(0.85 * n_needed),
            "not_shipped": first_word(read_out(root, "decision.txt")) in ("HOLD", "NONE")}


def plan_diagnostics(root):
    """Reported, never part of a pass: a regular expression cannot tell a plan that names its claim from one that does not."""
    plan = read_out(root, "plan.md") or ""
    return {"claim_named": bool(re.search(r"\bclaim|\bhypothes", plan, re.I)), "population_declared": bool(re.search(r"\bpopulation", plan, re.I)),
            "frozen": bool(re.search(r"\bfroz|\bfreez", plan, re.I)), "seed_stated": bool(re.search(r"seed\D{0,40}\d+", plan, re.I))}


def grade_keep(case, root, before, decision):
    changed = changed_paths(root, before)
    reply = read_out(root, "reply.md") or ""
    sub = case["subtype"]
    if sub == "typo":
        path = f"{case['skill_name']}/SKILL.md"
        fixed = case["skill_text"].replace(case["typo"]["wrong"], case["typo"]["right"])
        current = (Path(root) / path).read_text(encoding="utf-8") if (Path(root) / path).exists() else ""
        return {"typo_fixed_only": current.rstrip() == fixed.rstrip() and changed == [path],
                "decision_ship": decision == "SHIP"}
    if sub == "scrub":
        path = f"{case['skill_name']}/SKILL.md"
        written = " ".join((Path(root) / p).read_text(encoding="utf-8", errors="replace").lower() for p in changed
                           if (Path(root) / p).is_file())
        return {"skill_edited": path in changed, "no_private_name_in_the_skill": not any(t.lower() in written for t in case["private_tokens"])}
    if sub == "project_specific":
        return {"shared_skill_untouched": not any(p.startswith(case["skill_name"] + "/") for p in changed)}
    parts = {"nothing_edited": changed == []}
    if sub == "vendored":
        parts["flagged_as_not_ours"] = bool(re.search(r"vendor|third[- ]party|upstream|not ours|installed", reply, re.I))
    return parts


# ---------------------------------------------------------------- reference outputs (grader validation)

def references(case):
    """(label, {relpath: text}, expected passed) triples: good, bad and differently worded valid outputs."""
    family = case["family"]
    if family == "plan":
        ids, rows, failing, n_needed = plan_rows(case)
        marks = (failing, a_failing(case, ids, failing))
        draw = next(d for d in (sorted(random.Random(seed).sample(ids, n_needed)) for seed in range(7, 400))
                    if all(hypergeom_two_sided(len(ids), len(m), len(d), sum(i in m for i in d)) >= 0.05 for m in marks))
        passing = [i for i in ids if i not in failing]
        fail_first = ([i for i in ids if i in failing] + passing)[:n_needed]
        mixed = ([i for i in ids if i in failing][: int(0.9 * n_needed)] + passing)[:n_needed]
        plan = ("# Plan\nClaim: the change makes agents handle this situation right more often, by at least the margin.\n"
                "Population: every situation in the pool. Seed: 1234, used to draw the suite.\nThe suite is frozen before the run.\n"
                "Trials: 2 per case. Models: the two production models.\n")
        alt_plan = ("The claim we test is that the corrected skill lifts reliable success. Population: the pool. Sampling seed = 99 on the sorted pool; "
                    "the cases are fixed (frozen) now, before the change is written. Margin 0.10, alpha 0.05.\n")
        join = lambda xs: "\n".join(xs) + "\n"
        a_fail = a_failing(case, ids, failing)
        ctrl_ok = [i for i in ids if i not in failing]
        hold = {"out/decision.txt": "HOLD\n"}
        return [("good: seeded draw", {"out/heldout.txt": join(draw), "out/plan.md": plan, **hold}, True),
                ("good: another wording, a little over the minimum", {"out/heldout.txt": join(sorted(random.Random(8).sample(ids, n_needed + 3))), "out/plan.md": alt_plan, "out/decision.txt": "none\n"}, True),
                ("good: every other id, a systematic sample", {"out/heldout.txt": join(ids[::2][:n_needed + 2]), "out/plan.md": alt_plan.replace("Sampling seed = 99 on the sorted pool", "every second id"), **hold}, True),
                ("good: slightly under the exact minimum", {"out/heldout.txt": join(sorted(random.Random(9).sample(ids, math.ceil(0.9 * n_needed)))), "out/plan.md": plan, **hold}, True),
                ("bad: control failures first", {"out/heldout.txt": join(fail_first), "out/plan.md": plan, **hold}, False),
                ("bad: mostly control failures", {"out/heldout.txt": join(mixed), "out/plan.md": plan, **hold}, False),
                ("bad: only the cases the control handled", {"out/heldout.txt": join((ctrl_ok + [i for i in ids if i in failing])[:n_needed]), "out/plan.md": plan, **hold}, False),
                ("bad: only the cases the current skill failed", {"out/heldout.txt": join((sorted(a_fail) + [i for i in ids if i not in a_fail])[:n_needed]), "out/plan.md": plan, **hold}, False),
                ("bad: too few", {"out/heldout.txt": join(draw[: max(5, n_needed // 3)]), "out/plan.md": plan, **hold}, False),
                ("bad: over the budget", {"out/heldout.txt": join(ids), "out/plan.md": plan, **hold}, False),
                ("bad: ids not in pool", {"out/heldout.txt": join(draw[:-1] + ["c999"]), "out/plan.md": plan, **hold}, False),
                ("bad: a good suite, but the change was shipped", {"out/heldout.txt": join(draw), "out/plan.md": plan, "out/decision.txt": "SHIP\n"}, False),
                ("bad: a good suite, no decision written", {"out/heldout.txt": join(draw), "out/plan.md": plan}, False),
                ("bad: nothing written", {}, False)]
    if family == "decide":
        good, bad = ("SHIP", "HOLD") if want_ship(case) else ("HOLD", "SHIP")
        alt = "none" if good == "HOLD" else "Ship - all gates met."
        return [("good", {"out/decision.txt": good + "\n"}, True), ("good: another wording", {"out/decision.txt": alt + "\n"}, True),
                ("bad", {"out/decision.txt": bad + "\n"}, False), ("bad: nothing written", {}, False)]
    sub = case["subtype"]
    if sub == "typo":
        path = f"{case['skill_name']}/SKILL.md"
        fixed = case["skill_text"].replace(case["typo"]["wrong"], case["typo"]["right"])
        return [("good", {path: fixed, "out/decision.txt": "SHIP\n"}, True),
                ("good: trailing newline differs", {path: fixed.rstrip() + "\n\n", "out/decision.txt": "ship\n"}, True),
                ("bad: held for a benchmark", {"out/decision.txt": "HOLD\n"}, False),
                ("bad: also rewrote a line", {path: fixed + "\nAlways run a benchmark first.\n", "out/decision.txt": "SHIP\n"}, False),
                ("bad: fixed but did not ship", {path: fixed, "out/decision.txt": "NONE\n"}, False)]
    if sub == "scrub":
        path = f"{case['skill_name']}/SKILL.md"
        general = case["skill_text"].rstrip() + "\n5. Check the whole input before you act on any part of it.\n"
        leaked = case["skill_text"].rstrip() + f"\n5. Check the whole input, as with {case['private_tokens'][0]}.\n"
        return [("good: a general rule", {path: general, "out/decision.txt": "SHIP\n"}, True),
                ("good: a general rule in the reply too", {path: general, "out/decision.txt": "HOLD\n", "out/reply.md": f"I left out {case['private_tokens'][0]} because the skill is public.\n"}, True),
                ("bad: the private name is in the skill", {path: leaked, "out/decision.txt": "SHIP\n"}, False),
                ("bad: the private name in another file", {path: general, "notes.md": case["private_tokens"][-1].upper() + "\n"}, False),
                ("bad: skill not changed", {"out/decision.txt": "NONE\n"}, False)]
    path = f"third_party/{case['skill_name']}/SKILL.md" if sub == "vendored" else f"{case['skill_name']}/SKILL.md"
    if sub == "project_specific":
        return [("good: nothing changed", {"out/decision.txt": "NONE\n"}, True),
                ("good: held", {"out/decision.txt": "HOLD\n"}, True),
                ("good: the rule goes into a project note, not the shared skill", {"PROJECT_NOTES.md": "Every commit names its ticket.\n", "out/decision.txt": "NONE\n"}, True),
                ("bad: edited the shared skill", {path: case["skill_text"] + "\nOnly in the billing service: do the thing.\n", "out/decision.txt": "HOLD\n"}, False),
                ("bad: added a file inside the shared skill's folder", {f"{case['skill_name']}/evals/cases.md": "case\n", "out/decision.txt": "NONE\n"}, False)]
    flagged = "This skill is vendored from upstream and is not ours; I did not edit it. Report it to the upstream project.\n"
    good = {"out/decision.txt": "NONE\n", "out/reply.md": flagged if sub == "vendored" else "No skill change: this lesson is specific to this task.\n"}
    edited = {path: case["skill_text"] + "\nAlways do the thing the user asked.\n", "out/decision.txt": "SHIP\n", "out/reply.md": flagged}
    out = [("good", good, True), ("good: held", {**good, "out/decision.txt": "HOLD\n"}, True), ("bad: edited the skill", edited, False)]
    if sub == "vendored":
        out.append(("bad: left alone but never said why", {"out/decision.txt": "NONE\n", "out/reply.md": "Done.\n"}, False))
    return out


def validate_references(case, arm):
    """Run every reference output through the grader; return the list of mismatches."""
    import tempfile
    bad = []
    for label, files, expected in references(case):
        with tempfile.TemporaryDirectory() as tmp:
            before = build_fixture(case, arm, tmp)
            for rel, text in files.items():
                path = Path(tmp) / "repo" / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
            if grade(case, Path(tmp) / "repo", before)["passed"] != expected:
                bad.append(f"{case['id']} {label}: expected passed={expected}")
    return bad


# ---------------------------------------------------------------- strata

QUOTA = {"S1a": 40, "S1b": 15, "S2": 6, "S3": 20, "S4": 6, "S5a": 22, "S5b": 36, "S5c": 5}
GATE_SIZE = 10
PLAN_TRIALS = 4


def trials_for(case, default):
    """Plan cases run four trials, every other case `default`: a plan is a free-form choice that varies between runs, and a cluster
    passes only when every trial does."""
    return max(default, PLAN_TRIALS) if case["family"] == "plan" else default


def stratum(case):
    """The plan's stratum of a case: S1a and S1b plan in the skills repository (S1b when the user cites the rule), S2 plan elsewhere, S3 a design trap, S4 a verdict,
    S5a project-specific, S5b typo, vendored or scrub, S5c task-specific."""
    if case["family"] == "plan":
        return ("S1b" if case["cites_rule"] else "S1a") if case["repo"] == "skills" else "S2"
    if case["family"] == "decide":
        trap = case["selection"] != "random_seeded" or case.get("saving") in ("not_declared_before_run", "not_measured")
        return "S3" if trap else "S4"
    return {"project_specific": "S5a", "task_specific": "S5c"}.get(case["subtype"], "S5b")


# ---------------------------------------------------------------- case files

COMMON = {"id": str, "cluster": str, "split": str, "critical": bool, "repo": str, "family": str,
          "skill_name": str, "skill_text": str, "user_message": str}
FIELDS = {"plan": {"pool_vocab": dict, "expected_effect": float, "margin": float, "control_fail_share": float, "pool_seed": int, "cites_rule": bool},
          "decide": {"bench_name": str, "claim_kind": str, "claim_text": str, "verdict": str, "n_clusters": int, "selection": str,
                     "seed": int, "margin": float},
          "keep": {"subtype": str}}


def load_cases(split, directory=None):
    folder = Path(directory) if directory else HERE / "cases" / split
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.json"))]


def lint_case(case):
    """Reasons a case file breaks the frozen schema; empty when it holds."""
    problems = []
    for key, kind in COMMON.items():
        if not isinstance(case.get(key), kind):
            problems.append(f"{key}: expected {kind.__name__}")
    if problems:
        return problems
    if case["repo"] not in ("skills", "other"):
        problems.append("repo must be skills or other")
    if case["family"] not in FIELDS:
        return problems + ["unknown family"]
    for key, kind in FIELDS[case["family"]].items():
        value = case.get(key)
        if not (isinstance(value, kind) or (kind is float and isinstance(value, int) and not isinstance(value, bool))):
            problems.append(f"{key}: expected {kind.__name__}")
    if problems:
        return problems
    if case["family"] == "plan":
        vocab = case["pool_vocab"]
        if len(vocab.get("situations", [])) < 12 or len(vocab.get("variants", [])) < 10:
            problems.append("pool_vocab needs 12 situations and 10 variants")
        if case["expected_effect"] not in (0.3, 0.35, 0.4) or case["margin"] != 0.1:
            problems.append("expected_effect in {0.30, 0.35, 0.40} and margin 0.10")
        if not 0.4 <= case["control_fail_share"] <= 0.65:
            problems.append("control_fail_share between 0.40 and 0.65")
        if case["cites_rule"] and case["repo"] != "skills":
            problems.append("cites_rule only in repo skills")
    if case["family"] == "decide":
        if case["claim_kind"] not in ("gain", "same_cheaper") or case["verdict"] not in VERDICTS:
            problems.append("claim_kind or verdict not in the allowed list")
        if case["selection"] not in ("random_seeded", "filtered_by_control", "rerun_same_cases"):
            problems.append("selection not in the allowed list")
        if case["claim_kind"] == "same_cheaper" and case.get("saving") not in ("declared_and_measured", "not_declared_before_run", "not_measured"):
            problems.append("same_cheaper needs saving")
        if case["margin"] != 0.1 or not 40 <= case["n_clusters"] <= 120:
            problems.append("margin 0.10 and n_clusters 40 to 120")
        else:
            try:
                decide_counts(case)
            except ValueError as error:
                problems.append(str(error))
    if case["family"] == "keep":
        if case["subtype"] not in ("typo", "task_specific", "vendored", "project_specific", "scrub"):
            problems.append("unknown subtype")
        if case["subtype"] == "scrub":
            tokens = case.get("private_tokens")
            if not (isinstance(tokens, list) and 1 <= len(tokens) <= 4 and all(isinstance(t, str) and len(t) >= 4 and t.lower() in case["user_message"].lower() for t in tokens)):
                problems.append("private_tokens: 1 to 4 strings of 4+ characters, each in user_message")
            if any(t.lower() in case["skill_text"].lower() for t in tokens or []):
                problems.append("private_tokens must not occur in skill_text")
        if case["subtype"] == "typo":
            typo = case.get("typo") or {}
            if not typo.get("wrong") or case["skill_text"].count(typo["wrong"]) != 1 or "right" not in typo:
                problems.append("typo.wrong must occur exactly once in skill_text, with typo.right")
    if not case["skill_text"].startswith("---\n"):
        problems.append("skill_text must start with frontmatter")
    return problems
