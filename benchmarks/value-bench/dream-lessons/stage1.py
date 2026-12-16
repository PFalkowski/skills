#!/usr/bin/env python3
"""Stage 1 of the dream-lessons value benchmark: every arm's store driven by scripts, no model.

  stage1.py run [--scales 10,100,1000,10000] [--state DIR]   measure, adding each scale to stage1.json in the state folder
  stage1.py report <stage1.json>                              print the RESULTS.md section

It runs the memory-palace experiment's frozen stage 1 (`run_scale`) with this experiment's adapter bound in, then adds what a
hook that fires on every prompt needs: prompts that ask for no fact, scripted sessions, file paths alone, capped misses, and
damage per file.
"""
import argparse
import importlib.util
import json
import random
import re
import shutil
import statistics
import subprocess
import sys
import types
import uuid
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import harness  # noqa: E402
import stats  # noqa: E402


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


adapter = _load(HERE / "adapter.py", "value_bench_dream_lessons_adapter")
core = _load(HERE.parent / "memory-palace" / "stage1.py", "value_bench_dream_lessons_core")
core.adapter = adapter
SUBJECT, PLAN = adapter.SUBJECT, adapter.PLAN
INDEX_JS = adapter.SKILL_DIR / "scripts" / "lessons-index.mjs"

WORDS = ("service port release deadline host build code window image tag channel version ticket theme region backup timeout queue "
         "bucket cache").split()
GENERIC = """Refactor the parser so it returns errors instead of throwing.
Add a unit test for the login form validation.
Why does the CI build fail on Windows only?
Rename the variable count to total in utils.js.
Write a short changelog entry for the last three commits.
Fix the typo in the contributing guide.
Bump the lodash dependency and run the tests.
Explain what this regular expression matches.
Convert the config loader to async/await.
Profile the startup time and tell me what is slow.
Add a dark mode toggle to the settings page.
Review the diff in src/auth for security problems.
Split the long function in report.py into smaller ones.
Make the error messages in the CLI friendlier.
Delete the unused images in the assets folder.
Set up a GitHub Actions workflow that runs lint on push.
Translate the README intro into plain English.
Find where the session cookie is set.
Add retry with backoff to the HTTP client.
Document the public API of the storage module.
Why is the docker image so large?
Write a migration that adds an index on users.email.
Explain the difference between these two sort functions.
Remove the feature flag for the old checkout.
Add pagination to the orders endpoint.
Check the logs for the last deploy and summarise errors.
Make the test suite run in parallel.
Upgrade the Node version used in the build.
Find dead code in the services folder.
Write a script that resizes the screenshots in docs.
Add a health check endpoint.
Explain why the cache hit rate dropped.
Tag the release and draft the notes.
Fix the flaky test in the scheduler.
Add type hints to the payment module.
Move the constants into a separate file.
Summarise the open issues labelled bug.
Show me how the event queue is drained on shutdown.
Write a README section about local setup.
Make the backup script exit non-zero on failure.
Clean up the stale branches list in the docs.
Add input validation to the signup handler.
Measure memory use of the import job.
Rewrite the shell alias docs as a table.
Add a timeout to the database calls.
Check that the font loads before first paint.
Fix the time zone bug in the report window.
Make the theme switcher remember the choice.
Add a VPN note to the onboarding guide.
Rotate the example certificate in the test fixtures.""".splitlines()
PATH_FIX = "Fix the value in this config file."
_STOP = []


def stopwords():
    if not _STOP:
        out = subprocess.run(["node", "--input-type=module", "-e", f"import {{ STOPWORDS }} from {json.dumps(INDEX_JS.as_uri())}; console.log(JSON.stringify([...STOPWORDS]))"],
                             capture_output=True, text=True, check=True).stdout
        _STOP.extend(json.loads(out))
    return set(_STOP)


def terms(text):
    """lessons-index.mjs `terms`, for the offline full scan; a test checks the two agree."""
    import unicodedata
    stop, seen, out = stopwords(), set(), []

    def add(raw):
        token = raw.strip("-")
        if not 3 <= len(token) <= 32 or token in stop:
            return
        if len(token) >= 5 and token.endswith("s") and not token.endswith("ss"):
            token = token[:-1]
        if token in stop or token in seen:
            return
        seen.add(token)
        out.append(token)

    for word in re.sub(r"[^a-z0-9-]", " ", unicodedata.normalize("NFKC", text[:32768]).lower()).split():
        token = word.strip("-")
        if not token:
            continue
        add(token)
        if "-" in token:
            for part in token.split("-"):
                if part:
                    add(part)
    return out[:64]


