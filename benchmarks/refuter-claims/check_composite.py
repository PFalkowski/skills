"""Recompute every clause of a composite claim from its own words, and refuse a paragraph that does not add up.

Each clause is read with the patterns below, not with the generator's templates, and turned into a set of
members and a test that check_cases.py can run. No word of the paragraph may be left unread.
"""
import argparse
import collections
import json
import pathlib
import re
import sys
import tokenize

import check_cases
from check_cases import HERE, MEMBER, TICK, Unclear

THE, ITS, HERE_IN = '(?:it|the module|the document)', "(?:its|the (?:module|document)'s)", 'in (?:it|the module|the document)'
ONE = f'(?:{MEMBER.pattern})'
NAMES = f'(?P<names>{ONE}(?:(?:, | and ){ONE})*)'
BUT = f'(?: except {NAMES})?'
NOUN = (r'(?P<noun>`[^`]+` calls?|`raise`(?: statements?)?|(?:command-line )?options?'
        r'|top-level functions?(?: other than `main`)?|tests?|relative links?)')
DOES = r'(?P<does>(?:pass|raise|has|have|is|are|call|take|point|name|resolve|link)(?:es|s)? ?.+)'
OTHER = r'other (?P<kind>Python|Markdown) files?'
OWNER = re.compile(r"(calls?) the module's |(links? to) the document$")

PATTERNS = [(form, re.compile(pattern)) for form, pattern in (
    # consequences
    ('only', rf'a change to how {THE} (?P<stay>calls `[^`]+`) stays inside {NAMES}'),
    ('only', rf'a rename of (?P<rename>`\w+\(\)`) touches no Python file besides this one(?: and|,) {NAMES}'),
    ('no', rf'a rename of (?P<rename>it) touches no other Python file{BUT}'),
    ('only', rf'no other (?P<moved>document) besides {NAMES} has a link to fix when this one moves'),
    ('every', rf'catching (?P<catch>`\w+`) is enough for every `raise` {HERE_IN}{BUT}'),
    ('every', rf'every `subprocess.run` call {HERE_IN}{BUT} (?P<fails>raises when its command fails)'),
    ('no', rf'{THE} accepts (?:an (?P<empty>empty) command line|a command line that gives nothing but {NAMES})'),
    # two files
    ('every', rf'all (?P<both>options|top-level functions) that it shares with (?P<peer>`[^`]+`){BUT} '
              r'(?:have the same default|are word for word the same) in both files'),
    ('every', rf'{THE} gives (?:both )?{NAMES} the same (?P<both>default) as (?P<peer>`[^`]+`) does'),
    ('every', rf'{ITS} {NAMES} are unchanged (?P<both>copies) of the ones in (?P<peer>`[^`]+`)'),
    # other files
    ('no', rf'no {OTHER}{BUT} {DOES}'),
    ('only', rf'{NAMES} (?:is|are) the only {OTHER} that {DOES}'),
    ('only', rf'apart from {NAMES}, no {OTHER} {DOES}'),
    ('only', rf'outside the (?P<kind>module), only {NAMES} {DOES}'),
    # things in the file
    ('every', rf'(?:all|each) of {ITS} {NOUN}{BUT} {DOES}'),
    ('every', rf'{ITS} {NOUN} all {DOES}'),
    ('every', rf'every {NOUN} {HERE_IN} {DOES}'),
    ('every', rf'all of which{BUT} {DOES}'),
    ('every', rf'{THE} passes (?P<word>`[^`]+`) to every (?P<callee>`[^`]+`) call'),
    ('every', rf'{THE} never calls (?P<callee>`[^`]+`) without (?P<word>`[^`]+`)'),
    ('no', rf'{THE} never passes (?P<word>`[^`]+`) to (?P<callee>`[^`]+`)'),
    ('no', rf'(?:none|not one) of {ITS} {NOUN}{BUT} {DOES}'),
    ('only', rf'no {NOUN} {HERE_IN} but {NAMES} {DOES}'),
    ('no', rf'no {NOUN} {HERE_IN} {DOES}'),
    ('no', rf'none of which{BUT} {DOES}'),
    ('only', rf'of which only {NAMES} {DOES}'),
    ('only', rf'of {ITS} {NOUN}, only {NAMES} {DOES}'),
    ('only', rf'{NAMES} (?:is|are) the only {NOUN} {HERE_IN} that {DOES}'),
)]
Reading = collections.namedtuple('Reading', 'form things test names does')


