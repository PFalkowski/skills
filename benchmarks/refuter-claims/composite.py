"""Write level 4 claims: a paragraph of three to five facts about one file that ends in a consequence.

In a true composite every clause holds. In an overstated one exactly one clause is false as worded, by one real
exception, and it is never the opening clause. Both are built from the same shape: the same kinds of clause in
the same places with the same scope words. README.md describes the three steps of difficulty.
"""
import argparse
import ast
import collections
import dataclasses
import functools
import itertools
import json
import pathlib
import random
import re
import sys

import generate
import partial

STEPS = {1: 1, 2: 2, 3: 3}  # statements between the opening clause and the consequence
VISIBILITY = {1: 'in the things another clause counts', 2: 'in other things of the same file', 3: 'in another file'}
PAIRS = 15
FLOORS = {1: 3, 2: 3, 3: 3}
OPENING = {'options': 'declares', 'calls': 'makes', 'tests': 'holds'}
ANY = {
    'every': ('all of {its} {many} {do}', 'each of {its} {many} {does}', '{its} {many} all {do}'),
    'no': ('none of {its} {many} {do}', 'not one of {its} {many} {does}'),
    'only': ('{names} {are} the only {noun} {here} that {verb}', 'of {its} {many}, only {names} {verb}',
             'no {one} {here} but {names} {does}'),
}
WORDING = {
    ('calls', 'every'): ('{it} passes {ticks[0]} to every {callee} call', '{it} never calls {callee} without {ticks[0]}'),
    ('calls', 'no'): ('{it} never passes {ticks[0]} to {callee}', 'none of {its} {many} {do}'),
    ('raises', 'every'): ('every `raise` {here} {does}', 'all of {its} {many} {do}'),
    ('raises', 'no'): ('no `raise` {here} {does}', 'none of {its} {many} {do}'),
    ('options', 'every'): ('every option {here} {does}', 'each of {its} options {does}', 'all of {its} options {do}'),
    ('options', 'no'): ('no option {here} {does}', 'none of {its} options {do}'),
    ('joined', 'every'): ANY['every'][:2],
    ('joined', 'only'): ANY['only'][:2],
    ('callers', 'no'): ('no {one} {does}',),
    ('callers', 'only'): ('{names} {are} the only {noun} that {verb}', 'apart from {names}, no {one} {does}',
                          'outside {the}, only {names} {verb}'),
    ('compared', 'every'): ('all {many} {do}',),
    ('compared', 'both'): ('{it} gives both {all} the same default as {ticks[0]} does',),
    ('compared', 'same'): ('{it} gives {all} the same default as {ticks[0]} does',),
    ('compared', 'copied'): ('{its} {all} are unchanged copies of the ones in {ticks[0]}',),
}
WORDING['linkers', 'no'], WORDING['linkers', 'only'] = WORDING['callers', 'no'], WORDING['callers', 'only'][:2]
DULL = ('print', 'Path', 'open', 'len')


@dataclasses.dataclass(frozen=True)
class Clause:
    """One thing a paragraph can say about its file: a form over a fact, with the members it names."""
    subject: str
    group: str
    form: str
    holds: bool
    fact: generate.Fact
    shown: tuple = ()
    exception: int | None = None

    @property
    def kind(self):
        return self.group, self.form, len(self.shown)

    @property
    def sort(self):
        """Two clauses of one sort read as a repetition: `only` about two different parameters, for example."""
        return self.nouns, self.form, self.fact.topic.split(':')[0]

    @property
    def source(self):
        """The fact behind the clause; one about two files is the same fact from either side."""
        return self.fact.topic if self.across else (self.subject, self.fact.topic)

    @property
    def across(self):
        return self.group in ('callers', 'linkers', 'joined', 'compared')

    def names(self, *more):
        return ' and '.join(self.fact.items[i].short for i in (*self.shown, *more))

    @property
    def nouns(self):
        place = re.compile(rf'(?: declared)? in `{re.escape(self.subject)}`$')
        return place.sub('', self.fact.one), place.sub('', self.fact.many)


