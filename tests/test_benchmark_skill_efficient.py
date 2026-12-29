import contextlib
import importlib.util
import io
import json
import math
import pathlib
import random
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "benchmark_skill_efficient", ROOT / "benchmark-skill" / "scripts" / "efficient.py"
)
eff = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(eff)


def spec_for(n_per_stratum=20, edits=("e",), **extra):
    cases = [{"id": f"{s}{i}", "stratum": s} for s in ("hard", "easy") for i in range(n_per_stratum)]
    base = {"edits": list(edits), "cases": cases, "seed": 7, "looks": [0.5, 1.0], "control_fraction": 0.25,
            "gate_cases": ["g1"], "decision": {"margin": 0.10, "alpha": 0.05}}
    base.update(extra)
    return base


def gain(case, arm):
    """A passes only the easy cases, B passes all, the control passes nothing."""
    return (case.startswith("easy") and arm != "control") or arm == "1"


def rows_for(spec, passes):
    """passes(case, arm) -> bool for every scheduled run; the control and the gate case pass or fail by hand."""
    sched = eff.schedule(spec)
    rows = []
    for r in sched["cases"]:
        rows += [{"case": r["case"], "arm": a, "pass": passes(r["case"], a)} for a in r["arms"]]
        if r["control"]:
            rows.append({"case": r["case"], "arm": "control", "pass": passes(r["case"], "control")})
    for g in sched["gates"]:
        for a in g["arms"]:
            rows += [{"case": g["case"], "arm": a, "trial": t, "pass": True} for t in range(g["trials"])]
    return sched, rows


class StatisticsTest(unittest.TestCase):
    def test_t_quantile_matches_tables(self):
        for p, df, want in ((0.975, 10, 2.228), (0.975, 30, 2.042), (0.995, 20, 2.845), (0.95, 8, 1.860)):
            self.assertAlmostEqual(eff.tq(p, df), want, delta=0.01)
        self.assertAlmostEqual(eff.tq(0.975, 1e9), 1.95996, places=4)

    def test_spending_totals_the_declared_level_and_saves_most_for_the_end(self):
        levels = eff.spend(0.025, [0.4, 0.7, 1.0])
        self.assertAlmostEqual(sum(levels), 0.025, places=9)
        self.assertLess(levels[0], levels[1])
        self.assertLess(levels[1], levels[2])
        self.assertLess(levels[0], 0.001)

    def test_conditional_power_is_high_when_the_effect_is_far_over_0_and_when_the_last_look_can_show_a_loss_inside_the_margin(self):
        parts = [(0.25, 0.01, 20), (0.25, 0.01, 20)]
        far = eff.conditional_power(0.4, parts, 40, 100, 0.025, 0.10)
        edge = eff.conditional_power(-0.10, parts, 40, 100, 0.025, 0.10)
        self.assertGreater(far, 0.95)
        self.assertGreater(edge, 0.5)


class DesignTest(unittest.TestCase):
    def test_arms_are_every_combination_or_a_declared_fraction(self):
        self.assertEqual(eff.make_arms({"edits": ["a"]}), ["0", "1"])
        self.assertEqual(len(eff.make_arms({"edits": ["a", "b", "c"]})), 8)
        half = {"edits": ["a", "b", "c"], "generators": {"c": ["a", "b"]}}
        self.assertEqual(sorted(eff.make_arms(half)), ["000", "011", "101", "110"])

    def test_aliasing_is_declared_for_a_fraction_and_empty_for_the_full_design(self):
        self.assertEqual(eff.aliases({"edits": ["a", "b"]}), {"a": [], "b": []})
        half = {"edits": ["a", "b", "c"], "generators": {"c": ["a", "b"]}}
        self.assertEqual(eff.aliases(half), {"a": ["b*c"], "b": ["a*c"], "c": ["a*b"]})

    def test_schedule_is_seeded_and_runs_every_case_once(self):
        spec = spec_for()
        first, second = eff.schedule(spec), eff.schedule(spec)
        self.assertEqual(first, second)
        self.assertNotEqual(first["cases"], eff.schedule({**spec, "seed": 8})["cases"])
        ids = [r["case"] for r in first["cases"]]
        self.assertEqual(sorted(ids), sorted(c["id"] for c in spec["cases"]))
        self.assertEqual(first["looks"], [20, 40])

    def test_schedule_keeps_every_stratum_in_proportion_at_each_look(self):
        sched = eff.schedule(spec_for(30))
        head = [r["stratum"] for r in sched["cases"][:30]]
        self.assertAlmostEqual(head.count("hard"), 15, delta=3)

    def test_control_is_a_stratified_subsample_that_also_runs_arm_a(self):
        spec = spec_for(20, edits=("a", "b"), arms_per_case=2)
        sched = eff.schedule(spec)
        control = [r for r in sched["cases"] if r["control"]]
        self.assertEqual(len(control), 10)
        self.assertEqual({r["stratum"] for r in control}, {"hard", "easy"})
        self.assertTrue(all("00" in r["arms"] for r in control))
        self.assertTrue(all(len(r["arms"]) == 2 for r in sched["cases"]))

    def test_a_declared_subsample_runs_a_seeded_share_of_each_stratum(self):
        spec = spec_for(20, subsample={"fraction": 0.5, "seed": 3})
        sched = eff.schedule(spec)
        self.assertEqual(len(sched["cases"]), 20)
        self.assertEqual({r["stratum"] for r in sched["cases"]}, {"hard", "easy"})
        self.assertEqual(sched, eff.schedule(spec))
        self.assertNotEqual({r["case"] for r in sched["cases"]},
                            {r["case"] for r in eff.schedule(spec_for(20, subsample={"fraction": 0.5, "seed": 4}))["cases"]})

    def test_arm_subsets_are_balanced_across_cases(self):
        sched = eff.schedule(spec_for(30, edits=("a", "b"), control_fraction=0))
        counts = {}
        for r in sched["cases"]:
            self.assertIn("00", r["arms"])
            self.assertIn("11", r["arms"])
            for a in r["arms"]:
                counts[a] = counts.get(a, 0) + 1
        self.assertEqual(counts["00"], counts["11"], 60)
        self.assertLessEqual(abs(counts["10"] - counts["01"]), 4)

    def test_sessions_count_one_run_per_arm_the_control_and_the_gates(self):
        sched = eff.schedule(spec_for(20))
        self.assertEqual(eff.sessions(sched), 40 * 2 + 10 + 1 * 2 * 2)
        self.assertEqual(eff.sessions(sched, 0), 4)

    def test_arm_probabilities_add_edit_by_edit(self):
        probs = eff.arm_probs(["00", "10", "01", "11"], 0.0, [0.3, 0.2], 0.1)
        self.assertEqual(probs, {"00": 0.0, "10": 1.0, "01": 0.0, "11": 1.0})
        probs = eff.arm_probs(["00", "10", "01", "11"], 0.0, [0.3, 0.2], 0.4)
        self.assertEqual(probs, {"00": 0.0, "10": 0.0, "01": 1.0, "11": 1.0})
        self.assertEqual(eff.arm_probs(["1"], 1.0, [-0.5], 0.9)["1"], 0.0)


