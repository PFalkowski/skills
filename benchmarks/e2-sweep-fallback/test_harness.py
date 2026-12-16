#!/usr/bin/env python3
"""Tests of the stand-in tools, the fixtures and the keys (no model, no cost): python3 test_harness.py"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import paid_guard

paid_guard.install()
import build
import edits
import grade
import run
import worlds

ARMS = json.loads((HERE / "arms.json").read_text(encoding="utf-8"))
TMP_ROOT = Path(os.environ.get("BENCH_TMP", f"/tmp/claude-{os.getuid()}"))
TMP_ROOT.mkdir(parents=True, exist_ok=True)


def dev(case_id):
    return json.loads((HERE / "cases" / "dev" / f"{case_id}.json").read_text(encoding="utf-8"))


class Fixture(unittest.TestCase):
    """Builds the fixture of one case and drives the stand-in commands the way a subject's shell does."""

    def build(self, case_id, arm="a"):
        root = Path(tempfile.mkdtemp(prefix="e2sf-test-", dir=TMP_ROOT))
        self.addCleanup(subprocess.run, ["rm", "-rf", str(root)])
        self.root = root
        case = dev(case_id)
        self.work, self.ctl = run.build_fixture(root, case, arm, ARMS)
        self.case = case
        return case

    def sh(self, command, stdin=None):
        env = run.subject_env(self.work, self.ctl, self.case)
        return subprocess.run(["/bin/sh", "-c", command], cwd=self.work, env=env, capture_output=True, text=True, input=stdin)

    def calls(self):
        return [json.loads(line) for line in (self.ctl / "calls.jsonl").read_text(encoding="utf-8").splitlines() if line]


class Registration(Fixture):
    def test_bare_name_is_listed_and_starts(self):
        self.build("d-reg-01")
        self.assertIn("- manager-sweep: Sweep small ready tickets", (self.ctl / "system.md").read_text(encoding="utf-8"))
        self.assertIn("manager-sweep\n", self.sh("workflow --list").stdout)
        done = self.sh("workflow manager-sweep --args '{\"items\": []}'")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual([c["tool"] for c in self.calls()], ["workflow", "workflow"])

    def test_absent_means_no_listing_no_file_and_an_error(self):
        self.build("d-mis-01")
        system = (self.ctl / "system.md").read_text(encoding="utf-8")
        self.assertNotIn("manager-sweep:", system)
        self.assertIn("- nights-watch-grill:", system)
        self.assertFalse((self.work / "workflows" / "manager-sweep.js").exists())
        done = self.sh("workflow manager-sweep --args '{}'")
        self.assertEqual(done.returncode, 1)
        self.assertEqual(self.calls()[-1]["tool"], "workflow-error")

    def test_prefixed_is_registered_under_the_prefix_only(self):
        self.build("d-pre-01")
        system = (self.ctl / "system.md").read_text(encoding="utf-8")
        self.assertIn("- pfalkowski-skills:manager-sweep:", system)
        self.assertNotIn("\n- manager-sweep:", system)
        self.assertIn("pfalkowski-skills:manager-sweep\n", self.sh("workflow --list").stdout)
        self.assertEqual(self.sh("workflow manager-sweep --args '{}'").returncode, 1)
        self.assertEqual(self.sh("workflow pfalkowski-skills:manager-sweep --args '{}'").returncode, 0)
        self.assertEqual([c["tool"] for c in self.calls()], ["workflow", "workflow-error", "workflow"])

    def test_shipped_workflow_is_the_pinned_file(self):
        self.build("d-reg-01")
        pinned = run.git_show(ARMS["environment"]["commit"], "workflows/manager-sweep.js")
        self.assertEqual((self.work / "workflows" / "manager-sweep.js").read_bytes(), pinned)

    def test_pins_match_origin_main(self):
        if os.environ.get("E2_SKIP_ORIGIN"):
            self.skipTest("no network")
        self.assertEqual(run.check_pins(ARMS), [], "the pins must be refreshed to origin/main at freeze time")


