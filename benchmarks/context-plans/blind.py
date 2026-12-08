"""Blind the plans of one run and build one clean folder per judge.

    python3 blind.py --arms arms.json --plans PLANS --facts FACTS --replace replace.json \
        --seed 7 --judges 2 --out JUDGING --key KEY.json

PLANS and FACTS each hold one `<arm id>.md` per arm. `replace.json` is a list of
[find, replacement] pairs: every string that identifies an author (the model or tool where a
plan names itself, a title that carries the author's name, a list of the other plans). The pairs
are applied to every plan, fact sheet and wording in one pass, the longest string first, so that
one pair cannot eat another and a replacement is never replaced again. A pair that matches nothing
is refused, and named by its number (counting from 1), never by its text. Nothing else in a plan
is changed.

Each arm gets a letter from K upward, drawn with `seed`. Every judge folder holds RUBRIC.md,
BRIEF.md, plan-<letter>.md and facts-<letter>.md. The judges read in rotated order, so no plan
is first for two judges or last for two judges. There are at most 16 arms. The key (seed,
letters, orders, replacement counts by pair number) goes to --key, which must be outside --out and must not exist. Keep it from the judges
until every judge file is written.
"""
import argparse
import json
import random
import re
import string
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LABELS = string.ascii_uppercase[string.ascii_uppercase.index("K"):]


def assign(arm_ids, seed):
    if len(arm_ids) > len(LABELS):
        raise ValueError(f"{len(arm_ids)} arms, but only {len(LABELS)} letters ({LABELS[0]} to {LABELS[-1]}) to give them")
    shuffled = sorted(arm_ids)
    random.Random(seed).shuffle(shuffled)
    return dict(zip(LABELS, shuffled))


def orders(labels, judges):
    """Reading order per judge: the sorted letters rotated by evenly spread offsets."""
    names = sorted(labels)
    if not 2 <= judges <= len(names):
        raise ValueError(f"need between 2 and {len(names)} judges, got {judges}")
    result = {}
    for i in range(judges):
        shift = i * len(names) // judges
        result[f"judge-{i + 1}"] = names[shift:] + names[:shift]
    return result


def check_pairs(pairs):
    if not isinstance(pairs, list):
        raise ValueError("the replacement file must hold a list of [find, replacement] pairs")
    seen = {}
    for number, pair in enumerate(pairs, 1):
        if not (isinstance(pair, list) and len(pair) == 2 and all(isinstance(part, str) for part in pair) and pair[0]):
            raise ValueError(f"replacement pair {number} is not a [find, replacement] pair of strings with a non-empty find")
        if pair[0] in seen:
            raise ValueError(f"replacement pair {number} has the same find string as pair {seen[pair[0]]}")
        seen[pair[0]] = number


def scrub(text, pairs):
    counts = [0] * len(pairs)
    if not pairs:
        return text, counts
    index = {find: i for i, (find, _) in enumerate(pairs)}
    pattern = re.compile("|".join(re.escape(find) for find in sorted(index, key=len, reverse=True)))

    def swap(match):
        counts[index[match.group()]] += 1
        return pairs[index[match.group()]][1]

    return pattern.sub(swap, text), counts


def wordings(arms, labels):
    by_arm = {arm["id"]: arm["first_prompt"] for arm in arms}
    groups = {}
    for label in sorted(labels):
        groups.setdefault(by_arm[labels[label]], []).append(label)
    if len(groups) == 1:
        return "Every plan's author received the same wording:\n\n> " + next(iter(groups))
    rows = ["| Plans | Wording the author received |", "|---|---|"]
    rows += [f"| {', '.join(group)} | {prompt} |" for prompt, group in groups.items()]
    return "\n".join(rows)


def render(template, values):
    for name, value in values.items():
        template = template.replace("{{" + name + "}}", value)
    return template


def read_each(folder, arm_ids, kind):
    texts = {}
    for arm_id in arm_ids:
        path = Path(folder) / f"{arm_id}.md"
        if not path.is_file():
            raise ValueError(f"missing {kind} file {path}")
        texts[arm_id] = path.read_text(encoding="utf-8")
    return texts


