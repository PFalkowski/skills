import importlib.util
import hashlib
import json
import pathlib
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "benchmark_skill_score", ROOT / "benchmark-skill" / "scripts" / "score.py"
)
score = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(score)


def records_for(clusters, repeats=2, *, quality_floor=0.0, min_clusters=1,
                frozen=True, validated=True, sampling="representative"):
    cases = []
    records = [{"type": "manifest", "config": {
        "version": 1, "repeats": repeats, "model": "mock:latest",
        "options": {"temperature": 0, "seed": 0, "num_ctx": 4096,
                    "num_predict": 128}, "decision": {
            "margin": 0.05, "alpha": 0.05, "min_clusters": min_clusters,
            "quality_floor": quality_floor, "sampling": sampling,
            "holdout_frozen": frozen, "grader_validated": validated,
        }}}
    ]
    for index, (cluster, a_pass, b_pass) in enumerate(clusters):
        case_id = "case-" + cluster + "-" + str(index)
        grader = {"type": "exact", "expected": "good"}
        cases.append({"id": case_id, "cluster": cluster, "split": "test",
                      "critical": False, "input": "input " + case_id, "grader": grader})
        for trial in range(repeats):
            for arm, passed in (("a", a_pass), ("b", b_pass)):
                output = "good" if passed else "bad"
                request = {"model": "mock:latest", "system": f"prompt {arm}",
                           "prompt": "input " + case_id, "stream": False,
                           "options": records[0]["config"]["options"], "keep_alive": 0}
                request_hash = hashlib.sha256(json.dumps(
                    request, ensure_ascii=False, sort_keys=True,
                    separators=(",", ":")).encode("utf-8")).hexdigest()
                records.append({"type": "request", "case_id": case_id,
                                "arm": arm, "trial": trial,
                                "request_hash": request_hash, "request": request})
                records.append({"type": "result", "case_id": case_id,
                                "arm": arm, "trial": trial,
                                "cluster": cluster, "split": "test",
                                "passed": passed, "valid": True,
                                "request_hash": request_hash,
                                "output": output,
                                "response": {"response": output, "done": True,
                                             "done_reason": "stop", "eval_count": 8,
                                             "prompt_eval_count": 12, "total_duration": 100}})
    records[0]["config"]["cases"] = cases
    snapshots = {arm: [{"text": "prompt " + arm,
                        "sha256": hashlib.sha256(("prompt " + arm).encode()).hexdigest()}]
                 for arm in ("a", "b")}
    grader_hashes = {case["id"]: hashlib.sha256(json.dumps(
        case["grader"], ensure_ascii=False, sort_keys=True,
        separators=(",", ":")).encode()).hexdigest() for case in cases}
    records[0] = {"type": "manifest", "config": records[0]["config"],
                  "identity": {"engine": "ollama", "version": "0.1.0",
                               "model": "mock:latest", "digest": "sha256:mock",
                               "template_hash": "a" * 64, "system_hash": "b" * 64,
                               "parameters_hash": "c" * 64, "model_info_hash": "d" * 64,
                               "modelfile_hash": "e" * 64},
                  "runner_hash": "f" * 64, "scorer_hash": "0" * 64,
                  "hardware": {"platform": "test"},
                  "source_snapshots": snapshots, "grader_hashes": grader_hashes}
    records.append({"type": "complete", "results": len(cases) * 2 * repeats})
    return records


class PairedIntervalTests(unittest.TestCase):
    def test_zero_discordance_has_nonzero_width(self):
        low, high = score.paired_interval(0, 0, 40, 0.05)
        self.assertLess(low, 0)
        self.assertGreater(high, 0)
        self.assertGreater(high - low, 0)

    def test_all_wins_interval_matches_exact_binomial_boundary(self):
        low, high = score.paired_interval(10, 0, 10, 0.05)
        self.assertAlmostEqual(low, 0.2903900, places=6)
        self.assertAlmostEqual(high, 1.0, places=12)

    def test_alpha_must_be_strictly_below_one(self):
        with self.assertRaises(ValueError):
            score.paired_interval(0, 0, 10, 1)


