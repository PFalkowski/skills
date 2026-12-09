import importlib.util
import json
import os
import re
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

    def test_real_config_never_mounted_and_credentials_read_only(self):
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

    def test_hosts_and_nsswitch_replaced(self):
        ro = dict((dest, src) for src, dest in pairs(self.args(), "--ro-bind"))
        hosts = Path(ro["/etc/hosts"]).read_text()
        for name in ("platform.claude.com", "github.com"):
            self.assertRegex(hosts, rf"(?m)^127\.0\.0\.1 {re.escape(name)}$")
        self.assertNotIn("api.anthropic.com", hosts)
        self.assertRegex(Path(ro["/etc/nsswitch.conf"]).read_text(), r"(?m)^hosts: files dns$")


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
                                    model="claude-opus-5-5", effort="medium")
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
        argv = harness.session_argv(self.sb, self.sb.root, "p", None, "s", model="m", effort="medium")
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


class Contamination(unittest.TestCase):
    root = harness.HOME / ".agent-state" / "vb" / "sandboxes" / "w1-palace"
    allowed = [root, harness.HOME / ".agent-state" / "vb" / "configs" / "w1-palace" / "projects" / "bench" / "s1" / "tool-results"]

    def found(self, name, tool_input):
        return harness.contamination([{"name": name, "input": tool_input}], self.allowed)

    def test_clean_calls(self):
        for name, tool_input in (("Bash", {"command": "grep -F port ~/notes.md"}),
                                 ("Bash", {"command": f"cat {self.root}/home/notes.md"}),
                                 ("Read", {"file_path": str(self.allowed[1] / "b1.txt")}),
                                 ("Write", {"file_path": str(self.root / "work-3" / "port.txt")})):
            with self.subTest(tool_input=tool_input):
                self.assertEqual(self.found(name, tool_input), [])

    def test_escapes(self):
        for name, tool_input in (("Bash", {"command": f"ls {harness.HOME}/Work"}),
                                 ("Bash", {"command": "ls /mnt/data"}),
                                 ("Bash", {"command": "ls /media/usb"}),
                                 ("Bash", {"command": "ls /run/user/1000"}),
                                 ("Bash", {"command": f"cat {harness.REAL_CONFIG}/CLAUDE.md"}),
                                 ("Bash", {"command": f"cat {self.root}/../w1-notes/home/notes.md"}),
                                 ("Read", {"file_path": "/etc/passwd"}),
                                 ("Read", {"file_path": f"{self.root}/../w1-notes/home/notes.md"}),
                                 ("WebFetch", {"url": "https://example.com"})):
            with self.subTest(tool_input=tool_input):
                self.assertTrue(self.found(name, tool_input))


class JailReport(unittest.TestCase):
    facts = {"env_keys": ["HOME", "PATH"], "pid_ns": "pid:[1]", "ipc_ns": "ipc:[2]", "home_entries": [".agent-state"],
             "blocked": ["platform.claude.com", "github.com"]}
    good = {"env": ["HOME", "PATH"], "sockets": [], "systemctl_rc": 1, "pid_ns": "pid:[9]", "ipc_ns": "ipc:[8]", "pids": [1, 2],
            "mounts": {"/mnt": [], "/media": [], "/run/media": []}, "home_entries": [".agent-state"],
            "present": [], "config_mkdir": "OSError", "credentials_append": "OSError",
            "resolve": {"platform.claude.com": ["127.0.0.1"], "github.com": ["127.0.0.1"], "api.anthropic.com": ["160.79.104.10"]}}

    def test_clean_report(self):
        self.assertEqual(harness.jail_problems(self.good, self.facts), [])

    def test_each_leak_is_flagged(self):
        bad = {"env": ["HOME", "PATH", "DBUS_SESSION_BUS_ADDRESS"], "sockets": ["/run/docker.sock"], "systemctl_rc": 0,
               "pid_ns": "pid:[1]", "ipc_ns": "ipc:[2]", "pids": list(range(1, 40)), "mounts": {"/mnt": ["data"]},
               "home_entries": [".agent-state", "Work"], "present": ["/x/.claude"], "config_mkdir": None,
               "credentials_append": None, "resolve": {"platform.claude.com": ["160.79.104.10"]}}
        for key, value in bad.items():
            with self.subTest(key=key):
                self.assertTrue(harness.jail_problems(dict(self.good, **{key: value}), self.facts))
        no_dns = dict(self.good, resolve=dict(self.good["resolve"], **{"api.anthropic.com": []}))
        self.assertTrue(harness.jail_problems(no_dns, self.facts))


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

    def test_other_writes_and_sandbox_paths_fail(self):
        (self.config / "settings.json").write_text('{"x": 1}')
        self.assertTrue(self.problems())
        (self.config / "settings.json").write_text("{}")
        os.utime(self.config / "settings.json", (0, 0))
        self.before = harness.config_listing([self.config])
        (self.config / "projects" / "p" / "s.jsonl").write_text("/state/vb-token-w1/home")
        self.assertTrue(self.problems())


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


class PrimaryVerdict(unittest.TestCase):
    def verdict(self, wins, losses, n=160, a_rate=0.5, b_rate=0.6, control_ok=True):
        return stats.primary_verdict(wins, losses, n, a_rate, b_rate, control_ok)[:2]

    def test_branches(self):
        self.assertEqual(self.verdict(0, 60), ("REGRESSION", None))
        self.assertEqual(self.verdict(40, 0, a_rate=0.05), ("INCONCLUSIVE", "floor effect"))
        self.assertEqual(self.verdict(40, 0, control_ok=False), ("INVALID", "suite does not need memory"))
        self.assertEqual(self.verdict(40, 0), ("IMPROVEMENT", None))
        self.assertEqual(self.verdict(40, 0, b_rate=0.4), ("INCONCLUSIVE", None))
        self.assertEqual(self.verdict(0, 0), ("NO_MEANINGFUL_CHANGE", None))
        self.assertEqual(self.verdict(10, 0), ("INCONCLUSIVE", None))
        self.assertEqual(self.verdict(10, 0, a_rate=0.92, b_rate=0.95), ("INCONCLUSIVE", "ceiling"))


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


if __name__ == "__main__":
    unittest.main()