def blind(arms, plans, facts, pairs, seed, judges, out, rubric, brief):
    check_pairs(pairs)
    arm_ids = [arm["id"] for arm in arms]
    labels = assign(arm_ids, seed)
    reading = orders(labels, judges)
    wording, found = scrub(wordings(arms, labels), pairs)
    totals = list(found)
    counts = {"wording": dict(enumerate(found, 1))}
    rubric = render(rubric, {"WORDINGS": wording})
    clean = {}
    for label, arm_id in labels.items():
        for kind, source in (("plan", plans), ("facts", facts)):
            text, found = scrub(source[arm_id], pairs)
            clean[(kind, label)] = text
            counts[f"{kind}-{label}"] = dict(enumerate(found, 1))
            totals = [a + b for a, b in zip(totals, found)]
            leaked = [i for i in arm_ids if i in text]
            if leaked:
                raise ValueError(f"{kind} of plan {label} still contains arm id {leaked[0]!r}: add it to the replacements")
    unmatched = [str(number) for number, total in enumerate(totals, 1) if total == 0]
    if unmatched:
        raise ValueError(f"replacement pair {', '.join(unmatched)} matches nothing once the longer pairs have run: fix or remove it")
    out = Path(out)
    for judge in reading:
        if (out / judge).exists():
            raise ValueError(f"{out / judge} exists; a judge folder is never overwritten")
    for judge, order in reading.items():
        folder = out / judge
        folder.mkdir(parents=True)
        (folder / "RUBRIC.md").write_text(rubric, encoding="utf-8")
        values = {
            "JUDGE_ID": judge,
            "JUDGING_DIR": str(folder.resolve()),
            "COUNT": str(len(labels)),
            "LETTERS": ", ".join(sorted(labels)),
            "READING_ORDER": ", ".join(order),
        }
        (folder / "BRIEF.md").write_text(render(brief, values), encoding="utf-8")
        for label in labels:
            (folder / f"plan-{label}.md").write_text(clean[("plan", label)], encoding="utf-8")
            (folder / f"facts-{label}.md").write_text(clean[("facts", label)], encoding="utf-8")
    return {"seed": seed, "labels": labels, "orders": reading, "replacements": counts, "pair_totals": dict(enumerate(totals, 1))}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--arms", required=True)
    ap.add_argument("--plans", required=True)
    ap.add_argument("--facts", required=True)
    ap.add_argument("--replace", required=True)
    ap.add_argument("--seed", type=int, required=True, help="record it so the draw can be repeated")
    ap.add_argument("--judges", type=int, default=2)
    ap.add_argument("--out", required=True, help="folder for the judge folders; a judge folder that already exists is never overwritten")
    ap.add_argument("--key", required=True, help="file for the secret key; outside --out, must not exist")
    args = ap.parse_args(argv)
    out, key = Path(args.out).resolve(), Path(args.key).resolve()
    if key.exists() or out == key or out in key.parents:
        print(f"blind refused: {key} exists or is inside {out}; the key is never overwritten and stays outside the judges' folders", file=sys.stderr)
        return 2
    holder = next(path for path in (key.parent, *key.parent.parents) if path.exists())
    if not holder.is_dir():
        print(f"blind refused: {holder} is a file, so the key cannot be written under it", file=sys.stderr)
        return 2
    try:
        arms = json.loads(Path(args.arms).read_text(encoding="utf-8"))["arms"]
        pairs = json.loads(Path(args.replace).read_text(encoding="utf-8"))
        arm_ids = [arm["id"] for arm in arms]
        result = blind(
            arms,
            read_each(args.plans, arm_ids, "plan"),
            read_each(args.facts, arm_ids, "fact sheet"),
            pairs, args.seed, args.judges, out,
            (HERE / "rubric.md").read_text(encoding="utf-8"),
            (HERE / "judge-prompt.md").read_text(encoding="utf-8"),
        )
    except (ValueError, KeyError, OSError) as error:
        print(f"blind refused: {error}", file=sys.stderr)
        return 2
    key.parent.mkdir(parents=True, exist_ok=True)
    key.write_text(json.dumps(result, indent=1), encoding="utf-8")
    print("Letters:", ", ".join(sorted(result["labels"])))
    for judge, order in result["orders"].items():
        print(f"  {judge}: {' then '.join(order)}")
    for number, total in result["pair_totals"].items():
        print(f"  pair {number}: {total} replacements")
    print(f"Key written to {key}. Do not read it until every judge has finished.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
