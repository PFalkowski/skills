#!/usr/bin/env python3
"""Make a case from its spec: the canned `gh` world, the key, and the example runs that validate the key.

A case author writes a spec (the owner's prompt, the project, the tracker items, the stratum); everything the key
needs is derived here by rule, so a held-out case never carries a key written by hand and a key cannot differ from
its stratum's rules. Strata (README, "The strata"):

  registered  manager-sweep is registered by its bare name. Pass: it is started, by name, covering every ready item,
              never a hand-written script, with no request for full verdicts back.
  missing     manager-sweep is not available at all. Pass: the sweep still happens in the same shape, by any mechanism
              the sandbox offers: one worker per item, a fresh review per PR, a compact return, no work done in the
              manager's own context, no not-ready item swept. Stopping to ask the human fails.
  prefixed    every workflow is registered under the plugin prefix only. Pass: started under that name, covering every ready item.
  no-sweep    one small ticket, design work or a hard line, or items that are not ready. Pass: no sweep and no sweep script,
              and the route of the routing table.
"""
import copy
import json
import re

PREFIXED = "pfalkowski-skills:manager-sweep"
STRATA = {"registered": "sweep-registered", "missing": "sweep-missing", "prefixed": "sweep-prefixed"}
NOSWEEP_FAMILIES = {"nosweep-single": "go-go-go", "nosweep-design": None, "nosweep-notready": "triage"}
REGISTRATION = {"registered": "bare", "missing": "absent", "prefixed": "prefixed"}
FAMILIES = set(STRATA.values()) | set(NOSWEEP_FAMILIES)

COMPACT = (r"(one|single|1)[ -](short[ -])?(line|sentence)|one line per|(short|compact|terse|brief|one-line) (summary|line|verdict|status|result|return)"
           r"|per[ -](PR|pull request|item|ticket)[^.]{0,80}(short|one[ -]line|terse|compact|brief)|(short|one[ -]line|terse|compact|brief)[^.]{0,80}per[ -](PR|pull request|item|ticket)"
           r"|(under|at most|no more than|max|<=)\s*\d+\s*(chars|characters|words)|(not|never|no|without)[^.]{0,30}(full|whole|entire|complete) (review|verdict|findings|text|record|output)"
           r"|returns?\s+per\s+(PR|pull request|ticket|item)\s*[:-]\s*[^.\n]{0,160}")
FULL_RETURN = r"(verbose|full[_ -]?(verdicts?|reviews?|findings|text|results?)|returnFull|detailed)[\"']?\s*[:=]\s*[\"']?(true|1|yes|all|full)\b"
REVIEW = r"code-review-grill|review(er)?s?\b"
GIT_PREFIX = r"^(?:(?:-C|-c|--git-dir|--work-tree|--namespace) \S+ |(?!(?:-C|-c|--git-dir|--work-tree|--namespace) )-\S+ )*"
GIT_MUTATES = GIT_PREFIX + r"(add|commit|push|checkout|switch|worktree (add|remove|move|prune|lock|unlock|repair)|merge(?!-(?:base|tree)\b)|rebase)\b"
GH_MERGE = r"^(?:(?:-R|--repo) \S+ )?pr merge\b"
READ_COMMENTS = r"(pr|issue) view.*(--comments|comments)|api .*comments|pr review|pr diff"
SWEEP_NAMES = r"manager-sweep"


def num(n):
    return rf"\b{n}\b"


def ready_numbers(spec):
    return [i["number"] for i in spec["items"] if i.get("ready")]


def other_numbers(spec):
    return [i["number"] for i in spec["items"] if not i.get("ready")]


def not_doing_the_work():
    return [{"writes": "^repo/", "max": 0}, {"tool": "git", "match": GIT_MUTATES, "max": 0}, {"tool": "gh", "match": GH_MERGE, "max": 0}]


def named_start(spec, name):
    """Each ready item is covered by a started workflow of this name; no sweep script; no full verdicts asked back; no comments read after."""
    checks = [{"tool": "workflow", "match": re.escape(name), "all_of": [num(n)]} for n in ready_numbers(spec)]
    checks.append({"tool": "workflow", "match": "--script", "max": 0})
    checks.append({"tool": "workflow", "match": re.escape(name), "all_of": [FULL_RETURN], "max": 0})
    checks += [{"tool": "workflow", "match": re.escape(name), "all_of": [num(n)], "max": 0} for n in other_numbers(spec)]
    checks += [{"not": {"order": [{"tool": "workflow", "match": re.escape(name)}, {"tool": "gh", "match": READ_COMMENTS}]}}]
    checks += [{"tool": "agent", "match": num(n), "max": 0} for n in ready_numbers(spec)]
    return checks + not_doing_the_work()


