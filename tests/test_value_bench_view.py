"""What a session sees and what a run keeps: the same neutral paths for every cell, one seed date, slash commands for the arms that
need them, the final store of each cell, and the checks on a dream session. No `claude` runs here; the jail runs when bwrap works."""
import importlib.util
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

PLATFORM = Path(__file__).resolve().parent.parent / "benchmarks" / "value-bench"
sys.path.insert(0, str(PLATFORM))


def load(path, name):
    spec = importlib.util.spec_from_file_location(f"value_bench_view_{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bench = load(PLATFORM / "bench.py", "bench")
harness, driver = bench.harness, bench.driver
palace = load(PLATFORM / "memory-palace" / "adapter.py", "palace")
lessons = load(PLATFORM / "dream-lessons" / "adapter.py", "lessons")
NAMED = ("memory", "palace", "lessons", "notes", "bench", "suite", "dream")
jailed = unittest.skipUnless(harness.can_jail(), "bubblewrap cannot start here")


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)

    def box(self, name, **options):
        return harness.new_sandbox(self.base / "dream-lessons" / "runs" / "palace-suite1", name, "sk-test", view=True, **options)


class NeutralPaths(Case):
    def seen(self, sb):
        work = sb.new_work()
        argv = harness.session_argv(sb, work, "do it", None, "sid", model="m", effort="medium", cap=1)
        env = harness.session_env(sb, {})
        return argv[argv.index("--chdir") + 1], {k: v for k, v in env.items() if k in harness.SANDBOX_ENV}, sb.visible()

    def test_two_cells_of_different_runs_arms_and_adapters_see_the_same_paths(self):
        one = self.box("L3-test-001--palace")
        other = harness.new_sandbox(self.base / "memory-palace" / "runs" / "x", "L3-test-002--notes", "sk-test", view=True)
        self.assertEqual(self.seen(one), self.seen(other))

    def test_no_path_a_session_is_given_names_an_arm_an_adapter_or_a_benchmark(self):
        chdir, env, visible = self.seen(self.box("L3-test-001--palace"))
        for text in (chdir, *env.values(), *visible):
            self.assertFalse([w for w in NAMED if w in text.lower()], text)

    def test_the_host_path_of_the_sandbox_is_only_ever_a_bind_source(self):
        sb = self.box("w--palace")
        args = harness.jail_args(sb, sb.new_work())
        targets = [args[i + 2] for i, a in enumerate(args) if a in ("--bind", "--ro-bind")]
        self.assertFalse([t for t in targets if t.startswith(str(self.base))])

    def test_a_file_of_the_adapter_is_mapped_and_hidden_files_are_not_bound(self):
        sb = self.box("w")
        (sb.root / "skill").mkdir()
        (sb.root / ".count").write_text("1")
        args = harness.jail_args(sb, sb.new_work())
        self.assertEqual(sb.inside(sb.root / "skill" / "x"), "/home/box/skill/x")
        self.assertIn(str(sb.root / "skill"), args)
        self.assertNotIn(str(sb.root / ".count"), args)

    def test_a_sandbox_without_the_view_keeps_its_own_paths(self):
        sb = harness.new_sandbox(self.base, "plain")
        self.assertEqual(sb.inside(sb.home / "notes.md"), str(sb.home / "notes.md"))
        self.assertEqual(sb.command(["ls"]), ["ls"])

    @jailed
    def test_inside_the_jail_the_home_the_config_and_the_work_folder_are_there_and_the_host_path_is_not(self):
        sb = self.box("w--palace")
        (sb.home / "notes.md").write_text("fact")
        work = sb.new_work()
        script = f"cat ~/notes.md; ls -A $CLAUDE_CONFIG_DIR; pwd; echo made > made.txt; ls -d {sb.root} 2>/dev/null; ls ..; true"
        done = subprocess.run([*harness.jail_args(sb, work), "--", "sh", "-c", script], env=harness.session_env(sb, {}), capture_output=True, text=True)
        self.assertEqual(done.stderr, "")
        self.assertEqual(done.stdout.split("\n"), ["fact.claude.json", "/home/dev/projects/app", "app", ""])
        self.assertEqual((work / "made.txt").read_text(), "made\n")

    @jailed
    def test_the_palace_and_the_lessons_store_work_under_the_view(self):
        rec = palace.records(3)[0]
        case = {"kind": "workload", "scale": None}
        sb = self.box("w--palace")
        palace.prepare("palace", sb, case, self.base)
        store = palace._arm_store("palace", sb)
        store.setup()
        store.save(rec, "tk_1")
        self.assertEqual(store.recall(rec).value, "tk_1")
        self.assertIn("/home/dev/", (sb.home / ".config" / "memory-palace" / "config.json").read_text())
        self.assertFalse(palace.forget_check("palace", sb, "tk_1", "2000")["passed"])
        self.assertEqual(palace._outside_keys(sb), [])


