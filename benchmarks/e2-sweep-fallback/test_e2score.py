#!/usr/bin/env python3
"""Tests of the two-step scorer (e2score.py) on synthetic rows, with efficient.py of this checkout: python3 test_e2score.py

Rows are built so that every pass rate is exact: a case passes an arm when its fixed rank in its stratum is under the rate, so an arm with a
higher rate passes a superset of the cases of a lower one and the paired effect is exactly the difference of the rates.
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import e2score
import size_staged

EFF = e2score.load_efficient()
MIX = {"registered": 0.45, "missing": 0.20, "prefixed": 0.10, "no-sweep": 0.25}
SIZES = {"missing": 45, "registered": 79, "prefixed": 18, "no-sweep": 44}
SAME = {"0": 0.97, "1": 0.97, "control": 0.70}
RATES = {"missing": {"0": 0.33, "1": 0.90, "control": 0.03}, "registered": SAME, "prefixed": {"0": 0.97, "1": 0.97, "control": 0.83},
         "no-sweep": {"0": 0.80, "1": 0.80, "control": 0.20}}


def experiment(sizes=SIZES, step2=True, gate=True, control_fraction=0.5, floor=True):
    cases = [{"id": f"{s[:3]}-{i:03d}", "stratum": s} for s, n in sizes.items() for i in range(n)]
    groups = {"step1": {"strata": ["missing"], "seed": 101}}
    if step2:
        groups["step2"] = {"strata": ["registered", "prefixed", "no-sweep"], "seed": 202}
    return {"model": "test", "mix": MIX, "margin": 0.10, "looks": [0.4, 0.7, 1.0], "control_fraction": control_fraction,
            "gate": gate, "floor": floor, "groups": groups, "cases": cases}


def rows_for(spec, rates, upto=None):
    """Every scheduled run of every group, or only the cases of the first `upto` look of each group."""
    rank = {}
    for s in {c["stratum"] for c in spec["cases"]}:
        ids = sorted(c["id"] for c in spec["cases"] if c["stratum"] == s)
        rank.update({cid: (i * 7 % len(ids) + 0.5) / len(ids) for i, cid in enumerate(ids)})
    strata = {c["id"]: c["stratum"] for c in spec["cases"]}
    out = []
    for name in spec["groups"]:
        sched = EFF.schedule(e2score.group_spec(spec, name))
        last = sched["looks"][upto - 1] if upto else len(sched["cases"])
        for row in sched["cases"][:last]:
            for arm in row["arms"] + (["control"] if row["control"] else []):
                out.append({"case": row["case"], "arm": arm, "pass": rank[row["case"]] < rates[strata[row["case"]]][arm]})
    return out


def with_rates(**changes):
    return {s: {**r, **changes.get(s, {})} for s, r in RATES.items()}


class TwoStep(unittest.TestCase):
    def test_b_better_in_s2_and_equal_elsewhere_passes_both_steps_and_the_gate(self):
        spec = experiment()
        report = e2score.decide(EFF, spec, rows_for(spec, RATES))
        self.assertEqual(report["step1"]["verdict"], "IMPROVEMENT")
        self.assertEqual(report["step2"]["verdict"], "NO_MEANINGFUL_CHANGE")
        self.assertTrue(report["gate"]["passes"], report["gate"])
        self.assertTrue(e2score.passes(report))

    def test_b_equal_to_a_everywhere_fails_step_one_and_step_two_is_not_read(self):
        spec = experiment()
        rates = with_rates(missing={"1": 0.33})
        report = e2score.decide(EFF, spec, rows_for(spec, rates))
        self.assertNotEqual(report["step1"]["verdict"], "IMPROVEMENT")
        self.assertEqual(report["step2"], {"read": False})
        self.assertFalse(e2score.passes(report))
        self.assertEqual(report["status"], "FAIL")

    def test_b_worse_than_a_on_the_rest_by_more_than_the_margin_fails_step_two(self):
        spec = experiment()
        rates = with_rates(registered={"1": 0.75}, **{"no-sweep": {"1": 0.50}})
        report = e2score.decide(EFF, spec, rows_for(spec, rates))
        self.assertEqual(report["step1"]["verdict"], "IMPROVEMENT")
        self.assertEqual(report["step2"]["verdict"], "REGRESSION")
        self.assertFalse(e2score.passes(report))

    def test_the_gate_fails_when_a_equals_the_control(self):
        spec = experiment()
        rates = {s: {**r, "control": r["0"]} for s, r in RATES.items()}
        report = e2score.decide(EFF, spec, rows_for(spec, rates))
        self.assertEqual(report["step1"]["verdict"], "IMPROVEMENT")
        self.assertEqual(report["step2"]["verdict"], "NO_MEANINGFUL_CHANGE")
        self.assertFalse(report["gate"]["passes"])
        self.assertFalse(e2score.passes(report))

    def test_a_decisive_early_look_stops_the_group_and_later_rows_are_ignored(self):
        spec = experiment()
        rates = with_rates(missing={"0": 0.2, "1": 1.0})
        rows = rows_for(spec, rates)
        report = e2score.decide(EFF, spec, rows)
        stop = report["step1"]
        self.assertEqual(stop["verdict"], "IMPROVEMENT")
        self.assertLess(stop["look"], 3)
        self.assertLess(stop["cases_used"], SIZES["missing"])
        sched = EFF.schedule(e2score.group_spec(spec, "step1"))
        late = {r["case"] for r in sched["cases"][stop["cases_used"]:]}
        flipped = [{**r, "pass": not r["pass"]} if r["case"] in late else r for r in rows]
        again = e2score.decide(EFF, spec, flipped)
        self.assertEqual(again["step1"], stop)
        self.assertEqual(again["step2"]["verdict"], report["step2"]["verdict"])

    def test_a_group_with_only_some_looks_run_is_waiting_not_decided(self):
        spec = experiment()
        report = e2score.decide(EFF, spec, rows_for(spec, with_rates(missing={"0": 0.33, "1": 0.34}), upto=1))
        self.assertEqual(report["status"], "WAITING")
        self.assertIn("waiting", report["step1"]["stop"])

    def test_step_two_rows_are_waited_for_after_an_improvement_in_step_one(self):
        spec = experiment()
        rows = [r for r in rows_for(spec, RATES) if r["case"].startswith("mis")]
        report = e2score.decide(EFF, spec, rows)
        self.assertEqual(report["step1"]["verdict"], "IMPROVEMENT")
        self.assertEqual(report["status"], "WAITING")
        self.assertEqual(report["step2"]["read"], True)

    def test_an_opus_group_decides_step_one_alone_and_waives_the_floor_and_the_gate(self):
        spec = experiment({"missing": 30}, step2=False, gate=False, control_fraction=0, floor=False)
        rates = {"missing": {"0": 0.03, "1": 0.63, "control": 0.03}}
        report = e2score.decide(EFF, spec, rows_for(spec, rates))
        self.assertEqual(report["step1"]["verdict"], "IMPROVEMENT")
        self.assertNotIn("step2", report)
        self.assertEqual(report["gate"], {"waived": True})
        self.assertTrue(e2score.opus_ok(report))

    def test_a_floor_effect_in_step_one_is_inconclusive_on_sonnet_but_not_where_the_experiment_waives_it(self):
        sonnet = experiment()
        floored = e2score.decide(EFF, sonnet, rows_for(sonnet, with_rates(missing={"0": 0.05, "1": 0.90})))
        self.assertEqual(floored["step1"]["verdict"], "INCONCLUSIVE")
        self.assertEqual(floored["step1"]["reason"], "floor effect")
        self.assertEqual(floored["step2"], {"read": False})
        self.assertFalse(e2score.passes(floored))
        opus = experiment({"missing": 30}, step2=False, gate=False, control_fraction=0, floor=False)
        waived = e2score.decide(EFF, opus, rows_for(opus, {"missing": {"0": 0.05, "1": 0.90, "control": 0.0}}))
        self.assertEqual(waived["step1"]["verdict"], "IMPROVEMENT")
        self.assertTrue(e2score.opus_ok(waived))

    def test_the_floor_test_applies_to_every_group_that_does_not_waive_it_and_a_ceiling_is_still_allowed(self):
        spec = experiment()
        low_rest = e2score.decide(EFF, spec, rows_for(spec, with_rates(registered={"0": 0.05, "1": 0.05}, prefixed={"0": 0.05, "1": 0.05}, **{"no-sweep": {"0": 0.05, "1": 0.05}})))
        self.assertEqual(low_rest["step1"]["verdict"], "IMPROVEMENT")
        self.assertEqual((low_rest["step2"]["verdict"], low_rest["step2"]["reason"]), ("INCONCLUSIVE", "floor effect"))
        self.assertFalse(e2score.passes(low_rest))
        high = e2score.decide(EFF, spec, rows_for(spec, RATES))
        self.assertEqual(high["step2"]["verdict"], "NO_MEANINGFUL_CHANGE")

    def test_an_opus_group_that_loses_is_a_regression_and_blocks(self):
        spec = experiment({"missing": 30}, step2=False, gate=False, control_fraction=0, floor=False)
        report = e2score.decide(EFF, spec, rows_for(spec, {"missing": {"0": 0.9, "1": 0.3, "control": 0.0}}))
        self.assertEqual(report["step1"]["verdict"], "REGRESSION")
        self.assertFalse(e2score.opus_ok(report))

    def test_the_frozen_rule_needs_sonnet_to_pass_and_opus_not_to_be_regression_or_inconclusive(self):
        spec = experiment()
        sonnet = e2score.decide(EFF, spec, rows_for(spec, RATES))
        o = experiment({"missing": 30}, step2=False, gate=False, control_fraction=0, floor=False)
        good = e2score.decide(EFF, o, rows_for(o, {"missing": {"0": 0.03, "1": 0.63, "control": 0.03}}))
        bad = e2score.decide(EFF, o, rows_for(o, {"missing": {"0": 0.9, "1": 0.3, "control": 0.0}}))
        self.assertTrue(e2score.open_pr(sonnet, good))
        self.assertFalse(e2score.open_pr(sonnet, bad))
        self.assertFalse(e2score.open_pr({**sonnet, "gate": {"passes": False}}, good))

    def test_the_cells_of_a_look_follow_the_schedule_and_cover_every_case_once(self):
        spec = experiment()
        sched = EFF.schedule(e2score.group_spec(spec, "step1"))
        seen = []
        for look in (1, 2, 3):
            seen += e2score.cells(EFF, spec, "step1", look)
        self.assertEqual([c for c, a in seen if a == "a"], [r["case"] for r in sched["cases"]])
        self.assertEqual({a for _, a in seen}, {"a", "b", "control"})
        self.assertEqual(sorted(c for c, a in seen if a == "control"), sorted(r["case"] for r in sched["cases"] if r["control"]))
        first = e2score.cells(EFF, spec, "step1", 1)
        self.assertEqual(len([1 for _, a in first if a == "a"]), sched["looks"][0])

    def test_results_become_rows_and_an_invalid_result_voids_the_run(self):
        good = [{"case": "x", "arm": "a", "passed": True, "valid": True}, {"case": "x", "arm": "b", "passed": False, "valid": True},
                {"case": "x", "arm": "control", "passed": False, "valid": True}]
        self.assertEqual(e2score.rows_from_results(good), [{"case": "x", "arm": "0", "pass": True}, {"case": "x", "arm": "1", "pass": False},
                                                           {"case": "x", "arm": "control", "pass": False}])
        with self.assertRaises(ValueError):
            e2score.rows_from_results([{**good[0], "valid": False}])

    def test_the_command_line_prints_the_same_report_as_decide(self):
        spec = experiment()
        rows = rows_for(spec, RATES)
        tmp = Path(__import__("tempfile").mkdtemp())
        (tmp / "spec.json").write_text(json.dumps(spec))
        (tmp / "rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        done = subprocess.run([sys.executable, str(HERE / "e2score.py"), "analyze", str(tmp / "spec.json"), str(tmp / "rows.jsonl")],
                              capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(done.stdout), json.loads(json.dumps(e2score.decide(EFF, spec, rows))))
        for f in tmp.iterdir():
            f.unlink()
        tmp.rmdir()


class PlanFiles(unittest.TestCase):
    def load(self, name):
        return json.loads((HERE / name).read_text(encoding="utf-8"))

    def test_the_experiment_files_hold_the_planned_clusters_and_the_opus_ones_are_a_subset_of_the_sonnet_missing_ones(self):
        sonnet, opus = self.load("experiment-sonnet.json"), self.load("experiment-opus.json")
        count = lambda spec: {s: sum(c["stratum"] == s for c in spec["cases"]) for s in sorted({c["stratum"] for c in spec["cases"]})}
        self.assertEqual(count(sonnet), {"missing": 45, "no-sweep": 44, "prefixed": 18, "registered": 79})
        self.assertEqual(count(opus), {"missing": 30})
        missing = {c["id"] for c in sonnet["cases"] if c["stratum"] == "missing"}
        self.assertLessEqual({c["id"] for c in opus["cases"]}, missing)
        self.assertEqual({c["id"] for c in sonnet["cases"]}, {p.stem for p in (HERE / "cases" / "test").glob("*.json")})
        self.assertEqual(sonnet, e2score_make()[0])
        self.assertEqual(opus, e2score_make()[1])

    def test_the_sonnet_control_runs_on_half_the_cases_of_every_stratum_and_opus_runs_none(self):
        sonnet, opus = self.load("experiment-sonnet.json"), self.load("experiment-opus.json")
        controls = {}
        for group in sonnet["groups"]:
            for row in EFF.schedule(e2score.group_spec(sonnet, group))["cases"]:
                controls.setdefault(row["stratum"], []).append(row["control"])
        self.assertEqual({s: (sum(v), len(v)) for s, v in controls.items()}, {"missing": (22, 45), "registered": (40, 79), "prefixed": (9, 18), "no-sweep": (22, 44)})
        self.assertFalse(any(r["control"] for r in EFF.schedule(e2score.group_spec(opus, "step1"))["cases"]))
        self.assertFalse(opus["gate"])
        self.assertEqual((sonnet["jobs"], opus["jobs"]), (6, 2))
        self.assertFalse(opus["floor"])
        self.assertTrue(sonnet["floor"])
        self.assertNotIn("step2", opus["groups"])


class LooksFile(unittest.TestCase):
    def test_looks_json_holds_the_cells_of_every_look_of_both_models_and_is_what_make_experiments_writes(self):
        import make_experiments
        frozen = json.loads((HERE / "looks.json").read_text(encoding="utf-8"))
        self.assertEqual(frozen, make_experiments.looks())
        self.assertEqual({m: sorted(g) for m, g in frozen.items()}, {"sonnet": ["step1", "step2"], "opus": ["step1"]})
        self.assertEqual([len(look) for look in frozen["sonnet"]["step1"]], [len(e2score.cells(EFF, json.loads((HERE / "experiment-sonnet.json").read_text()), "step1", n)) for n in (1, 2, 3)])
        self.assertEqual(sum(len(look) for look in frozen["opus"]["step1"]), 60)


def e2score_make():
    import make_experiments
    return make_experiments.build()


class SizingSharesTheScorer(unittest.TestCase):
    def test_the_sizing_calls_the_scorers_decision_function(self):
        self.assertIs(size_staged.e2score, e2score)
        self.assertIs(size_staged.decide, e2score.decide)

    def test_the_sizing_waives_the_floor_only_when_its_plan_says_so(self):
        import random
        plan = {"strata": {"missing": {"cases": 1.0}}, "sizes": {"missing": 4}}
        self.assertTrue(size_staged.experiment(plan, {"missing": 4}, random.Random(1))["floor"])
        self.assertFalse(size_staged.experiment({**plan, "floor": False}, {"missing": 4}, random.Random(1))["floor"])

    def test_a_simulated_cell_is_decided_by_the_scorer_on_rows(self):
        calls = []
        real = e2score.decide
        e2score.decide = size_staged.decide = lambda *a, **k: (calls.append(1), real(*a, **k))[1]
        try:
            plan = {"strata": {s: {"cases": MIX[s] * 100, "a": RATES[s]["0"], "control": RATES[s]["control"], "icc": 0.3} for s in MIX},
                    "usd": {"a": 0.03, "control": 0.02}, "sims": 2, "seed": 5, "control_fraction": 0.5}
            row = size_staged.one_cell(EFF, plan, 12, {"registered": 15, "prefixed": 3, "no-sweep": 12}, 0.45, 0.0, __import__("random").Random(1))
        finally:
            e2score.decide = size_staged.decide = real
        self.assertEqual(len(calls), 2)
        self.assertEqual(sum(row["step1"].values()), 1.0)


if __name__ == "__main__":
    unittest.main()