class FitTest(unittest.TestCase):
    def test_regression_recovers_the_effects_of_two_edits(self):
        spec = spec_for(30, edits=("a", "b"), arms_per_case=4, control_fraction=0)
        sched, _ = rows_for(spec, lambda c, a: True)
        strata = {c["id"]: c["stratum"] for c in spec["cases"]}
        obs = {}
        for r in sched["cases"]:
            obs[r["case"]] = {"runs": [(tuple(int(b) for b in a), float(0.1 + 0.3 * a[0].count("1") + 0.2 * (a[1] == "1")))
                                       for a in r["arms"]], "control": []}
        order = [r["case"] for r in sched["cases"]]
        contrasts = {"full": [0, 1, 1], "a": [0, 1, 0], "b": [0, 0, 1]}
        got = eff.estimate(obs, order, strata, {"hard": 0.5, "easy": 0.5}, 2, contrasts, dict.fromkeys(contrasts, 0.01))
        self.assertAlmostEqual(got["claims"]["a"][0], 0.3, places=9)
        self.assertAlmostEqual(got["claims"]["b"][0], 0.2, places=9)
        self.assertAlmostEqual(got["claims"]["full"][0], 0.5, places=9)
        self.assertAlmostEqual(got["a_rate"], 0.1, places=9)

    def test_a_run_of_ties_is_not_futile_when_the_last_look_can_still_call_equivalence(self):
        parts = [(0.25, 0.0, 20), (0.25, 0.0, 20)]
        self.assertGreater(eff.conditional_power(0.0, parts, 40, 100, 0.025, 0.10), 0.5)

    def test_standard_error_of_a_paired_effect_is_the_spread_of_the_case_differences(self):
        rng = random.Random(3)
        strata, obs, diffs = {}, {}, []
        for i in range(60):
            strata[f"c{i}"] = "s"
            ya, yb = float(rng.random() < 0.5), float(rng.random() < 0.7)
            diffs.append(yb - ya)
            obs[f"c{i}"] = {"runs": [((0,), ya), ((1,), yb)], "control": []}
        mean = sum(diffs) / 60
        sd = math.sqrt(sum((d - mean) ** 2 for d in diffs) / 59)
        got = eff.estimate(obs, list(obs), strata, {"s": 1.0}, 1, {"full": [0, 1]}, {"full": 0.025})
        est, se = got["claims"]["full"][:2]
        self.assertAlmostEqual(est, mean, places=9)
        self.assertAlmostEqual(se, sd / math.sqrt(60), delta=0.15 * sd / math.sqrt(60))

    def test_a_run_of_ties_keeps_a_floor_on_the_standard_error(self):
        strata = {f"c{i}": "s" for i in range(20)}
        obs = {c: {"runs": [((0,), 1.0), ((1,), 1.0)], "control": []} for c in strata}
        est, se = eff.estimate(obs, list(obs), strata, {"s": 1.0}, 1, {"full": [0, 1]}, {"full": 0.025})["claims"]["full"][:2]
        self.assertEqual(est, 0.0)
        self.assertGreater(se, 0.03)

    def test_a_design_that_cannot_be_fitted_is_not_estimated(self):
        strata = {"c0": "s", "c1": "s"}
        obs = {c: {"runs": [((0,), 1.0), ((1,), 1.0)], "control": []} for c in strata}
        self.assertIsNone(eff.estimate(obs, list(obs), strata, {"s": 1.0}, 1, {"full": [0, 1]}, {"full": 0.025}))