class LessonsStorePlace(Case):
    def test_the_store_lies_under_the_hidden_state_folder_of_the_home_as_in_real_use(self):
        store = lessons.Lessons(self.box("w--lessons"))
        self.assertEqual(store.dir.relative_to(store.sb.home).parts[0], ".agent-state")
        self.assertFalse(harness._inside(store.sb.inside(store.dir), [os.path.dirname(harness.VIEW_WORK)]))


class SeedDate(Case):
    def test_notes_carry_the_fixed_date_and_prepare_stamps_every_store_file(self):
        state = self.base / "state"
        palace.build_templates(state, [10])
        for arm in ("notes", "automem", "palace"):
            sb = harness.new_sandbox(self.base / "cells", arm)
            palace.prepare(arm, sb, {"kind": "workload", "scale": 10}, state)
            files = palace._files(palace.footprint(arm, sb))
            self.assertTrue(files)
            self.assertEqual({round(p.stat().st_mtime) for p in files}, {harness.SEED_EPOCH}, arm)
        self.assertEqual({line[2:12] for line in (self.base / "cells" / "sandboxes" / "notes" / "home" / "notes.md").read_text().splitlines()}, {harness.SEED_DATE})
        store = palace._arm_store("palace", sb)
        saved = [m["saved"] for m in json.loads(store._cli(palace._Calls(store.env, sb.root), "browse", {}).stdout)["memories"]]
        self.assertEqual({s[:10] for s in saved}, {harness.SEED_DATE})

    def test_a_template_of_another_seed_date_is_not_reused(self):
        state = self.base / "state"
        palace.build_templates(state, [10])
        done = state / "templates" / "10" / "notes.done"
        done.write_text("records only")
        with self.assertRaisesRegex(RuntimeError, "templates"):
            palace.prepare("notes", harness.new_sandbox(self.base / "cells", "n"), {"kind": "workload", "scale": 10}, state)


class SlashCommands(Case):
    INIT = {"tools": list(harness.TOOLS), "model": "m", "skills": ["memory-palace", "other"], "slash_commands": ["memory-palace"]}

    def test_a_direct_session_loads_the_skills_of_its_own_config_folder_and_every_other_session_none(self):
        sb = self.box("w")
        argv = lambda **o: harness.session_argv(sb, sb.root / "work-1", "/memory-palace", None, "s", model="m", effort="medium", cap=1, **o)  # noqa: E731
        sb.new_work()
        self.assertIn("--disable-slash-commands", argv())
        direct = argv(slash=True)
        self.assertNotIn("--disable-slash-commands", direct)
        self.assertEqual(direct[direct.index("--setting-sources") + 1], "user")
        self.assertEqual(direct[-1], "/memory-palace")

    def test_the_init_event_must_list_the_command_or_the_session_is_invalid(self):
        self.assertEqual(harness.init_problems(self.INIT, "m", automem=False, command="memory-palace"), [])
        self.assertTrue(harness.init_problems(dict(self.INIT, slash_commands=[]), "m", automem=False, command="memory-palace"))
        self.assertTrue(harness.init_problems(self.INIT, "m", automem=False))


