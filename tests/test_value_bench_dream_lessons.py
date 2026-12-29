"""The dream-lessons experiment of value-bench, and the platform additions it needs. No `claude` and no jail run here."""
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PLATFORM = Path(__file__).resolve().parent.parent / "benchmarks" / "value-bench"
sys.path.insert(0, str(PLATFORM))


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bench = load(PLATFORM / "bench.py", "value_bench_dl_bench")
harness, driver = bench.harness, bench.driver
palace = load(PLATFORM / "memory-palace" / "adapter.py", "value_bench_dl_palace")
CASES = palace.load_cases()

GOLDEN_WITH_DUTY = ["--", "CLAUDE", "-p", "--model", "m", "--effort", "medium", "--output-format", "stream-json", "--verbose", "--setting-sources", "",
                    "--disable-slash-commands", "--strict-mcp-config", "--tools", "Bash,Read,Write,Edit", "--permission-mode", "bypassPermissions",
                    "--no-session-persistence", "--max-budget-usd", "1", "--session-id", "sid-1", "--append-system-prompt", "memory duty", "do it"]
GOLDEN_PLAIN = ["--", "CLAUDE", "-p", "--model", "m", "--effort", "medium", "--output-format", "stream-json", "--verbose", "--setting-sources", "",
                "--disable-slash-commands", "--strict-mcp-config", "--tools", "Bash,Read,Write,Edit", "--permission-mode", "bypassPermissions",
                "--no-session-persistence", "--max-budget-usd", "0.5", "--session-id", "sid-1", "do it"]