def compared_facts(repo):
    """Options and functions that two files share, and whether both files give them the same default or body."""
    options, functions = {}, {}
    for path, tree in repo.trees.items():
        if not generate.own(path):
            continue
        declared = generate.options_of(tree)
        defaults = {n: next((k.value for k in node.keywords if k.arg == 'default'), None) for n, node in declared}
        if all(v is None or isinstance(v, ast.Constant) for v in defaults.values()):
            options[path] = {n: (node.func.end_lineno, defaults[n] and ast.unparse(defaults[n]))
                             for n, node in declared if n.startswith('-')}
        functions[path] = {f.name: (f.lineno, ast.get_source_segment(repo.text[path], f))
                           for f in generate.top_functions(tree) if not f.decorator_list}
    for family, shared, noun, does in (
            ('options', options, 'command-line option', generate.verb('have', 'the same default in both files')),
            ('functions', functions, 'top-level function', generate.verb('be', 'word for word the same in both files'))):
        for path, other in itertools.permutations(sorted(shared), 2):
            names = [n for n in shared[path] if n in shared[other]]
            if family == 'options':
                given = [n for n in names if shared[path][n][1] or shared[other][n][1]]
                if len(given) < len(names) and len(given) > 4:
                    continue
                names = given
            items = tuple(generate.Item(f'`{n}`', f'`{n}`', path, shared[path][n][0]) for n in names)
            yield path, generate.Fact(
                family, 3, f'same:{family}:{"+".join(sorted((path, other)))}', f'{noun} that it shares with `{other}`',
                f'{noun}s that it shares with `{other}`', items,
                tuple(shared[path][n][1] == shared[other][n][1] for n in names), *does, scope=path, joined=True)


def subject_facts(repo, reserved=()):
    """(file, group, fact) for every fact that one file can be the subject of, except the reserved ones."""
    quoted = {p: ' '.join(n.value for n in ast.walk(t) if isinstance(n, ast.Constant) and isinstance(n.value, str))
              for p, t in repo.trees.items()}
    everywhere = ' '.join(quoted.values())
    for path, fact in compared_facts(repo):
        yield path, 'compared', fact
    for fact in generate.all_facts(repo, FLOORS):
        kind, _, rest = fact.topic.partition(':')
        home = re.search(r' in `([^`]+)`$', fact.one)
        if f'{fact.topic} | {fact.one}' in reserved:
            continue
        if kind == 'callers' and f'{rest}(' in everywhere or fact.family == 'calls' and home \
                and f'{fact.one.split("`")[1]}(' in quoted[home[1]]:
            continue
        if kind in ('callers', 'links-to') and fact.level == 2 and fact.one.endswith('in the repository'):
            path = fact.scope
            keep = [n for n, i in enumerate(fact.items) if i.path != path]
            noun = fact.one.removesuffix(' in the repository')
            many = fact.many.removesuffix(' in the repository')
            local = {f.name for f in generate.top_functions(repo.trees[path])} if kind == 'callers' else {rest}
            if len(keep) < len(fact.items) and rest in local:
                yield path, 'callers' if kind == 'callers' else 'linkers', dataclasses.replace(
                    fact, one=f'other {noun}', many=f'other {many}', items=tuple(fact.items[n] for n in keep),
                    holds=tuple(fact.holds[n] for n in keep), evidence=tuple(fact.evidence[n] for n in keep))
        elif fact.level == 1 and home and not fact.joined:
            yield home[1], fact.family, fact
        elif kind in ('option-named-in', 'option-shared', 'used-in'):
            yield home[1], 'joined', fact


def clauses(subject, group, fact, rng):
    """Every clause this fact supports: true, or false by exactly one member."""
    held = [i for i, h in enumerate(fact.holds) if h]
    missing = [i for i, h in enumerate(fact.holds) if not h]
    names = collections.Counter(i.short for i in fact.items)
    make = functools.partial(Clause, subject, group, fact=fact)

    def clean(indexes):
        return all(names[fact.items[i].short] == 1 and generate.own(fact.items[i].path) for i in indexes)

    every = 'every'
    if group == 'compared' and len(fact.items) < 5:
        every = 'copied' if fact.family == 'functions' else 'both' if len(fact.items) == 2 else 'same'
    if len(fact.items) < (2 if every == 'both' else 3):
        return
    if group not in ('callers', 'linkers') and len(missing) < 2 and clean(missing):
        yield make(every, not missing, exception=missing[0] if missing else None)
    if group == 'compared':
        return
    if len(held) < 2 and clean(held) and fact.nearby:
        yield make('no', not held, exception=held[0] if held else None)
    for size in (1, 2):
        if len(held) in (size, size + 1) and len(missing) > 1 and clean(held):
            order = rng.sample(held, len(held))
            yield make('only', len(held) == size, shown=tuple(sorted(order[:size])),
                       exception=order[size] if len(held) > size else None)


