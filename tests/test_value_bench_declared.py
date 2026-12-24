"""The declared scored runs of value-bench: the case lists drawn from the sealed pool, the claim, the sizes and the budgets. No model runs here."""
import importlib.util
import json
import sys
import unittest
from pathlib import Path

PLATFORM = Path(__file__).resolve().parent.parent / "benchmarks" / "value-bench"
ADAPTER = PLATFORM / "memory-palace"
sys.path.insert(0, str(PLATFORM))
sys.path.insert(0, str(ADAPTER))


def load(path, name):
    spec = importlib.util.spec_from_file_location(f"value_bench_declared_{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bench = load(PLATFORM / "bench.py", "bench")
driver = bench.driver
draw_runs = load(ADAPTER / "cases" / "author" / "draw_runs.py", "draw_runs")
SPLIT = json.loads((ADAPTER / "cases" / "levels" / "splits-test-L3.json").read_text(encoding="utf-8"))["test-L3"]
BY_ID = {c["id"]: c for c in SPLIT}
PLANS = {name: json.loads((PLATFORM / name / "plan.json").read_text()) for name in ("memory-palace", "dream-lessons")}
SUITE, PRODUCTION = "claude-haiku-5-5", "claude-opus-5-5"


def declared(plan, model):
    return plan["stage2"]["runs"][model]["cases"]


class DrawnLists(unittest.TestCase):
    def test_the_committed_lists_are_the_draw_of_the_recorded_seed(self):
        drawn = draw_runs.draw(SPLIT, PLANS["memory-palace"]["stage2"]["draw"]["seed"])
        for name, plan in PLANS.items():
            with self.subTest(plan=name):
                self.assertEqual(declared(plan, SUITE), drawn["suite"])
                self.assertEqual(declared(plan, PRODUCTION), drawn["production"])

    def test_the_draw_is_the_same_every_time_and_another_seed_draws_another_list(self):
        self.assertEqual(draw_runs.draw(SPLIT, 1), draw_runs.draw(SPLIT, 1))
        self.assertNotEqual(draw_runs.draw(SPLIT, 1), draw_runs.draw(SPLIT, 2))

    def test_both_adapters_declare_the_same_lists(self):
        for model in (SUITE, PRODUCTION):
            self.assertEqual(declared(PLANS["memory-palace"], model), declared(PLANS["dream-lessons"], model))

    def test_the_two_lists_are_disjoint_ids_of_the_sealed_split(self):
        suite, production = (declared(PLANS["memory-palace"], m) for m in (SUITE, PRODUCTION))
        self.assertEqual((len(suite), len(production)), (160, 101))
        self.assertEqual((len(set(suite)), len(set(production))), (160, 101))
        self.assertFalse(set(suite) & set(production))
        self.assertTrue(set(suite) | set(production) <= set(BY_ID))

    def test_suite_1_is_40_workloads_of_each_scale_and_makes_130_clusters(self):
        chosen = [BY_ID[i] for i in declared(PLANS["memory-palace"], SUITE)]
        self.assertEqual({s: sum(1 for c in chosen if c["scale"] == s) for s in (10, 100, 1000, 10000)}, {10: 40, 100: 40, 1000: 40, 10000: 40})
        self.assertEqual(len(driver.clusters(chosen)), 130)
        self.assertGreaterEqual(len(driver.clusters(chosen)), PLANS["memory-palace"]["stage2"]["runs"][SUITE]["min_clusters"])

    def test_the_production_run_has_10_workloads_at_scale_10_one_per_target_and_101_clusters(self):
        chosen = [BY_ID[i] for i in declared(PLANS["memory-palace"], PRODUCTION)]
        small = [c for c in chosen if c["scale"] == 10]
        self.assertEqual(len(small), 10)
        self.assertEqual(len({c["t"]["i"] for c in small}), 10)
        self.assertEqual(len(driver.clusters(chosen)), 101)

    def test_suite_1_holds_every_scale_10_target_so_its_10_clusters_are_all_there(self):
        small = [BY_ID[i] for i in declared(PLANS["memory-palace"], SUITE) if BY_ID[i]["scale"] == 10]
        self.assertEqual(len({c["t"]["i"] for c in small}), 10)


class DeclaredRuns(unittest.TestCase):
    ARMS = {"memory-palace": {SUITE: ["none", "notes", "automem", "palace"], PRODUCTION: ["notes", "automem", "palace"]},
            "dream-lessons": {SUITE: ["none", "notes", "automem", "lessons"], PRODUCTION: ["notes", "automem", "lessons"]}}

    def test_the_calibration_is_closed_and_no_quality_floor_gates_a_run(self):
        self.assertFalse(PLANS["memory-palace"]["calibration"]["open"])
        for plan in PLANS.values():
            self.assertNotIn("quality_floor", plan["stage2"])

    def test_the_claim_is_plus_020_on_l3_with_haiku_scored_and_opus_in_production(self):
        for plan in PLANS.values():
            declared_run = plan["stage2"]["declared"]
            self.assertEqual((declared_run["level"], declared_run["split"], declared_run["claimed_effect"]), ("L3", "test-L3", 0.20))
            self.assertEqual((declared_run["scored_model"], declared_run["production_model"]), (SUITE, PRODUCTION))
            self.assertIn("band_departure", declared_run)
            self.assertEqual(plan["stage2"]["runs"][SUITE]["suites"], 2)

    def test_each_budget_is_one_and_a_half_times_the_projected_cost_of_suite_1_plus_production_and_no_more(self):
        for name, plan in PLANS.items():
            budget = plan["stage2"]["budget"]
            projection = budget["projection"]
            projected = sum(len(declared(plan, model)) * sum(projection["per_workload_usd"][model].values()) for model in (SUITE, PRODUCTION))
            with self.subTest(plan=name):
                self.assertAlmostEqual(budget["stage2_usd"], projection["safety"] * projected, delta=0.01)
                self.assertEqual(projection["safety"], 1.5)
                self.assertLessEqual(budget["total_usd"], budget["spent_before_usd"] + budget["stage2_usd"] + 1e-9)

    def test_the_projection_names_the_arms_each_run_uses_and_the_production_run_leaves_out_no_memory(self):
        for name, plan in PLANS.items():
            per = plan["stage2"]["budget"]["projection"]["per_workload_usd"]
            with self.subTest(plan=name):
                self.assertEqual(sorted(per[SUITE]), sorted(self.ARMS[name][SUITE]))
                self.assertEqual(sorted(per[PRODUCTION]), sorted(self.ARMS[name][PRODUCTION]))

    def test_the_declared_workers_hold_no_more_in_flight_than_each_run_states_on_the_real_lists(self):
        for name, plan in PLANS.items():
            module = load(PLATFORM / name / "adapter.py", name.replace("-", "_"))
            for model in (SUITE, PRODUCTION):
                with self.subTest(plan=name, model=model):
                    chosen = [BY_ID[i] for i in declared(plan, model)]
                    entry = plan["stage2"]["runs"][model]
                    held = bench.in_flight_usd(module, chosen, self.ARMS[name][model], entry["workers"], entry["session_cap_usd"] + entry["session_headroom_usd"], scored=True)
                    self.assertGreater(held, 0)
                    self.assertLessEqual(held, entry["max_in_flight_usd"])
                    self.assertEqual(bench.scored_problems(module, plan, "test-L3", chosen, self.ARMS[name][model], model, entry["workers"]), [])
