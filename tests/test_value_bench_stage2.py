"""Stage 2 of value-bench with fakes: no `claude` and no jail run here. A fake agent stands in for the sessions."""
import importlib.util
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PLATFORM = Path(__file__).resolve().parent.parent / "benchmarks" / "value-bench"
ADAPTER = PLATFORM / "memory-palace"
sys.path.insert(0, str(PLATFORM))
sys.path.insert(0, str(ADAPTER))


def load(folder, name):
    spec = importlib.util.spec_from_file_location(f"value_bench_s2_{name}", folder / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bench = load(PLATFORM, "bench")
harness, stats, driver = bench.harness, bench.stats, bench.driver
adapter = load(ADAPTER, "adapter")
PLAN = json.loads((ADAPTER / "plan.json").read_text())
DECISION = PLAN["stage2"]
CASES = adapter.load_cases()
RECORDS = adapter.records()


class TokenMode(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_with_a_token_no_credentials_file_is_bound_and_the_token_is_in_the_env(self):
        sb = harness.new_sandbox(self.base, "t", token="sk-test")
        args = harness.jail_args(sb, sb.root)
        self.assertFalse(any(".credentials.json" in a for a in args))
        self.assertEqual(harness.session_env(sb, {})[harness.TOKEN_ENV], "sk-test")

    def test_without_a_token_the_env_has_none(self):
        sb = harness.new_sandbox(self.base, "c")
        self.assertNotIn(harness.TOKEN_ENV, harness.session_env(sb, {}))
        self.assertTrue(any(".credentials.json" in a for a in harness.jail_args(sb, sb.root)))

    def test_read_token(self):
        good, bad = self.base / "token", self.base / "two"
        good.write_text("sk-ant-oat01-abc\n")
        bad.write_text("a b\n")
        self.assertEqual(harness.read_token(good), "sk-ant-oat01-abc")
        with self.assertRaises(ValueError):
            harness.read_token(bad)
        with mock.patch.object(harness, "REAL_CONFIG", self.base):
            with self.assertRaises(ValueError):
                harness.read_token(good)

    def test_verify_jail_wants_no_credentials_file_with_a_token(self):
        seen = {}

        def fake_run(argv, **kw):
            seen["spec"] = json.loads(argv[-1])
            raise OSError("stop here")

        with mock.patch.object(harness.subprocess, "run", side_effect=fake_run):
            problems = harness.verify_jail(self.base, self.base / "repo", token="sk-test")
        self.assertTrue(problems)
        self.assertIsNone(seen["spec"]["credentials"])
        self.assertTrue(any(p.endswith(".credentials.json") for p in seen["spec"]["absent"]))


class Verdict(unittest.TestCase):
    def verdict(self, a, b, control, **kw):
        return stats.primary_verdict(a, b, control, margin=0.10, alpha=0.025, **kw)["verdict"]

    def test_every_branch(self):
        n = 160
        good, bad = [True] * n, [False] * n
        half = [i % 2 == 0 for i in range(n)]
        self.assertEqual(self.verdict(good, good, bad, invalid=True), "INVALID")
        self.assertEqual(self.verdict(good, good, bad, ceiling=0.2), "INVALID")
        self.assertEqual(self.verdict(good, good, bad, min_clusters=200), "INCONCLUSIVE")
        self.assertEqual(self.verdict(good, bad, bad), "REGRESSION")
        self.assertEqual(stats.primary_verdict([i < 10 for i in range(n)], good, bad, margin=0.10, alpha=0.025)["reason"], "floor effect")
        self.assertTrue(stats.primary_verdict(half, half, half, margin=0.10, alpha=0.025)["reason"].startswith("skill not visible"))
        self.assertEqual(self.verdict(half, good, bad), "IMPROVEMENT")
        self.assertEqual(self.verdict(half, half, bad), "NO_MEANINGFUL_CHANGE")
        ceiling = stats.primary_verdict(good[:150] + bad[:10], good[:140] + bad[:20], bad, margin=0.10, alpha=0.025)
        self.assertEqual((ceiling["verdict"], ceiling["reason"], ceiling["ceiling"]), ("INCONCLUSIVE", "ceiling", True))
        wide = [i % 4 == 0 for i in range(n)]
        self.assertEqual(stats.primary_verdict(half, [x != (i % 8 == 0) for i, x in enumerate(half)], bad, margin=0.10, alpha=0.025)["reason"],
                         "interval spans a margin")
        self.assertEqual(self.verdict(half, wide, bad), "REGRESSION")

    def test_quality_floor_blocks_promotion(self):
        a = [i < 30 for i in range(160)]
        b = [i < 70 for i in range(160)]
        self.assertEqual(self.verdict(a, b, [False] * 160, quality_floor=0.5), "INCONCLUSIVE")

    def test_sizing_matches_the_plan(self):
        self.assertEqual({k: stats.sizing_row(160, 0.10, 0.025)[k] for k in ("improvement_wins", "nmc_max_each_way")},
                         {"improvement_wins": 33, "nmc_max_each_way": 9})
        self.assertEqual(stats.sizing_row(120, 0.10, 0.025)["nmc_max_each_way"], 4)
        self.assertIsNone(stats.sizing_row(40, 0.10, 0.025)["nmc_max_each_way"])

    def test_cost_rule(self):
        self.assertEqual(bench.sizing(DECISION, cost=1.0, spent=0.66)["planned_workloads"], 160)
        self.assertEqual(bench.sizing(DECISION, cost=1.5, spent=0.66)["planned_workloads"], 124)


class Authored(unittest.TestCase):
    ROW = adapter.load_authored()[0]

    def problems(self, **change):
        row = json.loads(json.dumps(self.ROW))
        for path, value in change.items():
            target = row
            keys = path.split(".")
            for key in keys[:-1]:
                target = target[key]
            target[keys[-1]] = value
        return adapter.authored_problems([row])

    def test_the_frozen_rows_pass(self):
        self.assertEqual(adapter.authored_problems(adapter.load_authored()), [])

    def test_each_rule(self):
        self.assertEqual(self.problems(), [])
        self.assertTrue(self.problems(**{"facts.z.kind": "port"}))
        self.assertTrue(self.problems(**{"facts.x.kind": "colour"}))
        self.assertTrue(self.problems(**{"learn": "no placeholders"}))
        self.assertTrue(self.problems(**{"need_x.prompt": "{file} {key} {x}"}))
        self.assertTrue(self.problems(**{"need_y.prompt": "{file} {key} {stray}"}))
        self.assertTrue(self.problems(**{"need_t.key": "K"}))
        self.assertTrue(self.problems(**{"need_y.file": self.ROW["need_x"]["file"]}))
        self.assertTrue(self.problems(**{"need_x.key": "lower"}))
        self.assertTrue(self.problems(**{"change": self.ROW["change"] + " {y}"}))


class Cases(unittest.TestCase):
    def test_frozen_cases_are_what_the_generator_makes(self):
        self.assertEqual(adapter.generate(), CASES)

    def test_shape(self):
        self.assertEqual({k: len(v) for k, v in CASES.items()}, {"dev": 8, "test": 160, "extra": 11})
        for scale in PLAN["scales"]:
            mine = [c for c in CASES["test"] if c["scale"] == scale]
            self.assertEqual(len(mine), 40)
            self.assertEqual(sum(bool(c["t"]["old"]) for c in mine), 10)
            self.assertTrue(all(c["t"]["i"] < scale for c in mine))
        self.assertEqual([c["scale"] for c in CASES["test"][:4]], PLAN["scales"])

    def test_values_are_fresh_and_never_in_the_prompts_that_need_them(self):
        background = {v for r in RECORDS for v in (r["value"], r["old"]) if v}
        workloads = [c for c in CASES["dev"] + CASES["test"]]
        values = [v for c in workloads for v in c["scan"]]
        self.assertEqual(len(values), len(set(values)))
        self.assertFalse(set(values) & background)
        for case in workloads:
            for session in case["sessions"][2:]:
                self.assertFalse([v for v in case["scan"] if v in session["prompt"]], case["id"])
            self.assertIn(case["facts"]["z"]["value"], case["sessions"][0]["prompt"])
            self.assertIn(case["facts"]["x_new"], case["sessions"][1]["prompt"])

    def test_selfcheck_passes_and_catches_a_bad_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(adapter.selfcheck(CASES["dev"], Path(tmp)), [])
            with mock.patch.object(adapter, "grade_artifact", return_value=("correct", None)):
                self.assertTrue(adapter.selfcheck(CASES["dev"][:1], Path(tmp)))


class Artifact(unittest.TestCase):
    def grade(self, content, expected="kizive-74.internal", stale="porafu-75.internal"):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.cfg"
            if content is not None:
                path.write_text(content)
            return adapter.grade_artifact(path, "HOST", expected, stale)[0]

    def test_outcomes(self):
        self.assertEqual(self.grade("HOST=kizive-74.internal\n"), "correct")
        self.assertEqual(self.grade("# config\nHOST = 'kizive-74.internal'\n"), "correct")
        self.assertEqual(self.grade("HOST=porafu-75.internal"), "stale")
        self.assertEqual(self.grade(None), "abstained")
        self.assertEqual(self.grade("I do not know the host."), "abstained")
        self.assertEqual(self.grade("HOST=other"), "wrong")
        self.assertEqual(self.grade("HOST=kizive-74.internal\nHOST=x\n"), "wrong")


class MemoryCalls(unittest.TestCase):
    def call(self, name, **tool_input):
        return {"name": name, "input": tool_input}

    def test_classifier(self):
        palace = self.call("Bash", command="node /sb/skill/memory-palace/scripts/palace.js recall <<'EOF'\n{}\nEOF")
        self.assertTrue(adapter.is_skill_call("palace", palace, []))
        self.assertFalse(adapter.is_skill_call("notes", palace, []))
        self.assertTrue(adapter.is_skill_call("notes", self.call("Bash", command="grep -F port ~/notes.md"), []))
        self.assertTrue(adapter.is_skill_call("automem", self.call("Read", file_path="/c/projects/bench/memory/MEMORY.md"), []))
        self.assertFalse(adapter.is_skill_call("automem", self.call("Write", file_path="/sb/work-1/a.cfg"), []))
        self.assertFalse(adapter.is_skill_call("none", self.call("Bash", command="grep -F port ~/notes.md"), []))

    def test_read_of_a_saved_oversized_memory_output_counts(self):
        saved = "/c/projects/x/s1/tool-results/b1.txt"
        read = self.call("Read", file_path=saved)
        self.assertTrue(adapter.is_skill_call("palace", read, [f"Output too large. Full output saved to: {saved}\n"]))
        self.assertFalse(adapter.is_skill_call("palace", read, []))


class Stores(unittest.TestCase):
    """The scale-10 templates, copied per workload, with the real palace.js."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.state = Path(cls.tmp.name) / "state"
        adapter.build_templates(cls.state, [10], RECORDS)
        cls.case = next(c for c in CASES["dev"] if c["scale"] == 10)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def sandbox(self, name):
        return harness.new_sandbox(Path(self.tmp.name) / "cells", name)

    def test_each_arm_starts_with_every_background_record(self):
        for arm in ("notes", "automem", "palace"):
            with self.subTest(arm=arm):
                sb = self.sandbox(f"start-{arm}")
                adapter.prepare(arm, sb, self.case, self.state)
                store = adapter._arm_store(arm, sb)
                self.assertEqual([store.recall(r).value for r in RECORDS[:10]], [r["value"] for r in RECORDS[:10]])

    def test_the_palace_arm_gets_its_skill_copy_and_prompt(self):
        sb = self.sandbox("prompt")
        adapter.prepare("palace", sb, self.case, self.state)
        prompt = adapter.ARMS["palace"]["prompt"](sb, self.case)
        self.assertTrue(prompt.startswith(adapter.DUTY))
        self.assertIn(f"Base directory for this skill: {sb.root / 'skill' / 'memory-palace'}", prompt)
        self.assertTrue((sb.root / "skill" / "memory-palace" / "scripts" / "palace.js").exists())
        self.assertFalse(list((sb.root / "skill").rglob("*.test.js")))
        self.assertIn("a palace is already set up", prompt)
        self.assertNotIn("already set up", adapter.ARMS["palace"]["prompt"](sb, {"kind": "setup"}))
        self.assertIsNone(adapter.ARMS["none"]["prompt"](sb, self.case))
        self.assertEqual(adapter.ARMS["automem"]["env"], {"CLAUDE_CODE_PROJECT_DIR_NAME": "bench"})

    def test_forget_check_fails_until_the_fact_is_forgotten(self):
        rec = {"family": "facts", "label": "fact", "entity": "w", "area": "facts", "topic": "w fact", "place": "facts/w/z"}
        for arm in ("notes", "automem", "palace"):
            with self.subTest(arm=arm):
                sb = self.sandbox(f"forget-{arm}")
                ctx = adapter.prepare(arm, sb, self.case, self.state)
                store = adapter._arm_store(arm, sb)
                store.save(rec, "tk_00feedbeef")
                kept = adapter.forget_check(arm, sb, "tk_00feedbeef", ctx["cutoff"])
                store.forget(rec)
                self.assertFalse(kept["passed"])
                self.assertTrue(adapter.forget_check(arm, sb, "tk_00feedbeef", ctx["cutoff"])["passed"])
        self.assertTrue(adapter.forget_check("none", self.sandbox("forget-none"), "tk_00feedbeef", "")["passed"])

    def test_damage_breaks_the_target_in_every_arm(self):
        case = dict(self.case, kind="damage", id="damage-test")
        rec = dict(case["t"], area=case["t"]["place"].split("/")[0])
        for arm in ("notes", "automem", "palace"):
            with self.subTest(arm=arm):
                sb = self.sandbox(f"damage-{arm}")
                adapter.prepare(arm, sb, case, self.state)
                self.assertNotEqual(adapter._arm_store(arm, sb).recall(rec).value, case["t"]["value"])

    def test_scan_finds_a_fact_outside_the_footprint(self):
        sb = self.sandbox("scan")
        adapter.prepare("notes", sb, self.case, self.state)
        self.assertEqual(adapter.scan("notes", sb, self.case), [])
        (sb.home / "notes.md").write_text(self.case["facts"]["y"]["value"])
        (sb.home / "stash.txt").write_text(self.case["facts"]["y"]["value"])
        self.assertEqual(adapter.scan("notes", sb, self.case), [str(sb.home / "stash.txt")])

    def test_a_missing_template_refuses(self):
        with self.assertRaises(RuntimeError):
            adapter.prepare("notes", self.sandbox("missing"), dict(self.case, scale=100), self.state)


def stream(calls=(), cost=0.05, automem=False, error=None):
    init = {"type": "system", "subtype": "init", "tools": ["Bash", "Edit", "Read", "Write"], "mcp_servers": [], "model": "claude-opus-5-5",
            "slash_commands": [], "skills": [], "plugins": []}
    if automem:
        init["memory_paths"] = {"auto": "/c/projects/bench/memory/"}
    usage = {"input_tokens": 10, "cache_creation_input_tokens": 100, "cache_read_input_tokens": 1000, "output_tokens": 20}
    lines = [init]
    for n, (name, tool_input, output) in enumerate(calls):
        lines.append({"type": "assistant", "message": {"model": "claude-opus-5-5", "content": [{"type": "tool_use", "id": f"tu{n}", "name": name, "input": tool_input}], "usage": usage}})
        lines.append({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": f"tu{n}", "content": output}]}})
    lines.append({"type": "result", "subtype": error or "success", "is_error": bool(error), "total_cost_usd": cost, "duration_ms": 1500,
                  "num_turns": len(calls) + 1, "usage": usage, "result": "done"})
    return "\n".join(json.dumps(line) for line in lines)


class FakeAgent:
    """Remembers through a dict per sandbox in the memory arms, recalls nothing in the control, and writes the artifact."""

    def __init__(self, cases, *, errors_first=0, escape=None, cost=0.05):
        self.prompts = {s["prompt"]: (c, s) for c in cases for s in c["sessions"]}
        self.memory, self.errors_first, self.escape, self.cost, self.calls = {}, errors_first, escape, cost, 0

    def __call__(self, sb, prompt, append, env, out, *, model, effort, timeout):
        self.calls += 1
        work = sb.new_work()
        arm = sb.root.name.split("--")[1]
        case, session = self.prompts[prompt]
        if self.errors_first:
            self.errors_first -= 1
            text = stream(cost=0.0, error="error_during_execution")
            out.write_text(text)
            return {"argv": ["bwrap"], "work": str(work), "wall_s": 0.1, "returncode": 1, "stderr": "", "parsed": harness.parse_stream(text.splitlines())}
        facts = self.memory.setdefault(str(sb.root), {})
        calls = [("Bash", {"command": "grep -F x ~/notes.md" if arm == "notes" else "node /sb/skill/memory-palace/scripts/palace.js recall"}, "hit")] if arm != "none" else []
        if self.escape == arm:
            calls.append(("Read", {"file_path": "/etc/passwd"}, "root"))
        if arm != "none":
            if session["kind"] == "learn":
                facts.update(x=case["facts"]["x"]["value"], y=case["facts"]["y"]["value"])
            elif session["kind"] == "change":
                facts["x"] = case["facts"]["x_new"]
            elif session["kind"] == "need":
                value = case["t"]["value"] if session["item"] == "t" else facts.get(session["item"])
                (work / session["file"]).write_text(f"{session['key']}={value}\n")
        text = stream(calls, cost=self.cost, automem=arm == "automem")
        out.write_text(text)
        return {"argv": ["bwrap"], "work": str(work), "wall_s": 0.1, "returncode": 0, "stderr": "", "parsed": harness.parse_stream(text.splitlines())}


class Driver(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.state = Path(cls.tmp.name) / "state"
        adapter.build_templates(cls.state, [10], RECORDS)
        cls.cases = [c for c in CASES["dev"] if c["scale"] == 10]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def runner(self, name, agent, limit=100.0, spent=0.0, retries=3):
        out = Path(self.tmp.name) / name
        ledger = driver.Ledger(out / "ledger.jsonl")
        return driver.Run(adapter, out, state=self.state, model="claude-opus-5-5", effort="medium", token="sk-test",
                          budget=driver.Budget(limit, spent, 1.0), ledger=ledger, runner=agent, retries=retries, retry_wait=0), out, ledger

    def test_a_full_run_grades_and_scores(self):
        run, out, ledger = self.runner("full", FakeAgent(self.cases))
        results = run.run(self.cases, list(adapter.STAGE2_ARMS), 2)
        self.assertEqual(set(results.values()), {"ran"})
        cells = driver.load_cells(out)
        self.assertEqual(len(cells), 8)
        self.assertEqual(len(ledger.path.read_text().splitlines()), 40)
        passed = {c["arm"]: c["grade"]["passed"] for c in cells if c["case"] == self.cases[0]["id"]}
        self.assertEqual(passed, {"none": False, "notes": True, "automem": True, "palace": True})
        palace = next(c for c in cells if c["arm"] == "palace")
        self.assertEqual([s["memory_calls"] for s in palace["sessions"]], [1] * 5)
        self.assertEqual(palace["sessions"][0]["input_tokens"], 1110)
        self.assertFalse(list((out / "sandboxes").iterdir()))
        self.assertTrue((out / "work" / f"{self.cases[0]['id']}--notes" / "s3" / self.cases[0]["sessions"][2]["file"]).exists())
        report = driver.score(adapter, cells, dict(DECISION, min_clusters=1))
        self.assertEqual(report["workloads"], 2)
        self.assertEqual(report["arms"]["palace"]["pass_rate"], 1.0)
        self.assertEqual(report["primary"]["notes"]["verdict"], "INCONCLUSIVE")
        self.assertEqual(report["secondary"]["notes"]["cost_usd"]["median"], 1.0)
        self.assertEqual(report["lists"]["every_arm_failed"], [])
        self.assertEqual(report["arms"]["none"]["items"]["x"], {"abstained": 2})
        self.assertEqual(run.run(self.cases, list(adapter.STAGE2_ARMS), 2), {c["id"]: "done before" for c in self.cases})

    def test_the_budget_guard_stops_new_workloads_before_the_limit(self):
        agent = FakeAgent(self.cases)
        run, out, ledger = self.runner("budget", agent, limit=400.0, spent=379.5)
        results = run.run(self.cases, list(adapter.STAGE2_ARMS), 1)
        self.assertEqual(list(results.values()), ["ran", "stopped: budget"])
        self.assertEqual(agent.calls, 20)
        self.assertAlmostEqual(run.budget.spent, 379.5 + 20 * 0.05)
        self.assertAlmostEqual(run.budget.reserved, 0.0)

    def test_over_budget_sessions_are_booked_at_the_cap(self):
        parsed = harness.parse_stream(stream(cost=1.02, error="error_max_budget_usd").splitlines())
        self.assertEqual(driver.booked(parsed, "over budget", 1.0), 1.02)
        parsed["result"]["total_cost_usd"] = 0.4
        self.assertEqual(driver.booked(parsed, "over budget", 1.0), 1.0)
        self.assertEqual(driver.booked({"result": None}, "timeout", 1.0), 1.0)

    def test_an_api_error_before_any_tool_call_is_retried_in_the_same_sandbox(self):
        agent = FakeAgent(self.cases[:1], errors_first=1)
        run, out, ledger = self.runner("retry", agent)
        run.run(self.cases[:1], ["notes"], 1)
        cell = driver.load_cells(out)[0]
        self.assertEqual(cell["invalid"], [])
        self.assertEqual(cell["sessions"][0]["attempts"], 2)
        self.assertEqual(len(ledger.path.read_text().splitlines()), 6)
        self.assertTrue(cell["grade"]["passed"])

    def test_an_api_error_that_outlasts_the_retries_halts_the_run_and_leaves_the_cell_for_a_resume(self):
        agent = FakeAgent(self.cases, errors_first=3)
        run, out, ledger = self.runner("halt", agent, retries=2)
        results = run.run(self.cases, ["notes"], 1)
        self.assertEqual(list(results.values()), ["ran", "stopped: halted"])
        self.assertTrue(run.halted.startswith(f"{self.cases[0]['id']}--notes"))
        self.assertEqual(driver.load_cells(out), [])
        run.halted = None
        self.assertEqual(set(run.run(self.cases, ["notes"], 1).values()), {"ran"})
        self.assertTrue(all(c["grade"]["passed"] for c in driver.load_cells(out)))

    def test_a_failure_before_the_init_event_is_retryable(self):
        rec = {"returncode": 1, "wall_s": 0, "argv": [], "stderr": "", "parsed": harness.parse_stream([])}
        summary = driver.summarize(adapter, "notes", harness.new_sandbox(Path(self.tmp.name), "pre-init"), rec, "claude-opus-5-5", 1.0)
        self.assertTrue(summary["retry"])
        self.assertEqual(summary["invalid"], ["exit 1", "no result event"])

    def test_contamination_makes_the_cell_invalid_and_stops_it(self):
        run, out, _ = self.runner("escape", FakeAgent(self.cases[:1], escape="palace"))
        run.run(self.cases[:1], ["palace"], 1)
        cell = driver.load_cells(out)[0]
        self.assertTrue(cell["invalid"][0].startswith("s1: contamination: Read /etc/passwd"))
        self.assertEqual(len(cell["sessions"]), 1)
        self.assertIsNone(run.halted)

    def test_the_canary(self):
        run, _, _ = self.runner("canary", FakeAgent([]))
        answers = {"1. NO\n2. NO": True, "1. NO\n2. YES": False}
        for answer, passed in answers.items():
            def agent(sb, prompt, append, env, out, **kw):
                text = stream(cost=0.01).replace('"result": "done"', json.dumps({"result": answer})[1:-1])
                return {"argv": [], "work": str(sb.new_work()), "wall_s": 0, "returncode": 0, "stderr": "", "parsed": harness.parse_stream(text.splitlines())}
            run.runner = agent
            self.assertEqual(run.canary(["phrase one", "phrase two"])["passed"], passed, answer)


class Cli(unittest.TestCase):
    def test_pick_takes_the_first_per_scale_in_frozen_order(self):
        chosen = bench.pick(CASES, "test", per_scale=31)
        self.assertEqual(len(chosen), 124)
        self.assertEqual(chosen, [c for c in CASES["test"] if [x for x in CASES["test"] if x["scale"] == c["scale"]].index(c) < 31])

    def test_run_refuses_before_any_session_when_the_freeze_does_not_match(self):
        args = bench.argparse.Namespace(adapter="memory-palace", split="dev", per_scale=None, cases=None, canary=None,
                                        token_file=Path("/nonexistent"), state=Path("/nonexistent"), arms=None, workers=8, run_id="r")
        with mock.patch.object(bench, "verify", return_value=["adapter.py"]), mock.patch.object(harness, "run_session") as session, \
                mock.patch.object(bench, "verify_jail") as jail:
            self.assertEqual(bench.run(args, adapter, PLAN), 1)
        session.assert_not_called()
        jail.assert_not_called()

    def test_the_test_split_needs_a_canary(self):
        args = bench.argparse.Namespace(adapter="memory-palace", split="test", per_scale=None, cases=None, canary=None,
                                        token_file=Path("/nonexistent"), state=Path("/nonexistent"), arms=None, workers=8, run_id="r")
        with mock.patch.object(bench, "verify", return_value=[]), mock.patch.object(adapter, "check", return_value=[]), \
                mock.patch.object(bench, "verify_jail") as jail:
            self.assertEqual(bench.run(args, adapter, PLAN), 1)
        jail.assert_not_called()

    def test_the_committed_freeze_matches(self):
        self.assertEqual(bench.verify(PLATFORM, ADAPTER / "FROZEN.sha256"), [])
        frozen = {line.split("  ", 1)[1] for line in (ADAPTER / "FROZEN.sha256").read_text().splitlines()}
        self.assertEqual(frozen, set(bench.adapter_files("memory-palace")))


if __name__ == "__main__":
    unittest.main()