class SessionCommandLine(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.sb = harness.new_sandbox(Path(self.tmp.name), "x")

    def tearDown(self):
        self.tmp.cleanup()

    def tail(self, argv):
        tail = argv[argv.index("--"):]
        tail[1] = "CLAUDE"
        return tail

    def test_without_settings_the_command_line_is_byte_identical_to_the_palace_experiments(self):
        with_duty = harness.session_argv(self.sb, self.sb.root / "work-1", "do it", "memory duty", "sid-1", model="m", effort="medium", cap=1)
        plain = harness.session_argv(self.sb, self.sb.root / "work-1", "do it", None, "sid-1", model="m", effort="medium", cap=0.5)
        self.assertEqual(self.tail(with_duty), GOLDEN_WITH_DUTY)
        self.assertEqual(self.tail(plain), GOLDEN_PLAIN)

    def test_settings_adds_one_flag_and_nothing_else(self):
        argv = harness.session_argv(self.sb, self.sb.root / "work-1", "do it", None, "sid-1", model="m", effort="medium", cap=0.5,
                                    settings=self.sb.root / "settings.json")
        tail = self.tail(argv)
        at = tail.index("--settings")
        self.assertEqual(tail[at + 1], str(self.sb.root / "settings.json"))
        self.assertEqual(tail[:at] + tail[at + 2:], GOLDEN_PLAIN)

    def test_run_session_passes_settings_through(self):
        done = mock.Mock(stdout="", stderr="", returncode=0)
        with mock.patch.object(harness.subprocess, "run", return_value=done) as run:
            harness.run_session(harness.new_sandbox(Path(self.tmp.name), "tok", token="t"), "p", None, {}, Path(self.tmp.name) / "o",
                                model="m", effort="e", cap=1.0, settings=Path("/s/settings.json"))
        self.assertIn("--settings", run.call_args.args[0])


def stream(cost=0.05):
    init = {"type": "system", "subtype": "init", "tools": ["Bash", "Edit", "Read", "Write"], "mcp_servers": [], "model": "claude-opus-5-5",
            "slash_commands": [], "skills": [], "plugins": [], "claude_code_version": "9.9.9"}
    usage = {"input_tokens": 10, "cache_creation_input_tokens": 100, "cache_read_input_tokens": 1000, "output_tokens": 20}
    result = {"type": "result", "subtype": "success", "is_error": False, "total_cost_usd": cost, "duration_ms": 1500, "num_turns": 1,
              "usage": usage, "result": "done"}
    return "\n".join(json.dumps(line) for line in (init, result))


class Agent:
    def __init__(self, cases):
        self.prompts = {s["prompt"]: (c, s) for c in cases for s in c["sessions"]}
        self.calls, self.settings, self.prompts_seen = 0, [], []

    def __call__(self, sb, prompt, append, env, out, *, model, effort, timeout, cap, **extra):
        self.calls += 1
        self.settings.append(extra.get("settings"))
        self.prompts_seen.append(prompt)
        work = sb.new_work()
        case, session = self.prompts.get(prompt, (None, None))
        if session and session["kind"] == "need":
            (work / session["file"]).write_text(f"{session['key']}=x\n")
        text = stream()
        out.write_text(text)
        return {"argv": ["bwrap", "--", "claude", prompt], "work": str(work), "wall_s": 0.1, "returncode": 0, "stderr": "",
                "parsed": harness.parse_stream(text.splitlines())}


class Dreaming:
    """The palace adapter with a `between` callback and a settings file on one arm, to drive the platform."""

    DREAM_ARMS = ("notes",)

    def __init__(self, base, asked, valid=None):
        self.base, self.asked, self.afters = base, asked, []
        self.ARMS = dict(base.ARMS, notes=dict(base.ARMS["notes"], settings=lambda sb: sb.root / "settings.json"))
        if valid:
            self.valid = valid

    def __getattr__(self, name):
        return getattr(self.base, name)

    def between(self, arm, sb, k, rec):
        self.asked.append((arm, k, rec["argv"][-1]))
        spec = {"prompt": f"dream after {k}", "append": None, "env": {}, "after": lambda: self.afters.append(k)}
        return spec if arm in self.DREAM_ARMS else None


class Reservation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.state = Path(cls.tmp.name) / "state"
        palace.build_templates(cls.state, [10], palace.records())
        cls.cases = [c for c in CASES["dev"] if c["scale"] == 10][:1]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def runner(self, name, adapter, agent, limit=1000.0, hold=0.75):
        out = Path(self.tmp.name) / name
        run = driver.Run(adapter, out, state=self.state, model="claude-opus-5-5", effort="medium", token="sk-test",
                         budget=driver.Budget(limit, 0.0, hold), ledger=driver.Ledger(out / "ledger.jsonl"), runner=agent, retries=0, retry_wait=0)
        return run, out

    def watch(self, run):
        holds, real = [], run.session

        def spy(*args, **kw):
            result = real(*args, **kw)
            holds.append(args[7][0])
            return result

        run.session = spy
        return holds

    def test_an_adapter_without_between_reserves_exactly_what_it_did_before(self):
        run, _ = self.runner("plain", palace, Agent(self.cases))
        with mock.patch.object(run.budget, "reserve", wraps=run.budget.reserve) as reserve:
            run.run(self.cases, ["none", "notes"], 1)
        reserve.assert_called_once_with(10)
        self.assertAlmostEqual(run.budget.reserved, 0.0)

    def test_dream_sessions_are_reserved_up_front_and_the_hold_never_goes_below_zero(self):
        asked = []
        agent = Agent(self.cases)
        adapter = Dreaming(palace, asked)
        run, out = self.runner("dream", adapter, agent)
        holds = self.watch(run)
        with mock.patch.object(run.budget, "reserve", wraps=run.budget.reserve) as reserve:
            self.assertEqual(list(run.run(self.cases, ["none", "notes"], 1).values()), ["ran"])
        reserve.assert_called_once_with(2 * 5 + 1 * 4)
        self.assertEqual(len(holds), 14)
        self.assertGreaterEqual(min(holds), 0)
        self.assertEqual(holds[-1], 0)
        self.assertAlmostEqual(run.budget.reserved, 0.0)
        self.assertEqual(len(run.ledger.path.read_text().splitlines()), 28)
        self.assertEqual([k for _, k, _ in asked], [1, 2, 3, 4])
        self.assertEqual(adapter.afters, [1, 2, 3, 4])
        cell = json.loads((out / "cells" / f"{self.cases[0]['id']}--notes.json").read_text())
        self.assertEqual(len(cell["dream"]), 4)
        self.assertEqual(cell["dream"][0]["booked_usd"], 0.05)
        self.assertNotIn("dream", json.loads((out / "cells" / f"{self.cases[0]['id']}--none.json").read_text()))

    def test_a_dream_session_the_api_refused_halts_the_run_and_the_cell_is_not_recorded(self):
        adapter, agent, ends = Dreaming(palace, []), Agent(self.cases), []
        between = adapter.between
        adapter.between = lambda *args: {**between(*args), "valid": lambda rec: ["the dream session did not open its input"]}

        def refusing(sb, prompt, *args, **kw):
            rec = agent(sb, prompt, *args, **kw)
            if not prompt.startswith("dream after"):
                return rec
            ends.append(prompt)
            init = stream().split("\\n")[0]
            says = {"type": "assistant", "error": "rate_limit", "message": {"model": "<synthetic>", "content": [{"type": "text", "text": "limit"}]}}
            result = {"type": "result", "subtype": "success", "is_error": True, "total_cost_usd": 0, "result": "limit"}
            return {**rec, "returncode": 1, "parsed": harness.parse_stream([init, json.dumps(says), json.dumps(result)])}

        run, out = self.runner("dream-refused", adapter, refusing)
        run.run(self.cases, ["notes"], 1)
        self.assertEqual(ends, ["dream after 1"])
        self.assertTrue(run.halted)
        self.assertFalse((out / "cells").exists())

    def test_the_between_callback_sees_the_prompt_of_the_session_that_ended(self):
        asked = []
        run, _ = self.runner("prompt", Dreaming(palace, asked), Agent(self.cases))
        run.run(self.cases, ["notes"], 1)
        self.assertEqual([p for _, _, p in asked], [s["prompt"] for s in self.cases[0]["sessions"][:4]])

    def test_settings_reach_only_the_arms_that_declare_them(self):
        agent = Agent(self.cases)
        run, _ = self.runner("settings", Dreaming(palace, []), agent)
        run.run(self.cases, ["notes"], 1)
        self.assertTrue(all(str(s).endswith("settings.json") for s in agent.settings[0::2]))
        self.assertEqual(set(agent.settings[1::2]), {None})
        run2, _ = self.runner("settings2", Dreaming(palace, []), Agent(self.cases))
        agent2 = Agent(self.cases)
        run2.runner = agent2
        run2.run(self.cases, ["none"], 1)
        self.assertEqual(set(agent2.settings), {None})

    def test_a_validity_check_can_void_a_session_but_never_a_dream_session(self):
        seen = []

        def valid(arm, sb, rec):
            seen.append(arm)
            return ["the hook did not fire"] if len(seen) == 2 else []

        agent = Agent(self.cases)
        run, out = self.runner("valid", Dreaming(palace, [], valid), agent)
        run.run(self.cases, ["notes"], 1)
        cell = json.loads((out / "cells" / f"{self.cases[0]['id']}--notes.json").read_text())
        self.assertEqual(cell["invalid"], ["s2: the hook did not fire"])
        self.assertEqual(len(cell["sessions"]), 2)
        self.assertEqual(len(seen), 2)
        self.assertAlmostEqual(run.budget.reserved, 0.0)


class PilotOnly(unittest.TestCase):
    def args(self, split, arms=None, canary=None):
        return bench.argparse.Namespace(adapter="dream-lessons", split=split, per_scale=None, cases=None, canary=canary,
                                        token_file=Path("/nonexistent"), state=Path("/nonexistent"), arms=arms, workers=8, run_id="r")

    def adapter(self, pilot=True):
        base = load(PLATFORM / "memory-palace" / "adapter.py", "value_bench_dl_pilot")
        base.PILOT_ONLY = pilot
        base.check = lambda: []
        return base

    def run_with(self, adapter, args, arms_default=None):
        plan = json.loads((PLATFORM / "memory-palace" / "plan.json").read_text())
        closed = json.loads(json.dumps(plan))
        closed["calibration"]["open"] = False
        plan.pop("calibration"), plan.pop("retired_splits")
        with mock.patch.object(bench, "palace_plan", return_value=closed), \
                mock.patch.object(bench, "verify", return_value=[]), mock.patch.object(bench, "freeze_problems", return_value=[]), \
                mock.patch.object(harness, "read_token", side_effect=ValueError("no token")) as token, \
                mock.patch.object(bench, "verify_jail") as jail:
            status = bench.run(args, adapter, plan)
        return status, token, jail

    def test_every_split_but_dev_is_refused_before_the_token_is_read(self):
        adapter = self.adapter()
        for split, canary in (("test", "c"), ("test", None), ("extra", None), ("extra", "c")):
            with self.subTest(split=split, canary=canary):
                status, token, jail = self.run_with(adapter, self.args(split, canary=canary))
                self.assertEqual(status, 1)
                token.assert_not_called()
                jail.assert_not_called()

    def test_dev_with_the_subject_arm_is_admitted_for_a_pilot_only_adapter(self):
        status, token, _ = self.run_with(self.adapter(), self.args("dev", arms="none,notes,automem,palace"))
        self.assertEqual(status, 1)
        token.assert_called_once()

    def test_the_palace_adapter_stays_barred_from_dev_with_its_subject_arm(self):
        status, token, _ = self.run_with(self.adapter(pilot=False), self.args("dev", arms="none,notes,automem,palace"))
        self.assertEqual(status, 1)
        token.assert_not_called()

    def test_a_pilot_only_run_is_marked_descriptive_and_runs_one_workload_at_a_time(self):
        with tempfile.TemporaryDirectory() as tmp:
            adapter = self.adapter()
            args = self.args("dev")
            args.state, args.token_file = Path(tmp), Path("t")
            plan = json.loads((PLATFORM / "memory-palace" / "plan.json").read_text())
            frozen = PLATFORM / "memory-palace" / "FROZEN.sha256"
            fake = mock.Mock()
            fake.run.return_value = {}
            fake.halted = None
            fake.canary.return_value = {"passed": True}
            with mock.patch.object(bench.driver, "Run", return_value=fake) as made:
                bench.spend(args, adapter, plan, [], ["none", "notes", "automem", "palace"], "tok", "9.9.9", frozen)
            record = json.loads((Path(tmp) / "dream-lessons" / "runs" / "r" / "run.json").read_text())
            self.assertTrue(record["descriptive"])
            self.assertEqual(fake.run.call_args.args[2], 1)
            self.assertTrue(made.called)
            args.run_id = "r2"
            adapter.PILOT_ONLY = False
            with mock.patch.object(bench.driver, "Run", return_value=fake):
                bench.spend(args, adapter, plan, [], ["none", "notes", "automem", "palace"], "tok", "9.9.9", frozen)
            plain = json.loads((Path(tmp) / "dream-lessons" / "runs" / "r2" / "run.json").read_text())
            self.assertNotIn("descriptive", plain)
            self.assertEqual(fake.run.call_args.args[2], 2)


    def scored(self, adapter, **over):
        args = self.args("test", arms="none,notes,automem,palace", canary="c")
        for key, value in {"level": "L3", "model": "claude-haiku-5-5", **over}.items():
            setattr(args, key, value)
        adapter.load_cases = lambda: CASES
        return args

    def test_the_scored_test_split_lifts_the_pilot_rule_for_the_two_declared_runs(self):
        for model in ("claude-haiku-5-5", "claude-opus-5-5"):
            with self.subTest(model=model):
                adapter = self.adapter()
                status, token, _ = self.run_with(adapter, self.scored(adapter, model=model))
                self.assertEqual(status, 1)
                token.assert_called_once()

    def test_the_scored_test_split_still_refuses_another_model_and_a_missing_canary(self):
        for over in ({"model": "claude-sonnet-5-6"}, {"canary": None}):
            with self.subTest(over=over):
                adapter = self.adapter()
                status, token, _ = self.run_with(adapter, self.scored(adapter, **over))
                self.assertEqual(status, 1)
                token.assert_not_called()

    def test_a_scored_run_of_a_pilot_only_adapter_is_not_descriptive_and_runs_its_workloads_in_parallel(self):
        with tempfile.TemporaryDirectory() as tmp:
            adapter = self.adapter()
            args = self.scored(adapter, run_id="scored", canary=None)
            args.state, args.token_file = Path(tmp), Path("t")
            plan = json.loads((PLATFORM / "memory-palace" / "plan.json").read_text())
            fake = mock.Mock()
            fake.run.return_value = {}
            fake.halted = None
            with mock.patch.object(bench.driver, "Run", return_value=fake) as made:
                bench.spend(args, adapter, plan, [], ["none", "notes", "automem", "palace"], "tok", "9.9.9", PLATFORM / "memory-palace" / "FROZEN.sha256")
            record = json.loads((Path(tmp) / "dream-lessons" / "runs" / "scored" / "run.json").read_text())
            self.assertNotIn("descriptive", record)
            self.assertEqual((record["split"], record["model"]), ("test-L3", "claude-haiku-5-5"))
            self.assertEqual(fake.run.call_args.args[2], 2)
            self.assertEqual(made.call_args.kwargs["cap"], plan["stage2"]["runs"]["claude-haiku-5-5"]["session_cap_usd"])


class Descriptive(unittest.TestCase):
    def cell(self, case, arm, passed, dream=0.0, sessions=2):
        out = {"case": case, "arm": arm, "kind": "workload", "scale": 10, "cluster": "10:1", "invalid": [],
               "sessions": [{"booked_usd": 0.1, "memory_calls": 1, "memory_bytes": 5, "duration_ms": 10, "input_tokens": 1, "output_tokens": 1,
                             "tool_calls": 1, "failure": None, "off_mechanism": [], "claude_version": "9.9.9"}] * sessions,
               "disk": {"apparent": 3}, "grade": {"passed": passed, "items": [{"item": "x", "outcome": "correct" if passed else "wrong"}]}}
        if dream:
            out["dream"] = [{"booked_usd": dream, "tool_calls": 3}] * 4
        return out

    def test_counts_only_no_verdict(self):
        cells = [self.cell("w1", "none", False), self.cell("w1", "lessons", True, dream=0.2), self.cell("w2", "lessons", False, dream=0.2)]
        cells.append(dict(self.cell("w2", "none", False), invalid=["s1: x"]))
        report = driver.descriptive(cells)
        self.assertEqual(report["cells"], 4)
        self.assertEqual(report["invalid_cells"], ["w2 none"])
        self.assertEqual(report["arms"]["lessons"]["passed"], 1)
        self.assertEqual(report["arms"]["lessons"]["cells"], 2)
        self.assertAlmostEqual(report["arms"]["lessons"]["dream_usd"], 1.6)
        self.assertAlmostEqual(report["arms"]["lessons"]["dream_usd_per_workload"], 0.8)
        self.assertNotIn("primary", report)
        self.assertNotIn("headline", report)


class PalaceFreeze(unittest.TestCase):
    def test_the_palace_freeze_matches_after_the_platform_additions(self):
        self.assertEqual(bench.verify(PLATFORM, PLATFORM / "memory-palace" / "FROZEN.sha256"), [])




DREAM = PLATFORM / "dream-lessons"
dls = load(DREAM / "stage1.py", "value_bench_dl_stage1")
dla = dls.adapter
PLAN = dla.PLAN
RECORDS = dla.records()
SMALL = RECORDS[:10]
QUICK = dict(PLAN["stage1"], queries=12, superseded_queries=3, warmups=1, updates=3, forgets=3, setup_repeats=1, sessions=3, session_prompts=10,
             session_facts=2, path_only=4, path_unrelated=4, capped_queries=6, damage_file_trials=1, damage_file_recalls=3)


class Records(unittest.TestCase):
    def test_the_facts_are_the_palace_experiments(self):
        self.assertEqual(dla.records(), palace.records())
        self.assertEqual(dla.records_sha256(RECORDS), PLAN["records_sha256"])
        self.assertEqual(PLAN["records_sha256"], json.loads((PLATFORM / "memory-palace" / "plan.json").read_text())["records_sha256"])

    def test_the_arms(self):
        self.assertEqual(dla.STAGE1_ARMS, ("none", "notes", "automem", "palace-plain", "lessons"))
        self.assertEqual(dla.STAGE2_ARMS, ("none", "notes", "automem", "lessons"))
        self.assertTrue(dla.PILOT_ONLY)
        self.assertEqual(dla.DREAM_ARMS, ("lessons",))
        self.assertFalse(getattr(palace, "PILOT_ONLY", False))

    def test_nothing_is_generated_and_the_palace_cases_are_reused(self):
        with self.assertRaises(RuntimeError):
            dla.generate()
        self.assertEqual(dla.load_cases(), CASES)

    def test_no_private_path_is_committed(self):
        for path in DREAM.iterdir():
            if path.is_file():
                text = path.read_text(encoding="utf-8")
                self.assertNotIn("/home/", text, path.name)
                self.assertNotIn("/Users/", text, path.name)


class StoreCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def seeded(self, records=SMALL):
        store = dla.make_store("lessons", self.base, "lessons")
        store.setup()
        dla.seed(store, records)
        return store


class LessonsStore(StoreCase):
    def test_a_batch_seed_is_one_build_and_every_fact_is_recalled_in_its_latest_version(self):
        store = self.seeded()
        self.assertEqual((store.dir / "CURRENT").read_text().split()[0], "g000001")
        self.assertEqual([store.recall(r).value for r in SMALL], [r["value"] for r in SMALL])
        self.assertTrue(any(r["old"] for r in SMALL))
        self.assertEqual({store.recall(r).calls for r in SMALL}, {0})

    def test_a_lesson_is_read_in_every_form_a_version_prints(self):
        for text, row in (("- [2026-12-29 user] port: 41234 (6f5b43130781)", ("port: 41234", "6f5b43130781")),
                          ("- [2026-12-29 user 6f5b43130781] port: 41234", ("port: 41234", "6f5b43130781")),
                          ("- [2026-12-29 user] port: 41234", ("port: 41234", None))):
            self.assertEqual(dla.parse_lessons(f"a framing line\n{text}\n1 more matched"), [row])

    def test_update_forget_and_residue(self):
        store = self.seeded()
        rec = SMALL[0]
        store.save(rec, "updated-value")
        self.assertEqual(store.recall(rec).value, "updated-value")
        store.forget(rec)
        self.assertIsNone(store.recall(rec).value)
        check = dls.core.forget_check(store, dict(rec, value="updated-value"))
        self.assertTrue(check["passed"], check)

    def test_a_damaged_index_scores_as_detected_not_as_a_silent_miss(self):
        store = self.seeded()
        keys = next(p for p in store.store_files() if p.name == "keys.idx")
        keys.write_bytes(keys.read_bytes()[:20])
        got = store.recall(SMALL[1])
        self.assertTrue(got.error)
        self.assertIsNone(got.value)
        self.assertEqual(dls.core.outcome(SMALL[1], got), "detected")

    def test_store_files_are_every_file_of_the_live_generation(self):
        store = self.seeded()
        self.assertEqual(sorted(p.name for p in store.store_files()), ["CURRENT", "keys.idx", "lessons.dat", "lessons.off", "manifest.json", "post.bin"])

    def test_a_sandbox_inside_a_git_repo_is_refused(self):
        (self.base / ".git").mkdir()
        store = dla.make_store("lessons", self.base / "inner", "lessons")
        with self.assertRaises(RuntimeError):
            store.setup()


class Terms(unittest.TestCase):
    def test_the_python_terms_agree_with_the_scripts(self):
        prompts = ["I need the service port of ba-vo-ki.", "Tidy up the README, please!", "gateway timeout in ms", "on-call engineer", "Ports and ASSES services",
                   "x" * 40, "billing-service v1.2.3-ab12 at 10:15-20:25 UTC"] + dls.GENERIC[:10]
        script = "import { terms } from " + json.dumps(dls.INDEX_JS.as_uri()) + "; console.log(JSON.stringify(" + json.dumps(prompts) + ".map(terms)))"
        import subprocess
        out = json.loads(subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True).stdout)
        self.assertEqual([dls.terms(p) for p in prompts], out)