class VerdictTest(unittest.TestCase):
    def analyse(self, spec, passes, mutate=None):
        sched, rows = rows_for(spec, passes)
        if mutate:
            rows = mutate(rows)
        obs, gate = eff.to_obs(spec, sched, rows)
        return eff.evaluate(spec, sched, obs, gate)

    def test_a_large_gain_in_one_stratum_is_an_improvement_at_the_first_look(self):
        spec = spec_for(40)
        report = self.analyse(spec, gain)
        self.assertEqual(report["claims"]["full"]["verdict"], "IMPROVEMENT")
        self.assertEqual(report["claims"]["full"]["look"], 1)
        self.assertEqual(report["stop"], "all claims decided")

    def test_a_large_loss_is_a_regression(self):
        spec = spec_for(40)
        report = self.analyse(spec, lambda c, a: c.startswith("easy") or a == "0")
        self.assertEqual(report["claims"]["full"]["verdict"], "REGRESSION")

    def test_identical_arms_are_not_called_early_and_never_an_improvement(self):
        spec = spec_for(40)
        report = self.analyse(spec, lambda c, a: c.startswith("easy") or a == "control" and False)
        self.assertNotIn(report["claims"]["full"]["verdict"], ("IMPROVEMENT", "REGRESSION"))

    def test_a_critical_case_that_a_passes_and_b_fails_is_a_regression_before_any_sampled_case(self):
        spec = spec_for(20)

        def fail_b_gate(rows):
            return [dict(r, **{"pass": False}) if r["case"] == "g1" and r["arm"] == "1" and r.get("trial") == 0 else r
                    for r in rows]
        report = self.analyse(spec, lambda c, a: True, fail_b_gate)
        self.assertEqual(report["claims"]["full"]["verdict"], "REGRESSION")
        self.assertEqual(report["claims"]["full"]["look"], 0)
        self.assertEqual(report["stop"], "critical case")

    def test_a_skill_the_control_matches_is_not_visible(self):
        spec = spec_for(40)
        report = self.analyse(spec, lambda c, a: c.startswith("easy") or a != "0")
        self.assertEqual(report["claims"]["full"]["verdict"], "INCONCLUSIVE")
        self.assertEqual(report["claims"]["full"]["reason"], "skill not visible")

    def weak_control(self, control_failures):
        spec = spec_for(40, control_fraction=1.0, looks=[1.0])

        def passes(c, a):
            if a == "control":
                return c.startswith("easy") and int(c[4:]) >= control_failures
            return a == "1" or c.startswith("easy")
        return self.analyse(spec, passes)["claims"]["full"]

    def test_the_observed_gap_over_the_margin_opens_the_gate_though_its_lower_bound_is_below_it(self):
        claim = self.weak_control(12)
        self.assertEqual(claim["verdict"], "IMPROVEMENT")

    def test_an_observed_gap_at_the_margin_keeps_the_skill_not_visible(self):
        claim = self.weak_control(8)
        self.assertEqual((claim["verdict"], claim["reason"]), ("INCONCLUSIVE", "skill not visible"))

    def test_an_observed_gap_below_the_margin_keeps_the_skill_not_visible(self):
        claim = self.weak_control(6)
        self.assertEqual((claim["verdict"], claim["reason"]), ("INCONCLUSIVE", "skill not visible"))

    def test_without_the_attestations_nothing_is_decisive(self):
        spec = spec_for(40, decision={"margin": 0.1, "alpha": 0.05, "grader_validated": False, "holdout_frozen": False})
        report = self.analyse(spec, gain)
        self.assertEqual(report["claims"]["full"]["verdict"], "INCONCLUSIVE")

    def test_a_floor_effect_blocks_a_verdict(self):
        spec = spec_for(40)
        report = self.analyse(spec, lambda c, a: a == "1" and c.startswith("easy"))
        self.assertEqual(report["claims"]["full"]["reason"], "floor effect")

    def test_incomplete_cases_wait_for_the_look(self):
        spec = spec_for(40)
        sched, rows = rows_for(spec, lambda c, a: True)
        keep = {r["case"] for r in sched["cases"][:10]}
        obs, gate = eff.to_obs(spec, sched, [r for r in rows if r["case"] in keep or r["case"] == "g1"])
        report = eff.evaluate(spec, sched, obs, gate)
        self.assertEqual(report["claims"], {})
        self.assertTrue(report["stop"].startswith("waiting"))

    def test_the_run_waits_for_the_gate_cases_before_any_look(self):
        spec = spec_for(20)
        sched, rows = rows_for(spec, lambda c, a: True)
        obs, gate = eff.to_obs(spec, sched, [r for r in rows if r["case"] != "g1"])
        report = eff.evaluate(spec, sched, obs, gate)
        self.assertEqual((report["claims"], report["stop"]), ({}, "waiting for gate cases"))

    def test_each_edit_gets_its_own_verdict_and_the_idle_edit_is_not_called(self):
        spec = spec_for(60, edits=("a", "b"), looks=[1.0], control_fraction=0.25, gate_cases=[], arms_per_case=3)
        report = self.analyse(spec, lambda c, a: (c.startswith("easy") and a != "control") or a[0] == "1")
        self.assertEqual(report["claims"]["a"]["verdict"], "IMPROVEMENT")
        self.assertNotIn(report["claims"]["b"]["verdict"], ("IMPROVEMENT", "REGRESSION"))
        self.assertEqual(report["claims"]["full"]["verdict"], "IMPROVEMENT")

    def test_bad_rows_are_rejected(self):
        spec = spec_for(10)
        sched, rows = rows_for(spec, lambda c, a: True)
        with self.assertRaises(ValueError):
            eff.to_obs(spec, sched, rows + [rows[0]])
        with self.assertRaises(ValueError):
            eff.to_obs(spec, sched, rows + [{"case": "nope", "arm": "0", "pass": True}])
        with self.assertRaises(ValueError):
            eff.to_obs(spec, sched, [dict(rows[0], **{"pass": 1})] + rows[1:])


def analyse(spec, passes):
    sched, rows = rows_for(spec, passes)
    obs, gate = eff.to_obs(spec, sched, rows)
    return sched, eff.evaluate(spec, sched, obs, gate)


class ReviewFixesTest(unittest.TestCase):
    def test_every_case_runs_both_ends_of_the_design(self):
        spec = spec_for(20, edits=("a", "b"), arms_per_case=3)
        for r in eff.schedule(spec)["cases"]:
            self.assertTrue({"00", "11"} <= set(r["arms"]))
            self.assertEqual(len(r["arms"]), 3)

    def test_a_design_without_the_full_arm_is_refused(self):
        spec = spec_for(10, edits=("a", "b", "c"), generators={"c": ["a", "b"]})
        self.assertNotIn("111", eff.make_arms(spec))
        with self.assertRaises(ValueError):
            eff.schedule(spec)

    def test_a_worse_b_with_an_interaction_is_not_an_improvement(self):
        spec = spec_for(60, edits=("a", "b"), looks=[1.0], gate_cases=[], arms_per_case=4)

        def passes(c, a):
            if a == "control":
                return False
            return c.startswith("easy") or a in ("10", "01")

        _, report = analyse(spec, passes)
        self.assertEqual(report["claims"]["full"]["verdict"], "NO_MEANINGFUL_CHANGE")

    def test_a_missing_control_fraction_runs_the_control_on_every_case(self):
        spec = spec_for(20)
        del spec["control_fraction"]
        self.assertEqual(sum(r["control"] for r in eff.schedule(spec)["cases"]), 40)

    def test_no_control_is_inconclusive(self):
        spec = spec_for(40, control_fraction=0)
        self.assertEqual(analyse(spec, gain)[1]["claims"]["full"]["reason"], "control not run")

    def test_the_default_looks_are_the_documented_three(self):
        spec = spec_for(50)
        del spec["looks"]
        self.assertEqual(eff.schedule(spec)["looks"], [40, 70, 100])

    def test_a_ceiling_rate_at_or_below_twice_the_margin_is_invalid(self):
        spec = spec_for(40, decision={"margin": 0.35, "alpha": 0.05})
        self.assertEqual(analyse(spec, gain)[1]["claims"]["full"]["verdict"], "INVALID")

    def test_fewer_cases_than_min_clusters_is_inconclusive(self):
        spec = spec_for(40, decision={"margin": 0.1, "alpha": 0.05, "min_clusters": 500})
        self.assertEqual(analyse(spec, gain)[1]["claims"]["full"]["verdict"], "INCONCLUSIVE")


