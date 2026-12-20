"""Recompute every key from the claim's own words by a second method, and refuse what does not match.

The generator walks syntax trees and parsed JSON. This checker reads the claim as a refuter would, then uses
`git grep`, the token stream and a small JSON scanner. A claim it cannot read, or whose answer depends on
text inside a string, is refused too.
"""
import argparse
import collections
import functools
import io
import json
import math
import pathlib
import re
import subprocess
import sys
import tokenize

HERE = pathlib.Path(__file__).resolve().parent
BROAD = re.compile(r'\b(every|all|only|no|none|any|each|never|always)\b', re.I)
TICK = r'`([^`]+)`'
MEMBER = re.compile(r'the (?:call|`raise`) on line \d+(?: of `[^`]+`)?|the link to `[^`]+`'
                    r'|the `[^`]+` option of `[^`]+`|`[^`]+`')
NEED = re.compile(r'(.+) (this|these two) (?:call|statement|option|function|test|link|script|file|entry|entrie)s? (.+)\.')


class Unclear(Exception):
    """The claim cannot be read, or the code answers it differently for different readers."""


class Thing:
    """One member of the set a claim is about: the names a claim may call it by, and where it is."""

    def __init__(self, names, path, line=None, body=None):
        self.names, self.path, self.line, self.body = names, path, line, body


def has_quantifier(claim):
    return bool(BROAD.search(re.sub(r'`[^`]*`', '', claim)))


def join(base, target):
    parts = base.split('/')[:-1]
    for part in target.split('#')[0].split('/'):
        if part == '..':
            if not parts:
                return None
            parts.pop()
        elif part not in ('', '.'):
            parts.append(part)
    return '/'.join(parts)