class Distractors(unittest.TestCase):
    def test_the_set_is_132_prompts_none_naming_an_entity(self):
        prompts = dls.distractors(RECORDS)
        self.assertEqual(len(prompts), 132)
        self.assertEqual(len(set(prompts)), 132)
        self.assertEqual(prompts, dls.distractors(RECORDS))
        dev = [s for c in CASES["dev"] for s in c["sessions"]]
        self.assertEqual(sum(p in {s["prompt"] for s in dev} for p in prompts), 32)
        self.assertFalse(any(s["prompt"] in prompts for s in dev if s["kind"] == "need" and s["item"] == "t"))

    def test_a_prompt_naming_an_entity_is_refused(self):
        fake = [dict(RECORDS[0], entity="pick")]
        with self.assertRaises(ValueError):
            dls.distractors(fake)


class StageOne(StoreCase):
    def test_a_small_run_scores_every_arm_and_adds_the_session_cells(self):
        result = dls.run_scale(10, RECORDS, self.base / "scale", QUICK, damage=True)
        arms = result["arms"]
        self.assertEqual(arms["lessons"]["recall"]["outcomes"], {"correct": 12})
        self.assertEqual(arms["notes"]["recall"]["outcomes"], {"correct": 12})
        self.assertEqual(arms["none"]["recall"]["outcomes"], {"miss": 12})
        self.assertEqual(arms["lessons"]["updates"]["outcomes"], {"correct": 3})
        self.assertEqual(arms["lessons"]["forget"]["passed"], arms["lessons"]["forget"]["n"])
        self.assertEqual(arms["lessons"]["forget"]["residue"], 0)
        self.assertEqual(arms["lessons"]["seed"]["saves"], 11)
        extra = result["extras"]
        self.assertEqual(extra["distractors"]["prompts"], 132)
        self.assertEqual(set(extra["sessions"]), set(dla.STAGE1_ARMS))
        self.assertEqual(extra["sessions"]["lessons"]["sessions"], 3)
        self.assertGreater(extra["sessions"]["lessons"]["bytes_median"], 0)
        self.assertEqual(extra["sessions"]["none"]["bytes_median"], 0)
        self.assertGreater(extra["sessions"]["automem"]["bytes_median"], extra["sessions"]["notes"]["bytes_median"])
        self.assertEqual(extra["path_only"]["prompt_only_injections"], 0)
        self.assertEqual(extra["path_only"]["path_lookup_found"], 4)
        self.assertEqual(extra["path_only"]["unrelated_paths"], 4)
        self.assertLessEqual(extra["path_only"]["unrelated_false_positive_rate"], 1.0)
        self.assertEqual(extra["capped"]["capped_misses"], 0)
        self.assertGreater(extra["capped"]["index_reads_median"], 0)
        self.assertEqual(set(extra["damage_files"]), {f"{f} {k}" for f in ("CURRENT", "manifest.json", "keys.idx", "post.bin", "lessons.off", "lessons.dat") for k in ("D1", "D2", "D3")})
        self.assertEqual(extra["damage_files"]["keys.idx D3"], {"detected": 3})
        self.assertFalse((self.base / "scale" / "sandboxes" / "lessons-10").exists())
        text = dls.report({"machine": None, "scales": {"10": result}})
        self.assertIn("| lessons |", text)
        self.assertIn("Prompts that ask for no fact (132)", text)
        self.assertIn("Damage per file", text)
        self.assertEqual([p for p in dla.check() if "memory-palace" in p], [])