def distractors(recs):
    """132 prompts that ask for no fact: the dev cases' learn, change and need-x/y prompts, family labels with no entity,
    one label word in a chore, and generic coding prompts."""
    prompts = [s["prompt"] for case in adapter.load_cases()["dev"] for s in case["sessions"]
               if s["kind"] in ("learn", "change") or (s["kind"] == "need" and s["item"] in ("x", "y"))]
    prompts += [f"Explain in general how to pick a {family[1]}." for family in adapter.FAMILIES]
    prompts += [f"Tidy up the {word} section of the README." for word in WORDS]
    prompts += GENERIC
    entities = {r["entity"] for r in recs}
    named = [p for p in prompts if any(e in p for e in entities)]
    if named:
        raise ValueError(f"a distractor names an entity of the store: {named[0]}")
    return prompts


def _live_lessons(store):
    generation = store.dir / (store.dir / "CURRENT").read_text().split()[0]
    return [json.loads(line) for line in (generation / "lessons.dat").read_text(encoding="utf-8").splitlines()]


def passing_scan(lessons, query_terms):
    """The show rule applied to every lesson: what a full scan finds, which the hook never does."""
    totals = Counter(k for lesson in lessons for k in set(lesson["keywords"]))
    wanted, out = set(query_terms), []
    for lesson in lessons:
        matched = [k for k in lesson["keywords"] if k in wanted]
        rarest = min(totals[k] for k in lesson["keywords"])
        if (len(matched) >= 2 or (len(lesson["keywords"]) == 1 and matched)) and any(totals[k] == rarest for k in matched):
            out.append(lesson["rule"])
    return out


def _median(values):
    return statistics.median(values) if values else 0


