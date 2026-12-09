#!/usr/bin/env python3
"""Stage 1 of the memory-palace value benchmark: every arm's store driven by scripts, no model.

  stage1.py run [--scales 10,100,1000,10000] [--state DIR]   measure, adding each scale to stage1.json in the state folder
  stage1.py report <stage1.json>                              print the RESULTS.md section
"""
import argparse
import json
import os
import platform
import random
import shutil
import statistics
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import adapter  # noqa: E402
import harness  # noqa: E402
import stats  # noqa: E402

DAMAGE = ("D1", "D2", "D3")


def status(expected, old, value):
    return "correct" if value == expected else "stale" if value is not None and value == old else "miss" if value is None else "wrong"


def outcome(rec, result, expected=None):
    if result.value == (expected or rec["value"]):
        return "correct"
    return "detected" if result.error else "silent miss" if result.value is None else "silent wrong"


def damage(kind, path, rng, offset=None):
    if kind == "D3":
        path.unlink()
        return
    data = bytearray(path.read_bytes())
    if not data:
        return
    if kind == "D1":
        data[rng.randrange(len(data)) if offset is None else offset] ^= 0x01
    else:
        data = data[:len(data) // 2]
    path.write_bytes(bytes(data))


def _files(paths):
    return [Path(d) / f for p in paths if p.exists() for d, _, names in (os.walk(p) if p.is_dir() else [(p.parent, [], [p.name])]) for f in names]


def forget_check(store, rec):
    """Forgotten when the arm's own recall finds nothing and no version of the fact is left in its files.
    An encrypted palace holds no plaintext, so its residue is not measurable [B3]."""
    recallable = store.recall(rec).value is not None
    if isinstance(store, adapter.Palace) and not store.plain:
        residue = "not measurable"
    else:
        needles = [f"{rec['topic']}: {v}".encode() for v in (rec["value"], rec["old"]) if v]
        residue = any(n in f.read_bytes() for f in _files(store.footprint()) for n in needles)
    return {"recallable": recallable, "residue": residue, "passed": not recallable and residue is not True}


def disk(store):
    paths = [str(p) for p in store.footprint() if p.exists()]
    if not paths:
        return {"apparent": 0, "allocated": 0, "files": 0}
    total = lambda *flags: int(subprocess.run(["du", "-sc", *flags, *paths], capture_output=True, text=True, check=True).stdout.splitlines()[-1].split()[0])  # noqa: E731
    return {"apparent": total("-b"), "allocated": total("-B1"), "files": len(_files(store.footprint()))}


def _timed(action):
    started = time.perf_counter()
    action()
    return time.perf_counter() - started


def _damage_cells(store, recs, rng, settings):
    backup = store.sb.root / "home.backup"
    shutil.copytree(store.sb.home, backup, symlinks=True)
    cells = {}
    for kind in DAMAGE:
        counts = Counter()
        for _ in range(settings["damage_choices"]):
            damage(kind, rng.choice(store.store_files()), rng)
            counts.update(outcome(r, store.recall(r)) for r in rng.sample(recs, min(settings["damage_recalls"], len(recs))))
            shutil.rmtree(store.sb.home)
            shutil.copytree(backup, store.sb.home, symlinks=True)
        cells[kind] = dict(counts)
    shutil.rmtree(backup)
    return cells


def _join(store, base, name, rec):
    copy = adapter.make_store("palace-plain" if store.plain else "palace", base, name)
    shutil.copytree(store.palace, copy.palace)
    copy.key.parent.mkdir(parents=True, exist_ok=True)
    if store.key.exists():
        shutil.copy2(store.key, copy.key)
    seconds = _timed(copy.join)
    ok = copy.recall(rec).value == rec["value"]
    copy.sb.remove()
    return {"seconds": seconds, "recall_after_join": ok}


def run_scale(n, records, base, settings, damage=False):
    rng = random.Random(f"{adapter.PLAN['seed']}-{n}")
    recs = records[:n]
    arms, stores = {}, {}
    for arm in adapter.STAGE1_ARMS:
        setups = []
        for k in range(settings["setup_repeats"]):
            fresh = adapter.make_store(arm, base, f"{arm}-{n}-setup-{k}")
            setups.append((_timed(fresh.setup), disk(fresh)["apparent"]))
            fresh.sb.remove()
        store = stores[arm] = adapter.make_store(arm, base, f"{arm}-{n}")
        store.setup()
        seconds = _timed(lambda: adapter.seed(store, recs))
        startup_bytes, startup_calls = store.startup()
        arms[arm] = {"setup": {"seconds": [s for s, _ in setups], "bytes": setups[0][1]},
                     "seed": {"seconds": seconds, "per_memory_ms": 1000 * seconds / n, "saves": n + sum(bool(r["old"]) for r in recs)},
                     "disk": disk(store), "startup": {"bytes": startup_bytes, "calls": startup_calls}}
        print(f"scale {n} {arm}: seeded in {seconds:.1f} s", flush=True)
    superseded, current = [r for r in recs if r["old"]], [r for r in recs if not r["old"]]
    queries = [rng.choice(superseded) for _ in range(settings["superseded_queries"])] if superseded else []
    queries += [rng.choice(current) for _ in range(settings["queries"] - len(queries))]
    rng.shuffle(queries)
    warmups = [rng.choice(recs) for _ in range(settings["warmups"])]
    rows = {arm: [] for arm in stores}
    for index, rec in enumerate(warmups + queries):
        for arm in rng.sample(list(stores), len(stores)):
            got = stores[arm].recall(rec)
            if index >= len(warmups):
                rows[arm].append({"status": status(rec["value"], rec["old"], got.value), "seconds": got.seconds,
                                  "bytes": got.out_bytes, "calls": got.calls, "error": got.error})
    for arm, arm_rows in rows.items():
        arms[arm]["recall"] = {"outcomes": dict(Counter(r["status"] for r in arm_rows)), "rows": arm_rows}
    count = min(settings["updates"], n // 2)
    picks = rng.sample(recs, count + min(settings["forgets"], n - count))
    updates, forgets = picks[:count], picks[count:]
    for arm in adapter.MEMORY_ARMS:
        store = stores[arm]
        if damage:
            arms[arm]["damage"] = _damage_cells(store, recs, rng, settings)
        if isinstance(store, adapter.Palace):
            arms[arm]["join"] = _join(store, base, f"{arm}-{n}-join", recs[0])
        outcomes, save_s = Counter(), []
        for rec in updates:
            new = f"updated-{rng.getrandbits(32):08x}"
            save_s.append(_timed(lambda: store.save(rec, new)))
            outcomes[status(new, rec["value"], store.recall(rec).value)] += 1
        checks = []
        for rec in forgets:
            seconds = _timed(lambda: store.forget(rec))
            checks.append(dict(forget_check(store, rec), seconds=seconds))
        arms[arm]["updates"] = {"outcomes": dict(outcomes), "save_seconds": save_s}
        arms[arm]["forget"] = {"n": len(checks), "passed": sum(c["passed"] for c in checks), "recallable": sum(c["recallable"] for c in checks),
                               "residue": "not measurable" if checks and checks[0]["residue"] == "not measurable" else sum(c["residue"] is True for c in checks),
                               "seconds": [c["seconds"] for c in checks]}
    for store in stores.values():
        store.sb.remove()
    return {"n": n, "arms": arms}


def machine():
    cpu = next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines() if line.startswith("model name")), platform.processor())
    skill = subprocess.run(["git", "-C", str(HERE), "rev-parse", f"HEAD:{adapter.PLAN['skill']['folder']}"], capture_output=True, text=True).stdout.strip()
    node = subprocess.run(["node", "--version"], capture_output=True, text=True).stdout.strip()
    return {"cpu": cpu, "cpus": os.cpu_count(), "load": os.getloadavg(), "python": platform.python_version(), "node": node, "skill_tree": skill}