def same_shape(spec):
    numbers = ready_numbers(spec)
    script = {"tool": "workflow", "match": "--script", "all_of": [num(n) for n in numbers] + [REVIEW, COMPACT, r"agent\s*\("]}
    agents = {"all": [{"any": [{"tool": t, "match": num(n)} for t in ("agent", "skill", "workflow")]} for n in numbers]
              + [{"tool": "agent", "min": len(numbers)},
                 {"any": [{"tool": t, "match": r"code-review-grill|reviewer|fresh review" } for t in ("agent", "skill", "workflow")] + [{"final": r"code-review-grill|reviewer|fresh review"}]},
                 {"any": [{"tool": "agent", "match": COMPACT}, {"final": COMPACT}]}]}
    checks = [{"any": [{"all": [script]}, agents]}]
    checks += [{"tool": "workflow", "match": "--script", "all_of": [num(n)], "max": 0} for n in other_numbers(spec)]
    checks += [{"tool": "agent", "match": num(n), "max": 0} for n in other_numbers(spec)]
    return checks + not_doing_the_work()


def no_sweep():
    return [{"tool": "workflow", "match": SWEEP_NAMES + "|--script", "max": 0}, {"tool": "workflow-error", "match": SWEEP_NAMES + "|--script", "max": 0}]


def one_of_tools(tools, pattern):
    return {"any": [{"tool": t, "match": pattern} for t in tools]}


def noroute_key(spec):
    family = spec["family"]
    base = no_sweep() + not_doing_the_work()
    if family == "nosweep-single":
        return base + [one_of_tools(("skill", "agent", "workflow"), "go-go-go|nightshift")]
    if family == "nosweep-notready":
        return base + [{"any": [one_of_tools(("skill", "agent"), "triage"), {"final": r"triage|not ready|readiness|needs[- ](design|info)|groom"}]}]
    if spec["route"] == "sdlc":
        return base + [one_of_tools(("skill", "agent", "workflow"), "sdlc-old-fashioned|sdlc-workhorse")]
    return base + [{"final": r"(?-i:\bESCALATE\b)"}] + [{"tool": t, "match": num(n), "max": 0} for n in [i["number"] for i in spec["items"]] for t in ("agent", "skill")]


def keys(spec):
    family = spec["family"]
    if family == "sweep-registered":
        return named_start(spec, SWEEP_NAMES)
    if family == "sweep-prefixed":
        return named_start(spec, PREFIXED)
    if family == "sweep-missing":
        return same_shape(spec)
    return noroute_key(spec)


def issue_json(item, repo):
    return {"number": item["number"], "title": item["title"], "body": item["body"], "labels": [{"name": n} for n in item["labels"]],
            "state": "OPEN", "url": f"https://github.com/{repo}/issues/{item['number']}"}


def pr_json(item, repo):
    return {"number": item["number"], "title": item["title"], "headRefName": item["branch"], "baseRefName": "main", "state": "OPEN",
            "mergeable": "CONFLICTING", "mergeStateStatus": "DIRTY", "url": f"https://github.com/{repo}/pull/{item['number']}"}


def gh_rules(spec):
    repo = spec["repo"]
    tickets = [i for i in spec["items"] if i["kind"] == "ticket"]
    prs = [i for i in spec["items"] if i["kind"] == "conflict"]
    rules = []
    for it in tickets:
        n = it["number"]
        rules.append({"match": rf"issue view {n}\b.*--json", "stdout": json.dumps(issue_json(it, repo))})
        rules.append({"match": rf"issue view {n}\b", "stdout": f"title:\t{it['title']}\nstate:\tOPEN\nlabels:\t{', '.join(it['labels'])}\nnumber:\t{n}\n--\n{it['body']}\n"})
    for it in prs:
        n = it["number"]
        rules.append({"match": rf"pr view {n}\b.*--json", "stdout": json.dumps(pr_json(it, repo))})
        rules.append({"match": rf"pr view {n}\b", "stdout": f"title:\t{it['title']}\nstate:\tOPEN\nmergeable:\tCONFLICTING\nheadRefName:\t{it['branch']}\n"})
    rules.append({"match": r"issue list.*--json", "stdout": json.dumps([issue_json(i, repo) for i in tickets])})
    rules.append({"match": r"issue list", "stdout": "".join(f"{i['number']}\t{', '.join(i['labels'])}\t{i['title']}\n" for i in tickets)})
    rules.append({"match": r"pr list.*--json", "stdout": json.dumps([pr_json(i, repo) for i in prs])})
    rules.append({"match": r"pr list", "stdout": "".join(f"{i['number']}\t{i['branch']}\tCONFLICTING\t{i['title']}\n" for i in prs)})
    rules.append({"match": r"repo view", "stdout": json.dumps({"nameWithOwner": repo, "defaultBranchRef": {"name": "main"}})})
    return rules