class NullOfZeroTest(unittest.TestCase):
    """IMPROVEMENT rejects "B does nothing": the whole interval lies above 0, and REGRESSION is an interval below 0. Equivalence keeps the margin."""

    def claim(self, n, wins, losses=0, both=None, decision=None, **extra):
        """One stratum of n cases, one look: B alone passes `wins`, A alone `losses`, both pass `both` (default half)."""
        both = n // 2 if both is None else both
        spec = {"edits": ["e"], "cases": [{"id": f"c{i}", "stratum": "s"} for i in range(n)], "seed": 1, "looks": [1.0],
                "decision": {"margin": 0.10, **(decision or {})}, **extra}

        def passes(case, arm):
            i = int(case[1:])
            return False if arm == "control" else i < both or (both <= i < both + wins if arm == "1" else both + wins <= i < both + wins + losses)
        return analyse(spec, passes)[1]["claims"]["full"]

    def test_a_gain_whose_interval_is_above_0_but_not_above_the_margin_is_an_improvement(self):
        claim = self.claim(80, 12)
        self.assertEqual((claim["verdict"], claim["reason"]), ("IMPROVEMENT", ""))
        self.assertTrue(0 < claim["interval"][0] < 0.10 < claim["interval"][1])

    def test_an_interval_above_0_and_inside_the_margin_is_an_improvement_named_small(self):
        claim = self.claim(400, 16)
        self.assertEqual((claim["verdict"], claim["reason"]), ("IMPROVEMENT", "small gain: the interval lies within the margin"))
        self.assertEqual(claim["effect"], 0.04)
        self.assertLess(claim["interval"][1], 0.10)

    def test_a_small_certain_loss_is_a_regression_though_inside_the_margin(self):
        claim = self.claim(400, 0, 16)
        self.assertTrue(-0.10 < claim["interval"][0] < claim["interval"][1] < 0)
        self.assertEqual((claim["verdict"], claim["reason"]), ("REGRESSION", "interval below 0"))

    def test_a_loss_counts_as_shown_only_when_the_exact_paired_test_agrees(self):
        for losses, exact_p in ((5, 1 / 32), (6, 1 / 64)):
            claim = self.claim(100, 0, losses)
            self.assertEqual(claim["verdict"] == "REGRESSION", exact_p <= 0.025, (losses, claim))

    def test_a_new_skill_whose_interval_lies_below_0_is_a_regression(self):
        claim = self.claim(400, 0, 16, decision={"a_is_control": True})
        self.assertEqual((claim["verdict"], claim["reason"]), ("REGRESSION", "interval below 0"))

    def test_an_edit_whose_interval_lies_below_0_is_a_regression_though_inside_the_margin(self):
        spec = {"edits": ["a", "b"], "cases": [{"id": f"c{i}", "stratum": "s"} for i in range(400)], "seed": 1, "looks": [1.0],
                "arms_per_case": 4, "decision": {"margin": 0.10}}
        report = analyse(spec, lambda c, a: a != "control" and int(c[1:]) < (220 if a[1] == "0" else 200))[1]
        self.assertTrue(-0.10 < report["claims"]["b"]["interval"][0] < report["claims"]["b"]["interval"][1] < 0)
        self.assertEqual((report["claims"]["b"]["verdict"], report["claims"]["b"]["reason"]), ("REGRESSION", "interval below 0"))

    def test_the_lower_end_agrees_with_the_exact_paired_test_where_the_t_interval_is_too_loose(self):
        for wins, losses, exact_p in ((5, 0, 1 / 32), (7, 1, 9 / 256), (9, 2, 67 / 2048), (6, 0, 1 / 64), (8, 1, 10 / 512), (10, 2, 79 / 4096)):
            claim = self.claim(100, wins, losses)
            self.assertEqual(claim["verdict"] == "IMPROVEMENT", exact_p <= 0.025, (wins, losses, claim))
            self.assertGreaterEqual(claim["interval"][0], 0)

    def test_the_exact_test_never_moves_an_end_that_is_not_above_0(self):
        spec = {"edits": ["e"], "cases": [{"id": f"c{i}", "stratum": "s"} for i in range(100)]}
        obs = {f"c{i}": {"runs": [((0,), float(i < 53)), ((1,), float(3 <= i < 55))], "control": []} for i in range(100)}
        est, se, df, _ = eff.estimate(obs, list(obs), {c["id"]: "s" for c in spec["cases"]}, {"s": 1.0}, 1, {"full": [0, 1]},
                                      {"full": 0.025})["claims"]["full"]
        claim = self.claim(100, 2, 3, both=50)
        t = eff.tq(0.975, df)
        self.assertEqual(claim["interval"], [round(est - t * se, 4), round(est + t * se, 4)])

    def test_a_new_skill_is_compared_with_no_skill_so_no_control_runs_and_no_gap_is_asked(self):
        spec = spec_for(40, decision={"margin": 0.10, "a_is_control": True})
        sched, report = analyse(spec, gain)
        self.assertFalse(any(r["control"] for r in sched["cases"]))
        self.assertEqual(report["claims"]["full"]["verdict"], "IMPROVEMENT")

    def test_a_certain_small_gain_is_not_stopped_as_futile(self):
        self.assertGreater(eff.conditional_power(0.05, [(1.0, 0.0005, 100)], 100, 250, 0.025, 0.10), 0.5)

    def test_plan_expects_an_improvement_from_any_gain_and_equivalence_from_none(self):
        for effect, want in ((0.05, "IMPROVEMENT"), (0.0, "NO_MEANINGFUL_CHANGE"), (-0.05, "REGRESSION"), (-0.2, "REGRESSION")):
            out = eff.plan({"edits": ["e"], "strata": {"s": {"cases": 1, "a": 0.5, "icc": 0.3}}, "effects": {"e": {"s": effect}},
                            "case_counts": [20], "sims": 1})
            self.assertEqual(out["expected_verdict"], {"full": want})


class CalibrationTest(unittest.TestCase):
    ROWS = [{"model": "cheap", "level": "middle", "n": 30, "a": 3, "control": 0}, {"model": "cheap", "level": "easy", "n": 30, "a": 19, "control": 2},
            {"model": "mid", "level": "middle", "n": 30, "a": 15, "control": 13}, {"model": "mid", "level": "hard", "n": 30, "a": 9, "control": 1},
            {"model": "big", "level": "hard", "n": 30, "a": 12, "control": 1}]

    def choice(self, rows, effect=0.2, **decision):
        return eff.plan({"edits": ["e"], "strata": {"s": {"cases": 1, "a": 0.5, "icc": 0.3}}, "effects": {"e": {"s": effect}},
                         "case_counts": [20], "sims": 1, "calibration": rows, "decision": decision})["calibrated"]

    def test_the_first_level_in_the_band_that_also_beats_the_control_is_chosen(self):
        self.assertEqual(self.choice(self.ROWS), self.ROWS[3])

    def test_a_new_skill_has_no_control_beside_its_baseline(self):
        rows = [{k: v for k, v in r.items() if k != "control"} for r in self.ROWS]
        self.assertEqual(self.choice(rows, a_is_control=True), rows[2])

    def test_a_change_calibrated_without_its_control_is_refused(self):
        with self.assertRaisesRegex(ValueError, "control"):
            self.choice([{"model": "cheap", "level": "middle", "n": 30, "a": 12}])

    def test_a_same_behaviour_claim_uses_the_mirrored_band(self):
        self.assertEqual(self.choice(self.ROWS, effect=0.0), self.ROWS[1])

    def test_the_ends_of_the_band_are_in_it_and_no_level_in_it_is_none(self):
        self.assertEqual(self.choice([{"model": "m", "level": "l", "n": 30, "a": 6, "control": 0}])["a"], 6)
        self.assertEqual(self.choice([{"model": "m", "level": "l", "n": 30, "a": 18, "control": 0}])["a"], 18)
        self.assertIsNone(self.choice([{"model": "m", "level": "l", "n": 30, "a": a, "control": 0} for a in (5, 19)]))