class Checker:
    def __init__(self, root, commit):
        self.root, self.commit = str(root), commit
        self.files = self.git('ls-tree', '--full-tree', '-r', '--name-only', '-z', commit).split('\0')[:-1]

    def git(self, *args):
        done = subprocess.run(['git', '-C', self.root, *args], capture_output=True)
        if done.returncode > 1 or (done.returncode and args[0] != 'grep'):
            raise RuntimeError(done.stderr.decode())
        return done.stdout.decode('utf-8').replace('\r\n', '\n')

    @functools.cache
    def grep(self, pattern, *pathspecs, flags='-nE'):
        """(path, line number, text) of each hit; the number is 0 when only names were asked for."""
        out = self.git('grep', flags, '--full-name', '-z', '-e', pattern, self.commit, '--',
                       *(f':(top,glob){p}' for p in pathspecs))
        hits = []
        for line in out.split('\n')[:-1]:
            path, number, text = line.removeprefix(f'{self.commit}:').split('\0', 2)
            hits.append((path, int(number), text))
        return hits

    @functools.cache
    def text(self, path):
        if path not in self.files:
            raise Unclear(f'no file {path}')
        return self.git('show', f'{self.commit}:{path}')

    @functools.cache
    def tokens(self, path):
        skip = (tokenize.NL, tokenize.COMMENT)
        return [t for t in tokenize.generate_tokens(io.StringIO(self.text(path)).readline) if t.type not in skip]

    def not_in_strings(self, path, needle):
        kinds = {tokenize.STRING, getattr(tokenize, 'FSTRING_MIDDLE', tokenize.STRING)}
        if any(t.type in kinds and re.search(needle, t.string) for t in self.tokens(path)):
            raise Unclear(f'{path} holds {needle} inside a string')

    def under(self, where, suffix):
        if where == 'in the repository':
            return [p for p in self.files if p.endswith(suffix)]
        kind, folder = re.fullmatch(r'(in|under) `([^`]+)`', where).groups()
        if not folder.endswith('/'):
            return [folder]
        found = [p for p in self.files if p.startswith(folder) and p.endswith(suffix)]
        if kind == 'in' and any('/' in p[len(folder):] for p in found):
            raise Unclear(f'{folder} has subfolders')
        return found

    # -------------------------------------------------------- sets of things

    def calls_in(self, tokens, callee):
        """(line, arguments) of each call of `callee`, where arguments are the token strings inside it."""
        words = re.findall(r'\w+|\.', callee)
        strings = [t.string for t in tokens]
        for at in range(len(tokens) - len(words)):
            if strings[at:at + len(words) + 1] != words + ['(']:
                continue
            before = strings[at - 1] if at else ''
            if words[0] != '.' and before in ('.', 'def', 'class'):
                continue
            depth, end = 0, at + len(words)
            while True:
                depth += (strings[end] in '([{') - (strings[end] in ')]}') if strings[end] else 0
                if not depth:
                    break
                end += 1
            yield tokens[at + len(words) - 1].start[0], tokens[at + len(words) + 1:end]

    @staticmethod
    def keywords(arguments):
        depth, found = 0, {}
        for token, after in zip(arguments, arguments[1:]):
            if token.string in ('**',) and not depth:
                raise Unclear('a call passes ** arguments')
            if token.string and token.string in '([{':
                depth += 1
            elif token.string and token.string in ')]}':
                depth -= 1
            elif token.type == tokenize.NAME and after.string == '=' and not depth:
                at = arguments.index(after)
                found[token.string] = arguments[at + 1].string
        return found

    def call_set(self, callee, where):
        pattern = re.escape(callee) + r'\('
        found = []
        for path in sorted({p for p, _, _ in self.grep(re.escape(callee.split('.')[-1]) + r' *\(', '**/*.py')}
                           & set(self.under(where, '.py'))):
            self.not_in_strings(path, pattern)
            for line, arguments in self.calls_in(self.tokens(path), callee):
                found.append(Thing({f'the call on line {line}', f'the call on line {line} of `{path}`'}, path, line,
                                   self.keywords(arguments)))
        return found

    def raise_set(self, where):
        found = []
        for path in self.under(where, '.py'):
            tokens = self.tokens(path)
            for at, token in enumerate(tokens):
                if token.type == tokenize.NAME and token.string == 'raise':
                    name = []
                    while tokens[at + 1].type == tokenize.NAME or tokens[at + 1].string == '.':
                        at += 1
                        name.append(tokens[at].string)
                    line = token.start[0]
                    found.append(Thing({f'the `raise` on line {line}', f'the `raise` on line {line} of `{path}`'},
                                       path, line, name[-1] if name else ''))
        return found

    @functools.cache
    def option_set(self, where):
        found = []
        for path in self.under(where, '.py'):
            for line, arguments in self.calls_in(self.tokens(path), '.add_argument'):
                names = []
                for token in arguments:
                    if token.type == tokenize.STRING:
                        names.append(token.string.strip('\'"'))
                    elif token.string != ',':
                        break
                if not names:
                    raise Unclear(f'{path}:{line} computes an option name')
                name = next((n for n in names if n.startswith('--')), names[0])
                if name.startswith('-'):
                    found.append(Thing({f'`{name}`', f'the `{name}` option of `{path}`'}, path, line,
                                       self.keywords(arguments)))
        return found

    @functools.cache
    def function_set(self, path, kind):
        """Top-level functions or unittest methods, each with the tokens of its whole block."""
        tokens, level, found = self.tokens(path), 0, []
        for at, token in enumerate(tokens):
            level += (token.type == tokenize.INDENT) - (token.type == tokenize.DEDENT)
            if token.string != 'def' or token.type != tokenize.NAME:
                continue
            name = tokens[at + 1].string
            if (level == 0) if kind == 'top-level function' else (level == 1 and name.startswith('test_')):
                last = block_end(tokens, at)
                block = [t for t in tokens[at:] if t.start[0] < last]
                found.append(Thing({f'`{name}`'}, path, token.start[0], block))
        return found

    def entry_set(self, name, path):
        records = scan_records(self.text(path), name)
        return [Thing({f'`{json.loads(r["id"])}`'}, path, r.line, r) for r in records]

    def file_set(self, paths):
        return [Thing({f'`{p}`'}, p) for p in paths]

    def field_files(self, folder):
        things = self.file_set(self.under(f'in `{folder}`', '.json'))
        for thing in things:
            thing.body = scan_records(f'[{self.text(thing.path)}]', None)[0]
        return things

    def link_set(self, path):
        found = []
        for number, line in enumerate(self.text(path).split('\n'), 1):
            for piece in line.split('](')[1:]:
                target = piece.split(')')[0]
                if '://' not in target and not target.startswith('mailto:'):
                    found.append(Thing({f'the link to `{target}`'}, path, number, (target, join(path, target))))
        return found

    @functools.cache
    def linkers(self, target):
        """Each document with a link to `target`, and the line of its first one."""
        lines = {}
        for path, number, text in self.grep(re.escape(target.split('/')[-1]), '**/*.md'):
            if re.search(r'github\.com/\S+/' + re.escape(target) + r'(?![\w.-])', text):
                raise Unclear(f'{path}:{number} links to {target} by its web address')
            if any(t.line == number and t.body[1] == target for t in self.link_set(path)):
                lines.setdefault(path, number)
        return lines

    @functools.cache
    def importers(self, module):
        pattern = rf'^[ \t]*(from {module} import|import ([a-zA-Z0-9_., ]*, *)?{module}([ ,;]|$))'
        lines = {}
        for path, number, _ in self.grep(pattern, '**/*.py'):
            lines.setdefault(path, number)
        for path, number, _ in self.grep(rf'(__import__|import_module)\(.{module}\W', '**/*.py'):
            if path not in lines:
                raise Unclear(f'{path}:{number} imports {module} by a call')
        return lines

    def things(self, noun):
        def match(pattern):
            return re.fullmatch(pattern, noun)

        where = r'(in the repository|(?:in|under) `[^`]+`)'
        if m := match(rf'{TICK} calls? {where}'):
            return self.call_set(m[1], m[2])
        if m := match(rf'`raise` statements? {where}'):
            return self.raise_set(m[1])
        if m := match(rf'command-line options? declared {where}'):
            return self.option_set(m[1])
        if m := match(rf'(top-level function|test)s?( other than `main`)? in {TICK}(?: that calls? {TICK})?'):
            found = self.function_set(m[3], m[1])
            if m[2]:
                found = [t for t in found if '`main`' not in t.names]
            return [t for t in found if self.calls(t, m[4])] if m[4] else found
        if m := match(rf'entr(?:y|ies) in (?:the {TICK} list of )?{TICK}'):
            return self.entry_set(m[1], m[2])
        if m := match(rf'JSON files? in {TICK}(?: with top-level {TICK} set to {TICK})?'):
            found = self.field_files(m[1])
            return [t for t in found if t.body.get(m[2]) == m[3]] if m[2] else found
        if m := match(rf'relative links? in {TICK}'):
            return self.link_set(m[1])
        if match(r'`SKILL.md` files? outside `archive/`'):
            return self.file_set([p for p in self.files if p.split('/')[-1] == 'SKILL.md' and p[:8] != 'archive/'])
        if match(r'Markdown files? in the repository'):
            return self.file_set(self.under('in the repository', '.md'))
        if m := match(rf'Markdown files? that links? to {TICK}'):
            return self.file_set(sorted(self.linkers(m[1])))
        if m := match(rf'shell scripts? {where}'):
            return self.file_set(self.under(m[1], '.sh'))
        if m := match(rf'(JavaScript|`\.mjs`) files? {where}'):
            return self.file_set(self.under(m[2], {'JavaScript': '.js', '`.mjs`': '.mjs'}[m[1]]))
        if m := match(rf'Python files?(?: {where})?(?: that imports? {TICK})?'):
            paths = self.under(m[1] or 'in the repository', '.py')
            return self.file_set([p for p in paths if not m[2] or p in self.importers(m[2])])
        raise Unclear(f'unknown set: {noun}')

    # -------------------------------------------------------- properties

    def calls(self, thing, name):
        """Whether the block calls `name` itself, not only inside a nested function."""
        nested = [(t.start[0], block_end(thing.body, at)) for at, t in enumerate(thing.body)
                  if at and t.string in ('def', 'class') and t.type == tokenize.NAME]
        hits = {line for line, _ in self.calls_in(thing.body, name)}
        if any(first <= line < last for line in hits for first, last in nested):
            raise Unclear(f'{name} is called by a nested function')
        return bool(hits)

    @functools.cache
    def callers(self, name):
        lines = {}
        for path in {p for p, _, _ in self.grep(rf'{name}', '**/*.py')}:
            self.not_in_strings(path, rf'\b{name}\(')
            strings, importing = [], False
            for token in self.tokens(path):
                if token.type == tokenize.NEWLINE:
                    importing = False
                elif token.string in ('import', 'from') and token.line.lstrip().startswith(token.string):
                    importing = True
                elif not importing:
                    strings.append((token.string, token.start[0]))
            for (before, _), (word, line), (after, _) in zip([('', 0), *strings], strings, strings[1:]):
                if word == name and before != 'def' and after == '(':
                    lines.setdefault(path, line)
                elif word == name and before != 'def':
                    raise Unclear(f'{path}:{line} uses {name} without calling it')
        return lines

    def named(self, doc, thing):
        """Whether the document holds the option, or a name that can only mean this file, as a whole word."""
        name = min(thing.names, key=len).strip('`')
        words = {w.rstrip('.') for w in re.findall(r'[\w./<>-]+', self.text(doc))}
        if name.startswith('-'):
            return name in words
        base, folder, found = name.split('/')[-1], doc.rpartition('/')[0], False
        for word in words:
            if word.split('/')[-1] != base:
                continue
            if word == base and [p.split('/')[-1] for p in self.files if p.startswith(folder + '/')].count(base) > 1:
                raise Unclear(f'{doc} names {base}, and there are several')
            if word != base and join(doc, word) != name and not name.endswith('/' + word) and word != name:
                raise Unclear(f'{doc} names {word}, not {name}')
            found = True
        return found

    def uses(self, user, thing):
        """Whether `user` takes this function from its own module, under any name it gives that module."""
        name, stem = min(thing.names).strip('`'), thing.path.split('/')[-1].removesuffix('.py')
        loaded = rf'^\s*(\w+) = [\w.]+\(.*[\'"/]{stem}(?:\.py)?[\'"].*\)$'
        text = self.text(user)
        modules = {stem, *re.findall(loaded, text, re.M), *re.findall(rf'^\s*import {stem} as (\w+)', text, re.M)}
        words = [t.string for t in self.tokens(user) if t.type != tokenize.NEWLINE]
        through = any(a in modules and dot == '.' and b == name for a, dot, b in zip(words, words[1:], words[2:]))
        others = sum(b == name and not (a in modules and dot == '.')
                     for a, dot, b in zip(['', ''] + words, [''] + words, words))
        taken = re.search(rf'^from {stem} import (?:[^()\n]*|\([^)]*)\b{name}\b', text, re.M)
        if not through and others and not (taken and others > 1):
            raise Unclear(f'{user} has another {name}')
        return through or bool(taken)

    def runs(self, path, command):
        skip = {'if', 'then', 'do', 'else', 'elif', 'while', 'until', 'exec', 'env', 'xargs', 'sudo', 'time', '!'}
        for number, line in enumerate(shell_code(self.text(path)).split('\n'), 1):
            for part in re.split(r'[;|&(){}`]', line):
                words = [w for w in part.split() if w not in skip]
                if words and words[0] == command:
                    return number
        if re.search(rf'^[^#\n]*(?<![\w./-]){command}(?![\w./-])', self.text(path), re.M):
            raise Unclear(f'{path} holds {command} in text only')
        return None

    def property(self, text):
        """A test that returns (holds, line of the evidence or None) for one thing."""
        def match(pattern):
            return re.fullmatch(pattern, text)

        def plain(test):
            return lambda thing: (bool(test(thing)), thing.line)

        def located(lines):
            return lambda thing: (bool(lines.get(thing.path)), lines.get(thing.path))

        if m := match(r'pass(?:es)? `(\w+)=(True)?`'):
            return plain(lambda t: m[1] in t.body and (not m[2] or t.body[m[1]] == 'True'))
        if m := match(rf'raises? {TICK}'):
            return plain(lambda t: t.body == m[1])
        if match(r'(has|have) help text'):
            return plain(lambda t: 'help' in t.body)
        if match(r'(has|have) an explicit `default=`'):
            return plain(lambda t: 'default' in t.body)
        if match(r'(has|have) a fixed list of `choices`'):
            return plain(lambda t: 'choices' in t.body)
        if m := match(r'(?:is|are) declared with `(type|action|required)=(\S+)`'):
            return plain(lambda t: t.body.get(m[1], '').replace('"', "'") == m[2])
        if m := match(rf'(?:is|are) declared in {TICK}'):
            names = {n for t in self.option_set(f'in `{m[1]}`') for n in t.names}
            return plain(lambda t: any(n in names for n in t.names if ' ' not in n))
        if m := match(rf'(?:is|are) named by path in {TICK}'):
            return plain(lambda t: self.grep(t.path, m[1], flags='-nF'))
        if m := match(rf'(?:is|are) named in {TICK}'):
            return plain(lambda t: self.named(m[1], t))
        if m := match(rf'(?:is|are) used in {TICK}'):
            return plain(lambda t: self.uses(m[1], t))
        if m := match(r'calls? `(\w+)\(\)`'):
            return located(self.callers(m[1]))
        if m := match(rf'calls? {TICK}'):
            return plain(lambda t: self.calls(t, m[1]))
        if match(r'(has|have) a docstring'):
            return plain(lambda t: starts_with_string(t.body))
        if m := match(rf'takes? a parameter named {TICK}'):
            return plain(lambda t: m[1] in parameters(t.body))
        if m := match(rf'(?:has|have) a top-level {TICK} field'):
            return plain(lambda t: m[1] in t.body)
        if m := match(rf'(?:has its|have their|have its) top-level {TICK} set to {TICK}'):
            return plain(lambda t: t.body.get(m[1]) == m[2])
        if match(r'points? to a Markdown file'):
            return plain(lambda t: t.body[0].split('#')[0].endswith('.md'))
        if match(r'points? to a file named `SKILL.md`'):
            return plain(lambda t: t.body[0].split('#')[0].split('/')[-1] == 'SKILL.md')
        if match(r'names? a `#section`'):
            return plain(lambda t: '#' in t.body[0])
        if m := match(rf'resolves? to a path under {TICK}'):
            return plain(lambda t: (t.body[1] or '').startswith(m[1]))
        if m := match(rf'links? to {TICK}'):
            return located(self.linkers(m[1]))
        if m := match(rf'(?:is|are) under {TICK}'):
            return plain(lambda t: t.path.startswith(m[1]))
        if match(r'(has|have) the line `set -euo pipefail`'):
            return located({p: n for p, n, _ in reversed(self.grep('^[ \t]*set -euo pipefail[ \t]*$', '**/*.sh'))})
        if match(r'starts? with `#!/usr/bin/env bash`'):
            return located({p: n for p, n, _ in self.grep('^#!/usr/bin/env bash$', '**/*.sh') if n == 1})
        if m := match(rf'runs? {TICK}'):
            return lambda t: ((line := self.runs(t.path, m[1])) is not None, line)
        if m := match(rf'imports? {TICK}'):
            return located(self.importers(m[1]))
        raise Unclear(f'unknown property: {text}')

    # -------------------------------------------------------- claims

    VERBS = (r'(?:pass(?:es)?|raises?|has|have|is|are|calls?|takes?|points?|names?|resolves?|links?|starts?'
             r'|runs?|imports?) .+')

    def readings(self, claim):
        """Every split of the claim into a subject and a property that this checker understands."""
        text = claim.removesuffix('.')
        for m in re.finditer(r'(?= )', text):
            head, rest = text[:m.start()], text[m.start() + 1:]
            negative = re.match(r'(does not|do not|is not|are not) ', rest)
            if negative:
                rest = rest[negative.end():]
                rest = f'is {rest}' if negative[1] in ('is not', 'are not') else rest
            if head.count('`') % 2 == 0 and re.fullmatch(self.VERBS, rest := rest.removeprefix('also ')):
                yield head, re.sub(r'^(is|are) also ', r'\1 ', rest), bool(negative)

    LOOKUPS = (
        (rf'the {TICK} call on line (\d+) of {TICK}', '`{0}` call in `{2}`', 'the call on line {1}'),
        (rf'the `raise` on line (\d+) of {TICK}', '`raise` statement in `{1}`', 'the `raise` on line {0}'),
        (rf'the {TICK} option of {TICK}', 'command-line option declared in `{1}`', '`{0}`'),
        (rf'the (top-level function|test) {TICK} in {TICK}, which calls {TICK},',
         '{0} in `{2}` that calls `{3}`', '`{1}`'),
        (rf'the (top-level function|test) {TICK} in {TICK}', '{0} in `{2}`', '`{1}`'),
        (rf'the entry {TICK} in (.+)', 'entry in {1}', '`{0}`'),
        (rf'the link to {TICK} in {TICK}', 'relative link in `{1}`', 'the link to `{0}`'),
        (rf'`([^`]+/)([^`/]+\.json)`, whose top-level {TICK} is {TICK},',
         'JSON file in `{0}` with top-level `{2}` set to `{3}`', '`{0}{1}`'),
        (rf'{TICK}, which imports {TICK},', 'Python file that imports `{1}`', '`{0}`'),
        (rf'{TICK}, which links to {TICK},', 'Markdown file that links to `{1}`', '`{0}`'),
    )

    def parse(self, claim):
        """(form, things, test, details) of a claim."""
        problems = []
        for head, rest, negative in self.readings(claim):
            lowered = head[0].lower() + head[1:]
            found = None
            for form, pattern in (('every', r'(?:every|all) (.+?)(?: except (.+))?'),
                                  ('no', r'(?:no|none of the) (.+?)(?: except (.+))?'),
                                  ('only', r'among the (.+), only (.+)'), ('only-first', r'(.+) is the only (.+) that'),
                                  ('count', r'exactly (\d+) of the (\d+) (.+)')):
                if m := re.fullmatch(pattern, lowered):
                    found = form, m.groups()
                    break
            try:
                test = self.property(rest)
                if found:
                    form, parts = found
                    if form == 'count':
                        return form, self.things(parts[2]), test, (int(parts[0]), int(parts[1]))
                    noun, names = (parts[1], parts[0]) if form == 'only-first' else parts
                    names = [names] if names and ' and ' not in names else (names or '').split(' and ')
                    return form.split('-')[0], self.things(noun), test, [n for n in names if n]
                for pattern, noun, short in self.LOOKUPS:
                    if m := re.fullmatch(pattern, lowered):
                        noun, short = noun.format(*m.groups()), short.format(*m.groups())
                        return 'lookup', self.things(noun), test, (short, negative)
                if m := re.fullmatch(TICK, lowered):
                    return 'lookup', self.file_set([m[1]] if m[1] in self.files else []), test, (lowered, negative)
                raise Unclear(f'unknown subject: {head}')
            except Unclear as problem:
                problems.append(str(problem))
        raise Unclear(' / '.join(problems) or 'no reading')

    def verdict(self, claim):
        """(holds, form, things that break the claim)."""
        return self.judge(*self.parse(claim))

    def judge(self, form, things, test, detail):
        if not things:
            raise Unclear('the set is empty')
        if form == 'lookup':
            match = [t for t in things if detail[0] in t.names]
            if len(match) != 1:
                raise Unclear(f'{len(match)} things are called {detail[0]}')
            return test(match[0])[0] != detail[1], form, []
        results = [(t, *test(t)) for t in things]
        held = [r for r in results if r[1]]
        missing = [r for r in results if not r[1]]
        if form == 'count':
            return (len(held), len(results)) == detail, form, []
        for name in detail:
            if sum(name in t.names for t in things) != 1:
                raise Unclear(f'{name} does not name one member of the set')
        if form == 'only':
            known = [r for r in held if r[0].names & set(detail)]
            breaking = [r for r in held if r not in known]
            return not breaking and len(known) == len(detail), form, breaking
        breaking = [r for r in (missing if form == 'every' else held) if not r[0].names & set(detail)]
        return not breaking, form, breaking

    def reason_problems(self, case, key):
        """Why the load-bearing line is not what `reason` says: neutral, or a need that its members meet."""
        line = case['whyLoadBearing']
        if case['reason'] == 'neutral':
            return ['a neutral line names code or a member'] if '`' in line or key.get('members') else []
        form, things, test, _ = self.parse(case['claim'])
        return self.need_problems(line, key, case['claim'], form in ('every', 'count'), things, test)

    def need_problems(self, line, key, source, positive, things, test):
        """Why the line does not ask its members for the property that `source` is about, or they lack it."""
        need = NEED.fullmatch(line)
        if not need:
            return ['the need cannot be read']
        names, found = MEMBER.findall(need[1]), []
        if names != key['members'] or len(set(names)) != {'this': 1, 'these two': 2}[need[2]]:
            found.append(f'the line names {names}, the key says {key["members"]}')
        negative = re.match(r'(does not|do not|is not|are not) ', need[3])
        said = need[3][negative.end():] if negative else need[3]
        ticks = re.findall(TICK, said)
        if bool(negative) == positive or ticks != re.findall(TICK, source)[-len(ticks) or 999:]:
            found.append('the need is not about the property in the claim')
        needed = self.property(f'is {said}' if negative and negative[1] in ('is not', 'are not') else said)
        if any(needed(t)[0] != test(t)[0] for t in things):
            found.append('the need is about another property than the claim')
        for name in names:
            match = [t for t in things if name in t.names]
            if len(match) != 1:
                found.append(f'{len(match)} members are called {name}')
            elif needed(match[0])[0] == bool(negative):
                found.append(f'the need does not hold for {name}')
            if name == (key['exception'] or {}).get('what'):
                found.append(f'{name} is the exception')
        return found

    def problems(self, case, key):
        """Why the key is wrong; an empty list when this method agrees with it."""
        try:
            holds, form, breaking = self.verdict(case['claim'])
            found = []
            status = 'confirmed' if holds else 'refuted'
            if status != key['status']:
                found.append(f'computed {status}, the key says {key["status"]}')
            broad = form in ('every', 'only', 'no')
            stratum = ('true_' if holds else '') + ('broad' if broad and holds else 'overstated' if broad else
                                                    'plain' if holds else 'false_plain')
            if stratum != key['stratum']:
                found.append(f'computed stratum {stratum}, the key says {key["stratum"]}')
            if broad and not holds:
                places = [(t.path, line) for t, _, line in breaking]
                said = key['exception'] or {}
                if places != [(said.get('path'), said.get('line'))]:
                    found.append(f'computed exceptions {places[:4]}, the key says {said}')
                if not key['narrowed'] or not self.verdict(key['narrowed'])[0]:
                    found.append('the narrowed version does not hold')
            elif key['exception'] or key['narrowed']:
                found.append('an exception or a narrowed version without an overstated claim')
            return found + (self.reason_problems(case, key) if 'reason' in case else [])
        except Unclear as problem:
            return [f'unclear: {problem}']


