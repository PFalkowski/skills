import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

BUILD = Path(__file__).resolve().parents[1] / "workspace-map" / "scripts" / "build.py"
GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "init.defaultBranch=main"]


def make_repo(path, remote=None, files=None, date="2026-01-02T03:04:05"):
    path.mkdir(parents=True, exist_ok=True)
    for rel, text in (files or {"README.md": "# Readme\n"}).items():
        target = path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
    env = dict(os.environ, GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date)
    run = lambda *a: subprocess.run(GIT + ["-C", str(path), *a], check=True, capture_output=True, env=env)
    run("init", "-q")
    if remote:
        run("remote", "add", "origin", remote)
    run("add", "-A")
    run("commit", "-qm", "init")
    return path


class WorkspaceMapTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "work"
        self.out = Path(self.tmp.name) / "out"
        self.root.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def build(self, *extra, ok=True, env=None):
        out = [] if env else ["--out", str(self.out)]
        result = subprocess.run(
            [sys.executable, str(BUILD), "--root", str(self.root), *out, *extra],
            capture_output=True, text=True, env=env)
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def load(self):
        data = json.loads((self.out / "map.json").read_text())
        return {r["path"]: r for r in data["repos"]}, data

    def build_and_load(self):
        self.build()
        return self.load()

    def map_md(self):
        return (self.out / "MAP.md").read_text()

    def test_monorepo_with_react_frontend_and_aspnet_backend(self):
        make_repo(self.root / "shop", "https://github.com/acme/shop.git", {
            "README.md": "# Shop\n\n[![build](x.svg)](y)\n\nShop sells widgets online. More text here.\n",
            "package.json": json.dumps({"private": True, "workspaces": ["web"]}),
            "web/package.json": json.dumps({"scripts": {"dev": "vite"}, "dependencies": {"react": "18"}}),
            "api/Api.csproj": '<Project Sdk="Microsoft.NET.Sdk.Web"></Project>',
            "api/Program.cs": "var app = 1;",
            "api.tests/Api.Tests.csproj": '<Project Sdk="Microsoft.NET.Sdk"><ItemGroup>'
                                          '<PackageReference Include="Microsoft.AspNetCore.Mvc.Testing" />'
                                          '<PackageReference Include="Microsoft.NET.Test.Sdk" /></ItemGroup></Project>',
            "docs/adr/0001-use-react.md": "# Use React\n",
            "docs/troubleshooting.md": "Intro line\n## Build fails\n",
            "node_modules/dep/package.json": "{}",
        })
        repos, _ = self.build_and_load()
        shop = repos["shop"]
        self.assertEqual(shop["purpose"], "Shop sells widgets online.")
        self.assertEqual(shop["workspace_tool"], "npm workspaces")
        comps = {c["path"]: c for c in shop["components"]}
        self.assertEqual((comps["web"]["role"], comps["web"]["language"]), ("frontend", "javascript"))
        self.assertEqual((comps["api"]["role"], comps["api"]["language"]), ("backend", "csharp"))
        self.assertIn("api/Program.cs", comps["api"]["entry"])
        self.assertEqual(comps["api.tests"]["role"], "tests")
        self.assertIn("npm run dev", comps["web"]["entry"])
        self.assertNotIn("node_modules/dep", comps)
        docs = {d["path"]: d["summary"] for d in shop["docs"]}
        self.assertEqual(docs["docs/adr/0001-use-react.md"], "Use React")
        self.assertEqual(docs["docs/troubleshooting.md"], "Build fails")
        self.assertIn("README.md", docs)
        self.assertIn("web | component | frontend javascript", self.map_md())

    def test_microservices_grouped_by_owner_and_compose(self):
        for name in ("svc-a", "svc-b", "svc-c"):
            make_repo(self.root / name, f"git@github.com:acme/{name}.git")
        make_repo(self.root / "stack", None, {
            "docker-compose.yml": "services:\n  svc-a:\n    build: ../svc-a\n  db:\n    image: postgres\n"})
        make_repo(self.root / "other", "https://github.com/someone/other")
        repos, data = self.build_and_load()
        self.assertEqual(data["systems"]["github.com/acme"], ["stack", "svc-a", "svc-b", "svc-c"])
        self.assertEqual(repos["other"]["system"], "github.com/someone")
        self.assertEqual(repos["svc-b"]["host"], "github")
        stack = {c["path"]: c for c in repos["stack"]["components"]}
        self.assertEqual(stack["."]["role"], "infra")

    def test_duplicate_clones_shown_together(self):
        make_repo(self.root / "lib", "https://github.com/acme/lib.git", date="2026-03-01T00:00:00")
        make_repo(self.root / "old" / "lib", "https://github.com/acme/lib", date="2025-01-01T00:00:00")
        _, data = self.build_and_load()
        self.assertEqual(data["duplicates"], [["lib", "old/lib"]])
        dup_lines = [l for l in self.map_md().splitlines() if "duplicate" in l]
        self.assertTrue(any("2026-03-01" in l and "2025-01-01" in l for l in dup_lines), dup_lines)

    def test_repo_deleted_between_runs_is_missing(self):
        make_repo(self.root / "keep", "https://github.com/acme/keep")
        gone = make_repo(self.root / "gone", "https://github.com/acme/gone.git")
        self.build()
        subprocess.run(["rm", "-rf", str(gone)], check=True)
        repos, _ = self.build_and_load()
        self.assertTrue(repos["gone"]["missing"])
        self.assertFalse(repos["keep"]["missing"])
        self.assertIn("gone | repo | missing; clone from https://github.com/acme/gone.git", self.map_md())

    def test_azure_devops_remote(self):
        make_repo(self.root / "web", "https://contoso@dev.azure.com/contoso/shop/_git/web")
        make_repo(self.root / "api", "git@ssh.dev.azure.com:v3/contoso/shop/api")
        repos, data = self.build_and_load()
        self.assertEqual(repos["web"]["host"], "azure-devops")
        self.assertEqual(data["systems"]["dev.azure.com/contoso/shop"], ["api", "web"])

    def test_hint_file_overrides(self):
        make_repo(self.root / "tools", "https://github.com/acme/tools", {
            "README.md": "# Tools\n\nOriginal purpose.\n",
            ".workspace-map.toml": 'system = "toolbox"\npurpose = "Shared tools."\ndo_not_edit = true\n'
                                   '[roles]\n"lib" = "cli"\n',
            "lib/pyproject.toml": "[project]\nname = 'x'\n",
        })
        repos, data = self.build_and_load()
        tools = repos["tools"]
        self.assertEqual((tools["system"], tools["purpose"], tools["do_not_edit"]), ("toolbox", "Shared tools.", True))
        self.assertEqual({c["path"]: c["role"] for c in tools["components"]}["lib"], "cli")
        self.assertIn("toolbox", data["systems"])
        self.assertIn("do not edit", self.map_md())

    def test_write_root_writes_generated_files(self):
        make_repo(self.root / "a", "https://github.com/acme/a")
        self.build("--write-root")
        agents = (self.root / "AGENTS.md").read_text()
        self.assertIn("generated by workspace-map; do not edit", agents.splitlines()[0])
        self.assertIn(str(self.out / "MAP.md"), agents)
        self.assertIn("@AGENTS.md", (self.root / "CLAUDE.md").read_text())
        self.build("--write-root")

    def test_write_root_refuses_file_without_header(self):
        (self.root / "CLAUDE.md").write_text("my own notes\n")
        result = self.build("--write-root", ok=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("header", result.stderr)
        self.assertEqual((self.root / "CLAUDE.md").read_text(), "my own notes\n")
        self.assertFalse((self.root / "AGENTS.md").exists())

    def test_write_root_refuses_tracked_file(self):
        make_repo(self.root, None, {"AGENTS.md": "<!-- generated by workspace-map; do not edit -->\n", ".gitignore": "*/\n"})
        make_repo(self.root / "child", "https://github.com/acme/child")
        result = self.build("--write-root", ok=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("tracks", result.stderr)
        self.assertFalse((self.root / "CLAUDE.md").exists())
        repos, _ = self.build_and_load()
        self.assertIn("child", repos)
        self.assertNotIn(".", repos)


    def test_root_config_entries_win_over_repo_hint(self):
        hint = {"README.md": "# R\n", ".workspace-map.toml": 'purpose = "Own."\ndo_not_edit = false\n'}
        make_repo(self.root / "live" / "tool", "https://github.com/acme/tool", hint)
        make_repo(self.root / "work" / "tool", "https://github.com/acme/tool", hint)
        (self.root / ".workspace-map.toml").write_text(
            'exclude = ["old/*"]\n[repo."live/tool"]\npurpose = "Live install."\ndo_not_edit = true\n'
            '[repo."live/tool".roles]\n"." = "cli"\n')
        make_repo(self.root / "old" / "x", "https://github.com/acme/x")
        repos, _ = self.build_and_load()
        self.assertEqual((repos["live/tool"]["purpose"], repos["live/tool"]["do_not_edit"]), ("Live install.", True))
        self.assertEqual((repos["work/tool"]["purpose"], repos["work/tool"]["do_not_edit"]), ("Own.", False))
        self.assertNotIn("old/x", repos)

    def index_lines(self):
        return (self.out / "INDEX.md").read_text().splitlines()

    def test_index_has_short_component_hints_on_the_repo_line(self):
        make_repo(self.root / "shop", "https://github.com/acme/shop", {
            "README.md": "# Shop\n\nShop sells widgets.\n",
            "web/package.json": json.dumps({"dependencies": {"react": "18"}}),
            "src/Api/Api.csproj": '<Project Sdk="Microsoft.NET.Sdk.Web"></Project>', "src/Api/Program.cs": "x",
            "a/A.csproj": "<Project/>", "b/B.csproj": "<Project/>"})
        self.build()
        shop = next(l for l in self.index_lines() if l.startswith("- shop"))
        self.assertEqual(shop, "- shop: Shop sells widgets. (a, b, Api)")
        self.assertFalse([l for l in self.index_lines() if l.startswith("  ")])
        self.assertIn("web | component | frontend javascript", self.map_md())

    def test_index_has_no_hint_for_a_repo_that_is_one_component(self):
        make_repo(self.root / "tool", "https://github.com/acme/tool", {
            "README.md": "# T\n\nTool.\n", "pyproject.toml": '[project]\nname = "tool"\n'})
        self.build()
        self.assertIn("- tool: Tool.", self.index_lines())

    def test_index_cuts_long_purpose_at_a_word(self):
        long = "Alpha beta gamma delta " * 12
        make_repo(self.root / "wordy", "https://github.com/acme/wordy", {"README.md": f"# W\n\n{long}\n"})
        self.build()
        line = next(l for l in self.index_lines() if l.startswith("- wordy"))
        purpose = line.split(": ", 1)[1]
        self.assertLessEqual(len(purpose), 80)
        self.assertTrue(purpose.endswith(("alpha", "beta", "gamma", "delta", "Alpha", "Beta", "Gamma", "Delta")), purpose)
        self.assertIn(long.strip()[:100], self.map_md().replace("  ", " "))

    def test_index_drops_no_purpose_text(self):
        make_repo(self.root / "bare", "https://github.com/acme/bare", {"main.py": "print(1)\n"})
        self.build()
        self.assertIn("- bare", self.index_lines())
        self.assertNotIn("no purpose found", "\n".join(self.index_lines()))
        self.assertIn("no purpose found", self.map_md())

    def test_index_prints_a_duplicate_purpose_once_and_keeps_flags(self):
        readme = {"README.md": "# L\n\nLibrary of lists.\n"}
        make_repo(self.root / "lib", "https://github.com/acme/lib", readme, date="2026-03-01T00:00:00")
        make_repo(self.root / "old" / "lib", "https://github.com/acme/lib", readme, date="2025-01-01T00:00:00")
        make_repo(self.root / "live", "https://github.com/acme/live", {
            "README.md": "# V\n\nLive copy.\n", ".workspace-map.toml": "do_not_edit = true\n"})
        make_repo(self.root / "gone", "https://github.com/acme/gone")
        self.build()
        subprocess.run(["rm", "-rf", str(self.root / "gone")], check=True)
        self.build()
        lines = self.index_lines()
        self.assertEqual(sum("Library of lists." in l for l in lines), 1)
        self.assertIn("- lib: Library of lists. [duplicate of old/lib]", lines)
        self.assertIn("- old/lib [duplicate of lib]", lines)
        self.assertIn("- live: Live copy. [do not edit]", lines)
        self.assertIn("- gone [missing; clone from https://github.com/acme/gone]", lines)

    def test_index_keeps_a_duplicate_purpose_that_differs_from_its_twin(self):
        make_repo(self.root / "lib", "https://github.com/acme/lib", {"main.py": "x"})
        make_repo(self.root / "old" / "lib", "https://github.com/acme/lib", {"README.md": "# L\n\nLists.\n"})
        make_repo(self.root / "s", "https://github.com/acme/s")
        make_repo(self.root / "s2", "https://github.com/acme/s")
        (self.root / ".workspace-map.toml").write_text(
            '[repo."s"]\npurpose = "Edit here."\n[repo."s2"]\npurpose = "Never edit; use s."\n')
        self.build()
        lines = self.index_lines()
        self.assertIn("- old/lib: Lists. [duplicate of lib]", lines)
        self.assertIn("- s: Edit here. [duplicate of s2]", lines)
        self.assertIn("- s2: Never edit; use s. [duplicate of s]", lines)

    def test_short_keeps_text_that_fits_the_limit_exactly(self):
        sys.path.insert(0, str(BUILD.parent))
        try:
            from build import short
        finally:
            sys.path.pop(0)
        text = "x" * 75 + " abcd"
        self.assertEqual(short(text), text)
        self.assertEqual(short("x" * 75 + " abcd efgh"), "x" * 75 + " abcd")

    def test_index_keeps_systems_and_rules(self):
        make_repo(self.root / "a", "https://github.com/acme/a")
        make_repo(self.root / "b", "https://github.com/acme/b")
        self.build("--write-root")
        agents = (self.root / "AGENTS.md").read_text()
        self.assertIn("- github.com/acme: a, b", agents)
        self.assertIn("## Working in another repo", agents)

    def test_excluded_folder_of_many_repos_keeps_index_small(self):
        for i in range(50):
            (self.root / "corpus" / "sources" / str(i) / ".git").mkdir(parents=True)
        make_repo(self.root / "app", "https://github.com/acme/app")
        config = Path(self.tmp.name) / "config.toml"
        config.write_text('exclude = ["corpus"]\n')
        self.build("--config", str(config))
        repos, _ = self.load()
        self.assertEqual(list(repos), ["app"])
        self.assertLess(len((self.out / "INDEX.md").read_text().splitlines()), 15)
        self.assertNotIn("corpus", self.map_md())


    def test_unreadable_folder_is_skipped(self):
        make_repo(self.root / "a", "https://github.com/acme/a")
        locked = self.root / "a" / "locked"
        locked.mkdir()
        locked.chmod(0)
        try:
            repos, _ = self.build_and_load()
        finally:
            locked.chmod(0o755)
        self.assertIn("a", repos)

    def test_previous_map_of_another_root_is_ignored(self):
        make_repo(self.root / "first", "https://github.com/acme/first")
        self.build()
        self.root = Path(self.tmp.name) / "elsewhere" / "work"
        make_repo(self.root / "second", "https://github.com/acme/second")
        repos, _ = self.build_and_load()
        self.assertEqual(list(repos), ["second"])

    def test_moved_repo_is_not_missing_or_duplicate(self):
        make_repo(self.root / "old", "https://github.com/acme/app")
        self.build()
        (self.root / "old").rename(self.root / "new")
        repos, data = self.build_and_load()
        self.assertEqual(list(repos), ["new"])
        self.assertEqual(data["duplicates"], [])

    def test_remote_credentials_never_written(self):
        make_repo(self.root / "a", "https://alice:s3cretTOKEN@github.com/acme/a.git")
        self.build("--write-root")
        repos, _ = self.load()
        self.assertEqual(repos["a"]["remote"], "https://github.com/acme/a.git")
        for f in [self.out / n for n in ("MAP.md", "INDEX.md", "map.json")] + [self.root / "AGENTS.md"]:
            self.assertNotIn("s3cretTOKEN", f.read_text(), f)

    def test_roles_not_guessed_from_loose_text(self):
        make_repo(self.root / "r", None, {
            "tests/package.json": json.dumps({"dependencies": {"express": "4"}}),
            "py/pyproject.toml": '[project]\nname = "x"\ndescription = "flask-free scripts"\n',
            "both/package.json": json.dumps({"dependencies": {"react": "18", "express": "4"}}),
            "web/pyproject.toml": '[project]\nname = "y"\ndependencies = ["flask>=3"]\n',
        })
        repos, _ = self.build_and_load()
        roles = {c["path"]: c["role"] for c in repos["r"]["components"]}
        self.assertEqual(roles, {"tests": "tests", "py": "library", "both": "unknown", "web": "backend"})

    def test_agents_state_sets_default_output(self):
        make_repo(self.root / "a", "https://github.com/acme/a")
        state = Path(self.tmp.name) / "state"
        self.build(env=dict(os.environ, AGENTS_STATE=str(state)))
        self.assertTrue((state / "work" / "workspace-map" / "map.json").is_file())

    def test_write_root_refuses_file_tracked_by_enclosing_repo(self):
        outer = Path(self.tmp.name) / "outer"
        make_repo(outer, None, {"work/AGENTS.md": "<!-- generated by workspace-map; do not edit -->\n"})
        self.root = outer / "work"
        result = self.build("--write-root", ok=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("tracks", result.stderr)

    def test_wrong_shaped_pyproject_has_no_dependencies(self):
        make_repo(self.root / "r", None, {
            "a/pyproject.toml": '[project]\ndependencies = "flask"\n',
            "b/pyproject.toml": 'project = "x"\n[tool]\npoetry = "x"\n',
            "c/pyproject.toml": '[project]\ndependencies = [1]\n',
        })
        repos, _ = self.build_and_load()
        self.assertEqual({c["path"]: c["role"] for c in repos["r"]["components"]},
                         {"a": "library", "b": "library", "c": "library"})

    def test_remote_credentials_stripped_in_every_form(self):
        make_repo(self.root / "up", "HTTPS://bob:SECRET1@example.com/acme/up.git")
        make_repo(self.root / "at", "https://alice:p@ssSECRET2@example.com/acme/at.git")
        make_repo(self.root / "scp", "git@example.com:acme/scp.git")
        repos, _ = self.build_and_load()
        self.assertEqual(repos["up"]["remote"], "HTTPS://example.com/acme/up.git")
        self.assertEqual(repos["at"]["remote"], "https://example.com/acme/at.git")
        self.assertEqual(repos["scp"]["remote"], "git@example.com:acme/scp.git")
        self.assertNotIn("SECRET", self.map_md())

    def test_map_md_one_entry_per_line(self):
        make_repo(self.root / "shop", "https://github.com/acme/shop", {
            "README.md": "# Shop\n\nA long\nwrapped first sentence. Second.\n",
            "web/package.json": json.dumps({"dependencies": {"vue": "3"}}),
            "docs/guide.md": "# Guide\n",
        })
        self.build()
        lines = [l for l in self.map_md().splitlines() if l and not l.startswith("#")]
        kinds = [l.split(" | ")[1] for l in lines]
        self.assertEqual(sorted(kinds), ["component", "doc", "doc", "repo"])
        for line in lines:
            self.assertTrue(line.startswith("shop"), line)
        self.assertIn("A long wrapped first sentence.", self.map_md())


if __name__ == "__main__":
    unittest.main()