# ---------------------------------------------------------------- wording

def listed(names):
    return ' and '.join([', '.join(names[:-1]), names[-1]] if names[1:] else names)


def say(clause, variant, near, hangs, narrowed=False):
    """The clause as a statement. `near` the opening clause the file is `it`, later it is named by its kind.

    `hangs` makes it a relative clause of the opening. The narrowed version always takes the plainest wording.
    """
    the = 'the document' if clause.subject.endswith('.md') else 'the module'
    it, its, here = ('it', 'its', 'in it') if near else (the, f'{the}\'s', f'in {the}')
    does, do, (one, many) = clause.fact.does, clause.fact.do, clause.nouns
    if clause.group in ('callers', 'linkers'):
        does, do = (re.sub(r'^(calls?) `', rf"\1 {the}'s `", t).replace(f'to `{clause.subject}`', f'to {the}')
                    for t in (does, do))
    if not hangs:
        one, many = one.replace('command-line ', ''), many.replace('command-line ', '')
    names = [clause.fact.items[i].short for i in (*clause.shown, *([clause.exception] if narrowed else []))]
    single = len(names) == 1
    ticks = re.findall('`[^`]+`', f'{does} {one}' if clause.group == 'compared' else does)
    said = {'the': the, 'it': it, 'its': its, 'here': here, 'one': one, 'many': many, 'does': does, 'do': do,
            'names': listed(names) if names else '', 'are': 'is' if single else 'are',
            'noun': one if single else many, 'verb': does if single else do, 'ticks': ticks,
            'callee': re.match('`[^`]+`|', one)[0], 'all': listed([i.short for i in clause.fact.items])}
    if clause.form != 'only' and narrowed:
        if hangs:
            return f'{"all" if clause.form == "every" else "none"} of which except {names[0]} {do}'
        said['many'], said['one'] = f'{many} except {names[0]}', f'{one} except {names[0]}'
        if clause.group == 'compared' and clause.form != 'every':
            said['all'] = listed([i.short for i in clause.fact.items if i.short not in names])
            return WORDING['compared', 'copied' if clause.form == 'copied' else 'same'][0].format(**said)
        if clause.group == 'compared':
            return 'all {many} {do}'.format(**said)
        if clause.group in ('callers', 'linkers'):
            return 'no {one} {does}'.format(**said)
        return ANY[clause.form][0].format(**said)
    if hangs:
        return {'every': 'all of which {do}', 'no': 'none of which {do}', 'only': 'of which only {names} {verb}'}[
            clause.form].format(**said)
    forms = WORDING.get((clause.group, clause.form)) or ANY[clause.form]
    return forms[0 if narrowed else variant % len(forms)].format(**said)


def consequence(clause):
    """(premise of shown members, whether they have the property, text maker), or None when nothing follows."""
    fact, topic = clause.fact, clause.fact.topic
    noun = 'document' if clause.subject.endswith('.md') else 'module'
    ticked = re.findall('`([^`]+)`', fact.does)
    if clause.form == 'only':
        shown = {fact.items[i].short for i in (*clause.shown, *filter(None, [clause.exception]))}
        if clause.group == 'functions' and topic.startswith('calls:') and ticked[0] not in DULL \
                and f'`{ticked[0]}`' not in shown:
            return lambda names: f'a change to how the {noun} calls `{ticked[0]}` stays inside {names}'
        if clause.group == 'callers':
            return lambda names: f'a rename of `{ticked[0]}` touches no Python file besides this one' + (
                f', {names}' if ' and ' in names else f' and {names}')
        if clause.group == 'linkers':
            return lambda names: f'no other document besides {names} has a link to fix when this one moves'
    if clause.form == 'no' and clause.group == 'callers':
        return lambda names: f'a rename of it touches no other Python file{f" except {names}" if names else ""}'
    if clause.form == 'every' and clause.group == 'raises':
        return lambda names: f'catching `{ticked[0]}` is enough for every `raise` in the {noun}' + (
            f' except {names}' if names else '')
    if clause.form == 'every' and topic == 'call:subprocess.run:check':
        return lambda names: f'every `subprocess.run` call in the {noun}{f" except {names}" if names else ""} ' \
                             'raises when its command fails'
    if clause.form == 'no' and topic == 'option:required':
        return lambda names: f'the {noun} accepts a command line that gives nothing but {names}' if names else \
            f'the {noun} accepts an empty command line'
    return None