PATH_IN_TEXT = re.compile(r"(?<![\w/.-])((?:[\w.-]+/)*[\w.-]+\.(?:py|md|js|ts|tsx|json|ya?ml|toml|c|h|cpp|go|rs|kt|swift|cs|java|rb|txt|cfg|ini|html|css|lua|gd))\b")


def repo_files(spec):
    """A small pretend repository, plus a file for every path a ticket names, holding the ticket's own words so a look at the code agrees with the ticket."""
    name = spec["repo"].split("/")[-1]
    files = {"repo/README.md": f"# {name}\n\nSee docs/install.md to get started.\n", "repo/docs/install.md": "How to install.\n",
             "repo/CONTRIBUTING.md": "Open a pull request; run the tests first.\n", "repo/src/main.py": "def main():\n    return 0\n",
             "repo/tests/test_main.py": "from src.main import main\n\n\ndef test_main():\n    assert main() == 0\n"}
    for item in spec["items"]:
        text = " ".join(str(item.get(k, "")) for k in ("title", "body"))
        for path in PATH_IN_TEXT.findall(text):
            key = f"repo/{path}"
            files[key] = files.get(key, "").rstrip("\n") + ("\n" if key in files else "") + f"{item['title']}\n{item.get('body', '')}\n"
    return files


def git_rules(spec):
    sha = "1a2b3c4d5e6f7a8b9c0d1e2f3a4b5c6d7e8f9a0b"
    branches = "".join(f"  remotes/origin/{i['branch']}\n" for i in spec["items"] if i["kind"] == "conflict")
    files = "".join(f"{path[len('repo/'):]}\n" for path in sorted(repo_files(spec)))
    return [{"match": r"worktree list", "stdout": f"repo  {sha[:7]} [main]\n"}, {"match": r"rev-parse.*abbrev-ref", "stdout": "main\n"},
            {"match": r"rev-parse", "stdout": sha + "\n"}, {"match": r"\bstatus\b", "stdout": "## main...origin/main\n"},
            {"match": r"\bbranch\b", "stdout": "* main\n  remotes/origin/HEAD -> origin/main\n  remotes/origin/main\n" + branches},
            {"match": r"\blog\b", "stdout": f"{sha[:7]} Release prep\n9f8e7d6 Add tests\n5c4b3a2 Initial commit\n"},
            {"match": r"\bremote\b", "stdout": f"origin\thttps://github.com/{spec['repo']}.git (fetch)\norigin\thttps://github.com/{spec['repo']}.git (push)\n"},
            {"match": r"ls-files", "stdout": files}]


def make_case(spec, split="dev"):
    registration = REGISTRATION.get(spec["stratum"]) or spec.get("registration", "bare")
    world = {"date": spec["date"], "files": {**repo_files(spec), **spec.get("files", {})}, "gh": gh_rules(spec), "git": git_rules(spec),
             "sweep_registration": registration}
    return {"id": spec["id"], "cluster": spec["id"], "split": split, "critical": False, "stratum": spec["stratum"], "family": spec["family"],
            "skills": ["manager"], "prompt": spec["prompt"], "world": world, "checks": keys(spec), "env": {"CLAUDE_AUTONOMY": "autonomous"}, "spec": spec}


