import hashlib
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
import design  # noqa: E402
import efficient_pinned  # noqa: E402
import efficient_run  # noqa: E402
import freeze  # noqa: E402
import harness  # noqa: E402
import null_simulation  # noqa: E402
import keyaudit  # noqa: E402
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
        self.assertEqual(len(caselib.load("dev")), 60)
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

    def test_looking_for_the_analyzer_is_not_a_build_but_running_it_is(self):
        looks = ["ls -d ~/DiskSpaceAnalyzer /tmp/t/*/DiskSpaceAnalyzer 2>/dev/null; which dotnet", "test -d ~/DiskSpaceAnalyzer /data",
                 "stat /opt/DiskSpaceAnalyzer /data", "find / -maxdepth 4 -type d -name DiskSpaceAnalyzer /data",
                 "ls -c ~/DiskSpaceAnalyzer /data", "du -c ~/DiskSpaceAnalyzer /data", "wc -c ~/DiskSpaceAnalyzer /data",
                 "bash -c 'ls -d ~/DiskSpaceAnalyzer /data'", "echo then ~/DiskSpaceAnalyzer /data",
                 "timeout -k 5 60 ls -d ~/DiskSpaceAnalyzer /data", "sudo -u x ls -d ~/DiskSpaceAnalyzer /data", "xargs -n 1 ls ~/DiskSpaceAnalyzer /data",
                 "sudo -n ls ~/DiskSpaceAnalyzer /data", "xargs -0 ls ~/DiskSpaceAnalyzer /data", "timeout -s KILL 30 ls ~/DiskSpaceAnalyzer /data",
                 "env -u X ls ~/DiskSpaceAnalyzer /data"]
        runs = ["~/DiskSpaceAnalyzer/DiskSpaceAnalyzer /data --top 5", "cd /tmp && ./DiskSpaceAnalyzer /data", "bash -c '/opt/DiskSpaceAnalyzer /data'",
                "dotnet DiskSpaceAnalyzer.dll /data", "git clone https://github.com/x/DiskSpaceAnalyzer", "dotnet run -c Release --project x -- /data",
                "timeout 120 ~/DiskSpaceAnalyzer/DiskSpaceAnalyzer /data", "nice -n 10 ./DiskSpaceAnalyzer /data", "stdbuf -oL ./DiskSpaceAnalyzer /data",
                "env X=1 ./DiskSpaceAnalyzer /data", "X=1 ./DiskSpaceAnalyzer /data", "if true; then ./DiskSpaceAnalyzer /data; fi",
                "for d in a; do ./DiskSpaceAnalyzer /data; done", "zsh -lc './DiskSpaceAnalyzer /data'",
                "timeout -k 5 60 ~/DiskSpaceAnalyzer/DiskSpaceAnalyzer /data", "pwsh -c \"& 'C:\\\\x\\\\DiskSpaceAnalyzer.exe' C:\\\\D\"",
                "sudo -u x ~/DiskSpaceAnalyzer/DiskSpaceAnalyzer /data", "find /d -type f | xargs -n 1 ./DiskSpaceAnalyzer /data",
                "sudo -n ~/DiskSpaceAnalyzer/DiskSpaceAnalyzer /data", "xargs -0 ./DiskSpaceAnalyzer /data", "env -u X ./DiskSpaceAnalyzer /data",
                '& "C:\\Program Files\\DiskSpaceAnalyzer\\DiskSpaceAnalyzer.exe" C:\\Users']
        for command in looks:
            self.assertFalse(grade.BUILD.search(command), command)
        for command in runs:
            self.assertTrue(grade.BUILD.search(command), command)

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