class AnalyzeTests(unittest.TestCase):
    def test_equivalence_requires_enough_independent_evidence(self):
        enough = records_for([(f"c{i}", True, True) for i in range(100)])
        self.assertEqual(score.analyze(enough)["verdict"], "NO_MEANINGFUL_CHANGE")
        small = records_for([(f"c{i}", True, True) for i in range(10)])
        self.assertEqual(score.analyze(small)["verdict"], "INCONCLUSIVE")

    def test_population_regression_without_critical_flags(self):
        data = records_for([(f"c{i}", True, False) for i in range(100)])
        self.assertEqual(score.analyze(data)["verdict"], "REGRESSION")

    def test_unvalidated_critical_grader_cannot_decide(self):
        data = records_for([("x", True, False)], validated=False)
        data[0]["config"]["cases"][0]["critical"] = True
        self.assertEqual(score.analyze(data)["verdict"], "INCONCLUSIVE")

    def test_shared_critical_failure_blocks_promotion(self):
        data = records_for([(f"c{i}", True, True) for i in range(100)] + [("gate", False, False)])
        case = data[0]["config"]["cases"][-1]
        case["split"], case["critical"] = "gate", True
        for row in data:
            if row.get("type") == "result" and row["case_id"] == case["id"]:
                row["split"] = "gate"
        report = score.analyze(data)
        self.assertEqual(report["verdict"], "INCONCLUSIVE")
        self.assertEqual(report["candidate_critical_failures"], [case["id"]])

    def test_json_boolean_is_not_numeric_one(self):
        case = {"grader": {"type": "json_equal", "expected": {"value": 1}}}
        self.assertFalse(score._builtin_grade(case, '{"value":true}'))

    def test_missing_pins_and_corrupt_sources_are_invalid(self):
        data = records_for([("x", True, True)])
        del data[0]["identity"]
        self.assertEqual(score.analyze(data)["verdict"], "INVALID")
        data = records_for([("x", True, True)])
        data[0]["source_snapshots"]["a"][0]["text"] += "different"
        self.assertEqual(score.analyze(data)["verdict"], "INVALID")

    def test_rehashed_wrong_prompt_is_rejected(self):
        data = records_for([("x", True, True)])
        req = next(r for r in data if r["type"] == "request")
        res = next(r for r in data if r["type"] == "result")
        req["request"]["system"] = "Different instructions"
        req["request_hash"] = score._request_hash(req["request"])
        res["request_hash"] = req["request_hash"]
        self.assertEqual(score.analyze(data)["verdict"], "INVALID")

    def test_recorded_grade_must_agree_with_raw_output(self):
        data = records_for([("x", True, True)])
        next(r for r in data if r["type"] == "result")["passed"] = False
        self.assertEqual(score.analyze(data)["verdict"], "INVALID")

    def test_invalid_incomplete_or_duplicate_cells_never_score(self):
        data = records_for([("x", True, True)])
        self.assertEqual(score.analyze(data)["verdict"], "INCONCLUSIVE")
        data.pop()
        self.assertEqual(score.analyze(data)["verdict"], "INVALID")
        data = records_for([("x", True, True)])
        request = next(r for r in data if r["type"] == "request")
        data.insert(-1, dict(request))
        self.assertEqual(score.analyze(data)["verdict"], "INVALID")

    def test_deeply_nested_json_output_fails_the_grade_without_crashing(self):
        case = {"grader": {"type": "json_equal", "expected": {"x": 1}}}
        self.assertFalse(score._builtin_grade(case, "[" * 100000))

    def test_undecodable_input_file_is_invalid_exit_code(self):
        with tempfile.TemporaryDirectory() as temp:
            source = pathlib.Path(temp) / "bad.jsonl"
            source.write_bytes(bytes([0xFF, 0xFE]))
            report = pathlib.Path(temp) / "report.json"
            self.assertEqual(score.main([str(source), str(report)]), 3)
            self.assertEqual(json.loads(report.read_text(encoding="utf-8"))["verdict"], "INVALID")

    def test_deeply_nested_input_line_is_invalid_exit_code(self):
        with tempfile.TemporaryDirectory() as temp:
            source = pathlib.Path(temp) / "deep.jsonl"
            source.write_text("[" * 100000, encoding="utf-8")
            report = pathlib.Path(temp) / "report.json"
            self.assertEqual(score.main([str(source), str(report)]), 3)
            self.assertEqual(json.loads(report.read_text(encoding="utf-8"))["verdict"], "INVALID")

    def test_invalid_result_is_invalid(self):
        data = records_for([("x", True, True)])
        next(r for r in data if r["type"] == "result")["valid"] = False
        self.assertEqual(score.analyze(data)["verdict"], "INVALID")

    def test_repeated_trials_do_not_inflate_cluster_n(self):
        data = records_for([("x", False, True)], repeats=8)
        report = score.analyze(data)
        self.assertEqual(report["metrics"]["test"]["clusters"], 1)
        self.assertEqual(report["metrics"]["test"]["wins"], 1)

    def test_critical_failure_precedes_mean(self):
        data = records_for([("x", True, False)])
        data[0]["config"]["cases"][0]["critical"] = True
        report = score.analyze(data)
        self.assertEqual(report["verdict"], "REGRESSION")
        self.assertEqual(report["introduced_critical_failures"], ["case-x-0"])

    def test_quality_floor_blocks_nonregression_claims(self):
        data = records_for([("a", False, True), ("b", False, True)],
                           quality_floor=0.9)
        self.assertEqual(score.analyze(data)["verdict"], "INCONCLUSIVE")

    def test_only_representative_frozen_validated_sample_can_claim(self):
        data = records_for([(f"a{i}", i < 10, True) for i in range(40)], min_clusters=30)
        report = score.analyze(data)
        self.assertEqual(report["verdict"], "IMPROVEMENT")
        for key, value in (("frozen", False), ("validated", False),
                           ("sampling", "curated")):
            altered = records_for([(f"a{i}", i < 10, True) for i in range(40)], min_clusters=30,
                                  frozen=False if key == "frozen" else True,
                                  validated=False if key == "validated" else True,
                                  sampling="curated" if key == "sampling" else "representative")
            self.assertEqual(score.analyze(altered)["verdict"], "INCONCLUSIVE")

    def test_a_gain_is_an_improvement_when_its_interval_is_above_0_though_not_above_the_margin(self):
        data = records_for([(f"c{i}", i < 40, i < 52) for i in range(100)])
        report = score.analyze(data)
        self.assertTrue(0 < report["test_delta_interval"][0] < 0.05)
        self.assertEqual((report["verdict"], report["reason"]), ("IMPROVEMENT", None))

    def test_a_gain_inside_the_margin_is_an_improvement_named_small(self):
        data = records_for([(f"c{i}", i < 250, i < 262) for i in range(500)], repeats=1)
        report = score.analyze(data)
        self.assertTrue(0 < report["test_delta_interval"][0] < report["test_delta_interval"][1] < 0.05)
        self.assertEqual((report["verdict"], report["reason"]), ("IMPROVEMENT", "small gain: the interval lies within the margin"))
        self.assertAlmostEqual(report["test_point_delta"], 0.024)

    def test_a_loss_inside_the_margin_whose_interval_lies_below_0_is_a_regression(self):
        data = records_for([(f"c{i}", i < 262, i < 250) for i in range(500)], repeats=1)
        report = score.analyze(data)
        self.assertTrue(-0.05 < report["test_delta_interval"][0] < report["test_delta_interval"][1] < 0)
        self.assertEqual(report["verdict"], "REGRESSION")

    def non_inferior_run(self, b_pass=lambda i: i < 255 or 262 <= i < 266, **decision):
        data = records_for([(f"c{i}", i < 262, b_pass(i)) for i in range(500)], repeats=1)
        data[0]["config"]["decision"].update(non_inferior=True, **decision)
        return data

    def test_a_declared_same_behaviour_claim_passes_when_the_loss_is_inside_half_of_a_s_shown_effect(self):
        data = self.non_inferior_run()
        report = score.analyze(data, {"control_passed_case_ids": case_ids(data)[:100]})
        wins, losses = 162, 0
        self.assertEqual(report["gates"]["m1"], score.paired_interval(wins, losses, 500, 0.05)[0])
        self.assertAlmostEqual(report["gates"]["m2"], report["gates"]["m1"] / 2)
        self.assertTrue(-report["gates"]["m2"] < report["test_delta_interval"][0] < 0 < report["test_delta_interval"][1])
        self.assertEqual(report["verdict"], "NON_INFERIOR")

    def test_the_same_loss_beside_a_small_effect_of_a_does_not_pass(self):
        data = self.non_inferior_run()
        report = score.analyze(data, {"control_passed_case_ids": case_ids(data)[:250]})
        self.assertGreater(report["gates"]["m1"], 0)
        self.assertLess(report["test_delta_interval"][0], -report["gates"]["m2"])
        self.assertEqual(report["verdict"], "INCONCLUSIVE")

    def test_no_shown_effect_of_a_or_no_control_leaves_no_margin(self):
        data = self.non_inferior_run()
        none = score.analyze(data, {"control_passed_case_ids": case_ids(data)[:262]})
        self.assertLessEqual(none["gates"]["m1"], 0)
        self.assertEqual((none["verdict"], none["reason"]), ("INCONCLUSIVE", "skill not visible"))
        self.assertEqual((score.analyze(data)["verdict"], score.analyze(data)["reason"]), ("INCONCLUSIVE", "control not run"))

    def test_a_declared_share_to_keep_sets_the_margin(self):
        for share in (0.0, 0.25, 0.5):
            data = self.non_inferior_run(preserved_share=share)
            report = score.analyze(data, {"control_passed_case_ids": case_ids(data)[:100]})
            self.assertAlmostEqual(report["gates"]["m2"], (1 - share) * report["gates"]["m1"])

    def test_a_share_above_half_or_below_0_is_invalid(self):
        for share in (-0.1, 1.0, "half"):
            self.assertEqual(score.analyze(self.non_inferior_run(preserved_share=share))["verdict"], "INVALID")
        for share in (0.55, 0.9):
            report = score.analyze(self.non_inferior_run(preserved_share=share))
            self.assertEqual(report["verdict"], "INVALID")
            self.assertIn("at least 0 and at most 0.5", report["errors"][0])

    def test_a_small_certain_loss_on_a_declared_claim_is_a_regression(self):
        data = self.non_inferior_run(b_pass=lambda i: i < 250)
        report = score.analyze(data, {"control_passed_case_ids": case_ids(data)[:100]})
        self.assertTrue(-report["gates"]["m2"] < report["test_delta_interval"][0] < report["test_delta_interval"][1] < 0)
        self.assertEqual(report["verdict"], "REGRESSION")

    def test_a_better_b_whose_gain_is_not_shown_passes_where_the_two_sided_test_does_not(self):
        clusters = [(f"c{i}", i < 50, i < 56) for i in range(100)]
        self.assertEqual(score.analyze(records_for(clusters, repeats=1))["verdict"], "INCONCLUSIVE")
        data = records_for(clusters, repeats=1)
        data[0]["config"]["decision"]["non_inferior"] = True
        self.assertEqual(score.analyze(data, {"control_passed_case_ids": case_ids(data)[:20]})["verdict"], "NON_INFERIOR")

    def test_the_declaration_must_be_boolean(self):
        data = records_for([(f"c{i}", True, True) for i in range(20)])
        data[0]["config"]["decision"]["non_inferior"] = "yes"
        self.assertEqual(score.analyze(data)["verdict"], "INVALID")

    def test_the_command_exits_0_on_non_inferior(self):
        data = self.non_inferior_run()
        with tempfile.TemporaryDirectory() as folder:
            run, out, context = (pathlib.Path(folder) / name for name in ("run.jsonl", "report.json", "context.json"))
            run.write_text("\n".join(json.dumps(r) for r in data), encoding="utf-8")
            context.write_text(json.dumps({"control_passed_case_ids": case_ids(data)[:100]}), encoding="utf-8")
            self.assertEqual(score.main([str(run), str(out), "--context", str(context)]), 0)
            self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["verdict"], "NON_INFERIOR")

    def test_identical_bad_results_are_not_an_improvement(self):
        data = records_for([(f"a{i}", False, False) for i in range(40)], min_clusters=30)
        self.assertEqual(score.analyze(data)["verdict"], "INCONCLUSIVE")

    def test_output_diagnostics_are_always_reported(self):
        data = records_for([("x", True, True)])
        report = score.analyze(data)
        self.assertEqual(report["diagnostics"]["same_outputs"], 2)
        self.assertEqual(report["diagnostics"]["different_outputs"], 0)
        self.assertEqual(report["diagnostics"]["score_changes"], 0)

    def test_boolean_is_not_accepted_as_numeric_config(self):
        data = records_for([("x", True, True)])
        data[0]["config"]["decision"]["margin"] = True
        self.assertEqual(score.analyze(data)["verdict"], "INVALID")

    def test_request_must_precede_result_and_hash_must_match(self):
        data = records_for([("x", True, True)])
        request_index = next(i for i, r in enumerate(data) if r["type"] == "request")
        result_index = next(i for i, r in enumerate(data) if r["type"] == "result")
        data[request_index], data[result_index] = data[result_index], data[request_index]
        self.assertEqual(score.analyze(data)["verdict"], "INVALID")
        data = records_for([("x", True, True)])
        next(r for r in data if r["type"] == "result")["request_hash"] = "0" * 64
        self.assertEqual(score.analyze(data)["verdict"], "INVALID")

    def test_trial_float_and_cluster_split_leak_are_invalid(self):
        data = records_for([("x", True, True)])
        next(r for r in data if r["type"] == "result")["trial"] = 0.0
        self.assertEqual(score.analyze(data)["verdict"], "INVALID")
        data = records_for([("x", True, True)])
        data[0]["config"]["cases"].append({"id": "dev-case", "cluster": "x",
                                            "split": "dev", "critical": False})
        with self.assertRaises(ValueError):
            score.validate_config(data[0]["config"])
        self.assertEqual(score.analyze(data)["verdict"], "INVALID")

    def test_footer_result_count_and_new_diagnostics(self):
        data = records_for([("x", False, False)])
        data[-1]["results"] = 3
        self.assertEqual(score.analyze(data)["verdict"], "INVALID")
        data = records_for([("x", False, False)])
        for result in (r for r in data if r["type"] == "result"):
            result["output"] = "same"
            result["response"]["response"] = "same"
        report = score.analyze(data)
        self.assertEqual(report["test_point_delta"], 0)
        self.assertEqual(report["diagnostics"]["shared_failure_case_ids"], ["case-x-0"])
        self.assertEqual(report["diagnostics"]["repeated_output_stability"]["stable_cases"],
                         {"a": 1, "b": 1})

    def test_gate_cases_are_descriptive_and_cannot_inflate_test_n(self):
        data = records_for([(f"c{i}", True, True) for i in range(30)], min_clusters=30)
        grader = {"type": "exact", "expected": "good"}
        case = {"id": "rare-critical", "cluster": "rare", "split": "gate",
                "critical": True, "input": "gate input", "grader": grader}
        data[0]["config"]["cases"].append(case)
        events = []
        for trial in range(2):
            for arm in ("a", "b"):
                request = {"model": "mock:latest", "system": f"prompt {arm}",
                           "prompt": "gate input", "stream": False,
                           "options": data[0]["config"]["options"], "keep_alive": 0}
                request_hash = hashlib.sha256(json.dumps(
                    request, ensure_ascii=False, sort_keys=True,
                    separators=(",", ":")).encode("utf-8")).hexdigest()
                events.append({"type": "request", "case_id": case["id"], "arm": arm,
                               "trial": trial, "request_hash": request_hash,
                               "request": request})
                output = "good" if arm == "a" else "bad"
                events.append({"type": "result", "case_id": case["id"], "arm": arm,
                               "trial": trial, "request_hash": request_hash,
                               "cluster": case["cluster"], "split": case["split"],
                               "passed": arm == "a", "valid": True, "output": output,
                               "response": {"response": output, "done": True,
                                            "done_reason": "stop", "eval_count": 8,
                                            "prompt_eval_count": 12}})
        data[0]["grader_hashes"][case["id"]] = hashlib.sha256(json.dumps(
            grader, ensure_ascii=False, sort_keys=True,
            separators=(",", ":")).encode()).hexdigest()
        data[-1:-1] = events
        data[-1]["results"] = 30 * 2 * 2 + 2 * 2
        report = score.analyze(data)
        self.assertEqual(report["metrics"]["test"]["clusters"], 30)
        self.assertEqual(report["metrics"]["gate"]["clusters"], 1)
        self.assertEqual(report["verdict"], "REGRESSION")
        self.assertEqual(report["introduced_critical_failures"], ["rare-critical"])