class DamageGrading(StoreCase):
    def test_an_updated_record_is_graded_against_its_new_value(self):
        store = self.seeded()
        rec = SMALL[0]
        store.save(rec, "updated-value")
        with mock.patch.object(dls.core, "damage"):
            cells = dls.damage_files(store, [rec], QUICK, 10, {rec["topic"]: "updated-value"})
        self.assertEqual({k: dict(v) for k, v in cells.items() if k.endswith("D1")}, {k: {"correct": 1} for k in cells if k.endswith("D1")})


class Sessions(StoreCase):
    def test_the_prompts_of_a_session_share_one_session_id_and_mix_two_facts_with_eight_others(self):
        store = self.seeded()
        seen = []
        real = store.hook

        def spy(prompt, session=None):
            seen.append((prompt, session))
            return real(prompt, session)

        store.hook = spy
        kept = {arm: store for arm in dla.STAGE1_ARMS}
        for arm in dla.STAGE1_ARMS:
            if arm != "lessons":
                kept[arm] = dla.make_store(arm, self.base, f"{arm}-s")
                kept[arm].setup()
                dla.seed(kept[arm], SMALL)
        cells = dls.session_cells(kept, SMALL, dls.distractors(RECORDS), dict(QUICK, sessions=2), 10)
        self.assertEqual(len(seen), 20)
        for chunk in (seen[:10], seen[10:]):
            self.assertEqual(len({sid for _, sid in chunk}), 1)
            self.assertEqual(sum(p.startswith("I need the ") for p, _ in chunk), 2)
        self.assertEqual(len({sid for _, sid in seen}), 2)
        self.assertEqual(cells["lessons"]["starved_fact_queries"], 0)
        self.assertGreater(cells["lessons"]["bytes_median"], 0)
        first = list(seen)
        seen.clear()
        dls.session_cells(kept, SMALL, dls.distractors(RECORDS), dict(QUICK, sessions=2), 10)
        self.assertEqual(seen, first)

    def test_the_offline_scan_applies_the_show_rule_to_every_lesson(self):
        lessons = [{"keywords": ["entx", "service", "port"], "rule": "a"}, {"keywords": ["enty", "service", "port"], "rule": "b"}]
        self.assertEqual(dls.passing_scan(lessons, ["entx", "service", "port"]), ["a"])
        self.assertEqual(dls.passing_scan(lessons, ["service", "port"]), [])