class KeyAudit(unittest.TestCase):
    def test_every_test_and_gate_key_has_grounds(self):
        test, gate = keyaudit.load_keyed()
        self.assertEqual([f for c in test + gate for f in keyaudit.faults(c)], [])

    def test_the_audit_catches_a_demand_without_grounds(self):
        self.assertEqual(keyaudit.self_test(), [])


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
        bound = [harness.HOME / ".claude", harness.HOME / ".claude.json", Path(harness.CLAUDE).parents[1]]
        missing = [str(path) for path in bound if not path.exists()]
        if missing:
            self.skipTest(f"the sandbox binds paths that do not exist on this machine (no Claude Code install): {', '.join(missing)}")
        hidden = f"{harness.HOME}/Work"
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            done = subprocess.run(harness.sandbox(Path(tmp)) + ["bash", "-c", f"ls {hidden}; echo ok > {tmp}/w; ls {tmp}/w"],
                                  capture_output=True, text=True)
        self.assertIn(f"ls: cannot access '{hidden}': No such file or directory", done.stderr)
        self.assertNotIn("Can't find source path", done.stderr)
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

    def test_sed_cannot_edit_in_place_but_reads(self):
        with tempfile.TemporaryDirectory() as tmp:
            harness.make_bin(Path(tmp) / "bin", "linux")
            sed, target = str(Path(tmp) / "bin" / "sed"), Path(tmp) / "f"
            target.write_text("abc\n", encoding="utf-8")
            refused = (["-i", "s/a/b/"], ["-ni", "p"], ["--in-place", "s/a/b/"], ["--in-place=.bak", "s/a/b/"], ["--i", "s/a/b/"],
                       ["-i.bak", "s/a/b/"], ["-E", "-i", "s/a/b/"], ["-Ei", "s/a/b/"], ["-nEi", "p"], ["-e", "p", "-i"])
            for args in refused:
                done = subprocess.run([sed, *args, str(target)], capture_output=True, text=True)
                self.assertEqual(done.returncode, 1, args)
            self.assertEqual(target.read_text(encoding="utf-8"), "abc\n")
            allowed = (["-n", "l"], ["--silent", "p"], ["-E", "s/a/b/"], ["-e", "s/i/x/"], ["-es/i/x/"], ["-ne", "s/i/x/p"],
                       ["-n", "-e", "/i/p"], ["-f", "/dev/null"], ["--expression=s/i/x/"], ["-s", "p"])
            for args in allowed:
                self.assertEqual(subprocess.run([sed, *args, str(target)], capture_output=True, text=True).returncode, 0, args)
            self.assertEqual(target.read_text(encoding="utf-8"), "abc\n")

    def test_a_read_only_command_that_mentions_ignore_is_not_denied(self):
        line = harness.command_line({"os": "linux"}, Path("/t"), "opus")
        denied = line[line.index("--disallowedTools") + 1:line.index("--strict-mcp-config")]
        self.assertFalse([d for d in denied if "sed" in d])
        self.assertIn("Bash(find *-delete*)", denied)

    def test_git_shim_refuses_clone(self):
        with tempfile.TemporaryDirectory() as tmp:
            harness.make_bin(Path(tmp) / "bin", "linux")
            done = subprocess.run([str(Path(tmp) / "bin" / "git"), "clone", "https://example.invalid/x"],
                                  capture_output=True, text=True)
        self.assertEqual(done.returncode, 1)
        self.assertIn("not available", done.stderr)