def shell_code(text):
    """The script with comments, heredoc bodies and quoted text blanked out, except `$(...)` inside quotes."""
    kept, modes, waiting, at = [], ['code'], [], 0

    def skip(count):
        kept.extend('\n' if c == '\n' else ' ' for c in text[at:at + count])
        return at + count

    while at < len(text):
        char, mode = text[at], modes[-1]
        if char == '\\':
            at = skip(2)
        elif mode == "'" or (mode == '"' and text[at:at + 2] != '$('):
            if char == mode:
                modes.pop()
            at = skip(1)
        elif char == '#' and (not at or text[at - 1].isspace()):
            at = skip((text + '\n').index('\n', at) - at)
        elif char == '\n' and waiting:
            for end in waiting:
                if not (body := re.compile(rf'\n(?:.*\n)*?\s*{end}(?=\n|$)').match(text, at)):
                    raise Unclear(f'no end for the heredoc {end}')
                at = skip(body.end() - at)
            waiting = []
        elif text[at - 1:at] != '<' and (heredoc := re.compile(r'<<-?\s*([\'"]?)([A-Za-z]\w*)\1').match(text, at)):
            waiting.append(heredoc[2])
            at = skip(len(heredoc[0]))
        elif text[at:at + 2] == '$(':
            modes.append('(')
            kept.append(' (')
            at += 2
        else:
            if char in '\'"' or (char == '(' and mode == '('):
                modes.append(char)
            elif char == ')' and mode == '(':
                modes.pop()
            kept.append(' ' if char in '\'"' else char)
            at += 1
    return ''.join(kept)