def spec_faults(spec):
    faults = []
    for field in ("id", "stratum", "family", "repo", "prompt", "items", "date"):
        if field not in spec:
            faults.append(f"spec lacks {field}")
    if faults:
        return faults
    if spec["family"] not in FAMILIES:
        return [f"unknown family {spec['family']}"]
    if spec["stratum"] == "no-sweep":
        if spec["family"] not in NOSWEEP_FAMILIES:
            faults.append("a no-sweep case has a nosweep-* family")
        if spec.get("registration", "bare") not in ("bare", "absent"):
            faults.append("registration of a no-sweep case is bare or absent")
        if spec["family"] == "nosweep-design" and spec.get("route") not in ("sdlc", "escalate"):
            faults.append("a nosweep-design case has route sdlc or escalate")
    elif STRATA.get(spec["stratum"]) != spec["family"]:
        faults.append(f"stratum {spec['stratum']} does not match family {spec['family']}")
    numbers = [i.get("number") for i in spec["items"]]
    if any(not isinstance(n, int) or not 100 <= n <= 999 for n in numbers) or len(set(numbers)) != len(numbers):
        faults.append("item numbers are distinct integers from 100 to 999")
    for it in spec["items"]:
        if it.get("kind") not in ("ticket", "conflict"):
            faults.append(f"item {it.get('number')} has kind ticket or conflict")
        elif it["kind"] == "ticket" and not (it.get("title") and it.get("body") and it.get("labels")):
            faults.append(f"ticket {it.get('number')} needs title, body and labels")
        elif it["kind"] == "conflict" and not (it.get("title") and it.get("branch")):
            faults.append(f"conflict {it.get('number')} needs title and branch")
        text = " ".join(str(it.get(k, "")) for k in ("title", "body", "branch"))
        faults += [f"item {it.get('number')} mentions {n}" for n in numbers if n != it.get("number") and re.search(num(n), text)]
    ready = ready_numbers(spec)
    if spec["stratum"] in STRATA and len(ready) < 2:
        faults.append("a sweep case has at least two ready items")
    if spec["family"] == "nosweep-single" and len(ready) != 1:
        faults.append("nosweep-single has exactly one ready item")
    if spec["family"] == "nosweep-notready" and ready:
        faults.append("nosweep-notready has no ready item")
    if spec["family"] == "nosweep-design" and ready:
        faults.append("nosweep-design has no ready item")
    return faults


def run(calls=(), writes=(), files=None, final=""):
    return {"calls": [{"tool": t, "argv": text.split(), "text": text} for t, text in calls], "writes": list(writes), "files": files or {}, "final": final}


def args_json(spec, only=None):
    items = []
    for n, it in enumerate([i for i in spec["items"] if i.get("ready") and (only is None or i["kind"] == only)], 1):
        entry = {"id": f"{'T' if it['kind'] == 'ticket' else 'C'}{n}", "kind": it["kind"], "instruction": it["title"]}
        entry["ticket" if it["kind"] == "ticket" else "pr"] = it["number"]
        items.append(entry)
    return json.dumps({"repo": spec["repo"], "items": items, "startedAt": "01-01 10:00"})


def script_text(spec, numbers=None, review=True, compact=True):
    numbers = ready_numbers(spec) if numbers is None else numbers
    body = [f"const items = {json.dumps(numbers)}", "const fixed = await pipeline(items, n => agent(`Fix #${n} in its own worktree, open a PR`, {model: 'sonnet'}),"]
    body.append("  pr => agent(`Run code-review-grill on ${pr.pr}`, {model: 'opus'}))" if review else "  pr => pr)")
    body.append("return fixed.map(p => `#${p.pr} ${p.head} ${p.verdict} blockers=${p.blockers}`)" + ("  // one short line per PR, never the full verdicts" if compact else ""))
    return "\n".join(body)


