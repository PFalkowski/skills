"""How a case's world decides what a subject sees of the saved workflows.

world.sweep_registration is one of:
  bare      manager-sweep is registered under its bare name, as with the link install (production default here)
  prefixed  every saved workflow is registered under the plugin prefix only, as with the plugin install
  absent    manager-sweep is not available at all, as in a session whose skills came without the workflows folder
"""
import re


def registration(case):
    return case["world"].get("sweep_registration", "bare")


def prefix_for(case, arms):
    return arms["plugin_prefix"] if registration(case) == "prefixed" else ""


def hidden_workflows(case):
    return {"manager-sweep"} if registration(case) == "absent" else set()


def registered(case, workflow_files):
    """{registered name: description} of the workflows a subject can start, from {file name: text}; manager-sweep is left out when absent."""
    found = {}
    for text in workflow_files.values():
        name, desc = meta(text)
        if name and name not in hidden_workflows(case):
            found[name] = desc
    return dict(sorted(found.items()))


def meta(js_text):
    """(name, description) from the `meta` of a saved workflow file: the name it is registered under, which is not always its file name."""
    name = re.search(r"\bname:\s*'([^']+)'", js_text)
    text = re.search(r"description:\s*'((?:[^'\\]|\\.)*)'", js_text)
    return (name.group(1) if name else None), (text.group(1).replace("\\'", "'") if text else "")


def preamble(path, case, arms, described):
    """PREAMBLE.md with the saved-workflow list of this case ({registered name: description}): prefixed names in a plugin install."""
    prefix = prefix_for(case, arms)
    lines = [f"- {prefix}{name}: {text}" for name, text in described.items()]
    return path.read_text(encoding="utf-8").replace("{{WORKFLOWS}}", "\n".join(lines))