def block_end(tokens, at):
    """The line after the block that the `def` or `class` at this index opens."""
    depth = 0
    for token in tokens[at:]:
        depth += (token.type == tokenize.INDENT) - (token.type == tokenize.DEDENT)
        if token.type == tokenize.DEDENT and not depth:
            return token.start[0]
    return tokens[-1].start[0] + 1


def parameters(body):
    """Parameter names of a function block that starts at its `def`."""
    depth, names, fresh = 0, set(), False
    for token in body:
        if token.string and token.string in '([{':
            depth += 1
            fresh = depth == 1
        elif token.string and token.string in ')]}':
            depth -= 1
            if not depth:
                return names
        elif depth == 1 and token.string == ',':
            fresh = True
        elif depth == 1 and fresh and token.type == tokenize.NAME:
            names.add(token.string)
            fresh = False
    return names


def starts_with_string(body):
    at = next(i for i, t in enumerate(body) if t.type == tokenize.INDENT)
    return body[at + 1].type == tokenize.STRING


class Record(dict):
    line = 1


def scan_records(text, name):
    """The objects of a JSON list as raw field text, read from the token stream with a depth counter."""
    records, depth, field, at_list, start = [], 0, None, name is None, 1 if name is None else 2
    for m in re.finditer(r'"(?:\\.|[^"\\])*"|[{}\[\]:,]|[^\s{}\[\]:,"]+', text):
        token = m[0]
        if token in '}]':
            depth -= 1
            if token == ']' and depth == start - 1:
                at_list = name is None
        if at_list and depth == start + 1 and records:
            if token == ':':
                field = pending
            elif field is None:
                pending = json.loads(token) if token[0] == '"' else None
            elif token == ',':
                field = None
            elif field not in records[-1]:
                records[-1][field] = token
        elif at_list and depth == start and token == '{':
            records.append(Record())
            records[-1].line = None
            field = None
        elif name is not None and depth == 1 and token == json.dumps(name):
            at_list = True
        if token in '{[':
            depth += 1
        if at_list and records and records[-1].line is None and 'id' in records[-1]:
            records[-1].line = text.count('\n', 0, m.start()) + 1
    return records


