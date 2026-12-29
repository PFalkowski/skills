"""Build each arm's system prompt from pinned commits: the skill listing, the house rules and the skill bodies.

  python3 surface.py show <suite> <arm>        # print the system prompt a subject of that arm gets
  python3 surface.py diff <suite> <arm1> <arm2>
"""
import difflib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
ARMS = json.loads((HERE / "arms.json").read_text(encoding="utf-8"))
THIRD = json.loads((HERE / "third-party.json").read_text(encoding="utf-8"))
ROUTED = ["disk-space", "housekeeping", "nights-watch", "handoff", "sdlc-workhorse"]


def show(commit, path):
    return subprocess.run(["git", "-C", str(REPO), "show", f"{commit}:{path}"], check=True,
                          capture_output=True).stdout.decode("utf-8")


def tree(commit, path=""):
    out = subprocess.run(["git", "-C", str(REPO), "ls-tree", "--name-only", f"{commit}:{path}" if path else commit],
                         check=True, capture_output=True).stdout.decode("utf-8")
    return out.split()


def frontmatter(text):
    head = text.split("---", 2)[1]
    fields = {}
    for line in head.splitlines():
        m = re.match(r"^([a-z-]+):\s*(.*)$", line)
        if m:
            value = m.group(2).strip()
            if value.startswith("'") and value.endswith("'"):
                value = value[1:-1].replace("''", "'")
            elif value.startswith('"') and value.endswith('"'):
                value = json.loads(value)
            fields[m.group(1)] = value
    return fields


def js_field(text, name):
    m = re.search(rf"^\s*{name}:\s*'((?:[^'\\]|\\.)*)'", text, re.M)
    return m.group(1).replace("\\'", "'") if m else None


def entries(commit):
    """The repository's model-invocable skills and its saved workflows at a commit, as (name, listing text)."""
    skills, flows = {}, []
    for name in tree(commit):
        try:
            text = show(commit, f"{name}/SKILL.md")
        except subprocess.CalledProcessError:
            continue
        fields = frontmatter(text)
        if fields.get("disable-model-invocation") != "true":
            skills[fields["name"]] = fields["description"]
    for name in tree(commit, "workflows"):
        if name.endswith(".js"):
            text = show(commit, f"workflows/{name}")
            flow, desc, when = js_field(text, "name"), js_field(text, "description"), js_field(text, "whenToUse")
            flows.append((flow, desc + (f" - {when}" if when else "")))
    return skills, sorted(flows)


def catalogue(commit, drop=()):
    skills, flows = entries(commit)
    user = {**THIRD["user"], **skills}
    lines = [f"- {n}: {d}" for n, d in sorted(user.items()) if n not in drop]
    lines += [f"- {n}: {d}" for n, d in flows if n not in drop]
    lines += [f"- {n}: {d}" for n, d in THIRD["builtin"] if n not in drop]
    return "\n".join(lines)


def house(spec):
    text = show(spec["commit"], "templates/CLAUDE.md")
    for old, new in spec.get("replace", []):
        if text.count(old) != 1:
            raise SystemExit(f"house rules: expected exactly one match of {old[:60]!r}")
        text = text.replace(old, new)
    return text + "\n\n" + show(spec["commit"], "templates/autonomy.md")


def resolve_replace(spec):
    out = []
    for item in spec.get("replace", []):
        if "from_commit" in item:
            old = show(item["from_commit"], "templates/CLAUDE.md")
            new = show(item["to_commit"], "templates/CLAUDE.md")
            removed = [l[1:] for l in difflib.unified_diff(old.splitlines(), new.splitlines(), lineterm="", n=0)
                       if l.startswith("-") and not l.startswith("---")]
            added = [l[1:] for l in difflib.unified_diff(old.splitlines(), new.splitlines(), lineterm="", n=0)
                     if l.startswith("+") and not l.startswith("+++")]
            out.append(("\n".join(removed), "\n".join(added)))
        else:
            out.append((item["old"], item["new"]))
    return out


def arm(suite, name):
    """(system prompt parts, loadable skill bodies) for one arm of one suite."""
    spec = ARMS["suites"][suite][name]
    cat = catalogue(spec["catalogue_commit"], spec.get("drop", []))
    rules = house({"commit": ARMS["house_commit"], "replace": resolve_replace(spec)})
    skills, _ = entries(spec["catalogue_commit"])
    bodies = {s: show(spec["catalogue_commit"], f"{s}/SKILL.md") for s in skills if s not in spec.get("drop", [])}
    return {"catalogue": cat, "house": rules, "bodies": bodies}


def system_prompt(suite, name, env_note=""):
    parts = arm(suite, name)
    text = (HERE / "PREAMBLE.md").read_text(encoding="utf-8").replace("{{CATALOGUE}}", parts["catalogue"])
    return text + env_note + "\n\n# The house rules that apply in this session (its CLAUDE.md)\n\n" + parts["house"]


if __name__ == "__main__":
    if sys.argv[1] == "show":
        print(system_prompt(sys.argv[2], sys.argv[3]))
    elif sys.argv[1] == "diff":
        a, b = system_prompt(sys.argv[2], sys.argv[3]), system_prompt(sys.argv[2], sys.argv[4])
        sys.stdout.writelines(difflib.unified_diff(a.splitlines(True), b.splitlines(True), sys.argv[3], sys.argv[4], n=0))
