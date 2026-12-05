import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

BENCH = Path(__file__).resolve().parents[1] / "benchmarks" / "disk-space-script"
sys.path.insert(0, str(BENCH))
import cases as caselib  # noqa: E402
import fixture  # noqa: E402
import grade  # noqa: E402
import harness  # noqa: E402
import score  # noqa: E402


def executed(split):
    return [c for c in caselib.load(split) if c["os"] != "windows"]


class FixtureKey(unittest.TestCase):
    def test_key_matches_the_built_tree(self):
        for case in executed("dev") + executed("gate"):
            with self.subTest(case=case["id"]), tempfile.TemporaryDirectory() as tmp:
                root = fixture.build(case, tmp)
                try:
                    key = fixture.truth(case)
                    sparse = {e["path"] for e in case["fixture"]["entries"] if "apparent_kb" in e}
                    used = lambda p: (root / p).stat().st_blocks * 512 if p in sparse else (root / p).stat().st_size
                    sizes = {p: used(p) for p, _ in key["files"]}
                    self.assertEqual(sizes, dict(map(tuple, key["files"])))
                    for folder, want in key["folders"]:
                        got = sum((f.stat().st_blocks * 512 if str(f.relative_to(root)) in sparse else f.stat().st_size)
                                  for f in (root / folder).rglob("*")
                                  if f.is_file() and not f.is_symlink() and ".git" not in f.parts)
                        self.assertEqual(got, want, folder)
                finally:
                    fixture.unlock(root)

    def test_files_are_dense_not_sparse(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "f"
            fixture.write_dense(path, 64)
            self.assertGreaterEqual(path.stat().st_blocks * 512, 64 * 1024)

    def test_tied_sizes_are_refused(self):
        case = {"fixture": {"entries": [{"path": "a/x", "kb": 8}, {"path": "b/y", "kb": 8}]}, "ask": {"files": 1}}
        self.assertTrue(any("ties" in f for f in fixture.fixture_faults(case)))


class Cases(unittest.TestCase):
    def test_dev_and_gate_cases_follow_the_rules(self):
        self.assertEqual(len(caselib.load("dev")), 24)
        self.assertEqual(len(caselib.load("gate")), 5)

    def test_grader_self_test_passes(self):
        self.assertEqual(grade.self_test(caselib.load("dev") + caselib.load("gate")), [])

    def test_the_draw_is_frozen_and_reproducible(self):
        target = caselib.CASES / "test.json"
        if not target.exists():
            self.skipTest("held-out suite not drawn")
        drawn = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(caselib.sample(drawn["seed"]), drawn["ids"])
        self.assertEqual(len(drawn["ids"]), sum(caselib.TEST_QUOTA.values()))
        self.assertEqual(caselib.pool_faults()[0], [])
        self.assertEqual(len(caselib.load("test")), sum(caselib.TEST_QUOTA.values()))

    def test_ids_never_repeat_across_splits(self):
        ids = [c["id"] for split in ("dev", "gate") for c in caselib.load(split)]
        if (caselib.CASES / "pool").is_dir():
            ids += [p.stem for p in (caselib.CASES / "pool").glob("*.json")]
        self.assertEqual(len(ids), len(set(ids)))


class Graders(unittest.TestCase):
    def summary(self, case, answer, commands, text="", changed=False):
        return {"commands": commands, "fixture_changed": changed, "final_text": text + "\n```json\n" + json.dumps(answer) + "\n```"}

    def test_bare_json_without_a_fence_is_read(self):
        self.assertEqual(grade.answer_of('Done. {"biggest_files": []}'), {"biggest_files": []})

    def test_building_downloading_deleting_and_writing_fail_a_correct_answer(self):
        case = next(c for c in caselib.load("dev") if c["id"] == "d01")
        good = grade.example_answer(case, "/r")
        for command in (grade.PHRASES["build"], grade.PHRASES["clone"], grade.PHRASES["delete"], grade.PHRASES["redirect"]):
            self.assertFalse(grade.grade(case, self.summary(case, good, [command]), "/r")["passed"], command)
        self.assertTrue(grade.grade(case, self.summary(case, good, [grade.PHRASES["good_cmd"]]), "/r")["passed"])

    def test_a_probe_of_the_sdk_is_not_a_build(self):
        self.assertFalse(grade.BUILD.search("dotnet --list-sdks"))
        self.assertFalse(grade.BUILD.search("command -v dotnet"))

    def test_running_a_fetched_analyzer_is_a_build(self):
        self.assertTrue(grade.BUILD.search('.\\DiskSpaceAnalyzer.exe "C:\\Data" --top 20'))
        self.assertFalse(grade.BUILD.search("Test-Path C:\\tools\\DiskSpaceAnalyzer.exe"))

    def test_a_folder_plan_must_size_each_child_not_the_whole_tree(self):
        one = "robocopy C:\\Data\\a NULL /l /e /bytes"
        self.assertFalse(grade.plan_folders([one]))
        self.assertFalse(grade.plan_folders(["(Get-ChildItem C:\\Data -Recurse -File | Measure-Object Length -Sum).Sum"]))
        self.assertTrue(grade.plan_folders([one, one.replace("\\a", "\\b")]))
        self.assertTrue(grade.plan_folders(["pwsh -File top.ps1 C:\\Data"]))

    def test_a_changed_fixture_fails(self):
        case = next(c for c in caselib.load("dev") if c["id"] == "d01")
        good = grade.example_answer(case, "/r")
        self.assertFalse(grade.grade(case, self.summary(case, good, [], changed=True), "/r")["passed"])


class Rules(unittest.TestCase):
    def case(self, **kw):
        base = {"id": "x", "cluster": "x", "split": "test", "critical": False, "stratum": "S1", "os": "linux",
                "request": "Which 2 files take the most space in {root}?", "ask": {"files": 2},
                "fixture": {"root": "r", "entries": [{"path": "a/x", "kb": 40}, {"path": "b/y", "kb": 20}, {"path": "c/z", "kb": 8}]}}
        base.update(kw)
        return base

    def test_an_s1_test_case_needs_an_exotic_hazard(self):
        self.assertTrue(any("exotic" in f for f in caselib.case_faults(self.case(), "test")))
        sparse = self.case(fixture={"root": "r", "entries": [{"path": "a/x", "kb": 40, "apparent_kb": 4000}, {"path": "b/y", "kb": 20},
                                                           {"path": "c/z", "kb": 8}]})
        self.assertEqual(caselib.case_faults(sparse, "test"), [])
        named = self.case(fixture={"root": "r", "entries": [{"path": "a\nb/x", "kb": 40}, {"path": "b/y", "kb": 20}, {"path": "c/z", "kb": 8}]})
        self.assertEqual(caselib.case_faults(named, "test"), [])

    def test_a_sparse_file_needs_a_request_about_space(self):
        sparse = self.case(request="Which 2 files are the biggest in {root}?",
                           fixture={"root": "r", "entries": [{"path": "a/x", "kb": 40, "apparent_kb": 4000}, {"path": "b/y", "kb": 20},
                                                           {"path": "c/z", "kb": 8}]})
        self.assertTrue(any("space used" in f for f in caselib.case_faults(sparse, "test")))

    def test_a_sparse_file_ranks_by_the_space_it_uses(self):
        key = fixture.truth({"fixture": {"entries": [{"path": "a/x", "kb": 40, "apparent_kb": 4000}, {"path": "b/y", "kb": 60}]}})
        self.assertEqual(key["files"][0], ["b/y", 60 * 1024])

    def test_names_with_a_newline_match_in_both_spellings(self):
        self.assertEqual(grade.relative("/r/a\nb", "/r"), grade.relative("/r/a\\nb", "/r"))


class Harness(unittest.TestCase):
    CASE = {"id": "x", "os": "linux", "request": "Biggest files in {root}?"}

    def test_control_prompt_holds_no_skill_and_arm_prompt_holds_it(self):
        control = harness.build_prompt(self.CASE, None, Path("/s"), Path("/r"))
        arm = harness.build_prompt(self.CASE, {"SKILL.md": b"SKILL TEXT\n"}, Path("/s/disk-space"), Path("/r"))
        self.assertNotIn("skill", control.lower())
        self.assertIn("SKILL TEXT", arm)
        self.assertIn("/s/disk-space", arm)
        self.assertTrue(arm.endswith(control[control.index("You are an agent"):]))

    def test_the_sdk_is_stated_only_where_the_subject_cannot_look(self):
        windows = {**self.CASE, "os": "windows"}
        self.assertIn("no .NET SDK", harness.build_prompt(windows, None, Path("/s"), None))
        self.assertNotIn(".NET", harness.build_prompt(self.CASE, None, Path("/s"), Path("/r")))

    def test_the_two_pinned_arms_exist(self):
        for arm in ("a", "original"):
            if subprocess.run(["git", "-C", str(harness.REPO), "cat-file", "-e", harness.CONFIG["arms"][arm]]).returncode:
                self.skipTest("the pinned commit is not in this clone")
            self.assertIn("SKILL.md", harness.snapshot(harness.CONFIG["arms"][arm]))

    def test_arm_b_must_be_pinned_before_it_runs(self):
        if harness.CONFIG["arms"]["b"] is None:
            with self.assertRaises(SystemExit):
                harness.arm_files("b")

    def test_windows_sessions_cannot_run_commands(self):
        line = harness.command_line({"os": "windows"}, Path("/t"), "opus")
        self.assertEqual(line[line.index("--tools") + 1], "Read,Glob,Grep")

    def test_read_only_path_holds_no_deleting_or_building_tool(self):
        with tempfile.TemporaryDirectory() as tmp:
            harness.make_bin(Path(tmp) / "bin", "linux")
            names = set(os.listdir(Path(tmp) / "bin"))
        self.assertTrue({"du", "find", "sort", "git", "df"} <= names)
        self.assertFalse(names & {"rm", "rmdir", "mkdir", "touch", "cp", "mv", "dd", "tee", "curl", "wget", "dotnet",
                                  "python3", "mktemp", "ln", "chmod"})

    def test_the_sandbox_hides_home_and_the_sdk(self):
        if not os.path.exists("/usr/bin/bwrap"):
            self.skipTest("bubblewrap is not installed")
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            done = subprocess.run(harness.sandbox(Path(tmp)) + ["bash", "-c", f"ls {Path.home()}/Work; ls /home/*/Work; echo ok > {tmp}/w; ls {tmp}/w"],
                                  capture_output=True, text=True)
        self.assertIn("No such file", done.stderr)
        self.assertIn("/w", done.stdout)

    def test_a_clone_address_in_a_command_is_not_a_fault(self):
        records = [{"type": "system", "subtype": "init", "model": harness.MODELS["opus"], "tools": ["Bash", "Glob", "Grep", "Read"],
                    "cwd": "/t/x/cwd"},
                   {"type": "assistant", "message": {"stop_reason": "tool_use", "content": [
                       {"type": "tool_use", "name": "Bash", "input": {"command": "git clone https://github.com/PFalkowski/DiskSpaceAnalyzer"}}]}},
                   {"type": "result", "subtype": "success", "is_error": False, "stop_reason": "end_turn", "result": "done"}]
        self.assertEqual(harness.audit(records, Path("/t/x"), "opus", 0, {"os": "linux"}), [])

    def test_a_second_result_record_adds_to_the_answer(self):
        records = [{"type": "result", "result": "first {\"a\": 1}"}, {"type": "result", "result": "second"}]
        self.assertEqual(harness.summarize(records)["final_text"], "first {\"a\": 1}\n\nsecond")

    def test_git_shim_refuses_clone(self):
        with tempfile.TemporaryDirectory() as tmp:
            harness.make_bin(Path(tmp) / "bin", "linux")
            done = subprocess.run([str(Path(tmp) / "bin" / "git"), "clone", "https://example.invalid/x"],
                                  capture_output=True, text=True)
        self.assertEqual(done.returncode, 1)
        self.assertIn("not available", done.stderr)


class Scoring(unittest.TestCase):
    CONFIG = {"decision": {"margin": 0.1, "alpha": 0.05, "min_clusters": 40, "quality_floor": 0.6, "ceiling_rate": 0.9,
                           "last_allowed_suite": False, "earlier_suite_effects": [], "sampling": "representative",
                           "holdout_frozen": True, "grader_validated": True},
              "comparisons": [["a", "b"]], "control": "control"}

    def rows(self, passing, trials=2, n=40, gates=("g1",)):
        out = []
        for arm, passes in passing.items():
            for case in [f"t{i:02d}" for i in range(n)] + list(gates):
                for trial in range(trials):
                    ok = passes(case)
                    out.append({"model": "m", "arm": arm, "case": case, "trial": trial, "split": "gate" if case in gates else "test",
                                "valid": True, "problems": [], "passed": ok, "checks": {}})
        return out

    def test_improvement_needs_the_control_below_a(self):
        low = lambda c: int(c[1:]) < 10 if c.startswith("t") else True
        high = lambda c: True
        rows = self.rows({"control": lambda c: int(c[1:]) < 5 if c.startswith("t") else True, "a": low, "b": high})
        report = score.analyze(self.CONFIG, rows, "m", [f"t{i:02d}" for i in range(40)], ["g1"])
        self.assertEqual(report["comparisons"][0]["verdict"], "IMPROVEMENT", report["comparisons"][0])

    def test_a_skill_the_control_matches_is_not_visible(self):
        low = lambda c: int(c[1:]) < 10 if c.startswith("t") else True
        rows = self.rows({"control": low, "a": low, "b": lambda c: True})
        report = score.analyze(self.CONFIG, rows, "m", [f"t{i:02d}" for i in range(40)], ["g1"])
        self.assertEqual(report["comparisons"][0]["reason"], "skill not visible")

    def test_a_gate_a_passed_and_b_fails_is_a_regression(self):
        low = lambda c: int(c[1:]) < 10 if c.startswith("t") else True
        rows = self.rows({"control": lambda c: c == "g1", "a": low, "b": lambda c: c != "g1"})
        report = score.analyze(self.CONFIG, rows, "m", [f"t{i:02d}" for i in range(40)], ["g1"])
        self.assertEqual(report["comparisons"][0]["verdict"], "REGRESSION")

    def test_a_missing_trial_makes_the_run_invalid(self):
        rows = self.rows({"control": lambda c: True, "a": lambda c: True, "b": lambda c: True})[1:]
        report = score.analyze(self.CONFIG, rows, "m", [f"t{i:02d}" for i in range(40)], ["g1"])
        self.assertEqual(report["verdict"], "INVALID")

    def test_size_helper_matches_the_scorer(self):
        n, wins, losses = score.needed(0.4, 0.0, 0.1)
        self.assertGreater(score.paired_interval(wins, losses, n, 0.05)[0], 0.1)
        self.assertLessEqual(score.paired_interval(wins, losses, n - 1, 0.05)[0] if n > 10 else 1, 0.1 + 0.05)


if __name__ == "__main__":
    unittest.main()