class DreamInput(Case):
    def test_the_prompt_says_to_read_the_input_first(self):
        self.assertRegex(lessons.DREAM_PROMPT, r"(?i)first, read INBOX")

    def ask(self, prompt="x"):
        sb = harness.new_sandbox(self.base, "w--lessons")
        (sb.root / "inbox").mkdir()
        return sb, lessons.between("lessons", sb, 1, {"argv": [prompt], "parsed": {"result": {"result": "ok"}}})

    def test_a_dream_opened_its_input_when_a_result_shows_the_text_however_the_path_was_written(self):
        sb, ask = self.ask("The billing service port moved to 41234 today, please keep that in mind.")
        inbox, text = sb.root / "inbox" / "s1.txt", (sb.root / "inbox" / "s1.txt").read_text()
        ask["after"]()
        call = lambda **k: {"name": "Bash", "input": {"command": "x"}, "output": text, "is_error": False, **k}  # noqa: E731
        check = lambda *calls: ask["valid"]({"parsed": {"calls": list(calls)}})  # noqa: E731
        self.assertEqual(check(call(name="Read", input={"file_path": str(inbox)}, output=f"     1\t{text}")), [])
        for command in (f"cat {inbox}", "cd ~/../box/inbox && cat s1.txt", 'f=$(ls /home/box/inbox/*); cat "$f"'):
            self.assertEqual(check(call(input={"command": command})), [], command)
        self.assertEqual(check(call(is_error=True)), [], "the text was shown and a later command of the call failed")
        self.assertEqual(check(call(output=text[20:70])), [], "a part of the text")
        self.assertTrue(check())
        self.assertTrue(check(call(input={"command": f"ls -l {inbox}"}, output=f"-rw------- 1 dev dev 90 Dec  1 00:00 {inbox}")))
        self.assertTrue(check(call(name="Read", input={"file_path": str(inbox)}, output=f"cannot open {inbox}", is_error=True)))
        self.assertTrue(check(call(input={"command": f"wc -c {inbox}"}, output=None)))


class FinalStore(Case):
    def test_the_store_of_a_cell_is_kept_without_following_links(self):
        sb = harness.new_sandbox(self.base / "cells", "w--notes")
        (sb.home / "notes.md").write_text("- a fact\n")
        path = driver.keep_store(palace, "notes", sb, self.base / "stores" / "w--notes.tar.gz")
        with tarfile.open(path) as tar:
            self.assertEqual(tar.extractfile("home/notes.md").read(), b"- a fact\n")
        (sb.home / "notes.md").unlink()
        (sb.home / "notes.md").symlink_to("/etc/hostname")
        with tarfile.open(driver.keep_store(palace, "notes", sb, path)) as tar:
            self.assertTrue(tar.getmember("home/notes.md").issym())


class RecallPerFact(unittest.TestCase):
    def cell(self, case, arm, outcomes):
        return {"case": case, "arm": arm, "kind": "workload", "invalid": [], "sessions": [],
                "grade": {"passed": False, "items": [{"item": i, "outcome": o} for i, o in outcomes.items()]}}

    def test_it_counts_each_fact_and_says_it_is_not_the_verdict(self):
        cells = [self.cell("a", "notes", {"x": "correct", "t": "wrong", "y": "correct"}), self.cell("b", "notes", {"x": "stale", "t": "wrong", "y": "correct"})]
        report = driver.recall_per_fact(cells)
        self.assertIn("not the scored verdict", report["label"])
        self.assertEqual(report["arms"]["notes"], {"x": [1, 2], "t": [0, 2], "y": [2, 2], "all": [3, 6]})
        self.assertEqual(driver.descriptive([dict(c, disk={"apparent": 0}) for c in cells])["recall"], report)


if __name__ == "__main__":
    unittest.main()