class Paragraph:
    def __init__(self, checker, subject, clauses):
        self.checker, self.subject, self.clauses = checker, subject, clauses
        self.opening = re.fullmatch(rf'`{re.escape(subject)}` (?:has|declares|makes|holds) (\d+) (.+)', clauses[0])
        if not self.opening:
            raise Unclear('the opening clause cannot be read')

    def set_of(self, noun):
        noun = re.sub('^`raise`$', '`raise` statement', re.sub('^option', 'command-line option', noun))
        return self.checker.things(f'{noun} {"declared " if "option" in noun else ""}in `{self.subject}`')

    def others(self, kind):
        noun = 'Markdown files in the repository' if kind in ('Markdown', 'document') else 'Python files in the repository'
        return [t for t in self.checker.things(noun) if t.path != self.subject]

    def settled(self, does):
        does = OWNER.sub(lambda m: f'{m[1]} ' if m[1] else f'{m[2]} `{self.subject}`', does)
        return does, self.checker.property(re.sub('^(is|are) also ', r'\1 ', does))

    def read(self, text):
        for form, pattern in PATTERNS:
            if m := pattern.fullmatch(text):
                found = collections.defaultdict(lambda: None, m.groupdict())
                names = MEMBER.findall(found['names'] or '')
                if found['peer']:
                    return self.peers(found['both'], found['peer'].strip('`'), names, ' except ' in text)
                noun, does = found['noun'], found['does']
                if found['callee']:
                    noun, does = f'{found["callee"]} calls', f'pass {found["word"]}'
                things = None
                if found['stay']:
                    noun, does = 'top-level functions', found['stay']
                    self.only_inside_functions(does)
                elif found['rename']:
                    name = found['rename'] if found['rename'] != 'it' else self.defined()
                    things, does = self.others('Python'), f'calls {name}'
                    self.no_other_mention(name.strip('`()'))
                elif found['moved']:
                    things, does = self.others('document'), f'links to `{self.subject}`'
                elif found['catch']:
                    noun, does = '`raise` statements', f'raise {found["catch"]}'
                elif found['fails']:
                    noun, does = '`subprocess.run` calls', 'pass `check=True`'
                elif 'command line' in text and not noun and not does:
                    noun, does = 'options', 'is declared with `required=True`'
                    self.only_options()
                elif found['kind']:
                    things = self.others(found['kind'])
                elif 'of which' in text:
                    noun = self.opening[2]
                does, test = self.settled(does)
                return Reading(form, things or self.set_of(noun), test, names, does)
        raise Unclear(f'no reading of: {text}')

    def read_premise(self, text, outcome):
        """The fact before `so`: named members of the set that the consequence is about have its property."""
        if text == f'the module defines {self.defined(strict=False)}':
            return None
        m = re.fullmatch(rf'{NAMES} (?P<not>is not|do not|does not) (?P<does>.+)', text) or \
            re.fullmatch(rf'{NAMES} {DOES}', text.replace('the `subprocess.run` call', 'the call'))
        if not m:
            raise Unclear(f'no reading of: {text}')
        negative = m.groupdict().get('not')
        does, test = self.settled(('is ' if negative == 'is not' else '') + m['does'])
        return Reading('lookup', outcome.things, test, MEMBER.findall(m['names']), f'not {does}' if negative else does)

    # ------------------------------------------------------ what a consequence also promises

    def defined(self, strict=True):
        """The function that `The module defines ...` names, once it is found at the top level of the file."""
        for clause in self.clauses:
            if m := re.fullmatch(r'the module defines (`\w+\(\)`)', clause):
                if f'`{m[1].strip("`()")}`' in {n for t in self.set_of('top-level functions') for n in t.names}:
                    return m[1]
        if strict:
            raise Unclear('no function for `it`')

    def only_inside_functions(self, does):
        name = re.fullmatch('calls `([^`]+)`', does)[1]
        blocks = [(t.body[0].start[0], t.body[-1].end[0]) for t in self.set_of('top-level functions')]
        for line, _ in self.checker.calls_in(self.checker.tokens(self.subject), name):
            if not any(first <= line <= last for first, last in blocks):
                raise Unclear(f'{self.subject}:{line} calls {name} outside every top-level function')

    def no_other_mention(self, name):
        naming = {p for p, _, _ in self.checker.grep(name, '**/*.py', flags='-nwF')} - {self.subject}
        if naming != set(self.checker.callers(name)) - {self.subject}:
            raise Unclear(f'another Python file names {name} without calling it')

    def only_options(self):
        text = self.checker.text(self.subject)
        if re.search(r'add_argument\(\s*[\'"]\w', text) or re.search(r'\.error\(|add_subparsers|_group\(', text):
            raise Unclear('the parser asks for more than its options')

    def peers(self, what, peer, names, narrowed):
        """Options or functions that both files have; the test is whether the two agree on one."""
        checker = self.checker
        if what in ('default', 'options'):
            mine, theirs = self.defaults(self.subject), self.defaults(peer)
            things, does = self.set_of('options'), 'have the same default in both files'
        else:
            mine, theirs = self.bodies(self.subject), self.bodies(peer)
            things, does = self.set_of('top-level functions'), 'are word for word the same in both files'
        things = [t for t in things if min(t.names, key=len) in theirs]
        if what in ('default', 'copies'):
            if any(sum(n in t.names for t in things) != 1 for n in names):
                raise Unclear(f'{peer} does not have all of {names}')
            things, names = [t for t in things if t.names & set(names)], []
        for thing in things:
            name = min(thing.names, key=len)
            if mine[name] is None and theirs[name] is None:
                raise Unclear(f'{name} has no default in either file')
        return Reading('every', things, lambda t: (mine[min(t.names, key=len)] == theirs[min(t.names, key=len)], t.line),
                       names, does)

    def defaults(self, path):
        found = {}
        for _, arguments in self.checker.calls_in(self.checker.tokens(path), '.add_argument'):
            names = [t.string.strip('\'"') for t in arguments if t.type == tokenize.STRING and t.string[1:2] == '-']
            depth, value = 0, None
            for at, token in enumerate(arguments):
                if token.string in ('(', '[', '{', ')', ']', '}'):
                    depth += 1 if token.string in '([{' else -1
                if not depth and token.string == 'default' and arguments[at + 1].string == '=':
                    value = []
                elif not depth and token.string == ',' and value is not None:
                    break
                elif value is not None:
                    value.append(token.string)
            for name in names[:1] if not any(n.startswith('--') for n in names) else \
                    [n for n in names if n.startswith('--')][:1]:
                found[f'`{name}`'] = value and ''.join(value[1:]).replace('"', "'")
        return found

    def bodies(self, path):
        lines, found = self.checker.text(path).split('\n'), {}
        for thing in self.checker.function_set(path, 'top-level function'):
            last = max(t.end[0] for t in thing.body if t.type not in (tokenize.DEDENT, tokenize.NEWLINE))
            first = thing.line - 1
            while lines[first - 1].startswith('@'):
                first -= 1
            found[min(thing.names)] = '\n'.join(lines[first:last]).rstrip()
        return found