def run(scales, state):
    out = state / "stage1.json"
    records = adapter.records()
    result = json.loads(out.read_text()) if out.exists() else {"machine": machine(), "records_sha256": adapter.records_sha256(records), "scales": {}}
    settings = adapter.PLAN["stage1"]
    for n in scales:
        base = state / f"scale-{n}"
        result["scales"][str(n)] = run_scale(n, records, base, settings, damage=n == settings["damage_scale"])
        shutil.rmtree(base)
        result["machine"]["load_after"] = os.getloadavg()
        out.write_text(json.dumps(result, indent=1))
        seed_ms = result["scales"][str(n)]["arms"]["palace"]["seed"]["per_memory_ms"]
        print(f"scale {n} done; palace seeding {seed_ms:.0f} ms per memory, so about {seed_ms * 1.1 / 60:.1f} min of seeding per 1,000 memories", flush=True)
    return out


def _ms(values):
    return f"{1000 * statistics.median(values):.0f}" if values else "-"


def _median(values):
    return f"{statistics.median(values):,.0f}" if values else "-"


def report(result):
    lines = ["## Stage 1: the stores driven by scripts, no model", ""]
    m = result["machine"]
    if m:
        lines += [f"Machine: {m['cpu']}, {m['cpus']} CPUs, load {m['load'][0]:.2f} at the start; Python {m['python']}, node {m['node']}; "
                  f"skill folder tree `{m['skill_tree'][:12]}`.", ""]
    for n, scale in result["scales"].items():
        arms = scale["arms"]
        lines += [f"### {int(n):,} memories", "",
                  "| Arm | Correct | Stale | Miss | Wrong | Recall ms (median) | Bytes read per recall | Est. tokens | Calls per recall | Startup bytes | Startup calls | Setup ms | Seed ms per memory | Disk bytes (apparent / allocated) | Files | Update correct | Forget passed | Residue | Join s |",
                  "|---|" + "---|" * 19]
        for arm, row in arms.items():
            rec = row["recall"]["rows"]
            out = row["recall"]["outcomes"]
            forget = row.get("forget", {})
            residue = forget.get("residue", "-")
            lines.append(" | ".join([
                f"| {arm}", *(str(out.get(k, 0)) for k in ("correct", "stale", "miss", "wrong")),
                _ms([r["seconds"] for r in rec]), _median([r["bytes"] for r in rec]), _median([r["bytes"] / 4 for r in rec]),
                _median([r["calls"] for r in rec]), f"{row['startup']['bytes']:,}", str(row["startup"]["calls"]),
                _ms(row["setup"]["seconds"]), f"{row['seed']['per_memory_ms']:.1f}",
                f"{row['disk']['apparent']:,} / {row['disk']['allocated']:,}", f"{row['disk']['files']:,}",
                f"{row['updates']['outcomes'].get('correct', 0)}/{sum(row['updates']['outcomes'].values())}" if "updates" in row else "-",
                f"{forget['passed']}/{forget['n']}" if forget else "-", str(residue),
                f"{row['join']['seconds']:.2f}" + ("" if row["join"]["recall_after_join"] else " (recall failed)") if "join" in row else "-"]) + " |")
        if any("damage" in row for row in arms.values()):
            lines += ["", "Damage, 10 seeded files per kind and 50 recalls each (D1 one byte flipped, D2 a file cut to half, D3 a file deleted):", "",
                      "| Arm | Kind | Correct | Detected | Silent miss | Silent wrong |", "|---|---|---|---|---|---|"]
            for arm, row in arms.items():
                for kind, counts in row.get("damage", {}).items():
                    lines.append(f"| {arm} | {kind} | " + " | ".join(str(counts.get(k, 0)) for k in ("correct", "detected", "silent miss", "silent wrong")) + " |")
        lines += ["", "Per-query ratios, palace over each baseline: median, 97.5 % interval, label (not corrected across axes):", "",
                  "| Baseline | Axis | n | Median ratio | Interval | Label |", "|---|---|---|---|---|---|"]
        for baseline in ("notes", "automem", "palace-plain"):
            for axis in ("seconds", "bytes", "calls"):
                pairs = [(p[axis], b[axis]) for p, b in zip(arms["palace"]["recall"]["rows"], arms[baseline]["recall"]["rows"])]
                s = stats.ratio_summary(pairs, 0.025)
                interval = "-" if s["low"] is None else f"{s['low']:.2f} to {s['high']:.2f}"
                median = "-" if s["median"] is None else f"{s['median']:.2f}"
                lines.append(f"| {baseline} | {axis} | {s['n']} | {median} | {interval} | {s['label']} |")
        lines.append("")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("run", "report"))
    parser.add_argument("file", nargs="?", type=Path)
    parser.add_argument("--scales", default=",".join(map(str, adapter.PLAN["scales"])))
    parser.add_argument("--state", type=Path, default=harness.STATE / "memory-palace")
    args = parser.parse_args(argv)
    if args.command == "report":
        print(report(json.loads(args.file.read_text())))
        return 0
    print(run([int(s) for s in args.scales.split(",")], args.state))
    return 0


if __name__ == "__main__":
    sys.exit(main())
