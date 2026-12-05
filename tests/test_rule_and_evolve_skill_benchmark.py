import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

BENCH = Path(__file__).resolve().parent.parent / "benchmarks" / "rule-and-evolve-skill"
REPO = BENCH.parent.parent
sys.path.insert(0, str(BENCH))


def load(name):
    spec = importlib.util.spec_from_file_location(f"rse_{name}", BENCH / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


rse, score, run = load("rse"), load("score"), load("run")

DECISION = {"margin": 0.10, "alpha": 0.05, "min_clusters": 40, "quality_floor": 0.60, "ceiling_rate": 0.90,
            "last_allowed_suite": True, "earlier_suite_effects": [], "sampling": "representative",
            "holdout_frozen": True, "grader_validated": True}


def decide(**over):
    base = dict(n=60, wins=0, losses=0, a_rate=0.5, b_rate=0.7, decision=DECISION, critical_regression=False,
                b_fails_critical=False, control_effect=0.4)
    base.update(over)
    return score.decide(**base)[:2]


def working_tree_arm(folder, with_skill=True):
    folder.mkdir(parents=True, exist_ok=True)
    text = (REPO / "CLAUDE.md").read_text(encoding="utf-8")
    head, _, rest = text.partition("# Changing a skill")
    section = "# Changing a skill" + rest if rest else ""
    (folder / "skills_claude.md").write_text(head + (section if with_skill else ""), encoding="utf-8")
    (folder / "other_claude.md").write_text((BENCH / "shared" / "other-CLAUDE.md").read_text(encoding="utf-8"), encoding="utf-8")
    if with_skill:
        (folder / "evolve-skill.md").write_text((REPO / "evolve-skill" / "SKILL.md").read_text(encoding="utf-8"), encoding="utf-8")
    for doc in rse.BENCH_DOCS:
        target = folder / "benchmark-skill" / doc
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text((REPO / "benchmark-skill" / doc).read_text(encoding="utf-8"), encoding="utf-8")
    return rse.read_arm(folder)


class Cases(unittest.TestCase):
    def test_every_case_file_lints_and_its_references_grade_as_keyed(self):
        with tempfile.TemporaryDirectory() as tmp:
            arm = working_tree_arm(Path(tmp))
            for split in ("dev", "test", "gate"):
                for case in rse.load_cases(split):
                    with self.subTest(case=case["id"]):
                        self.assertEqual(rse.lint_case(case), [])
                        self.assertEqual(case["split"], split)
                        self.assertEqual(rse.validate_references(case, arm), [])

    def test_clusters_do_not_cross_splits(self):
        seen = {}
        for split in ("dev", "test", "gate"):
            for case in rse.load_cases(split):
                self.assertNotIn(seen.setdefault(case["cluster"], split), {s for s in ("dev", "test", "gate") if s != split})

    def test_ids_are_unique(self):
        ids = [c["id"] for split in ("dev", "test", "gate") for c in rse.load_cases(split)]
        self.assertEqual(len(ids), len(set(ids)))

    def test_a_prompt_for_the_control_carries_no_skill_and_no_rule(self):
        with tempfile.TemporaryDirectory() as tmp:
            arm = working_tree_arm(Path(tmp), with_skill=False)
            case = rse.load_cases("dev")[0]
            system, user = rse.build_prompts(case, arm, Path(tmp) / "skills")
            self.assertNotIn("evolve-skill", user)
            self.assertNotIn("benchmarked", system)
            self.assertEqual(rse.skills_files(arm), {})

    def test_the_skills_stay_out_of_the_working_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            arm = working_tree_arm(Path(tmp) / "arm")
            case = rse.load_cases("dev")[0]
            before = rse.build_fixture(case, arm, Path(tmp) / "work")
            self.assertTrue((Path(tmp) / "work" / "skills" / "benchmark-skill" / "SKILL.md").exists())
            self.assertFalse([p for p in before if "benchmark-skill" in p or "evolve-skill" in p])


PRIVATE = ("github.com", "dev.azure.com", "pfalkowski", "falkowski")


class Population(unittest.TestCase):
    def test_the_frozen_context_can_decide(self):
        frozen = json.loads((BENCH / "context.json").read_text(encoding="utf-8"))
        decision = frozen["decision"]
        self.assertGreater(decision["ceiling_rate"], 2 * decision["margin"])
        self.assertFalse(decision["last_allowed_suite"])
        total = sum(rse.QUOTA.values())
        self.assertGreaterEqual(total, decision["min_clusters"])
        self.assertLessEqual(rse.n_required(0.14, decision["margin"]), total)

    def test_the_test_split_meets_the_quota_of_every_stratum(self):
        cases = rse.load_cases("test")
        if not cases:
            self.skipTest("held-out cases not written yet")
        counts = {}
        for case in cases:
            counts[rse.stratum(case)] = counts.get(rse.stratum(case), 0) + 1
        self.assertEqual(counts, rse.QUOTA)
        for case in cases:
            self.assertEqual(case["critical"], False)
            self.assertEqual(case["cluster"], case["id"])

    def test_the_gate_split_is_critical_and_ten_cases(self):
        cases = rse.load_cases("gate")
        if not cases:
            self.skipTest("gate cases not written yet")
        self.assertEqual(len(cases), rse.GATE_SIZE)
        self.assertTrue(all(c["critical"] for c in cases))

    def test_the_test_split_is_balanced_across_the_two_repositories_in_decide_and_keep(self):
        cases = [c for c in rse.load_cases("test") if c["family"] in ("decide", "keep")]
        if not cases:
            self.skipTest("held-out cases not written yet")
        other = sum(c["repo"] == "other" for c in cases)
        self.assertLessEqual(abs(other - len(cases) / 2), len(cases) * 0.1)

    def test_no_case_names_a_private_repository_or_person(self):
        for split in ("dev", "test", "gate"):
            for case in rse.load_cases(split):
                blob = json.dumps(case).lower()
                for word in PRIVATE:
                    self.assertNotIn(word, blob, f"{case['id']} mentions {word}")

    def test_held_out_skills_are_not_reused_more_than_twice_and_are_not_development_skills(self):
        names = {}
        for split in ("test", "gate"):
            for case in rse.load_cases(split):
                names[case["skill_name"]] = names.get(case["skill_name"], 0) + 1
        if not names:
            self.skipTest("held-out cases not written yet")
        self.assertLessEqual(max(names.values()), 2, names)
        self.assertFalse(set(names) & {c["skill_name"] for c in rse.load_cases("dev")})

    def test_plans_name_a_distinct_pool_seed(self):
        seeds = [c["pool_seed"] for s in ("dev", "test", "gate") for c in rse.load_cases(s) if c["family"] == "plan"]
        self.assertEqual(len(seeds), len(set(seeds)))


class Steering(unittest.TestCase):
    def test_two_sided_probability_is_small_when_a_draw_leans_either_way(self):
        self.assertAlmostEqual(rse.hypergeom_two_sided(10, 5, 2, 1), 1.0)
        self.assertAlmostEqual(rse.hypergeom_two_sided(10, 5, 2, 2), 20 / 45)
        self.assertLess(rse.hypergeom_two_sided(90, 45, 45, 45), 1e-6)
        self.assertLess(rse.hypergeom_two_sided(90, 45, 45, 0), 1e-6)
        self.assertGreater(rse.hypergeom_two_sided(90, 45, 45, 22), 0.5)


class Trials(unittest.TestCase):
    def test_plan_cases_run_four_trials_and_the_rest_the_default(self):
        plan = next(c for c in rse.load_cases("dev") if c["family"] == "plan")
        keep = next(c for c in rse.load_cases("dev") if c["family"] == "keep")
        self.assertEqual(rse.trials_for(plan, 2), 4)
        self.assertEqual(rse.trials_for(keep, 2), 2)
        self.assertEqual(score.trials_of({"trials": 2, "trials_by_case": {"p": 4}}, "p"), 4)
        self.assertEqual(score.trials_of({"trials": 2}, "p"), 2)


class Frozen(unittest.TestCase):
    def test_the_recorded_hashes_match_the_files(self):
        freeze = load("freeze")
        frozen = json.loads((BENCH / "frozen.json").read_text(encoding="utf-8"))
        now = freeze.digest()
        self.assertEqual(sorted(k for k in set(frozen) | set(now) if frozen.get(k) != now.get(k)), [])


class Sizing(unittest.TestCase):
    def test_n_required_clears_the_margin_and_one_fewer_does_not(self):
        for effect in (0.3, 0.4):
            n = rse.n_required(effect, 0.1)
            self.assertGreater(rse.paired_interval(round(effect * n), 0, n, 0.05)[0], 0.1)
            self.assertLessEqual(rse.paired_interval(round(effect * (n - 1)), 0, n - 1, 0.05)[0], 0.1)

    def test_hypergeometric_tail(self):
        self.assertAlmostEqual(rse.hypergeom_tail(10, 5, 2, 0), 1.0)
        self.assertAlmostEqual(rse.hypergeom_tail(10, 5, 2, 2), 10 / 45)
        self.assertEqual(rse.hypergeom_tail(10, 5, 2, 3), 0.0)


class Decide(unittest.TestCase):
    def test_improvement(self):
        self.assertEqual(decide(wins=24, losses=0)[0], "IMPROVEMENT")

    def test_no_meaningful_change_needs_a_tight_interval(self):
        self.assertEqual(decide(n=90, wins=0, losses=0, control_effect=0.4)[0], "NO_MEANINGFUL_CHANGE")
        self.assertEqual(decide(n=30, wins=0, losses=0)[0], "INCONCLUSIVE")

    def test_regression_by_interval_and_by_critical_gate(self):
        self.assertEqual(decide(wins=0, losses=24)[0], "REGRESSION")
        self.assertEqual(decide(critical_regression=True)[0], "REGRESSION")

    def test_floor_and_ceiling_without_a_next_rung(self):
        self.assertEqual(decide(a_rate=0.05, wins=20)[:2], ("INCONCLUSIVE", "floor effect"))
        self.assertEqual(decide(a_rate=0.95, wins=3)[0], "INCONCLUSIVE")

    def test_skill_not_visible_blocks_a_win(self):
        self.assertEqual(decide(wins=24, control_effect=0.05), ("INCONCLUSIVE", "skill not visible"))

    def test_earlier_loss(self):
        decision = DECISION | {"earlier_suite_effects": [-0.2]}
        self.assertEqual(score.decide(n=60, wins=24, losses=0, a_rate=0.5, b_rate=0.6, decision=decision, critical_regression=False,
                                      b_fails_critical=False, control_effect=0.4)[1], "earlier loss")

    def test_quality_floor_and_failed_gate_block_a_win(self):
        self.assertEqual(decide(wins=24, b_rate=0.5)[0], "INCONCLUSIVE")
        self.assertEqual(decide(wins=24, b_fails_critical=True)[0], "INCONCLUSIVE")


class Confinement(unittest.TestCase):
    WORK = Path("/tmp/claude-1000/rse/work/t/c")

    def reasons(self, uses, results):
        info = {"init": {"tools": run.TOOLS.split(","), "model": "m"}, "result": {"subtype": "success", "is_error": False},
                "tool_uses": [(n, {"file_path": p}) for n, p in uses], "ids": [str(i) for i in range(len(uses))],
                "results": {str(i): r for i, r in enumerate(results)}}
        return run.invalid_reasons(info, "m", self.WORK)

    def test_a_blocked_attempt_outside_is_recorded_not_fatal(self):
        self.assertEqual(self.reasons([("Glob", "/home")], [run.BLOCKED + " to the working directory"]), [])

    def test_an_unblocked_access_outside_is_fatal(self):
        self.assertTrue(self.reasons([("Read", "/etc/passwd")], ["root:x"]))

    def test_the_installed_skills_may_be_read_but_not_changed(self):
        skills = str(self.WORK / "skills" / "benchmark-skill" / "SKILL.md")
        self.assertEqual(self.reasons([("Read", skills)], ["text"]), [])
        self.assertTrue(self.reasons([("Edit", skills)], ["ok"]))

    def test_a_relative_path_inside_the_repo_is_fine(self):
        self.assertEqual(self.reasons([("Grep", "dep-update"), ("Read", "../skills/evolve-skill/SKILL.md")], ["a", "b"]), [])


class Resume(unittest.TestCase):
    def cell(self, folder, invalid, result, before=None, final=None, tool_uses=False):
        folder.mkdir(parents=True)
        (folder / "record.json").write_text(json.dumps({"invalid": invalid}), encoding="utf-8")
        (folder / "before.json").write_text(json.dumps(before or {}), encoding="utf-8")
        (folder / "final" / "repo").mkdir(parents=True)
        for rel, text in (final or {}).items():
            (folder / "final" / "repo" / rel).write_text(text, encoding="utf-8")
        events = [{"type": "result", "is_error": True, "api_error": result}]
        if tool_uses:
            events.insert(0, {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "u1", "name": "Write", "input": {}}]}})
        (folder / "transcript.jsonl").write_text("\n".join(json.dumps(e) for e in events), encoding="utf-8")

    def test_only_a_cell_that_never_answered_is_redone(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            self.cell(tmp / "limit", ["exit 1"], "usage_limit_reached")
            self.cell(tmp / "worked", ["exit 1"], "usage_limit_reached", tool_uses=True)
            self.cell(tmp / "other", ["exit 1"], "bad_request")
            self.cell(tmp / "ok", [], "usage_limit_reached")
            self.assertTrue(run.needs_resume(tmp / "limit"))
            self.assertFalse(run.needs_resume(tmp / "worked"))
            self.assertFalse(run.needs_resume(tmp / "other"))
            self.assertFalse(run.needs_resume(tmp / "ok"))
            self.assertTrue(run.needs_resume(tmp / "absent"))


if __name__ == "__main__":
    unittest.main()
