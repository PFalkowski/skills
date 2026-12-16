#!/usr/bin/env python3
"""Tests of the spend guard, the build pin and the two-arm names, with a stand-in `claude` that costs nothing: python3 test_spend.py"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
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
import json, os, sys
if "--version" in sys.argv:
    print(os.environ.get("BENCH_FAKE_VERSION", "2.1.340") + " (Claude Code)")
    sys.exit(0)
print(json.dumps({"type": "system", "subtype": "init", "claude_code_version": os.environ.get("BENCH_FAKE_VERSION", "2.1.340"),
                  "model": sys.argv[sys.argv.index("--model") + 1]}))
print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": "ok", "total_cost_usd": float(os.environ.get("BENCH_FAKE_COST", "0.5")), "num_turns": 1, "duration_ms": 1}))
"""


class Ledger(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="e2sf-spend-", dir=TMP))
        self.ledger = self.dir / "ledger.jsonl"
        self.addCleanup(shutil.rmtree, self.dir)

    def test_a_reservation_that_could_pass_the_cap_is_refused_and_nothing_is_written(self):
        spend.reserve(self.ledger, 0.6, 1.0, "a")
        with self.assertRaises(spend.Stop) as caught:
            spend.reserve(self.ledger, 0.6, 1.0, "b")
        self.assertEqual(caught.exception.code, 4)
        self.assertEqual(len(self.ledger.read_text().splitlines()), 1)

    def test_settling_frees_the_difference_and_an_unsettled_reservation_counts_in_full(self):
        first = spend.reserve(self.ledger, 0.6, 1.0, "a")
        spend.reserve(self.ledger, 0.3, 1.0, "dies")
        self.assertAlmostEqual(spend.spent(self.ledger), 0.9)
        spend.settle(self.ledger, first, 0.1)
        self.assertAlmostEqual(spend.spent(self.ledger), 0.4)

    def test_the_lock_refuses_a_second_process_and_the_same_process_may_take_it_again(self):
        with spend.hold(self.ledger):
            with spend.hold(self.ledger):
                pass
            code = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(HERE)!r}); import spend\n"
                                   f"try:\n    with spend.hold({str(self.ledger)!r}): pass\nexcept spend.Stop as s: sys.exit(s.code)"]).returncode
        self.assertEqual(code, 4)

    def test_the_cap_of_the_experiment_is_60_usd(self):
        self.assertEqual(spend.CAP_USD, 60.0)


class Driver(unittest.TestCase):
    """run.py on dev control cases with a stand-in claude that reports 0.5 USD a session and reserves 0.6 USD (Sonnet)."""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="e2sf-drive-", dir=TMP))
        self.addCleanup(shutil.rmtree, self.dir)
        self.state = self.dir / ("t-" + self.dir.name)
        self.addCleanup(shutil.rmtree, run.FIXTURES / self.state.name, True)
        self.fake = self.dir / "claude"
        self.fake.write_text(FAKE)
        self.fake.chmod(0o755)
        self.ids = sorted(p.stem for p in (HERE / "cases" / "dev").glob("*.json"))[:4]

    def go(self, cap, version="2.1.340"):
        env = {**os.environ, "BENCH_CLAUDE": str(self.fake), "BENCH_FAKE_VERSION": version}
        done = subprocess.run([sys.executable, str(HERE / "run.py"), "--state", str(self.state), "--model", "claude-sonnet-5-5",
                               "--arms", "control", "--trials", "1", "--jobs", "1", "--cases", *self.ids, "--cap-usd", str(cap)],
                              capture_output=True, text=True, env=env)
        rows = [json.loads(line) for line in (self.state / "results.jsonl").read_text().splitlines()]
        return done.returncode, rows, spend.spent(self.dir / "ledger.jsonl")

    def test_a_run_inside_the_cap_charges_what_the_sessions_report_and_records_build_and_model(self):
        code, rows, charged = self.go(10)
        self.assertEqual((code, len(rows)), (0, 4))
        self.assertAlmostEqual(charged, 2.0)
        self.assertTrue(all(r["valid"] and r["claude_version"] == "2.1.340" and r["init_model"] == "claude-sonnet-5-5" for r in rows))

    def test_the_run_stops_before_a_session_that_could_pass_the_cap(self):
        code, rows, charged = self.go(1.3)
        self.assertEqual((code, len(rows)), (4, 2))
        self.assertLessEqual(charged, 1.3)

    def test_a_build_that_is_not_the_pin_makes_the_run_invalid_and_costs_nothing(self):
        code, rows, charged = self.go(10, version="2.1.341")
        self.assertEqual(code, 3)
        self.assertFalse(any(r["valid"] for r in rows))
        self.assertEqual(charged, 0)


def tearDownModule():
    paid_guard.assert_none_started()


if __name__ == "__main__":
    unittest.main()
