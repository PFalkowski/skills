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


class ArmTexts(unittest.TestCase):
    """Arm "0000" is arm A and "1111" is arm B, byte for byte; each single edit changes only its own file."""

    def setUp(self):
        import json
        import edits
        self.edits, self.arms = edits, json.loads((HERE / "arms.json").read_text(encoding="utf-8"))

    def show(self, commit, path):
        return subprocess.run(["git", "-C", str(HERE), "show", f"{commit}:{path}"], check=True, capture_output=True, text=True).stdout

    def test_all_off_is_arm_a_and_all_on_is_arm_b(self):
        a, b = self.arms["a"]["commit"], self.arms["b"]["commit"]
        off = self.edits.build("0000", lambda f: self.show(a, f))
        on = self.edits.build("1111", lambda f: self.show(a, f))
        for f in self.edits.FILES:
            self.assertEqual(off[f], self.show(a, f), f)
            self.assertEqual(on[f], self.show(b, f), f)

    def test_each_edit_changes_only_its_file(self):
        a = self.arms["a"]["commit"]
        off = self.edits.build("0000", lambda f: self.show(a, f))
        for bit, files in [("1000", ["manager/PRINCIPAL.md"]), ("0100", ["manager/SKILL.md"]),
                           ("0010", ["manager/SKILL.md"]), ("0001", ["save-tokens/SKILL.md"])]:
            built = self.edits.build(bit, lambda f: self.show(a, f))
            self.assertEqual([f for f in self.edits.FILES if built[f] != off[f]], files, bit)

    def test_the_two_manager_edits_are_separate(self):
        a = self.arms["a"]["commit"]
        date_only = self.edits.build("0010", lambda f: self.show(a, f))["manager/SKILL.md"]
        sweep_only = self.edits.build("0100", lambda f: self.show(a, f))["manager/SKILL.md"]
        self.assertIn("Take every date from `date`", date_only)
        self.assertNotIn("manager-sweep", date_only)
        self.assertIn("manager-sweep", sweep_only)
        self.assertNotIn("Take every date from `date`", sweep_only)


class Graders(unittest.TestCase):
    def test_validate_script_passes(self):
        done = subprocess.run([sys.executable, str(HERE / "validate.py")], capture_output=True, text=True, cwd=HERE)
        self.assertEqual(done.returncode, 0, done.stdout)


if __name__ == "__main__":
    unittest.main()
