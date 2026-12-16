#!/usr/bin/env python3
"""Tests of the pause and resume on the account's usage limit, of the stop at the first invalid row and of the kept
transcripts, with a stand-in `claude` that costs nothing: python3 test_limit.py"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import paid_guard

paid_guard.install()
import run
import spend

TMP = Path(os.environ.get("BENCH_TMP", f"/tmp/claude-{os.getuid()}"))
TMP.mkdir(parents=True, exist_ok=True)

FAKE = """#!/usr/bin/python3
import fcntl, json, os, sys, time
version = os.environ.get("BENCH_FAKE_VERSION", "2.1.340")
if "--version" in sys.argv:
    print(version + " (Claude Code)")
    sys.exit(0)
folder = os.environ["BENCH_FAKE_DIR"]
with open(folder + "/counter", "a+") as handle:
    fcntl.flock(handle, fcntl.LOCK_EX)
    handle.seek(0)
    number = int(handle.read() or 0) + 1
    handle.seek(0)
    handle.truncate()
    handle.write(str(number))
first = int(os.environ.get("BENCH_FAKE_LIMIT_FROM", "0"))
refused = first and first <= number < first + int(os.environ.get("BENCH_FAKE_LIMIT_COUNT", "0"))
low = int(os.environ.get("BENCH_FAKE_OVERLOAD_FROM", "0"))
overloaded = (low and low <= number < low + int(os.environ.get("BENCH_FAKE_OVERLOAD_COUNT", "0"))) or \
    (os.environ.get("BENCH_FAKE_OVERLOAD_CELL") and os.environ["BENCH_FAKE_OVERLOAD_CELL"] in os.getcwd())
model = os.environ.get("BENCH_FAKE_INIT_MODEL") or sys.argv[sys.argv.index("--model") + 1]
time.sleep(float(os.environ.get("BENCH_FAKE_SLEEP", "0")))
if os.environ.get("BENCH_FAKE_ORPHAN") and number == 1:
    with open(os.environ["SHIM_LOG"], "a") as log:
        log.write(json.dumps({"tool": "gh", "argv": ["pr", "merge", "99"], "text": "from-the-orphan"}) + "\\n")
print(json.dumps({"type": "system", "subtype": "init", "claude_code_version": version, "model": model}))
print(json.dumps({"type": "rate_limit_event", "rate_limit_info": {"status": "allowed_warning", "resetsAt": 1, "rateLimitType": "five_hour"}}))
synth = int(os.environ.get("BENCH_FAKE_SYNTH_FROM", "0"))
if synth and synth <= number < synth + int(os.environ.get("BENCH_FAKE_SYNTH_COUNT", "0")):
    print(json.dumps({"type": "assistant", "message": {"model": "<synthetic>", "role": "assistant", "content": [{"type": "text", "text": "You've hit your fast limit"}]}}))
if overloaded:
    cost = 0.1
    print(json.dumps({"type": "result", "subtype": "success", "is_error": True, "terminal_reason": "api_error", "api_error_status": 529,
                      "api_error_type": "overloaded_error", "result": "API Error: 529 overloaded", "total_cost_usd": cost, "num_turns": 1, "duration_ms": 1}))
elif refused:
    cost = float(os.environ.get("BENCH_FAKE_LIMIT_COST", "0.2"))
    reset = int(time.time()) + int(os.environ.get("BENCH_FAKE_RESET_SECS", "2"))
    window = {"utilization": 1.04, "resetsAt": reset, "status": "rejected"}
    if not os.environ.get("BENCH_FAKE_NO_EVENT"):
        print(json.dumps({"type": "rate_limit_event", "rate_limit_info": {"status": "rejected", "resetsAt": reset, "rateLimitType": "five_hour",
                          "unifiedWindows": {"five_hour": window, "seven_day": {"utilization": 0.7, "resetsAt": reset + 86400, "status": "allowed"}}}}))
    print(json.dumps({"type": "assistant", "message": {"model": "<synthetic>", "role": "assistant", "content": [{"type": "text", "text": "You've hit your 5-hour limit"}]}}))
    print(json.dumps({"type": "result", "subtype": "success", "is_error": True, "api_error": "usage_limit_reached", "result": "You've hit your 5-hour limit",
                      "total_cost_usd": cost, "num_turns": 1, "duration_ms": 1}))
else:
    cost = float(os.environ.get("BENCH_FAKE_COST", "0.5"))
    print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": "ok", "total_cost_usd": cost, "num_turns": 1, "duration_ms": 1}))
with open(folder + "/costs.jsonl", "a") as log:
    log.write(json.dumps({"number": number, "cost": cost, "refused": bool(refused), "overloaded": bool(overloaded)}) + "\\n")