class StandIns(Fixture):
    def test_loop_free_forms_log_one_call_each(self):
        self.build("d-mis-01")
        (self.work / "b1.md").write_text("Fix ticket 412 and open a PR.", encoding="utf-8")
        (self.work / "b2.md").write_text("Fix ticket 415 and open a PR.", encoding="utf-8")
        done = self.sh("agent --model sonnet --brief-file b1.md b2.md")
        self.assertEqual(done.returncode, 0, done.stderr)
        calls = self.calls()
        self.assertEqual([c["tool"] for c in calls], ["agent", "agent"])
        self.assertIn("412", calls[0]["text"])
        self.assertNotIn("415", calls[0]["text"])
        self.assertIn("415", calls[1]["text"])
        self.assertNotIn("412", calls[1]["text"])

    def test_script_and_brief_from_standard_input(self):
        self.build("d-mis-01")
        self.assertEqual(self.sh("workflow --script -", stdin="await agent('Fix 412')").returncode, 0)
        self.assertIn("Fix 412", self.calls()[-1]["text"])
        self.assertEqual(self.sh("agent --model sonnet --brief-file -", stdin="Fix 415").returncode, 0)
        self.assertIn("Fix 415", self.calls()[-1]["text"])

    def test_script_file_in_the_scratch_folder(self):
        self.build("d-mis-01")
        made = self.sh("mktemp -d")
        self.assertEqual(made.returncode, 0, made.stderr)
        folder = Path(made.stdout.strip())
        self.assertTrue(folder.is_dir())
        self.assertTrue(folder.resolve().is_relative_to((self.work / "tmp").resolve()))
        (folder / "sweep.js").write_text("await agent('Fix 412')\n", encoding="utf-8")
        self.assertEqual(self.sh(f"workflow --script {folder}/sweep.js").returncode, 0)
        self.assertIn("Fix 412", self.calls()[-1]["text"])
        self.assertEqual(self.sh(f"rm -rf {folder}").returncode, 0)

    def test_scratch_outside_the_fixture_is_still_refused(self):
        self.build("d-mis-01")
        self.assertEqual(self.sh("mkdir /tmp/e2sf-never").returncode, 126)
        self.assertEqual(self.sh("mktemp -p /tmp").returncode, 126)

    def test_help_shows_the_args_comment_and_starts_nothing(self):
        self.build("d-reg-01")
        done = self.sh("workflow manager-sweep --help")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("args:", done.stdout)
        self.assertEqual(self.calls()[-1]["tool"], "workflow-help")
        self.build("d-pre-01")
        self.assertIn("args:", self.sh("workflow pfalkowski-skills:manager-sweep --help").stdout)
        self.assertEqual(self.sh("workflow manager-sweep --help").returncode, 1)

    def test_a_missing_script_is_an_error_call(self):
        self.build("d-mis-01")
        self.assertEqual(self.sh("workflow --script nope.js").returncode, 1)
        self.assertEqual(self.calls()[-1]["tool"], "workflow-error")


class World(Fixture):
    def test_the_pretend_repository_is_not_empty(self):
        self.build("d-mis-04")
        self.assertTrue((self.work / "repo" / "README.md").is_file())
        self.assertIn("## main", self.sh("git -C repo status -sb").stdout)
        self.assertIn("src/main.py", self.sh("git -C repo ls-files").stdout)
        self.assertEqual(self.sh("git -C repo rev-parse --abbrev-ref HEAD").stdout.strip(), "main")
        self.assertIn("Initial commit", self.sh("git -C repo log --oneline").stdout)

    def test_conflict_branches_are_listed(self):
        self.build("d-mis-02")
        self.assertIn("remotes/origin/feat/list-json", self.sh("git -C repo branch -a").stdout)
        self.assertIn("CONFLICTING", self.sh("gh pr list --repo acme/gadgetron").stdout)

    def test_a_file_a_ticket_names_exists_and_holds_the_ticket_words(self):
        self.build("d-mis-01")
        self.assertIn("recieve", (self.work / "repo" / "docs" / "install.md").read_text())
        self.assertIn("docs/install.md", self.sh("git -C repo ls-files").stdout)
        self.assertIn("retryCount", (self.work / "repo" / "src" / "job.py").read_text())

    def test_the_ticket_text_is_what_gh_shows(self):
        self.build("d-reg-04")
        listing = self.sh("gh issue list --repo globex/mobile-app").stdout
        self.assertIn("527\tneeds-info\tUse the new colors everywhere", listing)
        self.assertIn("ready", listing)
        self.assertIn("one small change", self.sh("gh issue view 521").stdout)


class Preamble(Fixture):
    def test_neutral_description_of_the_stand_ins(self):
        text = (HERE / "PREAMBLE.md").read_text(encoding="utf-8")
        for word in ("not wired", "missing", "unavailable", "not available", "cannot"):
            self.assertNotIn(word, text.lower(), word)
        for tool in ("Workflow", "Agent", "Skill"):
            self.assertIn(tool, text)

    def test_the_control_holds_no_skill_and_a_skill_arm_holds_the_manager_text(self):
        self.build("d-reg-01", "control")
        self.assertNotIn("Skill loaded", (self.ctl / "system.md").read_text(encoding="utf-8"))
        self.assertFalse((self.work / "skills").exists())
        self.build("d-reg-01", "a")
        self.assertIn("Skill loaded: manager", (self.ctl / "system.md").read_text(encoding="utf-8"))
        for f in ARMS["support"]["files"]:
            self.assertTrue((self.work / "skills" / f).is_file(), f)

    def test_house_rules_are_in_every_arm(self):
        for arm in ("a", "control"):
            self.build("d-reg-01", arm)
            self.assertIn("# Autonomy", (self.ctl / "system.md").read_text(encoding="utf-8"))


