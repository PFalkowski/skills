#!/usr/bin/env python3
"""The tests fail closed: a test that starts a paid `claude` session raises AssertionError instead. python3 test_paid_guard.py"""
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

BILLED = "a test tried to start a paid session"
TMP = paid_guard.TMP
TMP.mkdir(parents=True, exist_ok=True)


class Guard(unittest.TestCase):
    def setUp(self):
        self.seen = list(paid_guard.ATTEMPTS)
        self.addCleanup(lambda: paid_guard.ATTEMPTS.__setitem__(slice(None), self.seen))

    def refused(self, command, **kwargs):
        with self.assertRaises(AssertionError) as stop:
            subprocess.run(command, capture_output=True, text=True, **kwargs)
        self.assertIn(BILLED, str(stop.exception))

    def test_launching_the_pinned_claude_binary_directly_raises_instead_of_starting_it(self):
        self.refused([run.CLAUDE, "--version"])

    def test_the_real_pinned_build_and_any_claude_on_the_path_are_refused_too(self):
        self.refused([str(run.STATE_HOME / "bin" / f"claude-{run.PIN}"), "--version"])
        if shutil.which("claude"):
            self.refused(["claude", "--version"])

    def test_the_subject_command_of_a_session_is_refused(self):
        case = json.loads(next((HERE / "cases" / "dev").glob("*.json")).read_text(encoding="utf-8"))
        self.refused(run.subject_command("claude-sonnet-5-5", HERE, HERE, case, "low"))

    def test_popen_and_a_command_string_are_refused_too(self):
        with self.assertRaises(AssertionError):
            subprocess.Popen([run.CLAUDE, "-p", "hello"])
        with self.assertRaises(AssertionError):
            subprocess.Popen(args=[run.CLAUDE, "-p", "hello"])
        with self.assertRaises(AssertionError):
            subprocess.run(f"{run.CLAUDE} -p hello", shell=True)

    def test_the_default_binary_is_the_tripwire_and_a_child_that_reaches_it_fails_closed(self):
        self.assertEqual(os.environ["BENCH_CLAUDE"], str(paid_guard.TRIPWIRE))
        self.assertEqual(run.CLAUDE, str(paid_guard.TRIPWIRE))
        child = paid_guard.GuardedPopen.__mro__[1]([sys.executable, str(paid_guard.TRIPWIRE), "-p", "hello"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        _, stderr = child.communicate()
        self.assertNotEqual(child.returncode, 0)
        self.assertIn(BILLED, stderr)

    def test_a_stand_in_inside_the_test_folder_still_runs_and_so_does_an_ordinary_program(self):
        folder = Path(tempfile.mkdtemp(prefix="e2sf-guard-", dir=TMP))
        self.addCleanup(shutil.rmtree, folder)
        fake = folder / "claude"
        fake.write_text("#!/bin/sh\necho stand-in\n")
        fake.chmod(0o755)
        self.assertEqual(subprocess.run([str(fake)], capture_output=True, text=True).stdout.strip(), "stand-in")
        self.assertEqual(subprocess.run(["/bin/sh", "-c", "echo ok"], capture_output=True, text=True).stdout.strip(), "ok")
        self.assertEqual(paid_guard.ATTEMPTS, self.seen)

    def test_a_bare_claude_on_the_path_reaches_the_tripwire_not_a_real_binary(self):
        self.assertEqual(Path(os.path.realpath(shutil.which("claude"))), paid_guard.TRIPWIRE.resolve())

    def test_a_claude_program_anywhere_in_argv_or_inside_a_shell_string_is_refused(self):
        self.refused(["env", "claude", "-p", "hello"])
        self.refused(["env", "FOO=1", run.CLAUDE, "--version"])
        self.refused(["nohup", "timeout", "5", run.CLAUDE, "-p", "hello"])
        self.refused(["sh", "-c", "cd /tmp && claude -p hello"])
        self.refused(["bash", "-lc", "echo ready; claude -p hello | cat"])
        self.refused(["env", "sh", "-c", f"cd /tmp && {run.CLAUDE} --version"])
        self.refused("cd /tmp && claude -p hello", shell=True)
        self.refused(f"echo ready; {run.CLAUDE} -p hello", shell=True)
        self.refused(["sh", "-c", f"cd /tmp && {paid_guard.TRIPWIRE} -p hello"])

    def test_the_word_claude_in_prose_or_in_a_stand_in_path_is_not_refused(self):
        folder = Path(tempfile.mkdtemp(prefix="e2sf-guard-", dir=TMP))
        self.addCleanup(shutil.rmtree, folder)
        fake = folder / "claude"
        fake.write_text("#!/bin/sh\necho stand-in\n")
        fake.chmod(0o755)
        self.assertEqual(subprocess.run(["env", str(fake)], capture_output=True, text=True).stdout.strip(), "stand-in")
        self.assertEqual(subprocess.run(["sh", "-c", f"cd {folder} && {fake}"], capture_output=True, text=True).stdout.strip(), "stand-in")
        self.assertEqual(subprocess.run(["echo", "the manager said claude is busy"], capture_output=True, text=True).stdout.strip(), "the manager said claude is busy")
        self.assertEqual(subprocess.run(["sh", "-c", "echo ask claude later"], capture_output=True, text=True).stdout.strip(), "ask claude later")
        self.assertEqual(paid_guard.ATTEMPTS, self.seen)

    def test_a_refused_attempt_is_remembered_so_that_a_swallowed_one_still_fails_the_module(self):
        self.refused([run.CLAUDE, "--version"])
        with self.assertRaises(AssertionError):
            paid_guard.assert_none_started()

    def test_a_driver_that_reaches_the_launch_is_stopped_before_any_session(self):
        with self.assertRaises(AssertionError) as stop:
            run.claude_version()
        self.assertIn(BILLED, str(stop.exception))
        self.assertEqual(paid_guard.ATTEMPTS[len(self.seen):], [run.CLAUDE])


def tearDownModule():
    del paid_guard.ATTEMPTS[:]


if __name__ == "__main__":
    unittest.main()
