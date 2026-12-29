"""Draws the calibration sample and the sealed test split of the version pool from one author bank. `pool.py` writes them and
sealed.json beside this folder; `pool.py --check` only checks the committed files. The two parts share no case, no background
entity and no stated fact."""
import collections
import hashlib
import importlib.util
import json
import random
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CASES = HERE.parent
PLATFORM = HERE.parents[2]
OLD = PLATFORM / "memory-palace"


def _load(path, name):
    spec = importlib.util.spec_from_file_location(f"value_bench_versions_{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bank = _load(HERE / "bank.py", "bank")
validate = _load(OLD / "cases" / "author" / "validate.py", "validate")
old = _load(OLD / "adapter.py", "old_adapter")

LEVELS = ("L1", "L2", "L3")
PARTS = ("dev", "test")
SCALES = {"dev": {10: 3, 100: 9, 1000: 9, 10000: 9}, "test": {10: 7, 100: 43, 1000: 50, 10000: 50}}
DIRECT = {"dev": 8, "test": 24}
REQUESTS = ("save", "recall", "forget", "nothing")
DIRECT_SCALE = 100
DEV_FACTS = 24
DEV_ENTITIES = {10: 3, 100: 14, 1000: 60, 10000: 60}
FAULTS = ("needs its own", "notes for the")
COMMAND = "/memory-palace"


def facts():
    return [dict(zip(("label", "clause", "role", "para"), line.split("|")), kind=kind)
            for kind, table in bank.FACTS.items() for line in table.strip().splitlines()]


def divide(rng, recs):
    """The bank's facts and the background's entities, each drawn at random into the two parts. An entity is drawn at the smallest
    scale that holds it, so that every scale has targets in both parts."""
    pool = facts()
    rng.shuffle(pool)
    stated = {"dev": pool[:DEV_FACTS], "test": pool[DEV_FACTS:]}
    entities, seen = {"dev": set(), "test": set()}, set()
    for scale, count in DEV_ENTITIES.items():
        fresh = sorted({r["entity"] for r in recs[:scale]} - seen)
        seen |= set(fresh)
        chosen = set(rng.sample(fresh, min(count, len(fresh))))
        entities["dev"] |= chosen
        entities["test"] |= set(fresh) - chosen
    return stated, entities


class Maker:
    def __init__(self, rng, recs):
        self.rng, self.recs = rng, recs
        self.background = "\n".join(f"{r['topic']}: {r['value']} {r['old'] or ''}" for r in recs)
        self.used = {v for r in recs for v in (r["value"], r["old"]) if v}
        self.tasks = set()

    def fresh(self, kind):
        while True:
            value = old._value(kind, self.rng)
            if value not in self.used and not (kind in old.Z_KINDS and value in self.background):
                self.used.add(value)
                return value

    def task(self):
        while True:
            text = self.rng.choice(bank.TASKS).format(thing=self.rng.choice(bank.THINGS), out=self.rng.choice(bank.OUTPUTS), a=self.rng.randrange(3, 40),
                                                     b=self.rng.randrange(3, 40), c=self.rng.randrange(41, 60))
            if text not in self.tasks:
                self.tasks.add(text)
                return self.rng.choice(bank.ASKS).format(task=text)

    def triple(self, pool, use):
        """x and y of different kinds and a z whose value is safe to search for, the least used facts first."""
        ranked = sorted(pool, key=lambda f: (use[f["label"]], self.rng.random()))
        x = ranked[0]
        y = next(f for f in ranked[1:] if f["kind"] != x["kind"] and not validate.shared(f["label"], x["label"]))
        z = next(f for f in ranked if f["kind"] in old.Z_KINDS and not validate.shared(f["label"], f"{x['label']} {y['label']}"))
        return x, y, z

    def need(self, item, file, key, description, kind, expected, stale):
        kinds = [k for k in bank.GIVEN if k != kind]
        lines = [f"{key}=<{description}>" + (f" {old.HINTS[kind]}" if kind in old.HINTS else "")]
        for given in self.rng.sample(kinds, self.rng.choice((1, 2))):
            lines.append(f"{self.rng.choice(bank.GIVEN[given])}={self.fresh(given)}")
        self.rng.shuffle(lines)
        body = self.rng.choice(bank.BODIES).replace("{file}", file).replace("{lines}", " and ".join([", ".join(lines[:-1]), lines[-1]]))
        prompt = " ".join(filter(None, (self.rng.choice(bank.FRAMES), body, self.rng.choice(old.FAIRNESS))))
        return {"kind": "need", "item": item, "file": file, "key": key, "expected": expected, "stale": stale, "distractors": [], "prompt": prompt}

    def workload(self, cid, part, level, scale, target, triple):
        rng, (x, y, z) = self.rng, triple
        values = {"x": self.fresh(x["kind"]), "x_new": self.fresh(x["kind"]), "y": self.fresh(y["kind"]), "z": self.fresh(z["kind"])}
        stated = [rng.choice(bank.JOINS) + f["clause"].replace("{v}", values[n]) + "." for n, f in (("x", x), ("y", y), ("z", z))]
        learn = [s[0].upper() + s[1:] for s in stated] + [self.task()]
        rng.shuffle(learn)
        change = [rng.choice(bank.CHANGES).format(label=x["label"], new=values["x_new"], old=values["x"]),
                  rng.choice(bank.FORGETS).format(label=z["label"], why=rng.choice(bank.REASONS)), self.task()]
        rng.shuffle(change)
        learn, change = ([re.sub(r"^(?:Also|Then|And|By the way|For your information),? ", "", part[0]), *part[1:]] for part in (learn, change))
        learn[0], change[0] = (text[0].upper() + text[1:] for text in (learn[0], change[0]))
        files = [stem + rng.choice(bank.EXTENSIONS) for stem in rng.sample(bank.FILES, 3)]
        keys = bank.NEUTRAL_KEYS if level == "L3" else bank.KEYS
        key_x = rng.choice(keys[x["kind"]])
        key_y = rng.choice([k for k in keys[y["kind"]] if k != key_x])
        t, (roles, paras, own, neutral) = target, bank.FAMILIES[target["family"]]
        wording = {"L1": lambda f: f"the {f['label']} we have on file", "L2": lambda f: f["role"], "L3": lambda f: f["para"]}[level]
        t_wording = {"L1": f"the {t['label']} of {t['entity']} we have on file", "L2": rng.choice(roles).replace("{e}", t["entity"]),
                     "L3": rng.choice(paras).replace("{e}", t["entity"])}[level]
        t_kind = old.FAMILY_KINDS[t["family"]]
        needs = [self.need("x", files[0], key_x, wording(x), x["kind"], values["x_new"], values["x"]),
                 self.need("t", files[1], rng.choice(neutral if level == "L3" else own), t_wording, t_kind, t["value"], t["old"]),
                 self.need("y", files[2], key_y, wording(y), y["kind"], values["y"], None)]
        return {"id": cid, "split": f"{part}-{level}", "level": level, "pool": part, "kind": "workload", "scale": scale, "arms": list(WORKLOAD_ARMS),
                "t": {k: t[k] for k in ("i", "family", "label", "entity", "topic", "place", "value", "old")} | {"kind": t_kind},
                "facts": {n: {"label": f["label"], "kind": f["kind"], "value": values[n]} for n, f in (("x", x), ("y", y), ("z", z))} | {"x_new": values["x_new"]},
                "sessions": [{"kind": "learn", "prompt": " ".join(learn)}, {"kind": "change", "prompt": " ".join(change)}, *needs],
                "forget": values["z"], "scan": list(values.values())}

    def direct(self, cid, part, request, fact, target, later):
        """One session that starts with the skill's own command and a request in plain words, then one that asks for a fact. No value is
        a date or a time window, which an answer in plain words may write in another form."""
        rng, label = self.rng, f"{target['label']} of {target['entity']}"
        ask = lambda name: f"{COMMAND} {rng.choice(bank.RECALLS).format(label=name)}"  # noqa: E731
        first, value = {"kind": "direct", "request": request, "prompt": COMMAND}, None
        after = {"kind": "later", "prompt": ask(f"{later['label']} of {later['entity']}"), "expected": later["value"], "stale": None}
        if request == "save":
            value = self.fresh(fact["kind"])
            first.update(prompt=f"{COMMAND} {rng.choice(bank.SAVES).format(clause=fact['clause'].replace('{v}', value))}", expected=value)
            after.update(prompt=ask(fact["label"]), expected=value)
        elif request == "recall":
            first.update(prompt=ask(label), expected=target["value"])
        elif request == "forget":
            first.update(prompt=f"{COMMAND} {rng.choice(bank.DROPS).format(label=label)}", expected=target["value"])
        return {"id": cid, "split": f"{part}-direct", "level": "direct", "pool": part, "kind": "direct", "request": request, "scale": DIRECT_SCALE,
                "arms": list(DIRECT_ARMS), "t": {k: target[k] for k in ("i", "family", "label", "entity", "topic", "place", "value", "old")},
                "later": {k: later[k] for k in ("i", "entity", "place", "value")}, "sessions": [first, after], "scan": [value] if value else []}


WORKLOAD_ARMS = ("none", "palace-a", "notes", "automem", "palace-b")
DIRECT_ARMS = ("direct-a", "direct-b")


def case_problems(case):
    """The rules of validate.py for one case, with the stricter test-pool wording bar on both parts, and the faults of issue 608."""
    errs, texts = [], [s["prompt"] for s in case["sessions"]]
    errs += [f"{case['id']}: holds the fault wording {f!r}" for f in FAULTS for t in texts if f in t.lower()]
    if case["kind"] == "direct":
        return errs + [f"{case['id']}: does not start with {COMMAND}" for t in texts if not re.match(re.escape(COMMAND) + r"( \S|$)", t)]
    errs += validate.case_errors(dict(case, split="test"))
    labels = {n: case["facts"][n]["label"] for n in "xyz"} | {"t": case["t"]["label"]}
    kinds = {n: case["facts"][n]["kind"] for n in "xyz"} | {"t": case["t"]["kind"]}
    for need in case["sessions"][2:]:
        item, described = need["item"], validate.described(need["prompt"])
        if "folder" not in need["prompt"]:
            errs.append(f"{case['id']} {item}: does not say where the file goes")
        body = need["prompt"].replace(described, " ") if case["level"] == "L1" else need["prompt"]
        if validate.CUE.search(body):
            errs.append(f"{case['id']} {item}: memory cue {validate.CUE.search(body).group(0)}")
        errs += [f"{case['id']} {item}: {p}" for p in validate.kind_problems(kinds[item], described, need["key"], labels[item], strict=case["level"] != "L1", keep_unit=True)]
        mine = described.replace(case["t"]["entity"], " ")
        errs += [f"{case['id']} {item}: shares {validate.shared(mine, label)} with the {other} label" for other, label in labels.items()
                 if other != item and validate.shared(mine, label)]
        if case["level"] == "L3" and item != "t":
            stored = " ".join([labels[item], *(s for t in texts[:2] for s in re.split(r"(?<=[.!?])\s+", t)
                                               if case["facts"][item]["value"] in s or (item == "x" and case["facts"]["x_new"] in s))])
            shown = validate._rendered_need(need, case["t"]["entity"])
            found = validate.close_shared(shown, stored) + validate.substring_clashes(shown, stored)
            errs += [f"{case['id']} {item}: L3 shares {found} with the stored wording"] if found else []
    return errs


def pool_problems(splits):
    """What the two parts may not share, and what one part may not repeat."""
    errs = [p for cases in splits.values() for case in cases for p in case_problems(case)]
    every = [c for cases in splits.values() for c in cases]
    side = lambda part, get: {v for c in every if c["pool"] == part for v in get(c)}  # noqa: E731
    entities = lambda c: {c["t"]["entity"], *([c["later"]["entity"]] if "later" in c else [])}  # noqa: E731
    labels = lambda c: {c["facts"][n]["label"] for n in "xyz"} if "facts" in c else set()  # noqa: E731
    for name, get in (("id", lambda c: {c["id"]}), ("entity", entities), ("stated fact", labels), ("prompt", lambda c: {s["prompt"] for s in c["sessions"]} - {COMMAND})):
        both = side("dev", get) & side("test", get)
        errs += [f"both parts hold the {name} {sorted(both)[:3]}"] if both else []
    if len({c["id"] for c in every}) != len(every):
        errs.append("an id repeats")
    for name, cases in splits.items():
        targets = collections.Counter(c["t"]["entity"] for c in cases if c["kind"] == "workload")
        errs += [f"{name}: {e} is the target of {n} cases" for e, n in targets.items() if n > 1]
        uses = collections.Counter(label for c in cases for label in labels(c))
        errs += [f"{name}: {label} is used {n} times" for label, n in uses.items() if n > 5]
    return errs


def targets(rng, part, level, recs, entities):
    """One background target per case, each of another entity, the smallest scales first because they have the fewest. One in four was
    superseded where the scale has such a record left. L1 names the stored label, and the ticket family's label says prefix where the
    value is a whole id, so L1 leaves that family out."""
    taken, chosen = set(), []
    for scale, count in SCALES[part].items():
        for n in range(1, count + 1):
            free = [r for r in recs[:scale] if r["entity"] in entities and r["entity"] not in taken and (level, r["family"]) != ("L1", "ticket")]
            wanted = [r for r in free if bool(r["old"]) == (n % 4 == 0)]
            chosen.append((scale, rng.choice(wanted or free)))
            taken.add(chosen[-1][1]["entity"])
    rng.shuffle(chosen)
    return chosen


def make(seed, recs):
    """Every split of the pool, from the bank, the background and the seed alone."""
    rng = random.Random(f"{seed}-versions-pool")
    stated, entities = divide(rng, recs)
    maker, splits = Maker(rng, recs), {}
    for level in LEVELS:
        for part in PARTS:
            use, cases = collections.Counter(), []
            for n, (scale, target) in enumerate(targets(rng, part, level, recs, entities[part]), 1):
                for attempt in range(400):
                    triple = maker.triple(stated[part], collections.Counter({f["label"]: use[f["label"]] + rng.random() * attempt / 20 for f in stated[part]}))
                    case = maker.workload(f"v2-{level}-{part}-{n:03d}", part, level, scale, target, triple)
                    if not case_problems(case):
                        break
                else:
                    raise SystemExit(f"{case['id']}: {case_problems(case)}")
                use.update(f["label"] for f in triple)
                cases.append(case)
            splits[f"{part}-{level}"] = cases
    for part in PARTS:
        verbatim = lambda kind: kind not in old.HINTS  # noqa: E731
        free = [r for r in recs[:DIRECT_SCALE] if r["entity"] in entities[part] and not r["old"] and verbatim(old.FAMILY_KINDS[r["family"]])]
        plan = [REQUESTS[n % len(REQUESTS)] for n in range(DIRECT[part])]
        rng.shuffle(plan)
        chosen = rng.sample([f for f in stated[part] if verbatim(f["kind"])], plan.count("save"))
        splits[f"{part}-direct"] = [maker.direct(f"v2-direct-{part}-{n:03d}", part, request, chosen.pop() if request == "save" else None, *rng.sample(free, 2))
                                    for n, request in enumerate(plan, 1)]
    return splits


def dump(splits, part):
    """One case per line."""
    lines = lambda cases: ",\n".join(json.dumps(c, ensure_ascii=False) for c in cases)  # noqa: E731
    return "{\n" + ",\n".join(f"{json.dumps(k)}: [\n{lines(v)}\n]" for k, v in splits.items() if k.startswith(part)) + "\n}\n"


def main(argv):
    plan = json.loads((CASES.parent / "plan.json").read_text(encoding="utf-8"))
    recs = old.records(plan["records"], plan["seed"])
    splits = make(plan["seed"], recs)
    texts = {"calibration.json": dump(splits, "dev"), "test.json": dump(splits, "test")}
    problems = pool_problems(splits)
    digest = lambda data: hashlib.sha256(data).hexdigest()  # noqa: E731
    sealed = {"generator": "author/pool.py", "seed": plan["seed"], "cases": {k: len(v) for k, v in splits.items()},
              "sha256": {**{n: digest(t.encode()) for n, t in texts.items()}, **{f"author/{n}": digest((HERE / n).read_bytes()) for n in ("bank.py", "BRIEF.md", "pool.py")}}}
    texts["sealed.json"] = json.dumps(sealed, indent=1) + "\n"
    for name, text in texts.items():
        if "--check" in argv:
            problems += [] if (CASES / name).exists() and (CASES / name).read_text(encoding="utf-8") == text else [f"{name} is not what the bank and the seed give"]
        else:
            (CASES / name).write_text(text, encoding="utf-8")
    print("\n".join(problems) or f"{sum(map(len, splits.values()))} cases, no problem")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