def unread(claim, clauses):
    """What the paragraph says beyond its clauses and the words that join them."""
    left = claim
    for place, clause in enumerate(clauses):
        glue = re.match(r'(?:\. |, and |, so |, while |, )?' if place else '', left)[0]
        left = left[len(glue):]
        want = clause[0].upper() + clause[1:] if glue == '. ' else clause
        if not left.startswith(want) or (place and not glue):
            return left
        left = left[len(want):]
    return '' if left == '.' else left


def problems(checker, case, key):
    """Why the key of a composite is wrong; an empty list when every clause comes out as it says."""
    try:
        texts, found = [c['text'] for c in key['clauses']], []
        if rest := unread(case['claim'], texts):
            return [f'the clauses leave this unread: {rest}']
        page = Paragraph(checker, case['cluster'], texts)
        so = next(n for n, t in enumerate(texts) if n and f', so {t}' in case['claim'])
        if len(page.set_of(page.opening[2])) != int(page.opening[1]) or not key['clauses'][0]['holds']:
            found.append('the opening clause does not hold')
        readings = {n: page.read(t) for n, t in enumerate(texts) if n not in (0, so - 1)}
        readings[so - 1] = page.read_premise(texts[so - 1], readings[so])
        false = []
        for place, reading in readings.items():
            if not reading:
                continue
            if reading.form == 'lookup':
                negative = reading.does.startswith('not ')
                chosen = [t for t in reading.things if t.names & set(reading.names)]
                holds = len(chosen) == len(reading.names) and all(reading.test(t)[0] != negative for t in chosen)
                breaking = []
            else:
                holds, _, breaking = checker.judge(*reading[:4])
            if holds != key['clauses'][place]['holds']:
                found.append(f'computed {holds} for: {texts[place]}')
            if not holds:
                false.append((texts[place], breaking))
        status, stratum = ('refuted', 'overstated_composite') if false else ('confirmed', 'true_composite')
        if (key['status'], key['stratum']) != (status, stratum) or len(false) > 1:
            found.append(f'{len(false)} false clauses, the key says {key["stratum"]}')
        if len(false) == 1:
            (text, breaking), said = false[0], key['exception'] or {}
            if [(t.path, line) for t, _, line in breaking] != [(said.get('path'), said.get('line'))] \
                    or said['what'] not in breaking[0][0].names:
                found.append(f'computed exceptions {[(t.path, line) for t, _, line in breaking][:4]}, the key says {said}')
            part = key['narrowed_clause'] or ''
            fixed = [part if t == text else t for t in texts]
            if not part or unread(key['narrowed'], fixed):
                found.append('the narrowed paragraph does not differ in the false clause alone')
            elif not checker.judge(*Paragraph(checker, case['cluster'], fixed).read(part)[:4])[0]:
                found.append('the narrowed clause does not hold')
        elif key['exception'] or key['narrowed'] or key['narrowed_clause']:
            found.append('an exception or a narrowed version of a true paragraph')
        need = readings.get(key['need_clause'])
        if not need or not key['clauses'][key['need_clause']]['holds']:
            return [*found, 'the need rests on no true clause']
        positive = need.form == 'every' or need.form == 'lookup' and not need.does.startswith('not ')
        return found + checker.need_problems(case['whyLoadBearing'], key, need.does, positive, need.things, need.test)
    except Unclear as problem:
        return [f'unclear: {problem}']


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--repo', default=str(HERE), help='a clone that holds the pinned commit')
    parser.add_argument('--dir', type=pathlib.Path, default=HERE, help='the folder with the case and key files')
    args = parser.parse_args(argv)
    cases = json.loads((args.dir / 'cases-composite-calibration.json').read_text(encoding='utf-8'))
    keys = json.loads((args.dir / 'keys-composite-calibration.json').read_text(encoding='utf-8'))['keys']
    checker, bad = check_cases.Checker(args.repo, cases['commit']), 0
    for case, key in zip(cases['cases'], keys, strict=True):
        if case['id'] != key['id'] or (reasons := problems(checker, case, key)):
            bad += 1
            print(f'REJECTED {case["id"]}: {case["claim"]}\n  {"; ".join(reasons)}')
    print(f'{len(keys)} paragraphs checked, {bad} rejected')
    for name, score in check_cases.guessers(cases['cases'], keys).items():
        print(f'  {name}: {score:.1%}')
    print(f'  wording alone, each half of the pairs trained on the other: '
          f'{check_cases.crossfit(cases["cases"], keys, [int(k["twin"].split(".")[1]) % 2 for k in keys]):.1%}')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
