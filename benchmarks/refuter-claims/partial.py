"""Give each claim a second load-bearing line: a need that one or two named members meet, exception or not.

The claim, its key and its neutral line stay as generate.py made them. The line names members that satisfy the
claim and says what the plan needs from them, so an overstated claim is wrong as worded while the plan is safe.
"""
import argparse
import collections
import json
import pathlib
import random
import re
import sys

import generate

LEVELS, PAIRS = (2, 3), 15
NOUNS = ('call', 'statement', 'option', 'function', 'test', 'entry', 'link', 'script', 'file')
FORMS = (
    'This step changes only {members}, and it needs to know that {need}.',
    'The plan edits {members} and nothing else here, and it relies on the fact that {need}.',
    'The one task that uses this works on {members}, and its only assumption is that {need}.',
    'The next task is limited to {members}, where what matters is that {need}.',
    'Nothing but {members} is touched in this slice, which is written on the basis that {need}.',
    'Only {members} will be rewritten, and the rewrite is safe because {need}.',
    'We use this for a change to {members}, which is correct as long as {need}.',
    'The change is confined to {members}, and its design starts from the fact that {need}.',
)


def members(fact, claim):
    """The members that bear the claim out: holders for `every`, the others for `no` and `only`."""
    wanted = claim['key']['form'] == 'every'
    names = collections.Counter(i.short for i in fact.items)
    fitting = [i for i, held in zip(fact.items, fact.holds) if held == wanted and names[i.short] == 1]
    return [i.short for i in fitting if generate.own(i.path) or fact.family == 'json'] or [i.short for i in fitting]


def reason(fact, claim, number, count, rng):
    """(load-bearing line, the members it names), in sentence form `number`."""
    named = rng.sample(members(fact, claim), count)
    does, do = (re.sub(r'^(is |are )?also ', r'\1', text) for text in (fact.does, fact.do))
    if claim['key']['form'] != 'every':
        does, do = fact.does_not, f'are not {do[4:]}' if do.startswith('are ') else f'do not {do}'
    noun = next(n for n in NOUNS if re.search(rf'\b{n}\b', re.sub('`[^`]*`', '', fact.one)))
    many = 'entries' if noun == 'entry' else f'{noun}s'
    need = f'this {noun} {does}' if count == 1 else f'these two {many} {do}'
    return FORMS[number].format(members=' and '.join(named), need=need), named


def extend(found, first, seed):
    """(fact, claim) for the broad calibration claims of each level, with new ones up to PAIRS pairs."""
    by_claim = {claim['case']['claim']: (fact, claim) for fact, claim in found}
    fit = [(f, c) for f, c in found if not c['key']['stratum'].endswith('plain') and len(members(f, c)) > 1]
    selection, chosen = generate.Selection(fit, seed), collections.defaultdict(list)
    for split, texts in first.items():
        for text in texts:
            fact, claim = by_claim[text]
            selection.take(fact, claim, split)
            if split == 'calibration' and not claim['key']['stratum'].endswith('plain'):
                chosen[fact.level].append(claim)
    for level in LEVELS:
        new = selection.draw(level, 'broad', {'calibration': PAIRS - len(chosen[level]) // 2})
        chosen[level] += [claim for _, claim in new]
    return [by_claim[claim['case']['claim']] for level in LEVELS for claim in chosen[level]]


def versions(drawn, seed):
    """Each claim once with its neutral line and once with a partial one.

    Sorting puts a true and a false claim of the same level, family and form at the same place in their lists,
    and the place alone picks the sentence form and the number of members.
    """
    rng, cells, made = random.Random(seed), collections.defaultdict(list), []
    for fact, claim in drawn:
        cells[claim['key']['status']].append((fact, claim))
    for cell in cells.values():
        cell.sort(key=lambda c: (c[1]['key']['level'], c[1]['key']['family'], c[1]['key']['form']))
        for place, (fact, claim) in enumerate(cell):
            turn, number = divmod(place, len(FORMS))
            made.append((claim, reason(fact, claim, number, 1 + (turn + number) % 2, rng)))
    rng.shuffle(made)
    out = []
    for place, (claim, (line, named)) in enumerate(made, 1):
        for kind, why, names in (('neutral', claim['case']['whyLoadBearing'], []), ('partial', line, named)):
            ids = {'id': f'p{place:02d}-{kind[0]}'}
            out.append({'case': {**claim['case'], **ids, 'pair': f'p{place:02d}', 'reason': kind, 'whyLoadBearing': why},
                        'key': {**claim['key'], **ids, 'members': names}})
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--repo', default=str(generate.HERE), help='a clone that holds the pinned commit')
    parser.add_argument('--out', type=pathlib.Path, default=generate.HERE)
    args = parser.parse_args(argv)

    def load(name):
        return json.loads((generate.HERE / f'{name}.json').read_text(encoding='utf-8'))

    refused = {r['claim'] for r in load('rejected')['rejected']}
    found = [(f, c) for f, c in generate.pool(generate.Repo(args.repo)) if c['case']['claim'] not in refused]
    first = {split: [c['claim'] for c in load(f'cases-{split}')['cases']] for split in generate.PAIRS}
    made = versions(extend(found, first, generate.SEED), generate.SEED)
    for part in ('case', 'key'):
        generate.write(args.out / f'{part}s-partial-calibration.json',
                       {'commit': generate.COMMIT, 'seed': generate.SEED, f'{part}s': [m[part] for m in made]})
    print(f'{len(made)} cases from {len(made) // 2} claims')
    return 0


if __name__ == '__main__':
    sys.exit(main())
