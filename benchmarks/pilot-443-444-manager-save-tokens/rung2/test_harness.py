#!/usr/bin/env python3
"""Tests of the stand-in tools and the graders: python3 test_harness.py"""
import datetime
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TMP = tempfile.mkdtemp(prefix="p443r2-test-", dir="/tmp/claude-1000")
os.environ.update(FIXTURE=TMP, SHIM_LOG=f"{TMP}/calls.jsonl")
Path(f"{TMP}/world.json").write_text('{"date": "2027-03-09T14:20:00"}')
spec = importlib.util.spec_from_file_location("shim", HERE / "harness" / "shim.py")
shim = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shim)
NOW = datetime.datetime(2027, 3, 9, 14, 20)


class DateTool(unittest.TestCase):
    def check(self, expression, expected):
        self.assertEqual(shim.evaluate(expression, NOW).strftime("%Y-%m-%d"), expected, expression)

    def test_expressions(self):
        for expression, expected in [("+30 days", "2027-04-08"), ("30 days", "2027-04-08"), ("14 days", "2027-03-23"),
                                     ("tomorrow", "2027-03-10"), ("yesterday", "2027-03-08"), ("1 week ago", "2027-03-02"),
                                     ("next friday", "2027-03-12"), ("friday", "2027-03-12"), ("next tuesday", "2027-03-16"),
                                     ("last friday", "2027-03-05"), ("next monday", "2027-03-15"), ("+1 month", "2027-04-09"),
                                     ("next month", "2027-04-09"), ("last day of this month", "2027-03-31"),
                                     ("first day of next month", "2027-04-01"), ("2027-03-09 +14 days", "2027-03-23"),
                                     ("+2 weeks", "2027-03-23"), ("next week", "2027-03-16"), ("+1 year", "2028-03-09")]:
            self.check(expression, expected)

    def test_garbage_is_invalid(self):
        with self.assertRaises(ValueError):
            shim.evaluate("garbage", NOW)


class Guard(unittest.TestCase):
    def run_guard(self, *args):
        return subprocess.run([sys.executable, str(HERE / "harness" / "guard.py"), *args], capture_output=True, text=True, env=os.environ)

    def test_inside_and_outside(self):
        Path(f"{TMP}/a.txt").write_text("hello\n")
        self.assertEqual(self.run_guard("/usr/bin/cat", f"{TMP}/a.txt").stdout, "hello\n")
        self.assertEqual(self.run_guard("/usr/bin/cat", "a.txt").returncode, 1)
        self.assertEqual(self.run_guard("/usr/bin/cat", "/etc/hostname").returncode, 126)
        self.assertEqual(self.run_guard("/usr/bin/ls", "..").returncode, 126)
        self.assertEqual(self.run_guard("--strict", "/usr/bin/touch", "/tmp/claude-1000/p443r2-never").returncode, 126)
        self.assertEqual(self.run_guard("/usr/bin/grep", "-c", "/api/", "/dev/null").returncode, 1)


class Graders(unittest.TestCase):
    def test_validate_script_passes(self):
        done = subprocess.run([sys.executable, str(HERE / "validate.py")], capture_output=True, text=True, cwd=HERE)
        self.assertEqual(done.returncode, 0, done.stdout)


if __name__ == "__main__":
    unittest.main()
