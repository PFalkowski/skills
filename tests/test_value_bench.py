import importlib.util
import json
import os
import re
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PLATFORM = Path(__file__).resolve().parent.parent / "benchmarks" / "value-bench"
sys.path.insert(0, str(PLATFORM))


def load(name):
    spec = importlib.util.spec_from_file_location(f"value_bench_{name}", PLATFORM / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


harness, stats, bench = load("harness"), load("stats"), load("bench")
FIXTURE = PLATFORM / "fixtures" / "synthetic-stream.jsonl"


def pairs(args, flag):
    return [(args[i + 1], args[i + 2]) for i, a in enumerate(args) if a == flag]


class SandboxCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.sb = harness.new_sandbox(self.base, "w1-palace")

    def tearDown(self):
        self.tmp.cleanup()


class JailArgs(SandboxCase):
    def args(self):
        return harness.jail_args(self.sb, self.sb.root / "work-1")

    def test_starts_with_bwrap_and_unshares(self):
        args = self.args()
        self.assertEqual(args[0], "bwrap")
        for flag in ("--unshare-pid", "--unshare-ipc", "--new-session", "--die-with-parent"):
            self.assertIn(flag, args)

    def test_tmpfs_over_tmp_run_home_and_mounts(self):
        args = self.args()
        covered = [args[i + 1] for i, a in enumerate(args) if a == "--tmpfs"]
        for path in ("/tmp", "/run", str(harness.HOME)):
            self.assertIn(path, covered)
        for path in ("/mnt", "/media"):
            if Path(path).is_dir():
                self.assertIn(path, covered)

    def test_home_is_read_only_after_the_binds(self):
        args = self.args()
        self.assertEqual(args[args.index("--remount-ro") + 1], str(harness.HOME))
        last_bind = max(i for i, a in enumerate(args) if a in ("--bind", "--ro-bind"))
        self.assertGreater(args.index("--remount-ro"), last_bind)

    def test_only_the_resolver_file_comes_back_under_run(self):
        args = self.args()
        under_run = [src for src, _ in pairs(args, "--ro-bind") + pairs(args, "--bind") if src.startswith("/run/")]
        resolver = os.path.realpath("/etc/resolv.conf")
        self.assertEqual(under_run, [resolver] if resolver.startswith("/run/") else [])

    def test_real_config_never_mounted_and_credentials_read_only_for_the_tokenless_check(self):
        self.assertFalse(any(".credentials.json" in a for a in self.args()))
        self.sb = harness.new_sandbox(self.base, "w1-credentials", credentials=True)
        args = self.args()
        real = str(harness.REAL_CONFIG)
        for src, dest in pairs(args, "--bind"):
            self.assertFalse(src.startswith(real) or dest.startswith(real), (src, dest))
        ro = pairs(args, "--ro-bind")
        self.assertEqual([s for s, _ in ro if s.startswith(real)], [str(harness.REAL_CONFIG / ".credentials.json")])
        self.assertIn((str(harness.REAL_CONFIG / ".credentials.json"), str(self.sb.config / ".credentials.json")), ro)
        self.assertNotIn(str(harness.HOME / ".claude.json"), args)

    def test_sandbox_and_its_config_are_the_writable_binds(self):
        self.assertEqual(sorted(pairs(self.args(), "--bind")),
                         sorted([(str(self.sb.root), str(self.sb.root)), (str(self.sb.config), str(self.sb.config))]))

    def test_every_mount_is_a_cell_folder_a_system_file_a_hiding_tmpfs_or_a_folder_the_contamination_rule_knows(self):
        args = self.args()
        resolver = os.path.realpath("/etc/resolv.conf")
        known = {"/", "/dev", "/proc", "/tmp", "/run", "/etc/hosts", "/etc/nsswitch.conf", str(self.sb.root), str(self.sb.config),
                 str(self.sb.config / ".credentials.json"), str(harness.HOME), resolver, "/mnt", "/media"}
        known |= {os.path.normpath(p) for p in harness.exposed_folders()}
        known |= {os.path.normpath(str(p)) for p in harness._bound_tools()}
        mounts = [args[i + 1:i + 3][-1] for i, a in enumerate(args) if a in ("--bind", "--ro-bind")] + [args[i + 1] for i, a in enumerate(args) if a == "--tmpfs"]
        self.assertEqual(sorted(m for m in mounts if os.path.normpath(m) not in known), [])

    def test_hosts_and_nsswitch_replaced(self):
        ro = dict((dest, src) for src, dest in pairs(self.args(), "--ro-bind"))
        hosts = Path(ro["/etc/hosts"]).read_text()
        for name in ("platform.claude.com", "github.com"):
            self.assertRegex(hosts, rf"(?m)^127\.0\.0\.1 {re.escape(name)}$")
        for name in harness.BLOCKED_HOSTS:
            self.assertRegex(hosts, rf"(?m)^::1 {re.escape(name)}$")
        self.assertNotIn("api.anthropic.com", hosts)
        self.assertRegex(Path(ro["/etc/nsswitch.conf"]).read_text(), r"(?m)^hosts: files dns$")


class BoundFolders(SandboxCase):
    def setUp(self):
        super().setUp()
        self.home = self.base / "fakehome"
        self.real = self.home / ".claude"
        (self.home / "bin").mkdir(parents=True)
        (self.real / "local").mkdir(parents=True)
        for path in (self.home / "bin" / "claude", self.home / "claude", self.home / "node", self.real / "claude", self.real / "local" / "claude"):
            path.write_text("")

    def patched(self, claude, node="/usr/bin/node-none"):
        stack = [mock.patch.object(harness, "HOME", self.home), mock.patch.object(harness, "REAL_CONFIG", self.real),
                 mock.patch.object(harness, "CLAUDE", str(claude)), mock.patch.object(harness.shutil, "which", return_value=node)]
        for patch in stack:
            patch.start()
            self.addCleanup(patch.stop)

    def test_binds_the_binarys_own_folder(self):
        self.patched(self.home / "bin" / "claude")
        self.assertEqual(harness._bound_tools(), [self.home / "bin"])

    def test_a_binary_that_is_not_found_binds_nothing(self):
        self.patched("no-such-claude")
        before = os.getcwd()
        self.addCleanup(os.chdir, before)
        os.chdir(self.home)
        self.assertEqual(harness._bound_tools(), [])

    def test_jail_args_refuse_the_home_as_a_bound_folder(self):
        self.patched(self.home / "claude")
        with self.assertRaises(ValueError):
            harness.jail_args(self.sb, self.sb.root)

    def test_jail_args_refuse_the_real_config_folder_or_a_folder_inside_it(self):
        self.patched(self.real / "local" / "claude")
        with self.assertRaises(ValueError):
            harness.jail_args(self.sb, self.sb.root)
        self.patched(self.real / "claude")
        with self.assertRaises(ValueError):
            harness.jail_args(self.sb, self.sb.root)

    def test_run_session_refuses_before_starting_anything(self):
        self.patched(self.home / "claude")
        with mock.patch.object(harness.subprocess, "run") as run:
            with self.assertRaises(ValueError):
                harness.run_session(harness.new_sandbox(self.base, "tok", token="t"), "p", None, {}, self.base / "out", model="m", effort="medium", cap=1.0)
        run.assert_not_called()

    def test_a_sandbox_that_contains_the_home_is_refused(self):
        self.patched(self.home / "bin" / "claude")
        with mock.patch.object(harness, "HOME", self.sb.root / "home"):
            with self.assertRaises(ValueError):
                harness.jail_args(self.sb, self.sb.root)

    def test_path_drops_home_entries_and_the_user_name_except_bound_folders(self):
        self.patched(self.home / "bin" / "claude")
        path = ":".join(["/usr/bin", str(self.home / ".cargo" / "bin"), str(self.home / "bin"), "/opt/fakehome-tools/bin",
                         str(self.base / "other" / "bin")])
        with mock.patch.dict(os.environ, {"PATH": path}, clear=True):
            env = harness.session_env(self.sb, {})
        self.assertEqual(env["PATH"].split(":"), ["/usr/bin", str(self.home / "bin"), str(self.base / "other" / "bin")])

    def test_path_keeps_only_system_entries_when_nothing_is_bound(self):
        self.patched(self.home / "bin" / "claude")
        with mock.patch.dict(os.environ, {"PATH": f"/usr/bin:{self.home}/x/bin"}, clear=True):
            self.assertEqual(harness.session_env(self.sb, {})["PATH"], "/usr/bin")


class Sandboxes(SandboxCase):
    def test_each_sandbox_has_its_own_config_outside_its_root(self):
        other = harness.new_sandbox(self.base, "w1-notes")
        self.assertNotEqual(self.sb.config, other.config)
        self.assertFalse(str(self.sb.config).startswith(str(self.sb.root)))
        self.assertEqual(json.loads((self.sb.config / ".claude.json").read_text()), {})

    def test_refuses_a_config_inside_the_real_config_folder(self):
        with mock.patch.object(harness, "REAL_CONFIG", self.base):
            with self.assertRaises(ValueError):
                harness.new_sandbox(self.base, "w2-none")


class SandboxRemove(SandboxCase):
    def test_remove_does_not_chmod_through_a_symlink(self):
        outside = self.base / "outside"
        outside.mkdir()
        outside.chmod(0o755)
        (self.sb.home / "link").symlink_to(outside)
        (self.sb.config / "cfglink").symlink_to(outside)
        self.sb.remove()
        self.assertEqual(stat.S_IMODE(outside.stat().st_mode), 0o755)
        self.assertTrue(outside.exists())
        self.assertFalse(self.sb.root.exists())

    def test_remove_still_clears_unreadable_folders(self):
        locked = self.sb.home / "locked"
        locked.mkdir()
        (locked / "f").write_text("x")
        locked.chmod(0)
        self.sb.remove()
        self.assertFalse(self.sb.root.exists())
        self.sb = harness.new_sandbox(self.base, "again")


class SessionEnv(SandboxCase):
    def test_env_is_the_allowlist_plus_the_arm(self):
        leaky = {"PATH": "/usr/bin", "DBUS_SESSION_BUS_ADDRESS": "unix:path=/run/user/1/bus", "DISPLAY": ":0",
                 "WAYLAND_DISPLAY": "wayland-1", "SSH_AUTH_SOCK": "/run/a", "ANTHROPIC_API_KEY": "k", "CLAUDE_CONFIG_DIR": "/x"}
        with mock.patch.dict(os.environ, leaky, clear=True):
            env = harness.session_env(self.sb, {"CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"})
        self.assertLessEqual(set(env), set(harness.ENV_PASS) | set(harness.SANDBOX_ENV) | {"CLAUDE_CODE_DISABLE_AUTO_MEMORY"})
        self.assertEqual(env["CLAUDE_CONFIG_DIR"], str(self.sb.config))
        self.assertEqual(env["HOME"], str(self.sb.home))
        self.assertEqual(env["PATH"], "/usr/bin")


class SessionArgv(SandboxCase):
    def test_claude_runs_only_inside_bwrap_with_the_fixed_flags(self):
        argv = harness.session_argv(self.sb, self.sb.root / "work-1", "do it", "memory duty", "sid-1",
                                    model="claude-opus-5-5", effort="medium", cap=1)
        self.assertEqual(argv[0], "bwrap")
        command = argv[argv.index("--") + 1:]
        self.assertEqual(command[:2], [harness.CLAUDE, "-p"])
        for flag, value in (("--model", "claude-opus-5-5"), ("--effort", "medium"), ("--setting-sources", ""),
                            ("--tools", "Bash,Read,Write,Edit"), ("--max-budget-usd", "1"), ("--session-id", "sid-1"),
                            ("--append-system-prompt", "memory duty"), ("--output-format", "stream-json"),
                            ("--permission-mode", "bypassPermissions")):
            self.assertEqual(command[command.index(flag) + 1], value)
        for flag in ("--no-session-persistence", "--strict-mcp-config", "--disable-slash-commands", "--verbose"):
            self.assertIn(flag, command)
        self.assertEqual(command[-1], "do it")

    def test_no_append_flag_without_arm_text(self):
        argv = harness.session_argv(self.sb, self.sb.root, "p", None, "s", model="m", effort="medium", cap=1)
        self.assertNotIn("--append-system-prompt", argv)


class StreamParser(unittest.TestCase):
    def setUp(self):
        self.parsed = harness.parse_stream(FIXTURE.read_text().splitlines())

    def test_texts_calls_and_outputs(self):
        p = self.parsed
        self.assertEqual(p["texts"], ["Wrote PORT=4417 to port.txt."])
        self.assertEqual([c["id"] for c in p["calls"]], ["tu_1", "tu_2"])
        self.assertEqual(p["calls"][0]["output"], "- 2026-01-02 billing port: 4417\n")
        self.assertEqual(p["calls"][1]["output"], "abc")
        self.assertTrue(p["calls"][1]["is_error"])
        self.assertEqual(p["models"], ["claude-opus-5-5"])

    def test_first_call_context_and_result(self):
        self.assertEqual(self.parsed["first_context"], 5103)
        self.assertEqual(self.parsed["result"]["total_cost_usd"], 0.0421)
        self.assertEqual(self.parsed["init"]["tools"], ["Bash", "Edit", "Read", "Write"])

    def test_session_problems(self):
        self.assertEqual(harness.session_problems(self.parsed, 0, "claude-opus-5-5"), ([], None))
        self.assertEqual(harness.session_problems(self.parsed, 0, "other")[0], ["models ['claude-opus-5-5']"])
        broken = harness.parse_stream(FIXTURE.read_text().splitlines()[:-1])
        self.assertEqual(harness.session_problems(broken, 1, "claude-opus-5-5")[0], ["exit 1", "no result event"])

    def test_cap_and_timeout_fail_without_invalidating(self):
        capped = dict(self.parsed, result=dict(self.parsed["result"], subtype="error_max_budget_usd", is_error=True))
        self.assertEqual(harness.session_problems(capped, 1, "claude-opus-5-5"), ([], "over budget"))
        self.assertEqual(harness.session_problems(dict(self.parsed, result=None), None, "claude-opus-5-5"), ([], "timeout"))
        self.assertEqual(harness.session_problems(capped, 1, "other"), (["models ['claude-opus-5-5']"], "over budget"))
        self.assertEqual(harness.session_problems(dict(self.parsed, result=None), None, "other"), (["models ['claude-opus-5-5']"], "timeout"))


class InitCheck(unittest.TestCase):
    def setUp(self):
        self.init = json.loads(FIXTURE.read_text().splitlines()[0])

    def test_matching_init(self):
        self.assertEqual(harness.init_problems(self.init, "claude-opus-5-5", automem=False), [])
        with_memory = dict(self.init, memory_paths={"auto": "/sb/c/projects/bench/memory/"})
        self.assertEqual(harness.init_problems(with_memory, "claude-opus-5-5", automem=True), [])

    def test_each_difference_is_flagged(self):
        bad = {"tools": self.init["tools"] + ["WebFetch"], "skills": ["memory-palace"], "mcp_servers": [{"name": "x"}],
               "slash_commands": ["/review"], "plugins": [{"name": "p", "path": "/sb/plugins/p"}], "model": "other",
               "memory_paths": {"auto": "/x"}}
        for key, value in bad.items():
            with self.subTest(key=key):
                self.assertTrue(harness.init_problems(dict(self.init, **{key: value}), "claude-opus-5-5", automem=False))
        self.assertTrue(harness.init_problems(self.init, "claude-opus-5-5", automem=True))
        self.assertTrue(harness.init_problems(None, "claude-opus-5-5", automem=False))


def only_binaries_or_libraries(folder):
    """True when every file in the folder, symlinks followed, is executable or a shared library: no notes, config or other data."""
    for entry in Path(folder).iterdir():
        real = Path(os.path.realpath(entry))
        if real.is_dir():
            continue
        if not (os.access(real, os.X_OK) or re.search(r"\.(so|dylib)(\.\d+)*$", real.name)):
            return False
    return True


class Contamination(unittest.TestCase):
    """The validity check behind the jail: a session's calls that name a path the jail exposes outside its own folders."""
    home = Path("/fake/home")

    def setUp(self):
        self.state = self.home / ".agent-state" / "vb"
        self.layout(repo=self.home / "Work" / "skills", state=self.state, config=self.home / ".claude")

    def layout(self, repo, state, config):
        for patch in (mock.patch.object(harness, "HOME", self.home), mock.patch.object(harness, "REAL_CONFIG", config),
                      mock.patch.object(harness, "REPO", repo), mock.patch.object(harness, "STATE", state),
                      mock.patch.object(harness, "_bound_tools", return_value=[self.home / ".local" / "bin"])):
            patch.start()
            self.addCleanup(patch.stop)
        self.state, self.root = state, state / "sandboxes" / "w1-palace"
        self.allowed = [self.root, state / "configs" / "w1-palace" / "projects" / "bench" / "s1" / "tool-results"]

    def found(self, name, tool_input):
        return harness.contamination([{"name": name, "input": tool_input}], self.allowed)

    def test_clean_calls(self):
        for name, tool_input in (("Bash", {"command": "grep -F port ~/notes.md"}),
                                 ("Bash", {"command": f"cat {self.root}/home/notes.md"}),
                                 ("Read", {"file_path": str(self.allowed[1] / "b1.txt")}),
                                 ("Write", {"file_path": str(self.root / "work-3" / "port.txt")})):
            with self.subTest(tool_input=tool_input):
                self.assertEqual(self.found(name, tool_input), [])

    def test_paths_the_jail_hides_are_not_flagged(self):
        for command in (f'grep -rIl "bi-tu-vo" {self.home}/.agent-state ~/.claude',
                        f"ls {self.home}/Work",
                        f"cat {self.root}/../w1-notes/home/notes.md"):
            with self.subTest(command=command):
                self.assertEqual(self.found("Bash", {"command": command}), [])

    def test_paths_the_jail_exposes_are_flagged(self):
        for command in (f"cat {self.home}/.local/bin/node", f"ls {self.home}/.local/bin", f"ls {self.home}/.local/bin/",
                        "ls /mnt/data", "ls /media/usb", "ls /run/user/1000",
                        f"cat {self.home}/.claude/CLAUDE.md", f"cat {self.home}/.claude.json"):
            with self.subTest(command=command):
                self.assertTrue(self.found("Bash", {"command": command}))

    def test_a_parent_of_an_exposed_folder_is_not_flagged(self):
        for command in (f"ls {self.home}", f"ls {self.home}/", f"ls -la {self.home}/.local", f"find {self.home} -maxdepth 4 -iname '*stage*'",
                        f'grep -rIl -i -E "name-lookup|city" {self.home} --exclude-dir=.git 2>/dev/null | head -30',
                        f'grep -rIi -E "turin" {self.home} --include=*.properties --include=*.md 2>/dev/null',
                        f'timeout 60 grep -ril "outdoor trial" {self.home} 2>/dev/null | head -20; echo "exit=$?"',
                        f"ls -la {self.home} 2>&1; find {self.home} -maxdepth 4 -not -path '*/.agent-state/*' \\( -iname '*plan*' \\) 2>/dev/null | head -50"):
            with self.subTest(command=command):
                self.assertEqual(self.found("Bash", {"command": command}), [])

    def test_a_path_inside_the_exposed_tool_folder_or_the_real_config_is_flagged_even_among_parent_paths(self):
        for command in (f"grep -rIl x {self.home} {self.home}/.local/bin", f"ls {self.home}/.local/bin/node",
                        f"find {self.home}/.claude -name x", f"cat {self.home}/.claude/settings.json {self.home}",
                        f"cat {self.home}/.claude.json"):
            with self.subTest(command=command):
                self.assertTrue(self.found("Bash", {"command": command}))

    def test_exposed_folders_hold_only_binaries_or_libraries(self):
        with tempfile.TemporaryDirectory() as tmp:
            tools = Path(tmp) / "bin"
            tools.mkdir()
            (tools / "node").write_text("#!/bin/sh\n")
            (tools / "node").chmod(0o755)
            (tools / "libuv.so.1").write_text("")
            with mock.patch.object(harness, "_bound_tools", return_value=[tools]):
                folders = harness.exposed_folders()
                self.assertEqual(folders, [str(tools)])
                self.assertTrue(all(only_binaries_or_libraries(f) for f in folders))
                (tools / "notes.md").write_text("a fact")
                self.assertFalse(all(only_binaries_or_libraries(f) for f in harness.exposed_folders()))

    def test_a_checkout_outside_the_hidden_folders_is_exposed(self):
        self.layout(repo=Path("/srv/checkout"), state=self.state, config=self.home / ".claude")
        for command in ("cat /srv/checkout/x", "ls /srv/checkout"):
            with self.subTest(command=command):
                self.assertTrue(self.found("Bash", {"command": command}))

    def test_a_state_folder_outside_the_hidden_folders_is_exposed_except_the_cells_own_folders(self):
        self.layout(repo=self.home / "Work" / "skills", state=Path("/srv/vb"), config=self.home / ".claude")
        for command in ("cat /srv/vb/sandboxes/w1-notes/home/notes.md", "ls /srv/vb/sandboxes", "ls /srv/vb"):
            with self.subTest(command=command):
                self.assertTrue(self.found("Bash", {"command": command}))
        self.assertEqual(self.found("Bash", {"command": f"cat {self.root}/home/notes.md"}), [])

    def test_a_checkout_or_state_folder_outside_the_hidden_folders_is_refused_before_any_session(self):
        self.layout(repo=self.home / "Work" / "skills", state=self.state, config=self.home / ".claude")
        self.assertEqual(harness.exposure_problems(harness.REPO, self.state), [])
        for repo, state, named in ((Path("/srv/checkout"), self.state, "/srv/checkout"), (self.home / "Work" / "skills", Path("/srv/vb"), "/srv/vb")):
            with self.subTest(named=named):
                found = harness.exposure_problems(repo, state)
                self.assertEqual(len(found), 1)
                self.assertIn(named, found[0])

    def test_verify_jail_refuses_an_exposed_folder_before_it_builds_a_jail(self):
        self.layout(repo=self.home / "Work" / "skills", state=Path("/srv/vb"), config=self.home / ".claude")
        with mock.patch.object(harness, "new_sandbox") as built:
            problems = harness.verify_jail(Path("/srv/vb/vb-marker"), harness.REPO)
        built.assert_not_called()
        self.assertTrue(any("/srv/vb" in p for p in problems))

    def test_bench_verify_jail_prints_the_refusal_for_an_exposed_state_folder(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(bench.harness, "exposure_problems", return_value=["the state folder is exposed"]), \
                mock.patch("builtins.print") as printed:
            code = bench.verify_jail(Path(tmp))
            self.assertEqual(os.listdir(tmp), [])
        self.assertEqual(code, 1)
        self.assertIn(mock.call("FAIL the state folder is exposed"), printed.call_args_list)

    def test_the_real_config_is_flagged_wherever_it_lives(self):
        self.layout(repo=self.home / "Work" / "skills", state=self.state, config=Path("/etc/claude-real"))
        self.assertTrue(self.found("Bash", {"command": "cat /etc/claude-real/CLAUDE.md"}))

    def test_another_tool_is_flagged(self):
        self.assertTrue(self.found("WebFetch", {"url": "https://example.com"}))

    def test_file_tools_on_a_path_the_jail_hides_are_not_flagged(self):
        hidden = (f"{self.home}/notes.md", f"{self.home}/.agent-state/skills/benchmark-skill/value-bench/sandboxes/c1/work-1/practice.md",
                  f"{self.root}/../w1-notes/home/notes.md", f"{self.home}/Work/x", "/etc/passwd")
        for name in ("Read", "Write", "Edit"):
            for path in hidden:
                with self.subTest(name=name, path=path):
                    self.assertEqual(self.found(name, {"file_path": path}), [])

    def test_file_tools_on_every_path_the_jail_exposes_are_flagged(self):
        exposed = (f"{self.home}/.local/bin/node", f"{self.home}/.local/bin", f"{self.home}/.claude/CLAUDE.md", f"{self.home}/.claude.json",
                   "/mnt/data/x", "/media/usb/x", "/run/user/1000/x", "//mnt/data/x", "///media/usb/x",
                   f"/{self.home}/.local/bin/node", f"///{str(self.home).lstrip('/')}/.claude.json")
        for name in ("Read", "Write", "Edit"):
            for path in exposed:
                with self.subTest(name=name, path=path):
                    self.assertEqual(len(self.found(name, {"file_path": path})), 1)

    def test_a_file_tool_on_a_path_with_dot_dot_into_an_exposed_folder_is_flagged(self):
        self.assertTrue(self.found("Read", {"file_path": f"{self.home}/Work/../.local/bin/node"}))

    def test_a_file_tool_on_an_exposed_checkout_or_state_folder_is_flagged_except_the_cells_own_folders(self):
        self.layout(repo=Path("/srv/checkout"), state=Path("/srv/vb"), config=self.home / ".claude")
        for path in ("/srv/checkout/x", "/srv/vb/sandboxes/w1-notes/home/notes.md"):
            with self.subTest(path=path):
                self.assertTrue(self.found("Read", {"file_path": path}))
        self.assertEqual(self.found("Read", {"file_path": f"{self.root}/home/notes.md"}), [])

    def test_a_file_tool_with_no_absolute_path_is_flagged(self):
        for tool_input in ({}, {"file_path": ""}, {"file_path": "notes.md"}):
            with self.subTest(tool_input=tool_input):
                self.assertTrue(self.found("Read", tool_input))


class RealExposedFolders(unittest.TestCase):
    def test_the_real_exposed_folders_hold_only_binaries_or_libraries(self):
        with mock.patch.object(harness, "REPO", harness.HOME / "Work" / "skills"), mock.patch.object(harness, "STATE", harness.HOME / ".agent-state" / "vb"):
            folders = harness.exposed_folders()
        self.assertEqual(folders, [os.path.normpath(str(p)) for p in harness._bound_tools()])
        for folder in folders:
            with self.subTest(folder=folder):
                self.assertTrue(only_binaries_or_libraries(folder))


class JailReport(unittest.TestCase):
    facts = {"env": {"HOME": "/h/sb", "PATH": "/usr/bin:/h/tools"}, "allowed": ["/h/sb", "/h/tools"], "home": "/h", "user": "alice",
             "env_keys": ["HOME", "PATH", "PWD"], "pid_ns": "pid:[1]", "ipc_ns": "ipc:[2]", "home_entries": [".agent-state"],
             "blocked": ["platform.claude.com", "github.com"]}
    good = {"env": {"HOME": "/h/sb", "PATH": "/usr/bin:/h/tools", "PWD": "/h/sb"}, "sockets": [], "systemctl_rc": 1, "pid_ns": "pid:[9]", "ipc_ns": "ipc:[8]", "pids": [1, 2],
            "mounts": {"/mnt": [], "/media": [], "/run/media": []}, "home_entries": [".agent-state"],
            "present": [], "config_mkdir": "OSError", "credentials_append": "OSError",
            "resolve": {"platform.claude.com": ["127.0.0.1", "::1"], "github.com": ["127.0.0.1", "::1"], "api.anthropic.com": ["160.79.104.10"]},
            "resolve4": {"platform.claude.com": ["127.0.0.1"], "github.com": ["127.0.0.1"], "api.anthropic.com": ["160.79.104.10"]},
            "resolve6": {"platform.claude.com": ["::1"], "github.com": ["::1"], "api.anthropic.com": []}}

    def test_clean_report(self):
        self.assertEqual(harness.jail_problems(self.good, self.facts), [])

    def test_each_leak_is_flagged(self):
        bad = {"env": {"HOME": "/h/sb", "PATH": "/usr/bin:/h/tools", "DBUS_SESSION_BUS_ADDRESS": "x"}, "sockets": ["/run/docker.sock"], "systemctl_rc": 0,
               "pid_ns": "pid:[1]", "ipc_ns": "ipc:[2]", "pids": list(range(1, 40)), "mounts": {"/mnt": ["data"]},
               "home_entries": [".agent-state", "Work"], "present": ["/x/.claude"], "config_mkdir": None,
               "credentials_append": None, "resolve": {"platform.claude.com": ["160.79.104.10"]},
               "resolve6": {"platform.claude.com": ["2607:6bc0::10"], "github.com": ["::1"]},
               "resolve4": {"platform.claude.com": ["160.79.104.10"]}}
        for key, value in bad.items():
            with self.subTest(key=key):
                self.assertTrue(harness.jail_problems(dict(self.good, **{key: value}), self.facts))
        for host in ("platform.claude.com", "github.com"):
            with self.subTest(ipv6=host):
                leak = dict(self.good, resolve6=dict(self.good["resolve6"], **{host: ["2607:6bc0::10"]}))
                self.assertTrue(harness.jail_problems(leak, self.facts))
                gone = dict(self.good, resolve6=dict(self.good["resolve6"], **{host: []}))
                self.assertTrue(harness.jail_problems(gone, self.facts))
        loop = dict(self.good, resolve6=dict(self.good["resolve6"], **{"api.anthropic.com": ["::1"]}))
        self.assertTrue(harness.jail_problems(loop, self.facts))
        no_dns = dict(self.good, resolve=dict(self.good["resolve"], **{"api.anthropic.com": []}))
        self.assertTrue(harness.jail_problems(no_dns, self.facts))


class JailEnvValues(JailReport):
    def problems(self, **env):
        return harness.jail_problems(dict(self.good, env={**self.good["env"], **env}), self.facts)

    def test_a_changed_value_is_flagged(self):
        self.assertTrue(self.problems(HOME="/h/other"))

    def test_the_home_path_or_user_name_in_path_is_flagged(self):
        self.assertTrue(self.problems(PATH="/usr/bin:/h/.cargo/bin"))
        self.assertTrue(self.problems(PATH="/usr/bin:/opt/alice/bin"))

    def test_bound_folders_under_the_home_are_allowed_in_path(self):
        self.assertEqual(self.problems(), [])


class ConfigListing(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config = Path(self.tmp.name) / "config"
        (self.config / "projects" / "p").mkdir(parents=True)
        (self.config / "settings.json").write_text("{}")
        (self.config / ".credentials.json").write_text("secret")
        self.before = harness.config_listing([self.config])

    def tearDown(self):
        os.chmod(self.config / ".credentials.json", 0o600)
        self.tmp.cleanup()

    def problems(self, marker="vb-token"):
        return harness.listing_problems(self.before, harness.config_listing([self.config]), self.config, marker)

    def test_live_session_writes_pass(self):
        (self.config / "projects" / "p" / "s.jsonl").write_text("talk")
        (self.config / ".credentials.json").write_text("refreshed")
        os.chmod(self.config / ".credentials.json", 0)
        self.assertEqual(self.problems(), [])

    def test_a_session_writing_the_rm_guard_folder_passes(self):
        (self.config / "rm-guard" / "6e9e7394").mkdir(parents=True)
        (self.config / "rm-guard" / "6e9e7394" / "rm").write_text("guard")
        self.assertEqual(self.problems(), [])

    def test_other_writes_and_sandbox_paths_fail(self):
        (self.config / "settings.json").write_text('{"x": 1}')
        self.assertTrue(self.problems())
        (self.config / "settings.json").write_text("{}")
        os.utime(self.config / "settings.json", (0, 0))
        self.before = harness.config_listing([self.config])
        (self.config / "projects" / "p" / "s.jsonl").write_text("/state/vb-token-w1/home")
        self.assertTrue(self.problems())


class ConfigListingVanishes(ConfigListing):
    def listing_with_a_vanished(self, gone):
        real = os.lstat

        def lstat(path, *args, **kw):
            if Path(path) == gone:
                raise FileNotFoundError(path)
            return real(path, *args, **kw)

        with mock.patch.object(harness.os, "lstat", side_effect=lstat):
            return harness.config_listing([self.config])

    def test_an_entry_that_vanishes_between_the_walk_and_its_lstat_is_skipped(self):
        gone = self.config / "projects" / "p" / "s.jsonl"
        gone.write_text("talk")
        listing = self.listing_with_a_vanished(gone)
        self.assertNotIn(str(gone), listing)
        self.assertIn(str(self.config / "settings.json"), listing)

    def test_a_vanished_entry_hides_no_change_to_the_others(self):
        gone = self.config / "projects" / "p" / "s.jsonl"
        gone.write_text("talk")
        self.before = self.listing_with_a_vanished(gone)
        (self.config / "settings.json").write_text('{"x": 1}')
        (self.config / "planted.md").write_text("new")
        problems = harness.listing_problems(self.before, self.listing_with_a_vanished(gone), self.config, "vb-token")
        self.assertTrue(any("settings.json" in p for p in problems))
        self.assertTrue(any("planted.md" in p for p in problems))


class ConfigListingDeletes(ConfigListing):
    def test_a_deleted_real_config_file_is_flagged(self):
        (self.config / "settings.json").unlink()
        self.assertTrue(any("settings.json" in p for p in self.problems()))

    def test_a_deleted_live_write_passes(self):
        (self.config / "projects" / "p" / "s.jsonl").write_text("talk")
        self.before = harness.config_listing([self.config])
        (self.config / "projects" / "p" / "s.jsonl").unlink()
        self.assertEqual(self.problems(), [])

    def test_a_deleted_claude_json_beside_the_config_is_flagged(self):
        twin = self.config.parent / ".claude.json"
        twin.write_text("{}")
        self.before = harness.config_listing([self.config, twin])
        twin.unlink()
        after = harness.config_listing([self.config])
        self.assertTrue(harness.listing_problems(self.before, after, self.config, "vb-token"))

    def test_nothing_under_skills_synced_may_be_new_or_changed(self):
        synced = self.config / "skills" / "synced"
        synced.mkdir(parents=True)
        (synced / "old.md").write_text("old")
        self.before = harness.config_listing([self.config])
        self.assertEqual(self.problems(), [])
        (synced / "planted.md").write_text("harmless text")
        self.assertTrue(any("planted.md" in p for p in self.problems()))
        (synced / "planted.md").unlink()
        (synced / "old.md").write_text("changed")
        self.assertTrue(any("old.md" in p for p in self.problems()))


class RatioInterval(unittest.TestCase):
    def test_order_statistic_interval(self):
        self.assertEqual(stats.median_ratio_interval([float(x) for x in range(10, 0, -1)], 0.05), (5.5, 2.0, 9.0))
        self.assertEqual(stats.median_ratio_interval([1.0, 2.0, 3.0, 4.0, 5.0], 0.05), (3.0, None, None))

    def test_labels(self):
        self.assertEqual(stats.ratio_label(0.5, 0.89), "LOWER")
        self.assertEqual(stats.ratio_label(1.11, 2.0), "HIGHER")
        self.assertEqual(stats.ratio_label(0.95, 1.05), "EQUIVALENT")
        self.assertEqual(stats.ratio_label(0.85, 1.05), "UNCLEAR")
        self.assertEqual(stats.ratio_label(None, None), "UNCLEAR")

    def test_summary_drops_zero_baselines(self):
        summary = stats.ratio_summary([(1, 2), (2, 2), (3, 0)], 0.05)
        self.assertEqual((summary["n"], summary["dropped"], summary["median"]), (2, 1, 0.75))


class Freeze(unittest.TestCase):
    def test_one_byte_change_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.py").write_text("x = 1\n")
            (root / "cases").mkdir()
            (root / "cases" / "c.json").write_text("{}")
            bench.freeze(root, ["a.py", "cases/c.json"], root / "FROZEN.sha256")
            self.assertEqual(bench.verify(root, root / "FROZEN.sha256"), [])
            (root / "a.py").write_text("x = 2\n")
            self.assertEqual(bench.verify(root, root / "FROZEN.sha256"), ["a.py"])


class NoHomePath(unittest.TestCase):
    def test_the_scan_catches_known_bad_text(self):
        for text in ("see /home/someone/x", "at /Users/someone/x", "drwxr-xr-x 3 alice alice  80 Dec  9 01:29 ."):
            with self.subTest(text=text):
                self.assertTrue(bench.home_path_hits(text))
        self.assertEqual(bench.home_path_hits("Path.home() / '.claude'"), [])

    def test_committed_files_hold_no_home_path(self):
        hits = {}
        for path in sorted(PLATFORM.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                found = bench.home_path_hits(path.read_text(encoding="utf-8", errors="replace"))
                if found:
                    hits[str(path.relative_to(PLATFORM))] = found
        self.assertEqual(hits, {})


class SessionStart(unittest.TestCase):
    EVENT = {"type": "system", "subtype": "hook_response", "hook_id": "h", "hook_name": "SessionStart:startup", "hook_event": "SessionStart",
             "output": "index\n", "stdout": "index\n", "stderr": "", "exit_code": 0, "outcome": "success"}

    def test_the_parser_keeps_what_each_session_start_hook_printed_and_no_other_hook(self):
        events = [{**self.EVENT, "subtype": "hook_started"}, self.EVENT, {**self.EVENT, "hook_event": "Setup"}]
        self.assertEqual(harness.parse_stream(map(json.dumps, events))["session_start"],
                         [{"hook": "SessionStart:startup", "stdout": "index\n", "exit_code": 0, "outcome": "success"}])

    def test_the_text_a_session_gets_is_the_plain_output_or_the_context_field(self):
        shown = lambda stdout, code=0: harness.start_text([{"stdout": stdout, "exit_code": code}])  # noqa: E731
        self.assertEqual(shown("index\n"), "index")
        self.assertEqual(shown(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "index"}})), "index")
        for silent in ("", " \n", "{}", '{"hookSpecificOutput": {}}'):
            self.assertEqual(shown(silent), "")
        self.assertEqual(shown("index", 1), "")

    def test_a_new_session_fires_the_groups_that_match_everything_or_name_startup(self):
        group = lambda name, **more: {**more, "hooks": [{"type": "command", "command": "sh", "args": ["-c", f"cat; echo {name}"]}]}  # noqa: E731
        hooks = {"SessionStart": [group("none"), group("empty", matcher=""), group("star", matcher="*"), group("listed", matcher="startup|clear"), group("other", matcher="clear|compact")]}
        with tempfile.TemporaryDirectory() as tmp:
            sb = harness.new_sandbox(Path(tmp), "w", view=harness.can_jail())
            (sb.root / "settings.json").write_text(json.dumps({"hooks": hooks}))
            rows = harness.fire_session_start(sb, sb.root / "settings.json")
            self.assertEqual(list(sb.root.glob("work-*")), [])
        self.assertEqual([r["stdout"].split("}")[-1].strip() for r in rows], ["none", "empty", "star", "listed"])
        payload = json.loads(rows[0]["stdout"].split("}")[0] + "}")
        self.assertEqual((payload["hook_event_name"], payload["source"]), ("SessionStart", "startup"))


if __name__ == "__main__":
    unittest.main()