class StageTwo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.state = Path(cls.tmp.name) / "state"
        dla.build_templates(cls.state, [10], RECORDS)
        cls.case = next(c for c in CASES["dev"] if c["scale"] == 10)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def sandbox(self, name):
        return harness.new_sandbox(Path(self.tmp.name) / "cells", name)

    def test_the_lessons_template_is_seeded_and_the_others_are_the_palace_experiments(self):
        folder, template = dla.base._template(self.state, 10, "lessons")
        self.assertTrue((folder / "lessons.done").exists())
        self.assertTrue((template.home / dla.STORE / "CURRENT").exists())
        self.assertTrue((dla.base._template(self.state, 10, "notes")[0] / "notes.done").exists())

    def test_prepare_gives_the_arm_its_scripts_store_inbox_and_hook_settings(self):
        sb = self.sandbox("prepare")
        ctx = dla.prepare("lessons", sb, self.case, self.state)
        self.assertIn("cutoff", ctx)
        scripts = sb.root / "skill" / "dream" / "scripts"
        self.assertTrue((scripts / "lessons.mjs").exists() and (scripts / "lessons-index.mjs").exists())
        self.assertFalse(list(scripts.rglob("*.test.*")))
        self.assertFalse((scripts / "fixtures").exists())
        self.assertTrue((sb.root / "inbox").is_dir())
        settings = json.loads((sb.root / "settings.json").read_text())
        start = settings["hooks"]["SessionStart"][0]
        self.assertEqual(start["matcher"], "clear|compact")
        command = settings["hooks"]["UserPromptSubmit"][0]["hooks"][0]["command"]
        self.assertIn(str(sb.home / dla.STORE), command)
        self.assertIn("DREAM_LESSONS_LOG=1", command)
        self.assertEqual(settings["hooks"]["UserPromptSubmit"][0]["hooks"][0]["timeout"], 5)
        self.assertEqual(dla.ARMS["lessons"]["settings"](sb), sb.root / "settings.json")
        self.assertIsNone(dla.ARMS["lessons"]["prompt"](sb, self.case))
        self.assertEqual(dla.ARMS["lessons"]["env"], {"CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"})

    def test_the_settings_hook_command_finds_the_target_fact(self):
        sb = self.sandbox("hookcmd")
        dla.prepare("lessons", sb, self.case, self.state)
        agent = dla.PlumbingAgent([self.case])
        work = sb.new_work()
        prompt = next(s["prompt"] for s in self.case["sessions"] if s["kind"] == "need" and s["item"] == "t")
        text = agent._hook(sb, prompt, work)
        self.assertIn(f"{self.case['t']['topic']}: {self.case['t']['value']}", text)
        self.assertEqual(len((sb.home / dla.STORE / "log.jsonl").read_text().splitlines()), 1)

    def test_the_hook_must_have_fired_in_a_lessons_session(self):
        sb = self.sandbox("valid")
        dla.prepare("lessons", sb, self.case, self.state)
        self.assertEqual(dla.valid("lessons", sb, {}), ["the hook did not fire: log.jsonl did not grow"])
        dla.PlumbingAgent([self.case])._hook(sb, "hello there world", sb.new_work())
        self.assertEqual(dla.valid("lessons", sb, {}), [])
        self.assertEqual(dla.valid("lessons", sb, {}), ["the hook did not fire: log.jsonl did not grow"])
        self.assertEqual(dla.valid("notes", sb, {}), [])

    def test_a_dream_session_gets_the_digest_inbox_and_deletes_it_afterwards(self):
        sb = self.sandbox("between")
        dla.prepare("lessons", sb, self.case, self.state)
        rec = {"argv": ["bwrap", "--", "claude", "I changed the port to 41234"], "parsed": {"result": {"result": "Noted: 41234."}}}
        ask = dla.between("lessons", sb, 2, rec)
        inbox = sb.root / "inbox" / "s2.txt"
        self.assertIn("I changed the port to 41234", inbox.read_text())
        self.assertIn("Noted: 41234.", inbox.read_text())
        self.assertTrue(ask["prompt"].startswith(dla.DREAM_OPENING))
        self.assertIn(str(inbox), ask["prompt"])
        self.assertIn(f"DREAM_LESSONS_STORE={sb.home / dla.STORE}", ask["prompt"])
        self.assertIn(str(sb.root / "skill" / "dream" / "scripts" / "lessons.mjs"), ask["prompt"])
        self.assertIn("forget", ask["prompt"])
        ask["after"]()
        self.assertFalse(inbox.exists())
        self.assertIsNone(dla.between("notes", sb, 2, rec))

    def test_a_lessons_call_is_a_memory_call(self):
        self.assertTrue(dla.is_skill_call("lessons", {"name": "Bash", "input": {"command": "node x/lessons.mjs find a"}}, []))
        self.assertFalse(dla.is_skill_call("lessons", {"name": "Bash", "input": {"command": "ls"}}, []))
        self.assertTrue(dla.is_skill_call("notes", {"name": "Bash", "input": {"command": "grep x notes.md"}}, []))

    def test_smoke_runs_the_whole_plumbing_with_a_scripted_agent(self):
        with tempfile.TemporaryDirectory() as out:
            result = bench.smoke(dla, self.state, [self.case], Path(out))
        self.assertEqual(result["failed"], [])
        self.assertEqual(result["passed"], [self.case["id"]])

    def test_smoke_passes_a_level_3_case_whose_prompts_share_no_word_with_the_stored_wording(self):
        cases = [c for c in CASES["dev-L3"] if c["scale"] == 10][:3]
        with tempfile.TemporaryDirectory() as out:
            result = bench.smoke(dla, self.state, cases, Path(out))
        self.assertEqual(result["failed"], [])
        self.assertEqual(result["passed"], [c["id"] for c in cases])

    def test_the_pin_check(self):
        calls = {"tree": PLAN["skill"]["pin_tree"] + "\n", "dirty": ""}

        def fake(argv, **kw):
            out = calls["tree"] if "rev-parse" in argv else calls["dirty"]
            return mock.Mock(returncode=0, stdout=out)

        with mock.patch.object(dla.subprocess, "run", side_effect=fake):
            self.assertEqual([p for p in dla.check() if "pinned tree" in p], [])
            calls["tree"] = "0" * 40 + "\n"
            self.assertEqual(len([p for p in dla.check() if "pinned tree" in p]), 1)
            calls["tree"], calls["dirty"] = PLAN["skill"]["pin_tree"] + "\n", " M dream/SKILL.md\n"
            self.assertEqual(len([p for p in dla.check() if "pinned tree" in p]), 1)