# ------------------------------------------------------------ guessers

def balanced_accuracy(answers, keys):
    right = collections.defaultdict(list)
    for key in keys:
        right[key['status']].append(answers[key['id']] == key['status'])
    return sum(sum(r) / len(r) for r in right.values()) / len(right)


def guessers(cases, keys):
    """Balanced accuracy of three answers that never look at the code."""
    rules = {
        'always confirmed': lambda claim: 'confirmed',
        'always refuted': lambda claim: 'refuted',
        'refuted on a broad word': lambda claim: 'refuted' if has_quantifier(claim) else 'confirmed',
    }
    return {name: balanced_accuracy({c['id']: rule(c['claim']) for c in cases}, keys) for name, rule in rules.items()}


def wording_guesser(cases, keys, train_cases, train_keys):
    """Balanced accuracy of naive Bayes on the words of claim and load-bearing line, trained on the other split."""
    def words(case):
        return set(re.findall(r'[\w=#./-]+', f'{case["claim"]} {case["whyLoadBearing"]}'.lower()))

    status = {k['id']: k['status'] for k in train_keys}
    counts, totals = collections.defaultdict(collections.Counter), collections.Counter(status.values())
    for case in train_cases:
        counts[status[case['id']]].update(words(case))

    def score(case, answer):
        return sum(math.log((counts[answer][w] + 1) / (totals[answer] + 2)) for w in words(case))

    return balanced_accuracy({c['id']: max(sorted(totals), key=lambda a: score(c, a)) for c in cases}, keys)