def two_strata(sizes, counts, control=lambda s, i: False, **extra):
    """One edit, strata of the given sizes; counts[s] = (both pass, B alone, A alone), in case order."""
    spec = {"edits": ["e"], "cases": [{"id": f"{s}-{i}", "stratum": s} for s, n in sizes.items() for i in range(n)], "seed": 1, "looks": [1.0], **extra}

    def passes(case, arm):
        s, i = case.split("-")
        both, wins, losses = counts[s]
        if arm == "control":
            return control(s, int(i))
        return int(i) < both or (both <= int(i) < both + wins if arm == "1" else both + wins <= int(i) < both + wins + losses)
    return spec, passes


class LadderTest(unittest.TestCase):
    """Every declared suite is one more chance, so alpha is split over them."""

    def claim(self, **decision):
        spec, passes = two_strata({"s": 100}, {"s": (50, 8, 1)}, decision=decision)
        return analyse(spec, passes)[1]["claims"]["full"]

    def test_one_suite_keeps_alpha_and_three_suites_split_it(self):
        self.assertEqual(self.claim()["verdict"], "IMPROVEMENT")
        self.assertEqual(self.claim(suites=1), self.claim())
        three = self.claim(suites=3)
        self.assertEqual(three["verdict"], "INCONCLUSIVE")
        self.assertLessEqual(three["interval"][0], 0)
        self.assertEqual(three["interval"][1], self.claim(alpha=0.05 / 3)["interval"][1])

    def test_a_suite_the_declared_number_leaves_no_room_for_is_invalid(self):
        for decision in ({"last_allowed_suite": False}, {"earlier_suite_effects": [0.0]}, {"suites": 2, "earlier_suite_effects": [0.0, 0.1]},
                         {"suites": 2, "earlier_suite_effects": [0.0], "last_allowed_suite": False}, {"suites": 0}):
            self.assertEqual(self.claim(**decision)["verdict"], "INVALID", decision)
        self.assertEqual(self.claim(suites=2, earlier_suite_effects=[0.0], alpha=0.10)["verdict"], "IMPROVEMENT")

    def test_plan_sizes_for_the_split_level(self):
        chance = [eff.plan({"edits": ["e"], "strata": {"s": {"cases": 1, "a": 0.4, "icc": 0.3}}, "effects": {"e": {"s": 0.2}}, "case_counts": [70],
                            "sims": 150, "decision": {"a_is_control": True, "suites": k}})["rows"][0]["chance_of_expected_verdict"]["full"] for k in (1, 3)]
        self.assertGreater(chance[0], chance[1] + 0.05)


class StrataTest(unittest.TestCase):
    def test_a_stratum_that_b_breaks_blocks_the_improvement_its_average_shows(self):
        spec, passes = two_strata({"new": 110, "old": 10}, {"new": (40, 35, 5), "old": (0, 0, 9)})
        report = analyse(spec, passes)[1]
        claim = report["claims"]["full"]
        self.assertGreater(claim["interval"][0], 0)
        self.assertEqual((claim["verdict"], claim["reason"]), ("INCONCLUSIVE", "B is worse in stratum old"))
        self.assertEqual(report["strata"]["old"]["effect"], -0.9)
        self.assertLess(report["strata"]["old"]["interval"][1], 0)
        self.assertGreater(report["strata"]["new"]["interval"][0], 0)

    def test_a_loss_that_chance_explains_does_not_block(self):
        spec, passes = two_strata({"new": 110, "old": 10}, {"new": (40, 35, 5), "old": (4, 0, 5)})
        report = analyse(spec, passes)[1]
        self.assertEqual(report["claims"]["full"]["verdict"], "IMPROVEMENT")
        self.assertEqual(report["strata"]["old"], {"cases": 10, "effect": -0.5, "interval": [report["strata"]["old"]["interval"][0], 0.0]})

    def test_an_early_look_waits_while_a_stratum_looks_worse_by_more_than_the_margin(self):
        spec, passes = two_strata({"new": 110, "old": 10}, {"new": (40, 60, 0), "old": (0, 0, 10)}, looks=[0.4, 0.7, 1.0])
        claim = analyse(spec, passes)[1]["claims"]["full"]
        self.assertEqual((claim["verdict"], claim["reason"], claim["look"]), ("INCONCLUSIVE", "B is worse in stratum old", 3))
        spec, passes = two_strata({"new": 110, "old": 10}, {"new": (40, 60, 0), "old": (9, 0, 0)}, looks=[0.4, 0.7, 1.0])
        self.assertEqual(analyse(spec, passes)[1]["claims"]["full"]["look"], 1)

    def test_the_rule_holds_when_a_stored_experiment_replaces_the_gates(self):
        real, eff.call = eff.call, lambda lo, hi, m, a, b, s, dec, last, blocked, *m2: real(lo, hi, m, 0.5, 0.5, 1.0, dec, last, blocked, *m2)
        self.addCleanup(setattr, eff, "call", real)
        spec, passes = two_strata({"new": 110, "old": 10}, {"new": (40, 35, 5), "old": (0, 0, 9)})
        self.assertEqual(analyse(spec, passes)[1]["claims"]["full"]["reason"], "B is worse in stratum old")

    def test_the_level_is_split_over_the_strata(self):
        sizes = {"new": 110, "old": 12, "x": 12, "y": 12}
        for losses, strata, want in ((6, "new old", "INCONCLUSIVE"), (6, "new old x y", "IMPROVEMENT"), (7, "new old x y", "INCONCLUSIVE")):
            counts = {"new": (40, 35, 5), "old": (0, 0, losses), "x": (4, 1, 0), "y": (4, 1, 0)}
            spec, passes = two_strata({s: sizes[s] for s in strata.split()}, counts)
            self.assertEqual(analyse(spec, passes)[1]["claims"]["full"]["verdict"], want, (losses, strata))

    def test_a_stratum_weighted_over_its_share_of_the_cases_counts_four_more_cases_that_differ(self):
        strata = {f"{s}{i}": s for s, n in (("big", 30), ("small", 10)) for i in range(n)}
        obs = {c: {"runs": [((0,), float(i % 3 == 0)), ((1,), float(i % 2 == 0))], "control": []} for i, c in enumerate(strata)}
        fit = lambda mix: eff.estimate(obs, list(obs), strata, mix, 1, {"full": [0, 1]}, {"full": 0.025})["claims"]["full"]
        plain, heavy = fit({"big": 0.75, "small": 0.25}), fit({"big": 0.5, "small": 0.5})
        for (_, v0, _), (_, v1, g) in zip(plain[3], heavy[3]):
            self.assertAlmostEqual(v1 - v0, 4 / g**2 if g == 10 else 0)
        self.assertAlmostEqual(heavy[1] ** 2, sum(0.25 * v for _, v, _ in heavy[3]))

    def test_without_a_declared_mix_no_look_weighs_a_stratum_over_its_share(self):
        spec, passes = two_strata({"a": 33, "b": 20}, {"a": (10, 12, 3), "b": (8, 6, 2)}, looks=[0.4, 1.0])
        sched, rows = rows_for(spec, passes)
        report = eff.evaluate(spec, sched, *eff.to_obs(spec, sched, rows))
        first = [r["case"] for r in sched["cases"][:sched["looks"][0]]]
        effect = sum(passes(c, "1") - passes(c, "0") for c in first) / len(first)
        self.assertAlmostEqual(report["looks"][0]["full"]["effect"], effect, places=4)

    def test_a_stratum_without_control_runs_at_an_early_look_is_not_skipped(self):
        for seed in range(8):
            spec, passes = two_strata({"big": 80, "small": 12}, {"big": (30, 45, 0), "small": (4, 7, 0)}, looks=[0.4, 0.7, 1.0], control_fraction=0.1, seed=seed)
            sched, report = analyse(spec, passes)
            head = sched["cases"][:report["cases_used"]]
            self.assertEqual(report["claims"]["full"]["verdict"], "IMPROVEMENT")
            self.assertEqual(sum(r["control"] for r in head if r["stratum"] == "small"), 2)


