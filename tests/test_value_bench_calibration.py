"""Calibration options of value-bench: a model per run, a spend limit per run, and cases picked by level. No model runs here."""
import importlib.util
import io
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

PLATFORM = Path(__file__).resolve().parent.parent / "benchmarks" / "value-bench"
ADAPTER = PLATFORM / "memory-palace"
sys.path.insert(0, str(PLATFORM))
sys.path.insert(0, str(ADAPTER))


def load(folder, name):
    spec = importlib.util.spec_from_file_location(f"value_bench_cal_{name}", folder / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bench = load(PLATFORM, "bench")
harness, driver = bench.harness, bench.driver
adapter = load(ADAPTER, "adapter")
PLAN = json.loads((ADAPTER / "plan.json").read_text())
PLAN["calibration"]["open"] = True
MODELS = ("claude-haiku-5-5", "claude-sonnet-5-6", "claude-opus-5-5")
RUNS = PLAN["stage2"]["runs"]
CALIBRATION_LIMIT = PLAN["stage2"]["budget"]["spent_before_usd"] + PLAN["calibration"]["budget_usd"]


def namespace(**over):
    base = dict(adapter="memory-palace", split="dev", level=None, per_scale=None, cases=None, canary=None, token_file=None, state=None,
                arms="none", workers=2, run_id="r", model=None, max_spend_usd=None)
    return bench.argparse.Namespace(**{**base, **over})


class ModelOption(unittest.TestCase):
    def test_the_plan_names_the_three_models_with_their_caps(self):
        self.assertEqual(sorted(PLAN["calibration"]["models"]), sorted(MODELS))
        for entry in PLAN["calibration"]["models"].values():
            self.assertGreater(entry["cap_usd"], 0)
            self.assertGreater(entry["headroom_usd"], 0)

    def test_each_model_is_allowed_on_a_calibration_split(self):
        for split in ("dev", "dev-L3", "reserve-L5"):
            for model in MODELS:
                with self.subTest(split=split, model=model):
                    self.assertEqual(bench.model_problems(model, split, PLAN), [])

    def test_no_model_option_is_no_problem_on_any_split(self):
        self.assertEqual(bench.model_problems(None, "test", PLAN), [])

    def test_the_retired_test_split_and_the_other_splits_refuse_a_model(self):
        for split in ("test", "extra", "made-up"):
            with self.subTest(split=split):
                self.assertTrue(bench.model_problems("claude-haiku-5-5", split, PLAN))

    def test_the_scored_test_split_takes_the_two_declared_models_and_no_other(self):
        for model in RUNS:
            with self.subTest(model=model):
                self.assertEqual(bench.model_problems(model, "test-L3", PLAN), [])
        for model in ("claude-sonnet-5-6", "claude-haiku-4", "claude-haiku-5-5 "):
            with self.subTest(model=model):
                self.assertIn("--model", " ".join(bench.model_problems(model, "test-L3", PLAN)))

    def test_a_plan_that_declares_no_run_refuses_a_model_on_the_scored_split(self):
        bare = json.loads(json.dumps(PLAN))
        bare["stage2"].pop("runs")
        self.assertTrue(bench.model_problems("claude-haiku-5-5", "test-L3", bare))

    def test_an_unknown_model_is_refused(self):
        self.assertTrue(bench.model_problems("claude-haiku-4", "dev", PLAN))

    def test_the_plan_without_a_calibration_block_refuses_every_model(self):
        stage2_only = {k: v for k, v in PLAN.items() if k != "calibration"}
        self.assertTrue(bench.model_problems("claude-haiku-5-5", "dev", stage2_only))

    def test_the_resume_keys_hold_the_model(self):
        self.assertIn("model", bench.RESUME_KEYS)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            self.assertEqual(bench.check_resume(out, {"model": "claude-haiku-5-5", "split": "dev"}), [])
            self.assertEqual(json.loads((out / "run.json").read_text())["model"], "claude-haiku-5-5")
            self.assertEqual(bench.check_resume(out, {"model": "claude-haiku-5-5", "split": "dev"}), [])
            self.assertEqual(bench.check_resume(out, {"model": "claude-sonnet-5-6", "split": "dev"}), ["model differs from the run's first start"])


class Spending(unittest.TestCase):
    """`spend` with the run, the ledger and the claude sessions replaced: what matters is the guard it builds."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def spend(self, args, booked=0.0, plan=PLAN):
        folder = self.state / "memory-palace"
        ledger = driver.Ledger(folder / "stage2-ledger.jsonl")
        if booked:
            ledger.end(ledger.start({"cell": "earlier"}, booked), booked)
        args.state = self.state
        frozen = ADAPTER / "FROZEN.sha256"
        made = mock.MagicMock()
        made.return_value.run.return_value = {}
        made.return_value.halted = None
        with mock.patch.object(driver, "Run", made), mock.patch.object(bench, "freeze_commit", return_value="c0ffee"), \
                mock.patch("sys.stdout", new_callable=io.StringIO):
            code = bench.spend(args, adapter, plan, [], ["none"], "tok", "9.9.9", frozen)
        return code, made

    def test_the_limit_is_what_is_booked_plus_the_allowance(self):
        code, made = self.spend(namespace(max_spend_usd=2.5), booked=1.0)
        budget = made.call_args.kwargs["budget"]
        self.assertEqual(code, 0)
        self.assertAlmostEqual(budget.limit, PLAN["stage2"]["budget"]["spent_before_usd"] + 1.0 + 2.5)

    def test_the_allowance_never_raises_the_limit(self):
        _, made = self.spend(namespace(max_spend_usd=1e6))
        self.assertAlmostEqual(made.call_args.kwargs["budget"].limit, CALIBRATION_LIMIT)

    def test_while_the_calibration_is_open_the_limit_is_the_calibrations_not_stage_2s(self):
        _, made = self.spend(namespace())
        self.assertAlmostEqual(made.call_args.kwargs["budget"].limit, CALIBRATION_LIMIT)
        self.assertLess(CALIBRATION_LIMIT, 25)

    def test_the_calibration_limit_counts_the_spend_already_booked(self):
        _, made = self.spend(namespace(max_spend_usd=1e6), booked=7.0)
        self.assertAlmostEqual(made.call_args.kwargs["budget"].limit, CALIBRATION_LIMIT)
        self.assertAlmostEqual(made.call_args.kwargs["budget"].spent, PLAN["stage2"]["budget"]["spent_before_usd"] + 7.0)

    def test_once_the_calibration_is_closed_the_stage_limit_stands(self):
        closed = json.loads(json.dumps(PLAN))
        closed["calibration"]["open"] = False
        _, made = self.spend(namespace(), plan=closed)
        self.assertAlmostEqual(made.call_args.kwargs["budget"].limit, PLAN["stage2"]["budget"]["spent_before_usd"] + PLAN["stage2"]["budget"]["stage2_usd"])

    def test_the_allowance_is_recorded_in_run_json(self):
        self.spend(namespace(max_spend_usd=2.5, run_id="allowed"))
        record = json.loads((self.state / "memory-palace" / "runs" / "allowed" / "run.json").read_text())
        self.assertEqual(record["max_spend_usd"], 2.5)
        self.assertAlmostEqual(record["limit_usd"], PLAN["stage2"]["budget"]["spent_before_usd"] + 2.5)

    def test_the_model_and_its_caps_reach_the_run_and_run_json(self):
        _, made = self.spend(namespace(model="claude-haiku-5-5", run_id="haiku"))
        caps = PLAN["calibration"]["models"]["claude-haiku-5-5"]
        self.assertEqual(made.call_args.kwargs["model"], "claude-haiku-5-5")
        self.assertEqual(made.call_args.kwargs["cap"], caps["cap_usd"])
        self.assertAlmostEqual(made.call_args.kwargs["budget"].hold, caps["cap_usd"] + caps["headroom_usd"])
        self.assertEqual(json.loads((self.state / "memory-palace" / "runs" / "haiku" / "run.json").read_text())["model"], "claude-haiku-5-5")

    def test_a_calibration_run_is_descriptive_so_that_score_prints_counts_and_no_verdict(self):
        self.spend(namespace(split="dev", level="L3", run_id="cal"))
        self.assertTrue(json.loads((self.state / "memory-palace" / "runs" / "cal" / "run.json").read_text())["descriptive"])
        self.assertEqual(json.loads((self.state / "memory-palace" / "runs" / "cal" / "run.json").read_text())["split"], "dev-L3")

    def test_the_default_model_is_the_plans(self):
        _, made = self.spend(namespace(run_id="default"))
        self.assertEqual(made.call_args.kwargs["model"], PLAN["stage2"]["model"])
        self.assertEqual(made.call_args.kwargs["cap"], PLAN["stage2"]["session_cap_usd"])

    def test_parallel_sessions_cannot_pass_the_limit(self):
        _, made = self.spend(namespace(max_spend_usd=1.0), booked=0.5)
        budget = made.call_args.kwargs["budget"]
        budget.hold = 0.15
        granted, start = [], threading.Barrier(8)

        def reserve():
            start.wait()
            granted.append(budget.reserve(1))

        threads = [threading.Thread(target=reserve) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertLess(budget.spent + budget.reserved, budget.limit)
        self.assertLess(sum(granted), 8)


class RefusedOptions(unittest.TestCase):
    """`run` refuses the options before any session."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.token = Path(self.tmp.name) / "token"
        self.token.write_text("sk-ant-oat01-abc\n")
        self.token.chmod(0o600)
        for patch in (mock.patch.object(bench, "verify", return_value=[]), mock.patch.object(adapter, "check", return_value=[]),
                      mock.patch.object(adapter, "selfcheck", return_value=[]), mock.patch.object(bench, "freeze_problems", return_value=[]),
                      mock.patch.object(bench, "claude_version", return_value="9.9.9"), mock.patch.object(bench, "verify_jail", return_value=0)):
            patch.start()
            self.addCleanup(patch.stop)

    def refuse(self, **over):
        args = namespace(token_file=self.token, state=Path(self.tmp.name), **{"cases": "dev-w124", **over})
        with mock.patch.object(driver, "Run") as made, mock.patch("sys.stdout", new_callable=io.StringIO) as shown:
            code = bench.run(args, adapter, PLAN)
        made.assert_not_called()
        return code, shown.getvalue()

    refused = refuse

    def test_a_level_goes_with_dev_reserve_or_test_only(self):
        code, shown = self.refuse(split="extra", level="L3")
        self.assertEqual(code, 1)
        self.assertIn("--level", shown)

    def test_a_split_that_does_not_exist_is_refused(self):
        code, shown = self.refuse(split="made-up")
        self.assertEqual(code, 1)
        self.assertIn("no split made-up", shown)

    def test_a_model_on_the_test_split_is_refused(self):
        code, shown = self.refused(split="test", model="claude-haiku-5-5", canary="phrases", per_scale=31)
        self.assertEqual(code, 1)
        self.assertIn("--model", shown)

    def test_an_unknown_model_is_refused(self):
        code, shown = self.refused(model="claude-haiku-4")
        self.assertEqual(code, 1)
        self.assertIn("claude-haiku-4", shown)

    def test_an_open_calibration_run_needs_the_allowance(self):
        code, shown = self.refuse(split="dev", level="L3", workers=1, cases="L3-dev-001")
        self.assertEqual(code, 1)
        self.assertIn("--max-spend-usd", shown)

    def test_a_closed_calibration_does_not_need_the_allowance(self):
        closed = json.loads(json.dumps(PLAN))
        closed["calibration"]["open"] = False
        self.assertEqual(bench.calibration_problems(adapter, closed, [], ["none"], 8, None, 1.5), [])

    def test_runs_whose_holds_in_flight_pass_the_calibration_cap_are_refused(self):
        for model, workers, arms in (("claude-haiku-5-5", 8, ["none", "notes", "automem"]), ("claude-opus-5-5", 8, ["none", "notes", "automem"]),
                                     ("claude-opus-5-5", 3, ["none", "notes", "automem"]), ("claude-opus-5-5", 2, ["none", "notes"])):
            with self.subTest(model=model, workers=workers, arms=arms):
                code, shown = self.refuse(split="dev", level="L3", model=model, workers=workers, arms=",".join(arms), max_spend_usd=3.0,
                                          cases="L3-dev-001,L3-dev-002,L3-dev-003,L3-dev-004")
                self.assertEqual(code, 1)
                self.assertIn("in flight", shown)

    def test_the_in_flight_holds_are_the_workloads_at_once_times_their_sessions_times_the_hold(self):
        cases = [{"id": f"c{i}", "sessions": [0] * 5} for i in range(4)]
        arms = ["none", "notes", "automem"]
        self.assertEqual(bench.in_flight_usd(adapter, cases, arms, 8, 0.15), 2 * 3 * 5 * 0.15)
        self.assertEqual(bench.in_flight_usd(adapter, cases, arms, 3, 0.15), 1 * 3 * 5 * 0.15)
        self.assertEqual(bench.in_flight_usd(adapter, cases[:1], ["none"], 8, 0.4), 5 * 0.4)

    def test_a_run_inside_the_cap_is_not_refused_for_it(self):
        cases = [{"id": f"c{i}", "sessions": [0] * 5} for i in range(4)]
        self.assertEqual(bench.calibration_problems(adapter, PLAN, cases, ["none", "notes", "automem"], 3, 3.0, 0.15), [])
        self.assertTrue(bench.calibration_problems(adapter, PLAN, cases, ["none", "notes", "automem"], 8, 3.0, 0.15))

    def test_a_non_positive_allowance_is_refused(self):
        for value in (0, -1.0):
            with self.subTest(value=value):
                code, shown = self.refused(max_spend_usd=value)
                self.assertEqual(code, 1)
                self.assertIn("--max-spend-usd", shown)


class ScoredRuns(unittest.TestCase):
    """The two runs the plan declares on the scored split test-L3: suite 1 on Haiku and the production run on Opus."""

    lessons = load(PLATFORM / "dream-lessons", "adapter")
    lessons_plan = json.loads((PLATFORM / "dream-lessons" / "plan.json").read_text())
    cases = [{"id": f"c{i}", "sessions": [0] * 5} for i in range(8)]
    ARMS = {"claude-haiku-5-5": ["none", "notes", "automem"], "claude-opus-5-5": ["notes", "automem"]}

    def test_the_plan_declares_suite_1_on_haiku_and_the_production_run_on_opus(self):
        self.assertEqual(sorted(RUNS), ["claude-haiku-5-5", "claude-opus-5-5"])
        self.assertEqual((RUNS["claude-haiku-5-5"]["production"], RUNS["claude-opus-5-5"]["production"]), (False, True))
        self.assertEqual((RUNS["claude-haiku-5-5"]["suites"], RUNS["claude-opus-5-5"]["suites"]), (2, 1))
        self.assertEqual(PLAN["stage2"]["model"], "claude-opus-5-5")
        for plan in (PLAN, self.lessons_plan):
            self.assertEqual(plan["stage2"]["runs"], RUNS)
            self.assertNotIn("quality_floor", plan["stage2"])

    def test_the_level_names_the_test_split(self):
        self.assertEqual(bench.resolve_split("test", "L3"), "test-L3")

    def test_each_declared_run_takes_its_own_session_caps(self):
        for model, entry in RUNS.items():
            with self.subTest(model=model):
                self.assertEqual(bench.session_caps(model, "test-L3", PLAN, True), (entry["session_cap_usd"], entry["session_headroom_usd"]))
        self.assertEqual(bench.session_caps("claude-opus-5-5", "dev-L3", PLAN, True), (0.30, 0.10))

    def test_the_declared_workers_hold_no_more_in_flight_than_each_run_states_for_both_subjects(self):
        for name, module, arms in (("palace", adapter, ["palace"]), ("lessons", self.lessons, ["lessons"])):
            for model, entry in RUNS.items():
                with self.subTest(subject=name, model=model):
                    chosen = [*self.ARMS[model], *arms]
                    hold = entry["session_cap_usd"] + entry["session_headroom_usd"]
                    held = bench.in_flight_usd(module, self.cases, chosen, entry["workers"], hold, scored=True)
                    self.assertGreater(held, 0)
                    self.assertLessEqual(held, entry["max_in_flight_usd"])
                    self.assertEqual(bench.scored_problems(module, PLAN, "test-L3", self.cases, chosen, model, entry["workers"]), [])

    def test_more_workers_than_the_declared_run_holds_are_refused(self):
        problems = bench.scored_problems(adapter, PLAN, "test-L3", self.cases, ["none", "notes", "automem", "palace"], "claude-haiku-5-5", 64)
        self.assertIn("in flight", " ".join(problems))

    def test_more_workers_than_the_declared_run_holds_are_refused_for_the_pilot_only_subject_too(self):
        for model, arms in self.ARMS.items():
            with self.subTest(model=model):
                problems = bench.scored_problems(self.lessons, PLAN, "test-L3", self.cases, [*arms, "lessons"], model, 64)
                self.assertIn("in flight", " ".join(problems))

    def test_the_pilot_only_subject_runs_its_workloads_at_once_on_the_scored_split_only(self):
        arms = ["none", "notes", "automem", "lessons"]
        self.assertEqual(bench.in_flight_usd(self.lessons, self.cases, arms, 64, 0.15), 1 * (5 * 3 + 9) * 0.15)
        self.assertEqual(bench.in_flight_usd(self.lessons, self.cases, arms, 64, 0.15, scored=True), 8 * (5 * 3 + 9) * 0.15)

    def test_no_in_flight_rule_applies_off_the_scored_split(self):
        self.assertEqual(bench.scored_problems(adapter, PLAN, "dev-L3", self.cases, ["none"], "claude-haiku-5-5", 64), [])


class ScoredSplitRun(unittest.TestCase):
    """`run` on test-L3 with every external check replaced: what it refuses before the token is read."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.token = Path(self.tmp.name) / "token"
        self.token.write_text("sk-ant-oat01-abc\n")
        self.token.chmod(0o600)
        self.closed = json.loads(json.dumps(PLAN))
        self.closed["calibration"]["open"] = False
        self.pool = adapter.load_cases()
        for patch in (mock.patch.object(bench, "verify", return_value=[]), mock.patch.object(adapter, "check", return_value=[]),
                      mock.patch.object(adapter, "selfcheck", return_value=[]), mock.patch.object(bench, "freeze_problems", return_value=[]),
                      mock.patch.object(adapter, "load_cases", return_value=self.pool), mock.patch.object(bench, "claude_version", return_value="9.9.9"),
                      mock.patch.object(bench, "verify_jail", return_value=0)):
            patch.start()
            self.addCleanup(patch.stop)

    def attempt(self, **over):
        args = namespace(**{"token_file": self.token, "state": Path(self.tmp.name), "split": "test", "level": "L3", "arms": "none,notes,automem",
                            "workers": 8, "canary": "phrases", **over})
        with mock.patch.object(bench, "spend", return_value=0) as spent, mock.patch("sys.stdout", new_callable=io.StringIO) as shown:
            bench.run(args, adapter, self.closed)
        self.chosen = [c["id"] for c in spent.call_args.args[3]] if spent.called else []
        return spent.called, shown.getvalue()

    def test_suite_1_on_haiku_and_the_production_run_on_opus_are_admitted(self):
        self.assertEqual(self.attempt(model="claude-haiku-5-5")[0], True)
        self.assertEqual(self.attempt(model="claude-opus-5-5", arms="notes,automem", workers=6)[0], True)
        self.assertEqual(self.attempt(arms="notes,automem", workers=6)[0], True)

    def test_every_other_model_is_refused(self):
        for model in ("claude-sonnet-5-6", "claude-haiku-4"):
            with self.subTest(model=model):
                called, shown = self.attempt(model=model)
                self.assertFalse(called)
                self.assertIn("--model", shown)

    def test_the_canary_is_still_required(self):
        called, shown = self.attempt(model="claude-haiku-5-5", canary=None)
        self.assertFalse(called)
        self.assertIn("--canary", shown)

    def test_each_run_takes_exactly_the_case_list_the_plan_declares(self):
        for model, arms, workers in (("claude-haiku-5-5", "none,notes,automem", 8), ("claude-opus-5-5", "notes,automem", 6)):
            with self.subTest(model=model):
                self.assertTrue(self.attempt(model=model, arms=arms, workers=workers)[0])
                self.assertEqual(self.chosen, RUNS[model]["cases"])

    def test_a_case_list_or_a_per_scale_count_typed_on_the_scored_split_is_refused(self):
        for over in ({"cases": "L3-test-001,L3-test-002"}, {"per_scale": 31}):
            with self.subTest(over=over):
                called, shown = self.attempt(model="claude-haiku-5-5", **over)
                self.assertFalse(called)
                self.assertIn("plan.json", shown)

    def test_a_declared_id_the_split_does_not_hold_is_refused(self):
        self.closed["stage2"]["runs"]["claude-haiku-5-5"]["cases"] = [*RUNS["claude-haiku-5-5"]["cases"][:-1], "L3-test-999"]
        called, shown = self.attempt(model="claude-haiku-5-5")
        self.assertFalse(called)
        self.assertIn("159 of them are in test-L3", shown)

    def test_a_run_with_no_declared_list_is_refused(self):
        del self.closed["stage2"]["runs"]["claude-haiku-5-5"]["cases"]
        called, shown = self.attempt(model="claude-haiku-5-5")
        self.assertFalse(called)
        self.assertIn("declares 0 cases", shown)

    def test_suite_1_below_the_cluster_floor_is_refused_and_the_production_run_has_its_own_floor(self):
        short = RUNS["claude-haiku-5-5"]["cases"][:50]
        self.closed["stage2"]["runs"]["claude-haiku-5-5"]["cases"] = short
        self.closed["stage2"]["runs"]["claude-opus-5-5"]["cases"] = short
        called, shown = self.attempt(model="claude-haiku-5-5")
        self.assertFalse(called)
        self.assertIn("independent clusters", shown)
        self.assertTrue(self.attempt(model="claude-opus-5-5", arms="notes,automem", workers=6)[0])

    def test_too_many_workers_for_the_declared_run_are_refused(self):
        called, shown = self.attempt(model="claude-haiku-5-5", workers=64)
        self.assertFalse(called)
        self.assertIn("in flight", shown)


class ExposedState(unittest.TestCase):
    """The driver hands the run's state folder to the contamination rule, so a state folder outside the hidden folders is flagged."""

    def summary(self, command, state):
        init = {"type": "system", "subtype": "init", "tools": list(harness.TOOLS), "mcp_servers": [], "model": "claude-opus-5-5",
                "slash_commands": [], "skills": [], "plugins": [], "claude_code_version": "9.9.9"}
        usage = {"input_tokens": 1, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0, "output_tokens": 1}
        lines = [init, {"type": "assistant", "message": {"model": "claude-opus-5-5", "content": [{"type": "tool_use", "id": "t0", "name": "Bash", "input": {"command": command}}], "usage": usage}},
                 {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t0", "content": "ok"}]}},
                 {"type": "result", "subtype": "success", "is_error": False, "total_cost_usd": 0.01, "duration_ms": 1, "num_turns": 2, "usage": usage, "result": "done"}]
        rec = {"returncode": 0, "wall_s": 0, "argv": [], "stderr": "", "parsed": harness.parse_stream([json.dumps(line) for line in lines])}
        with tempfile.TemporaryDirectory() as tmp:
            return driver.summarize(adapter, "none", harness.new_sandbox(Path(tmp), "c"), rec, "claude-opus-5-5", 1.0, "9.9.9", state=state)

    def test_a_state_folder_outside_the_home_is_exposed(self):
        self.assertTrue(any("contamination" in p for p in self.summary("ls /srv/vb/sandboxes", Path("/srv/vb"))["invalid"]))

    def test_the_same_path_is_not_flagged_when_it_is_not_the_state_folder(self):
        self.assertEqual(self.summary("ls /srv/vb/sandboxes", None)["invalid"], [])


class LevelOption(unittest.TestCase):
    cases = adapter.load_cases()

    def test_level_names_the_split(self):
        self.assertEqual(bench.resolve_split("dev", "L4"), "dev-L4")
        self.assertEqual(bench.resolve_split("reserve", "L2"), "reserve-L2")
        self.assertEqual(bench.resolve_split("dev", None), "dev")

    def test_every_level_split_exists_and_its_ids_carry_the_level(self):
        for level in ("L2", "L3", "L4", "L5"):
            for pool in ("dev", "reserve"):
                chosen = bench.pick(self.cases, bench.resolve_split(pool, level))
                self.assertEqual(len(chosen), 30)
                self.assertTrue(all(c["id"].startswith(f"{level}-{pool}-") for c in chosen))

    def test_cases_picks_level_tagged_ids_inside_the_split(self):
        chosen = bench.pick(self.cases, "dev-L4", ids={"L4-dev-001", "L4-dev-007", "L3-dev-001"})
        self.assertEqual([c["id"] for c in chosen], ["L4-dev-001", "L4-dev-007"])

    def test_per_scale_takes_the_first_of_each_scale_of_the_level(self):
        chosen = bench.pick(self.cases, "dev-L5", per_scale=1)
        self.assertEqual(sorted(c["scale"] for c in chosen), [10, 100, 1000, 10000])


class Gates(unittest.TestCase):
    """What `run` refuses while the calibration is open: any split but a calibration split, any arm but a baseline or the control, and
    every dream-lessons run. The check runs before the jail, the token and any session."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.token = Path(self.tmp.name) / "token"
        self.token.write_text("sk-ant-oat01-abc\n")
        self.token.chmod(0o600)
        for patch in (mock.patch.object(bench, "verify", return_value=[]), mock.patch.object(adapter, "check", return_value=[]),
                      mock.patch.object(adapter, "selfcheck", return_value=[]), mock.patch.object(bench, "freeze_problems", return_value=[]),
                      mock.patch.object(bench, "claude_version", return_value="9.9.9"), mock.patch.object(bench, "verify_jail", return_value=0)):
            patch.start()
            self.addCleanup(patch.stop)

    def attempt(self, module, plan, split, arm, name="memory-palace"):
        args = namespace(token_file=self.token, state=Path(self.tmp.name), split=split, arms=arm, canary="phrases", per_scale=None, adapter=name,
                         max_spend_usd=1.0, workers=1)
        with mock.patch.object(bench, "spend", return_value=0) as spent, mock.patch("sys.stdout", new_callable=io.StringIO):
            bench.run(args, module, plan)
        return spent.called

    def test_the_palace_adapter_runs_only_a_calibration_split_with_a_baseline_or_the_control(self):
        allowed = set(PLAN["calibration"]["splits"])
        for split in (*adapter.load_cases(), "made-up"):
            for arm in ("none", "notes", "automem", "palace", "palace-plain", "made-up"):
                with self.subTest(split=split, arm=arm):
                    self.assertEqual(self.attempt(adapter, PLAN, split, arm), split in allowed and arm in ("none", "notes", "automem"))

    def test_the_retired_splits_never_run(self):
        shut = json.loads(json.dumps(PLAN))
        shut["calibration"]["open"] = False
        for split in PLAN["retired_splits"]:
            with self.subTest(split=split):
                self.assertFalse(self.attempt(adapter, shut, split, "none"))

    def test_dream_lessons_is_refused_while_the_calibration_is_open(self):
        lessons = load(PLATFORM / "dream-lessons", "adapter")
        lessons_plan = json.loads((PLATFORM / "dream-lessons" / "plan.json").read_text())
        for split in ("dev", "test", "extra", "dev-L3", "made-up"):
            for arm in lessons.STAGE2_ARMS:
                with self.subTest(split=split, arm=arm), mock.patch.object(lessons, "check", return_value=[]), \
                        mock.patch.object(lessons, "selfcheck", return_value=[]), mock.patch.object(bench, "palace_plan", return_value=PLAN):
                    self.assertFalse(self.attempt(lessons, lessons_plan, split, arm, "dream-lessons"))

    def test_dream_lessons_keeps_its_own_pilot_rule_once_the_calibration_is_closed(self):
        lessons = load(PLATFORM / "dream-lessons", "adapter")
        lessons_plan = json.loads((PLATFORM / "dream-lessons" / "plan.json").read_text())
        closed = json.loads(json.dumps(PLAN))
        closed["calibration"]["open"] = False
        with mock.patch.object(bench, "palace_plan", return_value=closed), mock.patch.object(lessons, "check", return_value=[]), \
                mock.patch.object(lessons, "selfcheck", return_value=[]):
            self.assertTrue(self.attempt(lessons, lessons_plan, "dev", "notes", "dream-lessons"))
            self.assertFalse(self.attempt(lessons, lessons_plan, "test", "notes", "dream-lessons"))


if __name__ == "__main__":
    unittest.main()