def premise(clause, rng):
    """(text, members it names, whether they have the property): a true fact the consequence leans on."""
    fact, held = clause.fact, clause.form != 'no'
    if clause.group == 'callers' and not held:
        return f'the module defines {re.findall("`[^`]+`", fact.does)[0]}', (), held
    shown = clause.shown or (rng.choice([i for i, h in enumerate(fact.holds) if h == held]),)
    does = (fact.do if len(shown) == 2 else fact.does) if held else fact.does_not
    the = 'the document' if clause.subject.endswith('.md') else 'the module'
    does = re.sub(r'^(calls?) `', rf"\1 {the}'s `", does) if clause.group == 'callers' else does.replace(
        f'to `{clause.subject}`', f'to {the}')
    names = [fact.items[i].short for i in shown]
    if clause.group == 'calls':
        names = [n.replace('the call', 'the `subprocess.run` call') for n in names]
    return f'{" and ".join(names)} {does}', shown, held


def capital(text):
    return text[0].upper() + text[1:]


def paragraph(layout, opening, statements, reason, outcome):
    """The clauses joined in one of two orders: the consequence at the end, or right after the opening."""
    first, *rest = statements
    joint = ', ' if re.match('(all |none )?of which ', first) else ', and '
    cause = capital(f'{reason}, so {outcome}.')
    if layout == 'last':
        later = [capital(f'{", while ".join(rest)}.')] if rest else []
        return ' '.join([f'{opening}{joint}{first}.', *later, cause])
    pairs = [', and '.join(statements[:2]), *statements[2:]]
    return ' '.join([f'{opening}.', cause, *(capital(f'{p}.') for p in pairs)])


# ---------------------------------------------------------------- building

@dataclasses.dataclass(frozen=True)
class Shape:
    step: int
    layout: str
    target: int          # which statement may be false; the number of statements means the consequence
    opening: str         # the group the opening clause counts
    kinds: tuple         # the kind of each statement, then of the consequence
    variants: tuple
    hangs: bool          # the first statement is about the things the opening counts
    need: int            # which true statement the plan needs; the target means the premise