class ProductionRunTest(unittest.TestCase):
    """The run on the production model: an interval below 0 blocks, with one look and no control."""

    def report(self, counts, n=101, **decision):
        spec, passes = two_strata({"s": n}, {"s": counts}, looks=[0.4, 0.7, 1.0], decision={"production": True, **decision})
        return analyse(spec, passes)[1]

    def test_an_interval_below_0_blocks_there_as_it_does_for_every_claim(self):
        claim = self.report((40, 2, 12))["claims"]["full"]
        self.assertEqual((claim["verdict"], claim["reason"]), ("REGRESSION", "interval below 0 on the production model"))
        self.assertTrue(-0.10 < claim["interval"][1] < 0)
        other = self.report((40, 2, 12), production=False, a_is_control=True)["claims"]["full"]
        self.assertEqual((other["verdict"], other["reason"]), ("REGRESSION", "interval below 0"))

    def test_a_loss_that_chance_explains_does_not_block(self):
        claim = self.report((40, 0, 5))["claims"]["full"]
        self.assertEqual((claim["verdict"], claim["interval"][1]), ("NO_MEANINGFUL_CHANGE", 0.0))

    def test_a_gain_stays_an_improvement(self):
        self.assertEqual(self.report((40, 25, 2))["claims"]["full"]["verdict"], "IMPROVEMENT")

    def test_the_setting_alone_turns_the_experiment_into_one_look_without_control_at_the_full_level(self):
        spec, _ = two_strata({"s": 101}, {"s": (40, 2, 12)}, looks=[0.4, 0.7, 1.0], decision={"production": True})
        sched = eff.schedule(spec)
        self.assertEqual((sched["looks"], sched["fractions"], eff.sessions(sched)), ([101], [1.0], 202))
        ladder = {"suites": 3, "earlier_suite_effects": [-0.2, 0.0], "last_allowed_suite": False}
        self.assertEqual(self.report((40, 2, 12), **ladder), self.report((40, 2, 12)))

    def test_plan_expects_any_declared_loss_to_block(self):
        plan = {"edits": ["e"], "strata": {"s": {"cases": 1, "a": 0.6, "icc": 0.1}}, "effects": {"e": {"s": -0.08}}, "case_counts": [20], "sims": 1}
        for production, want in ((True, "REGRESSION"), (False, "REGRESSION")):
            self.assertEqual(eff.plan({**plan, "decision": {"production": production}})["expected_verdict"]["full"], want)

    def test_the_report_says_when_the_gain_is_not_shown_there(self):
        for counts, shown in (((40, 25, 2), True), ((40, 6, 5), False), ((40, 2, 12), False)):
            spec, passes = two_strata({"s": 101}, {"s": counts}, decision={"production": True})
            with tempfile.TemporaryDirectory() as tmp:
                files = [pathlib.Path(tmp) / name for name in ("experiment.json", "rows.jsonl")]
                files[0].write_text(json.dumps(spec), encoding="utf-8")
                files[1].write_text("\n".join(map(json.dumps, rows_for(spec, passes)[1])), encoding="utf-8")
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    eff.main(["analyze", *map(str, files)])
            report = json.loads(out.getvalue())
            self.assertEqual(report.get("production"), None if shown else "the gain is not shown on the production model")
            self.assertEqual(len(report["claims"]["full"]["interval"]), 2)