def case_ids(data):
    return [case["id"] for case in data[0]["config"]["cases"]]


class GateTests(unittest.TestCase):
    def test_ceiling_on_the_last_suite_is_inconclusive_with_the_reason(self):
        data = records_for([(f"c{i}", True, True) for i in range(20)])
        for context in (None, {"last_allowed_suite": True}):
            report = score.analyze(data, context)
            self.assertEqual(report["verdict"], "INCONCLUSIVE")
            self.assertEqual(report["reason"], "ceiling")
            self.assertTrue(report["gates"]["ceiling"])

    def test_ceiling_with_a_tight_interval_still_shows_no_meaningful_change(self):
        data = records_for([(f"c{i}", True, True) for i in range(100)])
        report = score.analyze(data, {"last_allowed_suite": True})
        self.assertEqual(report["verdict"], "NO_MEANINGFUL_CHANGE")
        self.assertTrue(report["gates"]["ceiling"])

    def test_ceiling_before_the_last_suite_is_inconclusive_with_next_step(self):
        data = records_for([(f"c{i}", True, True) for i in range(100)])
        report = score.analyze(data, {"last_allowed_suite": False})
        self.assertEqual(report["verdict"], "INCONCLUSIVE")
        self.assertEqual(report["reason"], "ceiling")
        self.assertEqual(report["next_step"], "run the next rung")

    def test_a_ceiling_does_not_hide_a_regression(self):
        data = records_for([(f"c{i}", True, False) for i in range(100)])
        report = score.analyze(data, {"last_allowed_suite": False})
        self.assertEqual(report["verdict"], "REGRESSION")

    def test_floor_effect(self):
        data = records_for([(f"c{i}", False, False) for i in range(100)])
        last = score.analyze(data, {"last_allowed_suite": True})
        self.assertEqual(last["verdict"], "INCONCLUSIVE")
        self.assertEqual(last["reason"], "floor effect")
        self.assertNotIn("next_step", last)
        earlier = score.analyze(data, {"last_allowed_suite": False})
        self.assertEqual(earlier["reason"], "floor effect")
        self.assertEqual(earlier["next_step"], "run the next rung")

    def test_a_rate_at_the_margin_is_a_floor_effect(self):
        data = records_for([("w", True, True)] + [(f"c{i}", False, False) for i in range(19)])
        self.assertEqual(score.analyze(data)["reason"], "floor effect")

    def test_ceiling_rate_must_exceed_twice_the_margin(self):
        data = records_for([("x", True, True)])
        for rate in (0.10, 0.05, 1.5, True):
            report = score.analyze(data, {"ceiling_rate": rate})
            self.assertEqual(report["verdict"], "INVALID", rate)

    def test_a_lower_frozen_ceiling_rate_changes_the_detection(self):
        data = records_for([(f"c{i}", i < 8, i < 8) for i in range(10)])
        self.assertFalse(score.analyze(data)["gates"]["ceiling"])
        report = score.analyze(data, {"ceiling_rate": 0.8})
        self.assertTrue(report["gates"]["ceiling"])
        self.assertEqual(report["gates"]["ceiling_rate"], 0.8)

    def test_an_earlier_loss_beyond_the_margin_blocks_a_later_clean_verdict(self):
        data = records_for([(f"c{i}", i < 50, i < 50) for i in range(100)])
        self.assertEqual(score.analyze(data)["verdict"], "NO_MEANINGFUL_CHANGE")
        report = score.analyze(data, {"earlier_suite_effects": [-0.2, 0.1]})
        self.assertEqual(report["verdict"], "INCONCLUSIVE")
        self.assertEqual(report["reason"], "earlier loss")
        small = score.analyze(data, {"earlier_suite_effects": [-0.05, 0.0]})
        self.assertEqual(small["verdict"], "NO_MEANINGFUL_CHANGE")

    def test_the_skill_must_beat_the_control_by_more_than_the_margin(self):
        data = records_for([(f"c{i}", i < 50, i < 50) for i in range(100)])
        ids = case_ids(data)
        same = score.analyze(data, {"control_passed_case_ids": ids[:50]})
        self.assertEqual(same["verdict"], "INCONCLUSIVE")
        self.assertEqual(same["reason"], "skill not visible")
        slightly = score.analyze(data, {"control_passed_case_ids": ids[:46]})
        self.assertEqual(slightly["reason"], "skill not visible")
        clear = score.analyze(data, {"control_passed_case_ids": ids[:30]})
        self.assertEqual(clear["verdict"], "NO_MEANINGFUL_CHANGE")
        self.assertEqual(clear["gates"]["control_success_rate"], 0.3)

    def test_a_difference_of_exactly_the_margin_is_not_enough(self):
        data = records_for([(f"c{i}", i < 80, i < 80) for i in range(200)])
        data[0]["config"]["decision"]["margin"] = 0.1
        ids = case_ids(data)
        report = score.analyze(data, {"control_passed_case_ids": ids[:60]})
        self.assertEqual(report["reason"], "skill not visible")
        beaten = score.analyze(data, {"control_passed_case_ids": ids[:59]})
        self.assertNotEqual(beaten["reason"], "skill not visible")

    def test_the_default_ceiling_rate_has_no_rounding_error(self):
        data = records_for([(f"c{i}", i < 41, i < 41) for i in range(50)])
        data[0]["config"]["decision"]["margin"] = 0.18
        self.assertTrue(score.analyze(data)["gates"]["ceiling"])

    def test_a_ceiling_is_named_when_the_quality_floor_blocks_a_clean_verdict(self):
        data = records_for([(f"c{i}", True, i != 0) for i in range(100)], quality_floor=1.0)
        report = score.analyze(data, {"last_allowed_suite": True})
        self.assertEqual(report["verdict"], "INCONCLUSIVE")
        self.assertEqual(report["reason"], "ceiling")

    def test_the_gates_apply_in_the_documented_order(self):
        data = records_for([(f"c{i}", i < 1, i < 1) for i in range(100)])
        ids = case_ids(data)
        context = {"last_allowed_suite": True, "earlier_suite_effects": [-0.3],
                   "control_passed_case_ids": ids[:1]}
        self.assertEqual(score.analyze(data, context)["reason"], "floor effect")
        data = records_for([(f"c{i}", i < 50, i < 50) for i in range(100)])
        ids = case_ids(data)
        context = {"last_allowed_suite": True, "earlier_suite_effects": [-0.3],
                   "control_passed_case_ids": ids[:50]}
        self.assertEqual(score.analyze(data, context)["reason"], "earlier loss")
        context["last_allowed_suite"] = False
        data = records_for([(f"c{i}", True, True) for i in range(100)])
        self.assertEqual(score.analyze(data, context)["reason"], "ceiling")

    def test_a_control_case_must_exist(self):
        data = records_for([("x", True, True)])
        self.assertEqual(score.analyze(data, {"control_passed_case_ids": ["nope"]})["verdict"],
                         "INVALID")

    def test_gates_the_scorer_could_not_check_are_named(self):
        data = records_for([(f"c{i}", i < 50, i < 50) for i in range(100)])
        self.assertEqual(score.analyze(data)["unchecked_gates"],
                         ["ladder position", "earlier loss", "sensitivity"])
        full = score.analyze(data, {"last_allowed_suite": True, "earlier_suite_effects": [],
                                    "control_passed_case_ids": []})
        self.assertEqual(full["unchecked_gates"], [])

    def test_case_lists_include_the_control(self):
        data = records_for([("both", True, True), ("onlyb", False, True),
                            ("none", False, False), ("onlya", True, False)])
        ids = {c["cluster"]: c["id"] for c in data[0]["config"]["cases"]}
        report = score.analyze(data, {"control_passed_case_ids": [ids["both"]]})
        lists = report["case_lists"]
        self.assertEqual(lists["every_arm_passed"], [ids["both"]])
        self.assertEqual(lists["every_arm_failed"], [ids["none"]])
        self.assertEqual(lists["only_one_arm_passed"], sorted([ids["onlyb"], ids["onlya"]]))
        without = score.analyze(data)["case_lists"]
        self.assertEqual(without["every_arm_passed"], sorted([ids["both"]]))
        self.assertEqual(without["every_arm_failed"], [ids["none"]])

    def test_an_empty_or_blocked_output_is_invalid(self):
        for change in ({"output": " \n"}, {"done_reason": "content_filter"}):
            data = records_for([("x", False, False)])
            for row in (r for r in data if r["type"] == "result"):
                if "output" in change:
                    row["output"] = change["output"]
                    row["response"]["response"] = change["output"]
                else:
                    row["response"]["done_reason"] = change["done_reason"]
            self.assertEqual(score.analyze(data)["verdict"], "INVALID", change)

    def test_the_command_line_reads_a_context_file(self):
        data = records_for([(f"c{i}", True, True) for i in range(20)])
        with tempfile.TemporaryDirectory() as folder:
            folder = pathlib.Path(folder)
            run = folder / "run.jsonl"
            run.write_text("\n".join(json.dumps(r) for r in data), encoding="utf-8")
            context = folder / "context.json"
            context.write_text(json.dumps({"last_allowed_suite": False}), encoding="utf-8")
            out = folder / "report.json"
            code = score.main([str(run), str(out), "--context", str(context)])
            report = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(code, 2)
            self.assertEqual(report["next_step"], "run the next rung")
            bad = folder / "bad.json"
            bad.write_text("[]", encoding="utf-8")
            out2 = folder / "report2.json"
            self.assertEqual(score.main([str(run), str(out2), "--context", str(bad)]), 3)


if __name__ == "__main__":
    unittest.main()