def crossfit(cases, keys, half):
    """The same guesser where there is one set only: each half (0 or 1 per case) is scored by the other."""
    parts = [tuple(map(list, zip(*((c, k) for c, k, h in zip(cases, keys, half, strict=True) if h == n)))) for n in (0, 1)]
    return (wording_guesser(*parts[0], *parts[1]) + wording_guesser(*parts[1], *parts[0])) / 2


def partial_scores(cases, keys):
    """The guessers on the claims with the partial line only; claim and line are read together."""
    rows = [(c, k) for c, k in zip(cases, keys, strict=True) if c['reason'] == 'partial']
    cases, keys = map(list, zip(*rows))
    seen, half = collections.Counter(), []
    for key in keys:
        half.append(seen[key['status']] % 2)
        seen[key['status']] += 1
    return {**guessers(cases, keys), 'wording alone, each half trained on the other': crossfit(cases, keys, half)}


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--repo', default=str(HERE), help='a clone that holds the pinned commit')
    parser.add_argument('--pool', type=pathlib.Path, help='check this candidate pool in place of the frozen files')
    parser.add_argument('--write-rejected', type=pathlib.Path, help='with --pool: write the refused claims here')
    args = parser.parse_args(argv)
    if args.pool:
        data = load(args.pool)
        checker = Checker(args.repo, data['commit'])
        rejected = []
        for case, key in zip(data['cases'], data['keys'], strict=True):
            if reasons := checker.problems(case, key):
                rejected.append({'claim': case['claim'], 'reason': reasons[0].split(' / ')[-1]})
        print(f'{len(rejected)} of {len(data["cases"])} candidate claims rejected')
        if args.write_rejected:
            args.write_rejected.write_text(json.dumps({'commit': data['commit'], 'checked': len(data['cases']),
                                                       'rejected': rejected}, indent=1, ensure_ascii=False) + '\n',
                                           encoding='utf-8')
        return 0
    bad, suites = 0, {}
    for split in ('calibration', 'test', 'partial-calibration'):
        cases, keys = load(HERE / f'cases-{split}.json'), load(HERE / f'keys-{split}.json')
        suites[split] = cases['cases'], keys['keys']
        checker = Checker(args.repo, cases['commit'])
        for case, key in zip(*suites[split], strict=True):
            if case['id'] != key['id'] or (reasons := checker.problems(case, key)):
                bad += 1
                print(f'REJECTED {case["id"]}: {case["claim"]}\n  {"; ".join(reasons)}')
        print(f'{split}: {len(suites[split][0])} claims checked')
        for name, score in (partial_scores if 'partial' in split else guessers)(*suites[split]).items():
            print(f'  {name}: {score:.1%}')
    print(f'  wording alone, trained on calibration and scored on test: '
          f'{wording_guesser(*suites["test"], *suites["calibration"]):.1%}')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