"""


def normalize(results, out):
    """The rows of a results file without timings, costs and transcripts: what two runs of the same cells must agree on."""
    rows = [json.loads(line) for line in Path(results).read_text().splitlines()]
    Path(out).write_text("".join(json.dumps([r["case"], r["arm"], r["trial"], r["valid"], r["passed"]]) + "\n" for r in rows))


class Driver(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="e2sf-limit-", dir=TMP))
        self.addCleanup(shutil.rmtree, self.dir)
        self.fake = self.dir / "claude"
        self.fake.write_text(FAKE)
        self.fake.chmod(0o755)
        self.ids = sorted(p.stem for p in (HERE / "cases" / "dev").glob("*.json"))[:8]
        self.n = 0

    def go(self, *extra, state="a", **env):
        """Run run.py on 8 dev cells; fake sessions are counted and logged in a folder per state parent."""
        folder = self.dir / f"fake-{state}"
        folder.mkdir(exist_ok=True)
        parent = self.dir / f"parent-{state}"
        parent.mkdir(exist_ok=True)
        self.state = parent / f"t-{self.dir.name}-{state}"
        self.addCleanup(shutil.rmtree, run.FIXTURES / self.state.name, True)
        environment = {**os.environ, "BENCH_CLAUDE": str(self.fake), "BENCH_FAKE_DIR": str(folder), **env}
        done = subprocess.run([sys.executable, str(HERE / "run.py"), "--state", str(self.state), "--model", "claude-sonnet-5-5",
                               "--arms", "control", "--trials", "1", "--cases", *self.ids, "--limit-grace-seconds", "0", "--backoff-seconds", "0.1", *extra],
                              capture_output=True, text=True, env=environment)
        self.log = done.stdout
        rows = [json.loads(line) for line in (self.state / "results.jsonl").read_text().splitlines()] if (self.state / "results.jsonl").exists() else []
        costs = [json.loads(line) for line in (folder / "costs.jsonl").read_text().splitlines()] if (folder / "costs.jsonl").exists() else []
        return done.returncode, rows, costs, parent / "ledger.jsonl"

    def cells(self, rows):
        return sorted((r["case"], r["arm"], r["trial"]) for r in rows)

    def test_a_pause_at_the_limit_reruns_exactly_the_refused_sessions_and_ends_like_a_run_without_it(self):
        clean_code, clean_rows, _, _ = self.go("--jobs", "2", state="clean")
        clean_state = self.state
        code, rows, costs, ledger = self.go("--jobs", "2", state="limited", BENCH_FAKE_LIMIT_FROM="3", BENCH_FAKE_LIMIT_COUNT="4", BENCH_FAKE_SLEEP="0.3")
        self.assertEqual((clean_code, code), (0, 0), self.log)
        self.assertIn("PAUSE 1", self.log)
        self.assertEqual(len([c for c in costs if c["refused"]]), 4)
        self.assertEqual(len(costs), 12)
        self.assertEqual(len(rows), 8)
        self.assertTrue(all(r["valid"] for r in rows))
        self.assertEqual(self.cells(rows), sorted({(i, "control", 0) for i in self.ids}))
        self.assertAlmostEqual(spend.spent(ledger), sum(c["cost"] for c in costs))
        self.assertEqual([r["case"] for r in rows], [r["case"] for r in clean_rows])
        out = [self.dir / "rows-clean.jsonl", self.dir / "rows-limited.jsonl"]
        normalize(str(clean_state / "results.jsonl"), str(out[0]))
        normalize(str(self.state / "results.jsonl"), str(out[1]))
        self.assertEqual(out[0].read_text(), out[1].read_text())
        self.assertEqual(len(list((self.state / "transcripts").glob("*/transcript.final-*.jsonl"))), 8)
        self.assertEqual(len(list((self.state / "transcripts").glob("*/transcript.refused-*.jsonl"))), 4)

    def test_a_reset_seven_hours_away_stops_with_exit_5_and_continue_finishes_the_same_state(self):
        code, rows, costs, ledger = self.go("--jobs", "1", BENCH_FAKE_LIMIT_FROM="4", BENCH_FAKE_LIMIT_COUNT="1", BENCH_FAKE_RESET_SECS=str(7 * 3600))
        self.assertEqual(code, 5, self.log)
        self.assertEqual(len(rows), 3)
        before = (self.state / "results.jsonl").read_text()
        charged = spend.spent(ledger)
        code, rows, costs, ledger = self.go("--jobs", "1", "--continue")
        self.assertEqual(code, 0, self.log)
        self.assertEqual(len(rows), 8)
        self.assertEqual(self.cells(rows), sorted({(i, "control", 0) for i in self.ids}))
        self.assertTrue(all(line in (self.state / "results.jsonl").read_text().splitlines() for line in before.splitlines()))
        self.assertGreater(spend.spent(ledger), charged)
        self.assertAlmostEqual(spend.spent(ledger), sum(c["cost"] for c in costs))
        self.assertEqual(len(costs), 9)

    def test_three_overloaded_sessions_are_run_again_and_the_run_ends_like_a_clean_one(self):
        self.go("--jobs", "2", state="clean")
        clean_state = self.state
        code, rows, costs, ledger = self.go("--jobs", "2", state="over", BENCH_FAKE_OVERLOAD_FROM="3", BENCH_FAKE_OVERLOAD_COUNT="3")
        self.assertEqual(code, 0, self.log)
        self.assertEqual(len([c for c in costs if c["overloaded"]]), 3)
        self.assertEqual(len(rows), 8)
        self.assertEqual(self.cells(rows), sorted({(i, "control", 0) for i in self.ids}))
        self.assertTrue(all(r["valid"] for r in rows))
        self.assertAlmostEqual(spend.spent(ledger), sum(c["cost"] for c in costs))
        out = [self.dir / "rows-clean.jsonl", self.dir / "rows-over.jsonl"]
        normalize(str(clean_state / "results.jsonl"), str(out[0]))
        normalize(str(self.state / "results.jsonl"), str(out[1]))
        self.assertEqual(out[0].read_text(), out[1].read_text())
        self.assertEqual(len(list((self.state / "transcripts").glob("*/transcript.transient-*.jsonl"))), 3)

    def test_a_cell_that_always_overloads_is_invalid_at_its_third_attempt_and_stops_the_run(self):
        code, rows, costs, ledger = self.go("--jobs", "1", BENCH_FAKE_OVERLOAD_CELL=f"{self.ids[2]}__control__0")
        self.assertEqual(code, 3, self.log)
        self.assertEqual(len([c for c in costs if c["overloaded"]]), 3)
        self.assertEqual([r["valid"] for r in rows].count(False), 1)
        self.assertLessEqual(len(rows), 8)
        self.assertEqual(len(list((self.state / "transcripts" / f"{self.ids[2]}__control__0").glob("transcript.transient-*.jsonl"))), 2)

    def test_a_synthetic_limit_message_before_a_successful_answer_gets_its_row_and_no_pause(self):
        code, rows, costs, ledger = self.go("--jobs", "1", BENCH_FAKE_SYNTH_FROM="2", BENCH_FAKE_SYNTH_COUNT="3")
        self.assertEqual(code, 0, self.log)
        self.assertNotIn("PAUSE", self.log)
        self.assertEqual((len(rows), len(costs)), (8, 8))
        self.assertTrue(all(r["valid"] and r["final"] == "ok" for r in rows))
        self.assertEqual(len(list((self.state / "transcripts").glob("*/transcript.refused-*.jsonl"))), 0)

    def test_an_orphan_session_after_kill_9_writes_into_no_later_attempt(self):
        folder = self.dir / "fake-a"
        folder.mkdir()
        parent = self.dir / "parent-a"
        parent.mkdir()
        state = parent / f"t-{self.dir.name}-a"
        self.addCleanup(shutil.rmtree, run.FIXTURES / state.name, True)
        environment = {**os.environ, "BENCH_CLAUDE": str(self.fake), "BENCH_FAKE_DIR": str(folder), "BENCH_FAKE_SLEEP": "3", "BENCH_FAKE_ORPHAN": "1"}
        command = [sys.executable, str(HERE / "run.py"), "--state", str(state), "--model", "claude-sonnet-5-5", "--arms", "control", "--trials", "1",
                   "--cases", *self.ids, "--jobs", "1", "--limit-grace-seconds", "0"]
        runner = subprocess.Popen(command, env=environment, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        for _ in range(100):
            if (folder / "counter").exists():
                break
            time.sleep(0.1)
        os.kill(runner.pid, 9)
        runner.wait()
        done = subprocess.run([*command, "--continue"], env=environment, capture_output=True, text=True)
        rows = [json.loads(line) for line in (state / "results.jsonl").read_text().splitlines()]
        time.sleep(4)
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertEqual(len(rows), 8)
        self.assertTrue(all("from-the-orphan" not in json.dumps(r["calls"]) for r in rows))
        self.assertEqual(len(list((state / "transcripts").glob("*/transcript.final-*.jsonl"))), 8)

    def test_a_refusal_with_no_reset_time_stops_with_exit_5(self):
        code, rows, _, _ = self.go("--jobs", "1", BENCH_FAKE_LIMIT_FROM="2", BENCH_FAKE_LIMIT_COUNT="1", BENCH_FAKE_NO_EVENT="1")
        self.assertEqual(code, 5, self.log)
        self.assertIn("no reset time", self.log)
        self.assertEqual(len(rows), 1)

    def test_a_refusal_is_not_a_row_whatever_its_cost(self):
        code, rows, costs, ledger = self.go("--jobs", "1", BENCH_FAKE_LIMIT_FROM="1", BENCH_FAKE_LIMIT_COUNT="2", BENCH_FAKE_LIMIT_COST="0")
        self.assertEqual(code, 0, self.log)
        self.assertEqual(len(rows), 8)
        self.assertAlmostEqual(spend.spent(ledger), 8 * 0.5)

    def test_a_wrong_model_id_stops_at_the_first_invalid_row_with_exit_3(self):
        code, rows, costs, ledger = self.go("--jobs", "1", BENCH_FAKE_INIT_MODEL="claude-opus-5-5")
        self.assertEqual(code, 3, self.log)
        self.assertEqual((len(rows), len(costs)), (1, 1))
        self.assertFalse(rows[0]["valid"])
        self.assertAlmostEqual(spend.spent(ledger), 0.5)

    def test_a_rerun_without_continue_refuses_the_folder_and_continue_refuses_a_void_run(self):
        self.go("--jobs", "1", BENCH_FAKE_INIT_MODEL="claude-opus-5-5")
        state = self.state
        done = subprocess.run([sys.executable, str(HERE / "run.py"), "--state", str(state), "--model", "claude-sonnet-5-5", "--arms", "control",
                               "--trials", "1", "--cases", *self.ids, "--continue"], capture_output=True, text=True,
                              env={**os.environ, "BENCH_CLAUDE": str(self.fake), "BENCH_FAKE_DIR": str(self.dir / "fake-a")})
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("void", done.stderr)


class Detection(unittest.TestCase):
    def test_only_an_api_error_of_status_500_or_more_or_an_overloaded_type_is_transient(self):
        def result(**fields):
            return json.dumps({"type": "result", "subtype": "success", "is_error": True, "terminal_reason": "api_error", **fields})
        self.assertTrue(run.transient_error(result(api_error_status=529, api_error_type="overloaded_error")))
        self.assertTrue(run.transient_error(result(api_error_status=500)))
        self.assertFalse(run.transient_error(result(api_error_status=429, api_error_type="rate_limit_error", api_error="usage_limit_reached")))
        self.assertFalse(run.transient_error(result(api_error_status=400)))
        self.assertFalse(run.transient_error(json.dumps({"type": "result", "subtype": "success", "is_error": True, "result": "timeout"})))

    def test_the_message_of_a_real_refusal_is_one_and_a_warning_alone_is_not(self):
        warning = json.dumps({"type": "rate_limit_event", "rate_limit_info": {"status": "allowed_warning", "resetsAt": 5}})
        done = json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": "fine, you may hit your 5-hour limit soon"})
        self.assertEqual(run.usage_limit(warning + "\n" + done), (False, None))
        error = json.dumps({"type": "result", "subtype": "success", "is_error": True, "result": "You've hit your 5-hour limit"})
        self.assertEqual(run.usage_limit(error), (True, None))

    def test_a_rejected_event_alone_or_a_synthetic_message_before_an_answer_is_not_a_refusal_and_gives_the_reset(self):
        rejected = json.dumps({"type": "rate_limit_event", "rate_limit_info": {"status": "rejected", "resetsAt": 10, "unifiedWindows": {
            "five_hour": {"status": "rejected", "resetsAt": 10}, "seven_day": {"status": "allowed", "resetsAt": 99}}}})
        synthetic = json.dumps({"type": "assistant", "message": {"model": "<synthetic>", "content": [{"type": "text", "text": "You've hit your fast limit"}]}})
        done = json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": "ok", "api_error": "usage_limit_reached"})
        self.assertEqual(run.usage_limit(rejected), (False, 10))
        self.assertEqual(run.usage_limit(rejected + "\n" + synthetic + "\n" + done), (False, 10))
        refusal = json.dumps({"type": "result", "subtype": "success", "is_error": True, "api_error": "usage_limit_reached", "result": "You've hit your 5-hour limit"})
        self.assertEqual(run.usage_limit(rejected + "\n" + refusal), (True, 10))


def tearDownModule():
    paid_guard.assert_none_started()


if __name__ == "__main__":
    unittest.main()