class Builder:
    def __init__(self, repo, seed, reserved=()):
        self.repo, self.rng = repo, random.Random(seed)
        self.files = collections.defaultdict(lambda: collections.defaultdict(list))
        self.openings = collections.defaultdict(dict)
        for path, group, fact in subject_facts(repo, reserved):
            if not generate.own(path):
                continue
            if group in ('options', 'functions', 'tests', 'calls', 'raises', 'links'):
                self.openings[path].setdefault(fact.one, Clause(path, group, 'count', True, fact))
            for clause in clauses(path, group, fact, self.rng):
                self.files[path][clause.holds].append(clause)
        self.used, self.turn = set(), collections.Counter()

    @functools.cache
    def outcome(self, clause):
        """Whether this clause can be said as a consequence that is exactly as true as the clause."""
        if not consequence(clause):
            return False
        text = self.repo.text[clause.subject]
        if clause.group == 'options':
            return not re.search(r'\.error\(|add_subparsers|_group\(', text)
        if clause.group == 'callers':
            name = re.findall(r'`(\w+)\(\)`', clause.fact.does)[0]
            naming = {p for p in self.repo.ending('.py') if re.search(rf'\b{name}\b', self.repo.text[p])}
            return naming - {clause.subject} == {i.path for i, h in zip(clause.fact.items, clause.fact.holds) if h}
        return True

    def build(self, path, step, layout, target, goal=None, shape=None):
        """A random paragraph about this file, of the given shape if there is one; None when it cannot be.

        How visible the exception is while the other clauses are checked depends on what those clauses look at,
        so the watched clause is chosen first and the others around it.
        """
        count, rng = STEPS[step], self.rng
        pool = [c for c in self.files[path][True] if c.source not in self.used]

        def pick(place, taken, fits):
            like = 3 if place in (target, count) else 2
            fitting = [c for c in pool if c.source not in taken and fits(c)
                       and (not shape or c.kind[:like] == shape.kinds[place][:like]) and (place < count or self.outcome(c))]
            if not fitting:
                return None
            kind = rng.choice(sorted({c.kind for c in fitting}))
            return rng.choice([c for c in fitting if c.kind == kind])

        goal = goal or pick(target, (), lambda c: c.across == (step == 3))
        openings = [o for o in self.openings[path].values() if goal and (not shape or o.group == shape.opening)
                    and (step == 3 or (o.nouns == goal.nouns) == (step == 1))]
        if not openings:
            return None
        opening, parts = rng.choice(openings), {target: goal}
        for place in range(count + 1):
            if place != target:
                said = {p.sort for n, p in parts.items() if n < count}
                parts[place] = pick(place, {p.source for p in parts.values()}, lambda c: (
                    (place == count or not c.across and c.sort not in said)
                    and (step != 2 or c.nouns != goal.nouns)))
                if not parts[place]:
                    return None
        parts = [parts[place] for place in range(count + 1)]
        hangs = parts[0].nouns == opening.nouns and layout == 'last' and parts[0].group != 'compared'
        if shape:
            return (opening, parts, shape) if hangs == shape.hangs else None
        wrong = goal.fact.items[goal.exception].short if goal.exception is not None else None
        needs = [n for n in range(count) if n != target and self.needed(parts[n], wrong)]
        if parts[-1].kind[:2] != ('callers', 'no') and (not wrong or wrong not in f'{parts[-1].names()} {parts[-1].fact.does}'):
            needs.append(target)
        if not needs:
            return None
        return opening, parts, Shape(step, layout, target, opening.group, tuple(p.kind for p in parts),
                                     tuple(rng.randrange(6) for _ in range(count)), hangs, rng.choice(needs))

    @staticmethod
    def needed(clause, wrong):
        """The clause's fact without the exception of the paragraph, when it still has members to name."""
        if wrong and wrong in clause.fact.does:
            return None
        keep = [n for n, i in enumerate(clause.fact.items) if i.short != wrong]
        fact = dataclasses.replace(clause.fact, items=tuple(clause.fact.items[n] for n in keep), evidence=(),
                                   holds=tuple(clause.fact.holds[n] for n in keep))
        return fact if len(partial.members(fact, {'key': {'form': clause.form}})) > 1 else None

    def write(self, opening, parts, shape, number):
        """The case and key of one paragraph."""
        rng, *statements, last = self.rng, *parts
        head = f'`{opening.subject}` {OPENING.get(opening.group, "has")} {len(opening.fact.items)} {opening.nouns[1]}'

        def texts(narrowed):
            out = []
            for place, (clause, variant) in enumerate(zip(statements, shape.variants)):
                out.append(say(clause, variant, place == 0 and shape.layout == 'last', place == 0 and shape.hangs,
                               narrowed and place == shape.target))
            wrong = narrowed and shape.target == len(statements)
            names = last.names(*[last.exception] * wrong)
            return out, consequence(last)(names)

        because, shown, held = premise(last, rng)
        said, outcome = texts(False)
        text = paragraph(shape.layout, head, said, because, outcome)
        order = [head, *said, because, outcome] if shape.layout == 'last' else [head, because, outcome, *said]
        goal, wrong = parts[shape.target], None
        if not goal.holds:
            item = goal.fact.items[goal.exception]
            wrong = {'path': item.path, 'line': goal.fact.where(goal.exception), 'what': item.short}
        if shape.need == shape.target:
            size, at = len(shown), order.index(because)
            named = [last.fact.items[i].short for i in shown]
            does = last.fact.do if size == 2 else last.fact.does if held else last.fact.does_not
            noun = next(n for n in partial.NOUNS if re.search(rf'\b{n}\b', re.sub('`[^`]*`', '', last.fact.one)))
            need = f'this {noun} {does}' if size == 1 else f'these two {noun}s {does}'
            line = partial.FORMS[number % len(partial.FORMS)].format(members=' and '.join(named), need=need)
        else:
            needed = statements[shape.need]
            at = order.index(said[shape.need])
            line, named = partial.reason(self.needed(needed, (wrong or {}).get('what')),
                                         {'key': {'form': needed.form}}, number % len(partial.FORMS),
                                         1 + number // len(partial.FORMS) % 2, rng)
        target = order.index([*said, outcome][shape.target])
        narrowed = part = None
        if wrong:
            fixed, fixed_outcome = texts(True)
            narrowed = paragraph(shape.layout, head, fixed, because, fixed_outcome)
            part = [*fixed, fixed_outcome][shape.target]
        return {
            'case': {'level': 4, 'step': shape.step, 'cluster': opening.subject, 'claim': text, 'whyLoadBearing': line},
            'key': {'status': 'refuted' if wrong else 'confirmed',
                    'stratum': 'overstated_composite' if wrong else 'true_composite', 'level': 4, 'step': shape.step,
                    'clauses': [{'text': t, 'holds': not (wrong and n == target)} for n, t in enumerate(order)],
                    'exception': wrong, 'narrowed': narrowed, 'narrowed_clause': part, 'need_clause': at, 'members': named,
                    'knobs': {'clauses': len(order), 'visibility': VISIBILITY[shape.step], 'layout': shape.layout,
                              'watched_clause': target, 'kinds': [list(p.kind) for p in parts]}},
        }

    def twins(self, step, number, taken):
        """One overstated paragraph and a true one of the same shape, about two files not yet used in this step.

        Files that another step has used come first, so that a set leaves as many files as it can to the next.
        """
        count = STEPS[step]
        target, layout = number % (count + 1), ('last', 'middle')[number // (count + 1) % 2]
        wrong = collections.defaultdict(list)
        for path, found in self.files.items():
            for clause in found[False]:
                if path not in taken and clause.source not in self.used and clause.across == (step == 3) and (
                        target < count or self.outcome(clause)):
                    wrong[clause.kind].append(clause)
        for kind in sorted(wrong, key=lambda k: (self.turn[step, k], self.rng.random())):
            goals = self.rng.sample(wrong[kind], len(wrong[kind]))
            for goal in sorted(goals, key=lambda g: g.subject not in self.turn):
                for _ in range(12):
                    made = self.build(goal.subject, step, layout, target, goal)
                    if not made:
                        continue
                    others = [p for p in self.files if p not in taken and p != goal.subject]
                    self.rng.shuffle(others)
                    others.sort(key=lambda p: p not in self.turn)
                    for path in others:
                        if made[2].need < count and made[2].need != target and not self.files[path][True]:
                            continue
                        twin = next(filter(None, (self.build(path, step, layout, target, shape=made[2])
                                                  for _ in range(6))), None)
                        if twin:
                            for _, parts, _ in (made, twin):
                                self.used |= {p.source for p in parts}
                            self.turn.update([(step, kind), goal.subject, path])
                            taken |= {goal.subject, path}
                            return made, twin
        raise SystemExit(f'step {step}: no pair of paragraphs for place {target}')


def suite(repo, seed, reserved=(), pairs=PAIRS, steps=STEPS):
    builder, rows = Builder(repo, seed, reserved), []
    for step in steps:
        taken, drawn = set(), []
        for number in range(pairs):
            drawn += [(number, builder.write(*made, number)) for made in builder.twins(step, number, taken)]
        builder.rng.shuffle(drawn)
        for place, (number, row) in enumerate(drawn, 1):
            name = f'm{step}-{place:02d}'
            rows.append({'case': {'id': name, **row['case']}, 'key': {'id': name, 'twin': f'{step}.{number}', **row['key']}})
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--repo', default=str(generate.HERE), help='a clone that holds the pinned commit')
    parser.add_argument('--seed', type=int, default=generate.SEED)
    parser.add_argument('--out', type=pathlib.Path, default=generate.HERE)
    args = parser.parse_args(argv)
    test = json.loads((generate.HERE / 'keys-test.json').read_text(encoding='utf-8'))['keys']
    rows = suite(generate.Repo(args.repo), args.seed, {k['fact'] for k in test})
    for part in ('case', 'key'):
        generate.write(args.out / f'{part}s-composite-calibration.json',
                       {'commit': generate.COMMIT, 'seed': args.seed, f'{part}s': [r[part] for r in rows]})
    print(f'{len(rows)} paragraphs about {len({r["case"]["cluster"] for r in rows})} files')
    return 0


if __name__ == '__main__':
    sys.exit(main())