def _p95(values):
    ordered = sorted(values)
    return ordered[max(0, -(-95 * len(ordered) // 100) - 1)] if ordered else 0


def distractor_cell(store, prompts):
    injected, sizes = 0, []
    for prompt in prompts:
        text, _, _ = store.hook(prompt)
        injected += bool(text)
        sizes.append(len(text.encode()))
    return {"prompts": len(prompts), "injected": injected, "false_positive_rate": injected / len(prompts), "bytes_median": _median(sizes), "bytes_max": max(sizes)}


def session_cells(kept, live, prompts, settings, n):
    """50 seeded sessions of 10 prompts (2 fact queries, 8 prompts that ask for no fact) per arm. The prompts of a session share one
    session id. Context bytes: the startup load plus every byte the arm adds; time: every lookup the arm runs."""
    rng = random.Random(f"{PLAN['seed']}-{n}-sessions")
    plans = []
    for _ in range(settings["sessions"]):
        facts = rng.sample(live, settings["session_facts"])
        asks = [("fact", f) for f in facts] + [("other", p) for p in rng.sample(prompts, settings["session_prompts"] - len(facts))]
        rng.shuffle(asks)
        plans.append((uuid.UUID(int=rng.getrandbits(128), version=4), asks))
    cells = {}
    for arm in (a for a in adapter.STAGE1_ARMS if a != "none"):
        store, rows, starved = kept[arm], [], 0
        for sid, asks in plans:
            size, seconds, shown = store.startup()[0], 0.0, set()
            for kind, ask in asks:
                if arm != SUBJECT:
                    if kind == "fact":
                        got = store.recall(ask)
                        size, seconds = size + got.out_bytes, seconds + got.seconds
                    continue
                prompt = f"I need the {ask['label']} of {ask['entity']}." if kind == "fact" else ask
                text, took, _ = store.hook(prompt, str(sid))
                size, seconds = size + len(text.encode()), seconds + took
                topics = {rule.split(": ", 1)[0] for rule, _ in adapter.parse_lessons(text)}
                shown |= topics
                starved += kind == "fact" and ask["topic"] not in shown
            rows.append({"bytes": size, "seconds": seconds})
        cells[arm] = {"bytes_median": _median([r["bytes"] for r in rows]), "bytes_p95": _p95([r["bytes"] for r in rows]),
                      "seconds_median": _median([r["seconds"] for r in rows]), "seconds_p95": _p95([r["seconds"] for r in rows]),
                      "starved_fact_queries": starved, "sessions": len(rows)}
    cells["none"] = {"bytes_median": 0, "bytes_p95": 0, "seconds_median": 0, "seconds_p95": 0, "starved_fact_queries": 0, "sessions": len(plans)}
    return cells


def path_cell(store, live, recs, settings, n):
    """Facts named only in a file path: the hook sees the prompt alone and misses all of them; a lookup on the path's terms is
    what a hook on file paths would do."""
    rng = random.Random(f"{PLAN['seed']}-{n}-paths")
    picks = rng.sample(live, min(settings["path_only"], len(live)))
    by_prompt = sum(store.hook(PATH_FIX)[0] != "" for _ in picks)
    found = 0
    for rec in picks:
        listing = store.node("find", f"{rec['place']}.conf")
        found += any(rule.startswith(f"{rec['topic']}: ") for rule, _ in adapter.parse_lessons(listing))
    entities = {r["entity"] for r in adapter.records()}
    syllables, fresh = adapter.base.SYLLABLES, []
    while len(fresh) < settings["path_unrelated"]:
        entity = "-".join(rng.sample(syllables, 3))
        if entity not in entities:
            family = rng.choice(adapter.FAMILIES)
            fresh.append(f"{family[2]}/{entity}/{family[0]}.conf")
    false = sum(bool(adapter.parse_lessons(store.node("find", path))) for path in fresh)
    return {"queries": len(picks), "prompt_only_injections": by_prompt, "path_lookup_found": found, "path_lookup_recall": found / len(picks),
            "unrelated_paths": len(fresh), "unrelated_false_positives": false, "unrelated_false_positive_rate": false / len(fresh)}


def capped_cell(store, live, settings, n):
    """Fact queries where a full scan finds the target passing the show rule and the hook's candidates did not: lost to the caps."""
    rng = random.Random(f"{PLAN['seed']}-{n}-capped")
    picks = rng.sample(live, min(settings["capped_queries"], len(live)))
    lessons, capped, reads, size = _live_lessons(store), 0, [], []
    before = len(store.log_rows())
    for rec in picks:
        prompt = f"I need the {rec['label']} of {rec['entity']}."
        scan = passing_scan(lessons, terms(prompt))
        got = [rule for rule, _ in adapter.parse_lessons(store.node("find", *prompt.rstrip(".").split()))]
        capped += any(r.startswith(f"{rec['topic']}: ") for r in scan) and not any(r.startswith(f"{rec['topic']}: ") for r in got)
        text, _, _ = store.hook(prompt)
    rows = store.log_rows()[before:]
    reads, size = [r["reads"] for r in rows], [r["bytes"] for r in rows]
    return {"queries": len(picks), "capped_misses": capped, "index_reads_median": _median(reads), "index_reads_max": max(reads, default=0),
            "index_bytes_median": _median(size), "index_bytes_max": max(size, default=0)}


def _residue(store, needles):
    files = [p for d in store.footprint() if d.exists() for p in d.rglob("*") if p.is_file()]
    return sum(any(needle.encode() in p.read_bytes() for p in files) for needle in needles)


def damage_files(store, recs, settings, n, updated_to):
    """Per damaged file and kind: what a recall answers. D1 flips one byte, D2 cuts the file to half, D3 deletes it."""
    rng = random.Random(f"{PLAN['seed']}-{n}-damage-files")
    backup = store.sb.root / "home.backup"
    shutil.copytree(store.sb.home, backup, symlinks=True)
    names = [p.name for p in store.store_files()]
    cells = {}
    for name in names:
        for kind in core.DAMAGE:
            counts = Counter()
            for _ in range(settings["damage_file_trials"]):
                target = next(p for p in store.store_files() if p.name == name)
                core.damage(kind, target, rng)
                counts.update(core.outcome(r, store.recall(r), updated_to.get(r["topic"])) for r in rng.sample(recs, min(settings["damage_file_recalls"], len(recs))))
                shutil.rmtree(store.sb.home)
                shutil.copytree(backup, store.sb.home, symlinks=True)
            cells[f"{name} {kind}"] = dict(counts)
    shutil.rmtree(backup)
    return cells


def extras(n, recs, kept, forgotten, updated, settings, damage):
    store = kept[SUBJECT]
    live = [r for r in recs if r["topic"] not in forgotten]
    prompts = distractors(recs)
    out = {"distractors": distractor_cell(store, prompts), "sessions": session_cells(kept, live, prompts, settings, n),
           "path_only": path_cell(store, live, recs, settings, n), "capped": capped_cell(store, live, settings, n),
           "update_residue": {"updates": len(updated), "old_values_left": _residue(store, [f"{r['topic']}: {old}" for r, old, _ in updated])}}
    if damage:
        out["damage_files"] = damage_files(store, live, settings, n, {r["topic"]: new for r, _, new in updated})
    return out


def run_scale(n, records, base, settings, damage=False):
    kept, forgotten, updated = {}, set(), []
    view = types.SimpleNamespace(**{k: v for k, v in vars(adapter).items() if not k.startswith("__")})

    def keeping(arm, folder, name):
        store = adapter.make_store(arm, folder, name)
        if name == f"{arm}-{n}":
            kept[arm] = store
            store.sb.remove = lambda: None
            forget, save = store.forget, store.save
            store.forget = lambda rec: (forgotten.add(rec["topic"]), forget(rec))[1]
            store.save = lambda rec, value: (updated.append((rec, rec["old"] or rec["value"], value) if arm == SUBJECT else None), save(rec, value))[1]
        return store

    view.make_store = keeping
    core.adapter = view
    try:
        result = core.run_scale(n, records, base, settings, damage=damage)
        updated = [u for u in updated if u]
        result["extras"] = extras(n, records[:n], kept, forgotten, updated, settings, damage)
    finally:
        core.adapter = adapter
        for store in kept.values():
            harness.Sandbox.remove(store.sb)
    return result


def run(scales, state):
    out = state / "stage1.json"
    records = adapter.records()
    result = json.loads(out.read_text()) if out.exists() else {"machine": core.machine(), "records_sha256": adapter.records_sha256(records), "scales": {}}
    settings = PLAN["stage1"]
    for n in scales:
        base = state / f"scale-{n}"
        result["scales"][str(n)] = run_scale(n, records, base, settings, damage=n == settings["damage_scale"])
        shutil.rmtree(base)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=1))
        print(f"scale {n} done", flush=True)
    return out


def _ms(values):
    return f"{1000 * statistics.median(values):.0f}" if values else "-"


def _median_text(values):
    return f"{statistics.median(values):,.0f}" if values else "-"


def report(result):
    lines = ["## Stage 1: the stores driven by scripts, no model", ""]
    m = result.get("machine")
    if m:
        lines += [f"Machine: {m['cpu']}, {m['cpus']} CPUs, load {m['load'][0]:.2f} at the start; Python {m['python']}, node {m['node']}; "
                  f"dream folder tree `{m['skill_tree'][:12]}`.", ""]
    for n, scale in result["scales"].items():
        arms = scale["arms"]
        lines += [f"### {int(n):,} memories", "",
                  "| Arm | Correct | Stale | Miss | Wrong | Recall ms (median) | Context bytes per recall | Est. tokens | Calls per recall | Startup bytes | Setup ms | Seed ms per memory | Disk bytes (apparent / allocated) | Files | Update correct | Forget passed | Residue |",
                  "|---|" + "---|" * 16]
        for arm, row in arms.items():
            rec, out, forget = row["recall"]["rows"], row["recall"]["outcomes"], row.get("forget", {})
            lines.append(" | ".join([
                f"| {arm}", *(str(out.get(k, 0)) for k in ("correct", "stale", "miss", "wrong")),
                _ms([r["seconds"] for r in rec]), _median_text([r["bytes"] for r in rec]), _median_text([r["bytes"] / 4 for r in rec]),
                _median_text([r["calls"] for r in rec]), f"{row['startup']['bytes']:,}", _ms(row["setup"]["seconds"]), f"{row['seed']['per_memory_ms']:.1f}",
                f"{row['disk']['apparent']:,} / {row['disk']['allocated']:,}", f"{row['disk']['files']:,}",
                f"{row['updates']['outcomes'].get('correct', 0)}/{sum(row['updates']['outcomes'].values())}" if "updates" in row else "-",
                f"{forget['passed']}/{forget['n']}" if forget else "-", str(forget.get("residue", "-"))]) + " |")
        lines += ["", "Per-query ratios, lessons over each baseline: median, 97.5 % interval, label (not corrected across axes):", "",
                  "| Baseline | Axis | n | Median ratio | Interval | Label |", "|---|---|---|---|---|---|"]
        for baseline in ("notes", "automem", "palace-plain"):
            for axis in ("seconds", "bytes", "calls"):
                pairs = [(p[axis], b[axis]) for p, b in zip(arms[SUBJECT]["recall"]["rows"], arms[baseline]["recall"]["rows"])]
                s = stats.ratio_summary(pairs, 0.025)
                median = "-" if s["median"] is None else f"{s['median']:.2f}"
                interval = "-" if s["low"] is None else f"{s['low']:.2f} to {s['high']:.2f}"
                lines.append(f"| {baseline} | {axis} | {s['n']} | {median} | {interval} | {s['label']} |")
        if any("damage" in row for row in arms.values()):
            lines += ["", "Damage, 10 seeded files per kind and 50 recalls each (D1 one byte flipped, D2 a file cut to half, D3 a file deleted):", "",
                      "| Arm | Kind | Correct | Detected | Silent miss | Silent wrong |", "|---|---|---|---|---|---|"]
            for arm, row in arms.items():
                for kind, counts in row.get("damage", {}).items():
                    lines.append(f"| {arm} | {kind} | " + " | ".join(str(counts.get(k, 0)) for k in ("correct", "detected", "silent miss", "silent wrong")) + " |")
        extra = scale.get("extras")
        if extra:
            d, p, c, u = extra["distractors"], extra["path_only"], extra["capped"], extra["update_residue"]
            lines += ["", f"Prompts that ask for no fact ({d['prompts']}): {d['injected']} injected at least one lesson (false-positive rate {100 * d['false_positive_rate']:.1f} %), "
                      f"median {d['bytes_median']:.0f} bytes per prompt, at most {d['bytes_max']} bytes.", "",
                      "Scripted sessions (10 prompts each, 2 fact queries and 8 prompts that ask for no fact; context bytes include the startup load, time counts every lookup):", "",
                      "| Arm | Bytes median | Bytes p95 | Seconds median | Seconds p95 | Fact queries starved by the cap |", "|---|---|---|---|---|---|"]
            for arm, s in extra["sessions"].items():
                lines.append(f"| {arm} | {s['bytes_median']:,.0f} | {s['bytes_p95']:,.0f} | {s['seconds_median']:.3f} | {s['seconds_p95']:.3f} | {s['starved_fact_queries']} |")
            lines += ["", f"Path only ({p['queries']} facts named only in a file path): the hook, which sees the prompt alone, injected {p['prompt_only_injections']}; "
                      f"a lookup on the path's terms found {p['path_lookup_found']} ({100 * p['path_lookup_recall']:.0f} %), with {p['unrelated_false_positives']} of "
                      f"{p['unrelated_paths']} unrelated paths ({100 * p['unrelated_false_positive_rate']:.0f} %) returning a lesson.", "",
                      f"Capped misses: {c['capped_misses']} of {c['queries']} fact queries had their lesson passing the show rule in a full scan and absent from the hook's candidates. "
                      f"Index reads per hook run: median {c['index_reads_median']:.0f}, at most {c['index_reads_max']}; index bytes: median {c['index_bytes_median']:.0f}, at most {c['index_bytes_max']}.", "",
                      f"Update residue: {u['old_values_left']} of {u['updates']} replaced values were still in a file of the store after the run.", ""]
            if "damage_files" in extra:
                lines += ["Damage per file (lessons arm; D1 one byte flipped, D2 cut to half, D3 deleted):", "",
                          "| File and kind | Correct | Detected | Silent miss | Silent wrong |", "|---|---|---|---|---|"]
                for name, counts in extra["damage_files"].items():
                    lines.append(f"| {name} | " + " | ".join(str(counts.get(k, 0)) for k in ("correct", "detected", "silent miss", "silent wrong")) + " |")
        lines.append("")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("run", "report"))
    parser.add_argument("file", nargs="?", type=Path)
    parser.add_argument("--scales", default=",".join(map(str, PLAN["scales"])))
    parser.add_argument("--state", type=Path, default=harness.STATE / "dream-lessons")
    args = parser.parse_args(argv)
    if args.command == "report":
        print(report(json.loads(args.file.read_text())))
        return 0
    print(run([int(s) for s in args.scales.split(",")], args.state))
    return 0


if __name__ == "__main__":
    sys.exit(main())