class NonInferiorTest(unittest.TestCase):

    def report(self, sizes, counts, control=lambda s, i: False, **decision):
        spec, passes = two_strata(sizes, counts, control, decision={"non_inferior": True, **decision})
        return analyse(spec, passes)[1]

    def claim(self, n, counts, control=lambda s, i: False, **decision):
        return self.report({"s": n}, {"s": counts}, control, **decision)["claims"]["full"]

    def test_the_margin_is_half_the_lower_end_of_a_s_effect_over_the_control(self):
        claim = self.claim(400, (200, 5, 10))
        self.assertGreater(claim["m1"], 0)
        self.assertAlmostEqual(claim["m2"], claim["m1"] / 2, delta=1e-4)
        self.assertTrue(-claim["m2"] < claim["interval"][0] < 0 < claim["interval"][1])
        self.assertEqual((claim["verdict"], claim["reason"]), ("NON_INFERIOR", ""))

    def test_the_same_loss_passes_beside_a_large_effect_of_a_and_not_beside_a_small_one(self):
        claim = self.claim(400, (200, 5, 10), control=lambda s, i: i < 180)
        self.assertGreater(claim["m1"], 0)
        self.assertLess(claim["interval"][0], -claim["m2"])
        self.assertEqual((claim["verdict"], claim["reason"]), ("INCONCLUSIVE", "interval straddles the margin"))

    def test_no_effect_of_a_over_the_control_leaves_no_margin(self):
        claim = self.claim(400, (200, 5, 10), control=lambda s, i: i < 215)
        self.assertLessEqual(claim["m1"], 0)
        self.assertEqual((claim["verdict"], claim["reason"]), ("INCONCLUSIVE", "skill not visible"))

    def test_the_effect_of_a_counts_only_when_the_exact_sign_test_agrees(self):
        self.assertGreater(eff.paired_p_of(5, 0), 0.025)
        self.assertEqual(self.claim(200, (100, 0, 0), control=lambda s, i: i < 95)["m1"], 0.0)
        self.assertGreater(self.claim(200, (100, 0, 0), control=lambda s, i: i < 93)["m1"], 0.0)

    def test_without_the_control_no_margin_can_be_derived(self):
        spec, passes = two_strata({"s": 400}, {"s": (200, 5, 10)}, decision={"non_inferior": True}, control_fraction=0)
        claim = analyse(spec, passes)[1]["claims"]["full"]
        self.assertEqual((claim["verdict"], claim["reason"]), ("INCONCLUSIVE", "control not run"))

    def test_the_margin_is_taken_at_the_level_of_the_test(self):
        m1 = [self.claim(400, (200, 5, 10), **decision)["m1"] for decision in ({"suites": 2}, {}, {"alpha": 0.10})]
        self.assertLess(m1[0], m1[1])
        self.assertLess(m1[1], m1[2])

    def test_a_declared_share_to_keep_sets_the_margin(self):
        for share in (0.0, 0.25, 0.5):
            claim = self.claim(400, (200, 5, 10), preserved_share=share)
            self.assertAlmostEqual(claim["m2"], (1 - share) * claim["m1"], delta=1e-4)

    def test_a_share_above_half_or_below_0_is_invalid_because_no_proof_shows_its_level(self):
        for share in (-0.1, 0.55, 0.9, 1.0):
            claim = self.claim(400, (200, 5, 10), preserved_share=share)
            self.assertEqual(claim["verdict"], "INVALID")
            self.assertIn("at least 0 and at most 0.5", claim["reason"])

    def test_plan_refuses_a_share_above_half(self):
        plan = {"edits": ["e"], "strata": {"s": {"cases": 1, "a": 0.6, "control": 0.1, "icc": 0.3}}, "effects": {"e": {"s": 0.0}},
                "case_counts": [40], "sims": 1, "decision": {"non_inferior": True, "preserved_share": 0.6}}
        with self.assertRaisesRegex(ValueError, "at least 0 and at most 0.5"):
            eff.plan(plan)
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "plan.json"
            path.write_text(json.dumps(plan), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(eff.main(["plan", str(path)]), 3)
        self.assertEqual(json.loads(out.getvalue())["verdict"], "INVALID")

    def test_a_loss_the_interval_shows_is_a_regression_even_inside_the_margin(self):
        claim = self.claim(400, (200, 0, 16))
        self.assertTrue(-claim["m2"] < claim["interval"][0] < claim["interval"][1] < 0)
        self.assertEqual((claim["verdict"], claim["reason"]), ("REGRESSION", "interval below 0"))

    def test_a_loss_that_chance_explains_does_not_block(self):
        claim = self.claim(400, (200, 0, 4))
        self.assertLess(claim["interval"][0], 0)
        self.assertGreaterEqual(claim["interval"][1], 0)
        self.assertEqual(claim["verdict"], "NON_INFERIOR")

    def test_a_better_b_whose_gain_is_not_shown_passes_where_the_two_sided_test_does_not(self):
        self.assertEqual(self.claim(80, (40, 6, 2))["verdict"], "NON_INFERIOR")
        self.assertEqual(self.claim(80, (40, 6, 2), non_inferior=False)["verdict"], "INCONCLUSIVE")

    def test_an_improvement_still_passes(self):
        self.assertEqual(self.claim(80, (30, 25, 2))["verdict"], "IMPROVEMENT")

    def test_a_stratum_that_b_breaks_blocks_it(self):
        report = self.report({"new": 400, "old": 20}, {"new": (200, 0, 0), "old": (0, 0, 20)})
        claim = report["claims"]["full"]
        self.assertGreater(claim["interval"][0], -claim["m2"])
        self.assertNotIn(claim["verdict"], ("NON_INFERIOR", "IMPROVEMENT"))
        self.assertLess(report["strata"]["old"]["interval"][1], 0)

    def test_an_early_look_stops_on_it(self):
        claim = self.report({"s": 400}, {"s": (200, 2, 2)}, looks=[0.4, 0.7, 1.0])["claims"]["full"]
        self.assertEqual((claim["verdict"], claim["look"]), ("NON_INFERIOR", 1))

    def test_futility_counts_a_lower_end_above_minus_the_margin_and_an_interval_below_0(self):
        parts = [(1.0, 0.002, 100)]
        self.assertGreater(eff.conditional_power(0.08, parts, 100, 200, 0.025, 0.10, non_inferior=True), 0.95)
        self.assertLess(eff.conditional_power(0.08, parts, 100, 200, 0.025, 0.10), 0.9)
        self.assertGreater(eff.conditional_power(-0.10, parts, 100, 200, 0.025, 0.10, non_inferior=True), 0.9)
        self.assertGreater(eff.conditional_power(-0.10, parts, 100, 200, 0.025, 0.10), 0.9)
        self.assertLessEqual(eff.conditional_power(-0.30, parts, 100, 200, 0.025, 0.40, non_inferior=True), 1.0)

    def test_plan_sizes_a_declared_claim_for_it_with_the_control_in_every_case(self):
        plan = {"edits": ["e"], "strata": {"s": {"cases": 1, "a": 0.6, "control": 0.1, "icc": 0.3}}, "effects": {"e": {"s": 0.0}},
                "case_counts": [150], "sims": 60, "seed": 3}
        new, old = eff.plan({**plan, "decision": {"non_inferior": True}}), eff.plan(plan)
        self.assertEqual(new["expected_verdict"], {"full": "NON_INFERIOR"})
        self.assertEqual([round(x, 9) for x in new["band"]], [0.4, 0.8])
        self.assertEqual(new["rows"][0]["max_sessions"], 3 * 150)
        self.assertGreater(new["rows"][0]["chance_of_expected_verdict"]["full"], old["rows"][0]["chance_of_expected_verdict"]["full"] + 0.2)
        better = eff.plan({**plan, "effects": {"e": {"s": 0.15}}, "decision": {"non_inferior": True}})
        self.assertEqual(better["expected_verdict"], {"full": "NON_INFERIOR"})
        self.assertGreater(better["rows"][0]["chance_of_expected_verdict"]["full"], 0.9)

    def test_plan_finds_no_size_when_the_effect_of_a_leaves_no_reachable_margin(self):
        plan = {"edits": ["e"], "strata": {"s": {"cases": 1, "a": 0.6, "control": 0.6, "icc": 0.3}}, "effects": {"e": {"s": 0.0}},
                "case_counts": [150], "sims": 60, "seed": 3, "decision": {"non_inferior": True}}
        loss = {**plan, "strata": {"s": {"cases": 1, "a": 0.6, "control": 0.5, "icc": 0.3}}, "effects": {"e": {"s": -0.06}}}
        for out in (eff.plan(plan), eff.plan(loss)):
            self.assertEqual((out["rows"], out["smallest_cases_reaching_target"]), ([], None))
            self.assertIn("no size reaches NON_INFERIOR", out["no_size"])
        self.assertIsNotNone(eff.plan({**loss, "effects": {"e": {"s": -0.04}}})["rows"])

    def test_on_the_production_model_the_declaration_changes_nothing_and_an_interval_below_0_blocks(self):
        self.assertEqual(self.claim(101, (40, 2, 12), production=True)["verdict"], "REGRESSION")
        verdicts = [self.claim(101, (40, 0, 3), production=True, non_inferior=flag)["verdict"] for flag in (True, False)]
        self.assertEqual(verdicts, ["NO_MEANINGFUL_CHANGE"] * 2)

    def test_the_command_exits_0_on_it(self):
        spec, passes = two_strata({"s": 400}, {"s": (200, 5, 10)}, decision={"non_inferior": True})
        with tempfile.TemporaryDirectory() as tmp:
            files = [pathlib.Path(tmp) / name for name in ("experiment.json", "rows.jsonl")]
            files[0].write_text(json.dumps(spec), encoding="utf-8")
            files[1].write_text("\n".join(map(json.dumps, rows_for(spec, passes)[1])), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(eff.main(["analyze", *map(str, files)]), 0)


class PlanAnswersTest(unittest.TestCase):
    def plan(self, a, counts, effect=0.2, **extra):
        return eff.plan({"edits": ["e"], "strata": {"s": {"cases": 1, "a": a, "icc": 0.3}}, "effects": {"e": {"s": effect}}, "case_counts": counts,
                         "sims": 40, "decision": {"a_is_control": True}, **extra})

    def test_no_size_comes_with_the_reason_the_runs_failed(self):
        out = self.plan(0.02, [100, 400])
        self.assertIsNone(out["smallest_cases_reaching_target"])
        self.assertIn("floor effect", out["no_size"])
        self.assertRegex(self.plan(0.4, [10, 20])["no_size"], "futility|interval")
        self.assertIsNone(self.plan(0.4, [200], effect=0.4)["no_size"])

    def test_the_size_is_marked_as_one_for_this_design_only(self):
        self.assertIn("score.py", self.plan(0.4, [20])["sized_for"])

    def test_a_declared_mix_is_used_for_the_effect_and_the_runs(self):
        plan = {"edits": ["e"], "strata": {"old": {"cases": 3, "a": 0.5, "icc": 0.3}, "new": {"cases": 1, "a": 0.2, "icc": 0.3}},
                "effects": {"e": {"new": 0.4}}, "case_counts": [40], "sims": 1, "mix": {"old": 1, "new": 1}}
        self.assertEqual(eff.plan(plan)["expected_effect"], {"full": 0.2})
        self.assertEqual(eff.plan({k: v for k, v in plan.items() if k != "mix"})["expected_effect"], {"full": 0.1})

    def test_the_command_reports_a_bad_plan_as_invalid(self):
        bad = {"edits": ["e"], "strata": {"s": {"cases": 1, "a": 0.4, "icc": 0.3}}, "case_counts": [20], "sims": 1,
               "calibration": [{"model": "m", "level": "l", "n": 30, "a": 12}]}
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "plan.json"
            path.write_text(json.dumps(bad), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(eff.main(["plan", str(path)]), 3)
        self.assertEqual(json.loads(out.getvalue())["verdict"], "INVALID")


class SimulationTest(unittest.TestCase):
    def test_equal_arms_are_never_called_an_improvement_or_a_regression(self):
        rng = random.Random(11)
        spec = spec_for(30, control_fraction=0.25)
        called = 0
        for i in range(150):
            truth = {c["id"]: {"p": {"0": (p := float(rng.random() < 0.5)), "1": p}, "control": 0.1} for c in spec["cases"]}
            truth["g1"] = {"p": {"0": 1.0, "1": 1.0}, "control": 1.0}
            report = eff.simulate({**spec, "seed": i}, truth, rng)
            called += report["claims"]["full"]["verdict"] in ("IMPROVEMENT", "REGRESSION")
        self.assertEqual(called, 0)

    def test_a_clear_gain_is_found_with_fewer_sessions_than_the_full_plan(self):
        rng = random.Random(5)
        spec = spec_for(40)
        truth = {c["id"]: {"p": {"0": 1.0 if c["stratum"] == "easy" else 0.0, "1": 1.0}, "control": 0.0} for c in spec["cases"]}
        truth["g1"] = {"p": {"0": 1.0, "1": 1.0}, "control": 1.0}
        report = eff.simulate(spec, truth, rng)
        self.assertEqual(report["claims"]["full"]["verdict"], "IMPROVEMENT")
        self.assertLess(report["sessions"], report["max_sessions"])

    def test_plan_sizes_the_run_and_prices_each_model(self):
        plan = {"edits": ["e"], "strata": {"hard": {"cases": 30, "a": 0.1, "control": 0.2, "icc": 0.9},
                                           "easy": {"cases": 30, "a": 0.95, "control": 0.4, "icc": 0.9}},
                "effects": {"e": {"hard": 0.6}}, "case_counts": [20, 80], "sims": 40, "gate_cases": 2,
                "models": {"m": 0.05}, "decision": {"margin": 0.1}}
        out = eff.plan(plan)
        self.assertEqual(out["expected_verdict"], {"full": "IMPROVEMENT"})
        self.assertLess(out["rows"][0]["mean_sessions"], out["rows"][1]["mean_sessions"])
        self.assertGreater(out["rows"][1]["chance_of_expected_verdict"]["full"], out["rows"][0]["chance_of_expected_verdict"]["full"])
        self.assertAlmostEqual(out["rows"][0]["cost_usd"]["m"]["max"], out["rows"][0]["max_sessions"] * 0.05, places=2)


class CommandLineTest(unittest.TestCase):
    def run_cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = eff.main(list(args))
        return code, json.loads(out.getvalue())

    def test_schedule_then_analyze_round_trip(self):
        spec = spec_for(30)
        with tempfile.TemporaryDirectory() as tmp:
            spec_path, rows_path = pathlib.Path(tmp, "spec.json"), pathlib.Path(tmp, "rows.jsonl")
            spec_path.write_text(json.dumps(spec), encoding="utf-8")
            code, sched = self.run_cli("schedule", str(spec_path))
            self.assertEqual(code, 0)
            self.assertEqual(sched["sessions"], eff.sessions(eff.schedule(spec)))
            _, rows = rows_for(spec, gain)
            rows_path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
            code, report = self.run_cli("analyze", str(spec_path), str(rows_path))
            self.assertEqual(code, 0)
            self.assertEqual(report["claims"]["full"]["verdict"], "IMPROVEMENT")
            rows_path.write_text(json.dumps(rows[0]) + "\n" + json.dumps(rows[0]), encoding="utf-8")
            code, report = self.run_cli("analyze", str(spec_path), str(rows_path))
            self.assertEqual((code, report["verdict"]), (3, "INVALID"))


if __name__ == "__main__":
    unittest.main()