class PilotBudget(unittest.TestCase):
    def test_the_first_workload_is_admitted_and_the_next_waits_until_it_no_longer_fits_the_declared_budget(self):
        decision = PLAN["stage2"]
        hold = decision["session_cap_usd"] + decision["session_headroom_usd"]
        limit = min(decision["budget"]["total_usd"], decision["budget"]["spent_before_usd"] + decision["budget"]["stage2_usd"])
        self.assertEqual((hold, limit), (0.75, 145.44))
        workload = 4 * 5 + 4
        self.assertEqual(workload * hold, 18)
        self.assertTrue(driver.Budget(limit, 0.0, hold).reserve(workload))
        self.assertTrue(driver.Budget(limit, limit - 18.01, hold).reserve(workload))
        self.assertFalse(driver.Budget(limit, limit - 18.0, hold).reserve(workload))

    def test_the_pilot_covers_eight_dev_workloads(self):
        self.assertEqual(len(CASES["dev"]), 8)
        self.assertEqual(sum(len(c["sessions"]) for c in CASES["dev"]), 8 * 5)

    def test_the_committed_freeze_matches_and_lists_every_file_of_the_folder(self):
        frozen = DREAM / "FROZEN.sha256"
        self.assertEqual(bench.verify(PLATFORM, frozen), [])
        self.assertEqual({line.split("  ", 1)[1] for line in frozen.read_text().splitlines()}, set(bench.adapter_files("dream-lessons")))


if __name__ == "__main__":
    unittest.main()