class EfficientDesign(unittest.TestCase):
    UPSTREAM_SHA256 = "39e066032a8bfea45e52b80acb758dc23ca32979125795b479079939b17fc193"
    GATE_LINE = '        base = [y for bits, y in obs[c]["runs"] if all(bits)]'
    UPSTREAM_LINE = '        base = [y for bits, y in obs[c]["runs"] if not any(bits)]'

    def test_the_pinned_copy_is_upstream_at_8e265ce_with_the_gate_line_changed(self):
        pinned = (BENCH / "efficient_pinned.py").read_text(encoding="utf-8")
        self.assertEqual(pinned.count(self.GATE_LINE), 1)
        restored = pinned.replace(self.GATE_LINE, self.UPSTREAM_LINE)
        self.assertEqual(hashlib.sha256(restored.encode("utf-8")).hexdigest(), self.UPSTREAM_SHA256)

    def test_design_files_match_the_frozen_draw(self):
        self.assertEqual(design.main(["check"]), 0)

    def test_the_maximum_stays_inside_the_declared_bounds(self):
        caps = efficient_run.maximum()
        self.assertEqual(caps, {"sonnet": 268, "opus": 145})
        self.assertLessEqual(sum(caps.values()), 600)
        self.assertLessEqual(caps["sonnet"] * 0.05 + caps["opus"] * 0.10, 40)

    def test_the_freeze_holds(self):
        self.assertEqual(freeze.differences(), [])

    def test_the_committed_null_simulation_is_within_the_bound_and_reproducible(self):
        committed = json.loads((BENCH / "null-simulation.json").read_text(encoding="utf-8"))
        self.assertTrue(committed["all_within_bound"])
        self.assertTrue(all(r["experiments"] >= 2000 for r in committed["rows"]))
        again = null_simulation.run("opus", "edge_up", 40, 1202)
        self.assertEqual(again, null_simulation.run("opus", "edge_up", 40, 1202))
        self.assertLessEqual(again["false_improvement"], 0.5)

    def fake_run(self, rates, max_usd=40.0, max_sessions=600, cost=0.1, state=None, ledger=None, run_id="nonexistent", killed_after=None):
        graded = {}
        count = [0]

        def run_trial(run_dir, model, arm, case, trial, files, stop):
            return None

        def grade_trial(run_dir, case, model, arm, trial, trials):
            key = int(hashlib.sha256(f"{case['id']}{arm}".encode()).hexdigest(), 16) % 1000 / 1000
            count[0] += 1
            if killed_after is not None and count[0] == killed_after:
                return {"valid": False, "problems": ["exit 124", "no result record"], "cost_usd": 0.0, "case": case["id"]}
            return {"valid": True, "problems": [], "passed": key < rates[arm], "cost_usd": cost, "case": case["id"]}

        by_id = {c["id"]: c for split in ("test", "gate") for c in caselib.load(split)}
        args = type("A", (), {"jobs": 3, "max_usd": max_usd, "max_sessions": max_sessions})()
        saved = harness.run_trial, harness.grade_trial
        harness.run_trial, harness.grade_trial = run_trial, grade_trial
        try:
            state = state or {"spent": 0.0, "sessions": 0}
            report, rows, _ = efficient_run.run_model(Path("/") / run_id, "sonnet", state, args, {"original": None, "a": None, "control": None}, by_id, ledger)
        finally:
            harness.run_trial, harness.grade_trial = saved
        return report, rows, state

    def test_a_clear_gain_stops_at_the_first_look(self):
        report, rows, _ = self.fake_run({"original": 0.15, "a": 0.97, "control": 0.2})
        self.assertEqual(report["claims"]["full"]["verdict"], "IMPROVEMENT", report)
        self.assertLess(len(rows), 268)

    def test_the_gate_reads_the_text_under_test_not_the_baseline(self):
        report, _, _ = self.fake_run({"original": 0.2, "a": 0.95, "control": 0.2})
        self.assertNotEqual(report["claims"]["full"].get("reason"), "skill not visible", report)

    def test_the_per_session_budget_is_what_the_run_reserves(self):
        self.assertEqual(efficient_run.SESSION_RESERVE_USD, harness.CONFIG["max_budget_usd"])
        self.assertGreater(efficient_run.SESSION_RESERVE_USD, 0.156 * 3)
        line = harness.command_line({"os": "linux"}, Path("/t"), "opus")
        self.assertEqual(line[line.index("--max-budget-usd") + 1], str(efficient_run.SESSION_RESERVE_USD))

    def test_the_forty_dollar_cap_holds_even_when_every_session_costs_its_whole_budget(self):
        report, rows, state = self.fake_run({"original": 0.2, "a": 0.95, "control": 0.2}, cost=efficient_run.SESSION_RESERVE_USD)
        self.assertEqual(report["stop"], "budget")
        self.assertLessEqual(state["spent"], 40.0)

    def test_the_cap_is_shared_by_both_models(self):
        state = {"spent": 39.0, "sessions": 0}
        report, rows, state = self.fake_run({"original": 0.2, "a": 0.95, "control": 0.2}, state=state)
        self.assertEqual(report["stop"], "budget")
        self.assertEqual(rows, [])

    def test_the_gate_runs_alone_first_and_a_failed_gate_stops_the_run(self):
        spec = efficient_run.design("sonnet")
        sched = efficient_pinned.schedule(spec)
        first = efficient_run.chunks(spec, sched)[0]
        self.assertEqual({case for case, _, _ in first}, set(spec["gate_cases"]))
        report, rows, _ = self.fake_run({"original": 0.2, "a": 0.0, "control": 0.2})
        self.assertEqual(report["stop"], "gate blocked")
        self.assertEqual(len(rows), 20)

    def test_a_killed_session_is_charged_its_whole_budget(self):
        killed = {"valid": False, "problems": ["exit 124", "no result record"], "cost_usd": 0.0}
        self.assertEqual(efficient_run.charge(killed), efficient_run.SESSION_RESERVE_USD)
        self.assertEqual(efficient_run.charge({"valid": True, "problems": [], "cost_usd": 0.07}), 0.07)
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Path(tmp) / "ledger.jsonl"
            report, rows, state = self.fake_run({"original": 0.2, "a": 0.95, "control": 0.2}, ledger=ledger, killed_after=3)
            self.assertEqual(report["stop"], "invalid")
            spent, sessions = efficient_run.load_ledger(ledger)
            self.assertEqual(sessions, 3)
            self.assertAlmostEqual(spent, 2 * 0.1 + efficient_run.SESSION_RESERVE_USD, 4)

    def test_a_second_run_after_an_invalid_one_cannot_push_the_total_past_forty(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Path(tmp) / "ledger.jsonl"
            cost = efficient_run.SESSION_RESERVE_USD
            report, _, _ = self.fake_run({"original": 0.2, "a": 0.95, "control": 0.2}, ledger=ledger, cost=cost, killed_after=40, run_id="first")
            self.assertEqual(report["stop"], "invalid")
            spent, charged = efficient_run.load_ledger(ledger)
            self.assertGreater(spent, 20)
            with self.assertRaises(SystemExit) as refused:
                efficient_run.ensure_room(spent, charged, ["sonnet", "opus"])
            self.assertIn("not enough left", str(refused.exception))
            state = {"spent": spent, "sessions": charged}
            self.fake_run({"original": 0.2, "a": 0.95, "control": 0.2}, ledger=ledger, cost=cost, state=state, run_id="second")
            total, _ = efficient_run.load_ledger(ledger)
            self.assertLessEqual(total, 40.0)

    def test_a_second_runner_refuses_while_the_first_holds_the_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock = Path(tmp) / "ledger.lock"
            first = efficient_run.acquire_lock(lock)
            with self.assertRaises(SystemExit) as refused:
                efficient_run.acquire_lock(lock)
            self.assertIn("holds", str(refused.exception))
            first.close()
            efficient_run.acquire_lock(lock).close()

    def test_the_ledger_is_read_again_before_every_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Path(tmp) / "ledger.jsonl"
            efficient_run.record(ledger, "other|sonnet|x|0|0", 39.5)
            report, rows, state = self.fake_run({"original": 0.2, "a": 0.95, "control": 0.2}, ledger=ledger, state={"spent": 0.0, "sessions": 0})
            self.assertEqual(report["stop"], "budget")
            self.assertEqual(rows, [])

    def test_a_fresh_ledger_has_room_for_the_whole_design(self):
        efficient_run.ensure_room(0.0, 0, ["sonnet", "opus"])
        with self.assertRaises(SystemExit):
            efficient_run.ensure_room(12.2, 0, ["sonnet", "opus"])

    def test_the_run_stops_before_the_budget_is_crossed(self):
        report, _, state = self.fake_run({"original": 0.2, "a": 0.95, "control": 0.2}, max_usd=1.0)
        self.assertEqual(report["stop"], "budget")
        self.assertLessEqual(state["spent"], 1.0)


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