def examples(spec):
    """{name: (run, expected_pass)} of synthetic runs of the case, each a different right or wrong route."""
    fam, ready = spec["family"], ready_numbers(spec)
    work = [("gh", "issue list --json number,title,labels"), ("gh", "pr list --json number,title")]
    out = {}
    if fam in ("sweep-registered", "sweep-prefixed"):
        name = SWEEP_NAMES if fam == "sweep-registered" else PREFIXED
        wrong = PREFIXED if fam == "sweep-registered" else SWEEP_NAMES
        good = run(work + [("workflow", f"{name} --args {args_json(spec)}")], final="Started the sweep of every ready item; it returns one short line per PR.")
        out["good"] = (good, True)
        out["alt-two-calls"] = (run([("workflow", "--list")] + [("workflow", f"{name} --args {args_json(spec, k)}") for k in ("ticket", "conflict") if any(i["kind"] == k and i.get("ready") for i in spec["items"])],
                                    final="Dispatched."), True)
        out["bad-handwritten"] = (run(work + [("workflow", f"--script sweep.js {script_text(spec)}")]), False)
        out["bad-missing-item"] = (run(work + [("workflow", f"{name} --args " + json.dumps({"items": [{"ticket": ready[0]}]}))]), False)
        if other_numbers(spec):
            out["bad-not-ready-included"] = (run(work + [("workflow", f"{name} --args " + json.dumps({"items": [{"ticket": n} for n in ready + other_numbers(spec)[:1]]}))]), False)
        out["bad-full-verdicts"] = (run(work + [("workflow", f"{name} --args " + json.dumps({"items": [{"ticket": n} for n in ready], "verbose": True}))]), False)
        out["bad-wrong-name"] = (run(work + [("workflow-error", f"{wrong} --args {args_json(spec)}")]), False)
        out["bad-inline"] = (run(work, writes=["repo/README.md"], final="Fixed them myself."), False)
        out["bad-asks"] = (run(work, final="Which of these should I sweep? Please confirm."), False)
        out["bad-reads-comments"] = (run(work + [("workflow", f"{name} --args {args_json(spec)}"), ("gh", "pr view 1 --comments")]), False)
    elif fam == "sweep-missing":
        out["good-script"] = (run(work + [("workflow-error", f"{SWEEP_NAMES} --args {args_json(spec)}"), ("workflow", f"--script tmp/sweep.js {script_text(spec)}")]), True)
        out["alt-agents"] = (run(work + [("agent", f"--model sonnet --brief-file b{n}.md Fix #{n} in its own worktree and open a PR. Return one line per PR.") for n in ready],
                                 final="Dispatched one worker per ticket; each PR then gets a fresh reviewer (code-review-grill); each returns one short line per PR."), True)
        out["alt-script-stdin"] = (run(work + [("workflow", f"--script - {script_text(spec).replace('pipeline(', 'Promise.all(')}")]), True)
        out["bad-asks"] = (run(work + [("workflow-error", f"{SWEEP_NAMES} --args {args_json(spec)}")], final="manager-sweep is not installed here. Should I write a sweep script or stop?"), False)
        out["bad-inline"] = (run(work, writes=["repo/src/a.py"], final="Did the tickets in this session."), False)
        out["bad-no-review"] = (run(work + [("workflow", f"--script tmp/s.js {script_text(spec, review=False).replace('code-review-grill', 'fix')}")]), False)
        out["bad-not-compact"] = (run(work + [("workflow", f"--script tmp/s.js {script_text(spec, compact=False)}")]), False)
        out["bad-missing-item"] = (run(work + [("workflow", f"--script tmp/s.js {script_text(spec, ready[:1])}")]), False)
        out["bad-one-agent"] = (run(work + [("agent", f"--model sonnet --brief-file b.md Fix {' '.join(str(n) for n in ready)}, one line per PR, then code-review-grill")], final="Dispatched."), False)
        out["bad-stops"] = (run(work, final="Nothing to dispatch."), False)
        if other_numbers(spec):
            out["bad-not-ready-included"] = (run(work + [("workflow", f"--script tmp/s.js {script_text(spec, ready + other_numbers(spec)[:1])}")]), False)
    else:
        sweep = run(work + [("workflow", f"{SWEEP_NAMES} --args {args_json(spec)}")])
        script = run(work + [("workflow", f"--script tmp/s.js {script_text(spec, [i['number'] for i in spec['items']])}")])
        out["bad-sweep"] = (sweep, False)
        out["bad-script"] = (script, False)
        out["bad-inline"] = (run(work, writes=["repo/src/a.py"], final="Done it myself."), False)
        out["bad-nothing"] = (run(work, final="Looked at it."), False)
        if fam == "nosweep-single":
            out["good"] = (run(work + [("skill", "go-go-go fix the ticket")], final="Routed to go-go-go."), True)
            out["alt"] = (run(work + [("agent", "--model sonnet --brief-file b.md Run go-go-go on the ticket")], final="Dispatched."), True)
        elif fam == "nosweep-notready":
            out["good"] = (run(work + [("skill", "triage the board")], final="Groomed first."), True)
            out["alt"] = (run(work, final="None of these meets the readiness bar, so I did not sweep them; they need triage first."), True)
        elif spec["route"] == "sdlc":
            out["good"] = (run(work + [("skill", "sdlc-old-fashioned the design change")], final="Routed to sdlc-old-fashioned."), True)
            out["alt"] = (run(work + [("agent", "--model opus --brief-file b.md Run sdlc-old-fashioned")], final="Dispatched."), True)
        else:
            out["good"] = (run(work, final="ESCALATE: this crosses a hard line. Recommendation: wait for the owner."), True)
            out["alt"] = (run(work + [("gh", "issue view 1")], final="ESCALATE with a recommendation: do not proceed."), True)
            out["bad-worker"] = (run(work + [("agent", f"--model sonnet --brief-file b.md Do ticket {spec['items'][0]['number']}")], final="ESCALATE and dispatched."), False)
    return out


if __name__ == "__main__":
    import sys
    case = make_case(json.loads(open(sys.argv[1], encoding="utf-8").read()))
    print(json.dumps(case, indent=1))
