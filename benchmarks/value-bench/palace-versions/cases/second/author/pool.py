"""Draws the second pool: `pool.py` writes calibration.json, test.json and sealed.json beside this folder, `pool.py --check` checks the
committed files, `pool.py --hardness` prints the measures of both pools. The generator, the levels, the scales, the sizes and every
wording but the stated facts are the first pool's own code, loaded as a private copy. It shares no case, entity, stated fact or value
with an earlier pool."""
import collections
import functools
import hashlib
import importlib.util
import json
import random
import re
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CASES, FIRST = HERE.parent, HERE.parents[1]
SEED = 20261230
VALUE = re.compile(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}|\d{2}:\d{2}-\d{2}:\d{2} UTC|#?\w[\w.-]*\w")
NAME = re.compile(r"(?=\b([A-Z][a-z]+ [A-Z][a-z]+)\b)")
FIELDS = set("""port host name nickname version build firmware software driver serial id key access licence token master number code case order
work ticket booking request report invoice contract agreement limit count cap quota capacity ceiling total control departure opening open grand
launch start final replacement relocation channel window setup""".split())
TOLERANCE = {"words": 0.05, "share": 0.05}


def _load(path, name):
    spec = importlib.util.spec_from_file_location(f"value_bench_second_{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bank = _load(HERE / "bank.py", "bank")
first = _load(FIRST / "author" / "pool.py", "first_pool")
old, validate = first.old, first.validate
FIRST_FACTS, first.bank.FACTS = first.bank.FACTS, bank.FACTS
PLAN = json.loads((FIRST.parent / "plan.json").read_text(encoding="utf-8"))


def earlier_text():
    files = [*sorted(p for p in (first.OLD / "cases").rglob("*.json*") if p.is_file()), FIRST / "calibration.json", FIRST / "test.json"]
    return "\n".join(p.read_text(encoding="utf-8") for p in files)


@functools.lru_cache(maxsize=None)
def spent():
    """The entities and the values of every earlier pool: of its background, and of its cases as they are written."""
    recs, text = old.records() + old.records(PLAN["records"], PLAN["seed"]), earlier_text()
    return {r["entity"] for r in recs}, {v for r in recs for v in (r["value"], r["old"]) if v} | set(VALUE.findall(text)) | set(NAME.findall(text))


def background(count=PLAN["records"]):
    """The background of the shared generator at this pool's seed. An entity or a value an earlier pool holds is drawn again in place, so
    every scale keeps its families, its superseded facts and its order."""
    recs, (entities, values), rng = old.records(count, SEED), spent(), random.Random(f"{SEED}-again")
    names, used = {r["entity"]: r["entity"] for r in recs}, {v for r in recs for v in (r["value"], r["old"]) if v}
    kinds = {slug: kind for slug, _, _, kind in old.FAMILIES}

    def again(draw, taken):
        while (found := draw()) in taken:
            pass
        taken.add(found)
        return found

    taken = entities | set(names)
    for name in sorted(entities & set(names)):
        names[name] = again(lambda: "-".join(rng.sample(old.SYLLABLES, 3)), taken)
    taken = values | used
    for rec in recs:
        for field in ("old", "value"):
            if rec[field] in values:
                rec[field] = again(lambda: old._value(kinds[rec["family"]], rng), taken)  # noqa: B023
        rec["entity"] = names[rec["entity"]]
        rec.update(topic=f"{rec['entity']} {rec['label']}", place=f"{rec['area']}/{rec['entity']}/{rec['family']}")
    return recs


class Maker(first.Maker):
    """The first pool's maker: it takes no value of an earlier pool, and its case ids start with v3."""

    def __init__(self, rng, recs):
        super().__init__(rng, recs)
        self.used |= spent()[1]

    def workload(self, cid, *args):
        return super().workload(cid.replace("v2-", "v3-", 1), *args)

    def direct(self, cid, *args):
        return super().direct(cid.replace("v2-", "v3-", 1), *args)


first.Maker = Maker


def rows(facts):
    return {kind: [line.split("|") for line in table.strip().splitlines()] for kind, table in facts.items()}


def twin_problems():
    """Line n of a kind has the length of line n of the first bank (the paraphrase within one word), and its subject is another one."""
    errs, theirs = [], rows(FIRST_FACTS)
    subjects = set().union(*(validate.roots(row[0]) for table in theirs.values() for row in table)) - set().union(*map(validate.variants, FIELDS))
    mine = rows(bank.FACTS)
    if {k: len(v) for k, v in mine.items()} != {k: len(v) for k, v in theirs.items()}:
        return ["the banks differ in their kinds or their counts"]
    for kind, table in mine.items():
        for row, twin in zip(table, theirs[kind]):
            gaps = [abs(len(a.split()) - len(b.split())) for a, b in zip(row, twin)]
            errs += [f"{row[0]}: its length differs from {twin[0]}"] if len(row) != 4 or any(gaps[:3]) or gaps[3] > 1 else []
            errs += [f"{row[0]}: the first bank has the subject {sorted(validate.roots(row[0]) & subjects)}"] if validate.roots(row[0]) & subjects else []
    return errs


def values_of(case):
    """Every value a case holds: the stated ones, the target's, and the lines a request gives."""
    values = {*case["scan"], case["t"]["value"], case["t"]["old"], case.get("later", {}).get("value")}
    for session in case["sessions"]:
        values |= {session.get("expected"), session.get("stale")}
        if session["kind"] == "need":
            for key, value in re.findall(r"\b([A-Z][A-Z0-9_]+)=([A-Z][a-z]+ [A-Z][a-z]+|[^\s,<]+)", session["prompt"]):
                values |= {value.rstrip(".")} if key != session["key"] else set()
    return values - {None}


def novelty_problems(splits, recs):
    """What the second pool may not share with any earlier one."""
    (entities, values), text = spent(), earlier_text()
    lower, cases = text.lower(), [c for split in splits.values() for c in split]
    clauses = {piece.strip() for fact in first.facts() for piece in fact["clause"].split("{v}") if len(piece.split()) > 2}
    wordings = clauses | {fact[name] for fact in first.facts() for name in ("label", "role", "para")}
    found = {
        "entity": ({r["entity"] for r in recs} | {c[k]["entity"] for c in cases for k in ("t", "later") if k in c}) & entities,
        "value": ({v for r in recs for v in (r["value"], r["old"]) if v} | set().union(*map(values_of, cases))) & values,
        "case id": {c["id"] for c in cases if f'"{c["id"]}"' in text},
        "prompt": {s["prompt"] for c in cases for s in c["sessions"] if s["prompt"] != first.COMMAND and json.dumps(s["prompt"], ensure_ascii=False) in text},
        "stated fact": {w for w in wordings if json.dumps(w, ensure_ascii=False)[1:-1].lower() in lower},
    }
    return [f"an earlier pool holds the {name} {sorted(shared)[:3]}" for name, shared in found.items() if shared]


def hardness(splits):
    """Per split: the mean words of each session kind, the mean share of a request's content words that stand in the stored wording, and
    the share of superseded targets."""
    out = {}
    for name, cases in splits.items():
        work, measures = [c for c in cases if c["kind"] == "workload"], collections.defaultdict(list)
        for case in work:
            for session in case["sessions"]:
                measures[f"words of a {session['kind']} request"].append(len(session["prompt"].split()))
                if session["kind"] == "need":
                    item = session["item"]
                    label = case["t"]["label"] if item == "t" else case["facts"][item]["label"]
                    asked = validate.roots(validate.described(session["prompt"]).replace(case["t"]["entity"], " "))
                    measures[f"share of {item}'s words that are stored"].append(len(asked & validate.roots(label)) / len(asked))
            measures["share of superseded targets"].append(bool(case["t"]["old"]))
        if work:
            out[name] = {key: round(statistics.mean(got), 3) for key, got in measures.items()}
    return out


def hardness_problems(mine, theirs):
    """The test splits are large enough to compare: a mean length within 5 percent of the first pool's, a share within 0.05."""
    errs = []
    for split in (s for s in mine if s.startswith("test-")):
        for key, value in mine[split].items():
            other = theirs[split][key]
            gap, allowed = (abs(value - other) / other, TOLERANCE["words"]) if key.startswith("words") else (abs(value - other), TOLERANCE["share"])
            errs += [f"{split}: {key} is {value}, and {other} in the first pool"] if gap > allowed else []
    return errs


def committed(folder):
    return {k: v for name in ("calibration.json", "test.json") for k, v in json.loads((folder / name).read_text(encoding="utf-8")).items()}


def main(argv):
    if "--hardness" in argv:
        print(json.dumps({"first": hardness(committed(FIRST)), "second": hardness(committed(CASES))}, indent=1))
        return 0
    recs = background()
    splits = first.make(SEED, recs)
    problems = first.pool_problems(splits) + twin_problems() + novelty_problems(splits, recs) + hardness_problems(hardness(splits), hardness(committed(FIRST)))
    texts = {"calibration.json": first.dump(splits, "dev"), "test.json": first.dump(splits, "test")}
    digest = lambda data: hashlib.sha256(data).hexdigest()  # noqa: E731
    sealed = {"generator": "author/pool.py", "seed": SEED, "records_sha256": old.records_sha256(recs), "cases": {k: len(v) for k, v in splits.items()},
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