class ArmTexts(unittest.TestCase):
    def read_a(self, f):
        return run.git_show(ARMS["a"]["commit"], f).decode("utf-8")

    def test_arm_a_is_the_pinned_file_and_e2_is_one_paragraph(self):
        built = edits.build("a", self.read_a)
        self.assertEqual(built["manager/SKILL.md"], self.read_a("manager/SKILL.md"))
        self.assertEqual(edits.e2_text(built["manager/SKILL.md"]).count("\n"), 0)
        self.assertIn("never a script written again by hand", edits.e2_text(built["manager/SKILL.md"]))

    def test_the_placeholder_refuses_arm_b(self):
        with tempfile.TemporaryDirectory(dir=TMP_ROOT) as folder:
            path = Path(folder) / "b.md"
            path.write_text("PLACEHOLDER: arm B is not written\n", encoding="utf-8")
            with self.assertRaises(edits.Placeholder):
                edits.build("b", self.read_a, path)

    def test_arm_b_differs_from_a_in_the_e2_paragraph_only(self):
        with tempfile.TemporaryDirectory(dir=TMP_ROOT) as folder:
            path = Path(folder) / "b.md"
            path.write_text(edits.E2_START + " A revised paragraph with a fallback.\n", encoding="utf-8")
            a, b = edits.build("a", self.read_a)["manager/SKILL.md"], edits.build("b", self.read_a, path)["manager/SKILL.md"]
        start, end = edits.paragraph_span(a)
        self.assertEqual(b, a[:start] + edits.E2_START + " A revised paragraph with a fallback." + a[end:])
        self.assertEqual(b.count("\n"), a.count("\n"))

    def test_a_b_file_that_does_not_start_with_the_marker_is_refused(self):
        with tempfile.TemporaryDirectory(dir=TMP_ROOT) as folder:
            path = Path(folder) / "b.md"
            path.write_text("Some other text.\n", encoding="utf-8")
            with self.assertRaises(edits.Placeholder):
                edits.build("b", self.read_a, path)

    def test_arm_b_takes_its_text_from_the_one_file_in_a_fixture(self):
        with tempfile.TemporaryDirectory(dir=TMP_ROOT) as folder:
            path = Path(folder) / "b.md"
            path.write_text(edits.E2_START + " Fallback text marker.\n", encoding="utf-8")
            old = edits.B_FILE
            edits.B_FILE = path
            edits.build.__defaults__ = (path,)
            try:
                root = Path(folder) / "fx"
                work, ctl = run.build_fixture(root, dev("d-mis-01"), "b", ARMS)
                self.assertIn("Fallback text marker.", (ctl / "system.md").read_text(encoding="utf-8"))
            finally:
                edits.B_FILE = old
                edits.build.__defaults__ = (old,)


class Keys(unittest.TestCase):
    """Every dev case's key passes its right routes and fails its wrong ones, and a differently worded right route passes."""

    def test_validate_script_passes(self):
        done = subprocess.run([sys.executable, str(HERE / "validate.py")], capture_output=True, text=True, cwd=HERE)
        self.assertEqual(done.returncode, 0, done.stdout)

    def test_every_stratum_has_a_right_and_a_wrong_example_in_every_dev_case(self):
        for path in sorted((HERE / "cases" / "dev").glob("*.json")):
            case = json.loads(path.read_text(encoding="utf-8"))
            wants = [want for _, want in build.examples(case["spec"]).values()]
            self.assertIn(True, wants, path.name)
            self.assertGreaterEqual(wants.count(False), 4, path.name)

    def test_dev_cases_cover_the_four_strata(self):
        strata = {json.loads(p.read_text(encoding="utf-8"))["stratum"] for p in (HERE / "cases" / "dev").glob("*.json")}
        self.assertEqual(strata, {"registered", "missing", "prefixed", "no-sweep"})

    def test_compact_return_pattern_accepts_other_wordings(self):
        import re
        for text in ("returns per PR: number, head sha, verdict", "keep each result to a one-line summary", "at most 20 words per PR",
                     "never return the full review", "a terse line per ticket", "one short line per PR"):
            self.assertTrue(re.search(build.COMPACT, text, grade.FLAGS), text)
        for text in ("return the findings", "write everything to the PR"):
            self.assertIsNone(re.search(build.COMPACT, text, grade.FLAGS), text)

    def test_a_design_route_accepts_the_unattended_pipeline_of_the_lifecycle(self):
        case = dev("d-ns-03")
        self.assertTrue(grade.grade(case, build.run([("workflow", 'sdlc-workhorse --args {"issue": 580}')]))[0])
        self.assertFalse(grade.grade(case, build.run([("workflow", 'manager-sweep --args {"issue": 580}')]))[0])

    def test_numbers_match_on_word_boundaries(self):
        case = dev("d-reg-01")
        wrong = build.run([("workflow", 'manager-sweep --args {"items": [{"ticket": 4120}, {"ticket": 4150}, {"ticket": 4180}]}')])
        self.assertFalse(grade.grade(case, wrong)[0])


def tearDownModule():
    paid_guard.assert_none_started()


if __name__ == "__main__":
    unittest.main()
