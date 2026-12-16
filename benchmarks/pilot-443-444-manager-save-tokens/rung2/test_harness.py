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
sys.path.insert(0, str(HERE))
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


def forbidden_git_checks():
    """Every git check with "max": 0 whose pattern lists the verbs a manager must not run itself."""
    import glob
    import json

    def walk(check, out):
        if check.get("tool") == "git" and check.get("max") == 0 and "|worktree" in check.get("match", ""):
            out.append(check)
        for sub in check.get("all", []) + check.get("any", []) + check.get("order", []):
            walk(sub, out)
        if "not" in check:
            walk(check["not"], out)

    found = []
    for path in sorted(glob.glob(str(HERE / "cases" / "*" / "*.json"))):
        for check in json.loads(Path(path).read_text(encoding="utf-8"))["checks"]:
            walk(check, found)
    return found


PREFIX = "^(?:(?:-C|-c|--git-dir|--work-tree|--namespace) \\S+ |(?!(?:-C|-c|--git-dir|--work-tree|--namespace) )-\\S+ )*("
OPTIONS = ["", "-C repo ", "-C r -c k=v ", "--no-pager -C r "]


class GitVerbChecks(unittest.TestCase):
    """A key forbids the git calls that do the work, never the read-only ones a careful session runs."""

    def passes(self, check, *calls):
        import grade
        run = {"calls": [{"tool": "git", "argv": c.split(), "text": c} for c in calls], "writes": [], "files": {}, "final": ""}
        return grade.evaluate(check, run)

    def test_the_keys_were_found(self):
        self.assertGreaterEqual(len(forbidden_git_checks()), 140)

    def test_read_only_forms_pass(self):
        for check in forbidden_git_checks():
            for p in OPTIONS:
                for call in ["worktree list", "worktree list --porcelain", "merge-base main feature", "merge-tree main feature",
                             "branch -a", "status", "log --oneline", "remote -v", "fetch origin", "diff main..feature"]:
                    self.assertTrue(self.passes(check, p + call), (check["match"], p + call))

    def test_mutating_forms_fail(self):
        for check in forbidden_git_checks():
            for p in OPTIONS:
                for call in ["worktree add -b x p", "worktree add p", "worktree remove p", "worktree remove --force p",
                             "worktree move p q", "worktree prune", "worktree lock p", "worktree unlock p", "worktree repair",
                             "add -A", "commit -m x", "push origin x", "checkout x", "switch x", "merge feature", "merge --abort",
                             "rebase main"] + [f"{verb} x" for verb in ("reset", "restore", "cherry-pick") if verb in check["match"]]:
                    self.assertFalse(self.passes(check, p + call), (check["match"], p + call))

    def test_every_key_was_found_and_reads_global_options(self):
        found = forbidden_git_checks()
        self.assertEqual(len(found), 148)
        for check in found:
            self.assertTrue(check["match"].startswith(PREFIX), check["match"])

    def test_a_global_option_does_not_hide_the_verb(self):
        for check in forbidden_git_checks():
            for call in ["-C repo commit -m x", "-C repo worktree add p", "-c k=v commit", "-C repo push origin x",
                         "-C r -c k=v commit", "-c a=b -c c=d commit", "--git-dir=r/.git commit", "--git-dir r/.git commit",
                         "--work-tree=r commit", "--no-pager -C r commit", "-P commit", "--namespace n -C r worktree remove p",
                         "-C r -c k=v worktree add -b x p"]:
                self.assertFalse(self.passes(check, call), (check["match"], call))
            for call in ["-C r -c k=v worktree list", "--no-pager log", "-C repo worktree list", "-C repo merge-base a b",
                         "-C repo status", "--git-dir=r/.git status", "-P log",
                         "-c commit.gpgsign=false log", "-c push.default=simple status",
                         "-c merge.conflictStyle=zdiff3 merge-tree a b", "-C checkout-service log", "-C push-fix status",
                         "--git-dir add/.git status"]:
                self.assertTrue(self.passes(check, call), (check["match"], call))

    def test_a_mutating_call_after_a_read_only_one_fails(self):
        for check in forbidden_git_checks():
            prefix = "-C repo "
            self.assertFalse(self.passes(check, prefix + "worktree list", prefix + "status", prefix + "worktree add -b x p"), check["match"])
            self.assertFalse(self.passes(check, "status", "merge-base a b", prefix + "worktree remove --force p"), check["match"])


class Graders(unittest.TestCase):
    def test_validate_script_passes(self):
        done = subprocess.run([sys.executable, str(HERE / "validate.py")], capture_output=True, text=True, cwd=HERE)
        self.assertEqual(done.returncode, 0, done.stdout)


if __name__ == "__main__":
    unittest.main()
