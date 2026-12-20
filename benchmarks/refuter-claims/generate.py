"""Write claims about this repository at a pinned commit, with the key of each claim computed from the code.

A fact is a set of items (calls, files, options, tests) and a property that each item has or lacks. The
number of items with the property decides which broad claims about the set are true and which have one
exception. README.md describes the levels and the strata.
"""
import argparse
import ast
import builtins
import collections
import dataclasses
import functools
import importlib
import inspect
import itertools
import json
import pathlib
import posixpath
import random
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
COMMIT = '25d3e78637dcefde6cefcfdf6295fa85277f2368'
SEED = 20261219
FLOORS = {1: 5, 2: 8, 3: 5}
CEILINGS = {1: 15}
MIN_FILES_LEVEL_2 = 4
PAIRS = {'calibration': {'broad': 8, 'plain': 7}, 'test': {'broad': 20, 'plain': 20}}
CLUSTER_CAP = 3
CHECKS = '.github/workflows/checks.yml'
DATA = re.compile(r'(^|/)(cases|keys|fixtures|Fixtures|results|retired|authored|first-run|examples|specs|runs|raw)/')
TEXT = ('.py', '.md', '.sh', '.json', '.yml')

SHARED_LINES = [
    'The plan treats this as settled and schedules no separate check for it.',
    'Two later tasks are ordered on the assumption that it holds.',
    'It keeps the change small, because no other place has to be touched.',
    'The estimate for this slice was made with this in mind.',
]
LINES = {
    'calls': ['The shared wrapper that replaces these calls is written to fit this.'],
    'raises': ['The caller that handles these errors is being rewritten around it.'],
    'options': ['The launcher that starts this script builds its command line from it.'],
    'functions': ['The module is about to be split, and the cut follows from it.'],
    'tests': ['The test helpers are being merged on the strength of it.'],
    'json': ['The loader for this data is being tightened to match it.'],
    'links': ['The documents are about to be moved, and the redirects rely on it.'],
    'shell': ['The container image for these scripts is being trimmed to match it.'],
    'imports': ['The list of what this code needs at run time is taken from it.'],
}


@dataclasses.dataclass(frozen=True)
class Item:
    short: str
    full: str
    path: str
    line: int | None
    one_line: bool = True


@dataclasses.dataclass(frozen=True)
class Fact:
    family: str
    level: int
    topic: str
    one: str
    many: str
    items: tuple
    holds: tuple
    does: str
    do: str
    does_not: str
    scope: str
    joined: bool = False
    evidence: tuple = ()
    grep_settles: bool = False
    nearby: bool = True

    def where(self, index):
        return self.evidence[index] if self.evidence else self.items[index].line

    @functools.cached_property
    def places(self):
        return {(i.path, i.short) for i in self.items}

    @functools.cached_property
    def shape(self):
        """The fact without its folder, so that a copied file does not yield the same fact twice."""
        return self.family, self.does, tuple(posixpath.basename(i.short) for i in self.items), self.holds


def own(path):
    return not DATA.search(path) and 'pinned' not in path and not path.startswith('archive/')


def verb(base, rest):
    forms = {'be': ('is', 'are', 'is not'), 'have': ('has', 'have', 'does not have')}
    one = base + ('es' if base.endswith('s') else 's')
    return tuple(f'{form} {rest}' for form in forms.get(base, (one, base, f'does not {base}')))


def also(base, rest):
    one, many, negative = verb(base, rest)
    return f'also {one}', f'also {many}', negative


def within(folder):
    return f'under `{folder}/`' if folder else 'in the repository'


class Repo:
    def __init__(self, root, commit=COMMIT):
        self.root, self.commit = str(root), commit
        listing = self._git('ls-tree', '--full-tree', '-r', '-z', commit).decode('utf-8').split('\0')[:-1]
        blobs = [line.split('\t', 1) for line in listing]
        self.paths = [path for _, path in blobs]
        wanted = [(meta.split()[2], path) for meta, path in blobs if path.endswith(TEXT)]
        raw = self._git('cat-file', '--batch', stdin='\n'.join(sha for sha, _ in wanted).encode())
        self.text, at = {}, 0
        for _, path in wanted:
            end = raw.index(b'\n', at)
            size = int(raw[at:end].split()[2])
            self.text[path] = raw[end + 1:end + 1 + size].decode('utf-8').replace('\r\n', '\n')
            at = end + size + 2

    def _git(self, *args, stdin=None):
        return subprocess.run(['git', '-C', self.root, *args], input=stdin, check=True, capture_output=True).stdout

    def ending(self, *suffixes):
        return [p for p in self.paths if p.endswith(suffixes)]

    @functools.cached_property
    def trees(self):
        return {p: ast.parse(self.text[p]) for p in self.ending('.py')}


def names_file(repo, doc, path):
    """Whether a document names this file; None when the name could mean a file of another folder."""
    name, folder = re.escape(posixpath.basename(path)), posixpath.dirname(doc)
    said = re.findall(rf'(?<![\w./-])(?:[\w.-]+/)*{name}(?![\w-])', repo.text[doc])
    if len(said) != len(re.findall(rf'(?<![\w.-]){name}(?![\w-])', repo.text[doc])):
        return None
    if said and sum(re.fullmatch(name, posixpath.basename(p)) is not None and p.startswith(f'{folder}/')
                    for p in repo.paths) > 1:
        return None
    for word in said:
        if posixpath.normpath(posixpath.join(folder, word)) != path and not f'/{path}'.endswith(f'/{word}'):
            return None
    return bool(said)


def file_item(path):
    return Item(f'`{path}`', f'`{path}`', path, None)


def scopes(items):
    """Every folder with its items, the whole repository included; a folder that adds no item is skipped."""
    groups = collections.defaultdict(list)
    for item in items:
        parts = item.path.split('/')[:-1]
        for depth in range(len(parts) + 1):
            groups['/'.join(parts[:depth])].append(item)
    seen = set()
    for folder in sorted(groups, key=lambda f: (f.count('/'), f)):
        members = tuple(groups[folder])
        if own(f'{folder}/x') and members not in seen:
            seen.add(members)
            yield folder, members


def dotted(node):
    """`name`, `module.name` or `self.name` for a call target, else None."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
        return f'{node.value.id}.{node.attr}'
    return None


def top_functions(tree):
    found = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    return found if len({n.name for n in found}) == len(found) else []


def direct_calls(function):
    """Names the body calls, and the names it calls only inside a nested function."""
    own_calls, nested = set(), set()

    def walk(node, inner):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.Call) and (name := dotted(child.func)):
                (nested if inner else own_calls).add(name)
            walk(child, inner or isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)))

    for part in function.body:
        walk(ast.Module([part], []), False)
    for part in function.decorator_list + [function.args]:
        walk(ast.Expression(part), True)
    return own_calls, nested


# ---------------------------------------------------------------- calls

PATH_METHODS = ('read_text', 'write_text', 'mkdir', 'unlink')


def parameter_index(callee, keyword, tree):
    """Where `keyword` may also be passed by position; None when it cannot be."""
    local = {f.name: f for f in top_functions(tree)}
    if callee in local:
        names = [a.arg for a in local[callee].args.posonlyargs + local[callee].args.args]
        return names.index(keyword) if keyword in names else None
    if callee.startswith('.'):
        target, offset = getattr(pathlib.Path, callee[1:]), 1
    elif '.' in callee:
        module, name = callee.split('.')
        target, offset = getattr(importlib.import_module(module), name, None), 0
    else:
        target, offset = getattr(builtins, callee), 0
    try:
        parameters = list(inspect.signature(target).parameters.values())[offset:]
    except (TypeError, ValueError):
        return 0
    for index, parameter in enumerate(parameters):
        if parameter.name == keyword:
            return None if parameter.kind is parameter.KEYWORD_ONLY else index
    return None


def call_sites(repo):
    sites, aliased = collections.defaultdict(list), set()
    for path, tree in repo.trees.items():
        modules = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules |= {a.name for a in node.names if a.name in sys.stdlib_module_names and not a.asname}
            elif isinstance(node, ast.ImportFrom):
                aliased |= {(path, f'{node.module}.{a.name}') for a in node.names}
        local = {f.name for f in top_functions(tree)}
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = dotted(node.func)
            if isinstance(node.func, ast.Attribute) and node.func.attr in PATH_METHODS:
                callee = f'.{node.func.attr}'
            elif name and name.split('.')[0] in modules and '.' in name:
                callee = name
            elif name in local or name == 'open':
                callee = name
            else:
                continue
            sites[callee, path if callee in local else ''].append((path, node, tree))
    return sites, aliased


def call_facts(repo):
    sites, aliased = call_sites(repo)
    for (callee, home), found in sorted(sites.items()):
        keywords = sorted({k.arg for _, node, _ in found for k in node.keywords if k.arg})
        nodes = {}
        items = []
        for path, node, tree in found:
            line = node.func.end_lineno
            item = Item(f'the call on line {line}', f'the `{callee}` call on line {line} of `{path}`', path, line,
                        node.lineno == node.end_lineno)
            nodes[item] = node, tree
            items.append(item)
        if len(nodes) != len(items):
            continue
        items.sort(key=lambda i: (i.path, i.line))
        by_file = collections.defaultdict(list)
        for item in items:
            by_file[item.path].append(item)
        groups = [(1, f'in `{path}`', members) for path, members in by_file.items() if own(path)]
        if not home:
            groups += [(2, within(folder), members) for folder, members in scopes(items)]
        for level, where, members in groups:
            if any((i.path, callee) in aliased for i in members):
                continue
            if any(k.arg is None for i in members for k in nodes[i][0].keywords):
                continue
            if any(isinstance(a, ast.Starred) for i in members for a in nodes[i][0].args):
                continue
            if level == 2:
                members = [dataclasses.replace(i, short=f'the call on line {i.line} of `{i.path}`') for i in members]
                lookup = {i: nodes[dataclasses.replace(i, short=f'the call on line {i.line}')] for i in members}
            else:
                lookup = nodes
            for keyword in keywords:
                values = [next((k.value for k in lookup[i][0].keywords if k.arg == keyword), None) for i in members]
                given = [v.value if isinstance(v, ast.Constant) else v for v in values if v]
                always_on = bool(given) and all(v is True for v in given)
                if any(v is None or v is False or (v is True and not always_on) for v in given):
                    continue
                index = parameter_index(callee, keyword, lookup[members[0]][1])
                if index is not None and any(v is None and len(lookup[i][0].args) > index
                                             for i, v in zip(members, values)):
                    continue
                shown = f'`{keyword}=True`' if always_on else f'`{keyword}=`'
                topic = f'call:{home}:{callee}:{keyword}' if home else f'call:{callee}:{keyword}'
                yield Fact('calls', level, topic, f'`{callee}` call {where}', f'`{callee}` calls {where}',
                           tuple(members), tuple(v is not None for v in values),
                           *verb('pass', shown), scope=members[0].path if level == 1 else where,
                           grep_settles=all(i.one_line for i in members))


# ---------------------------------------------------------------- raises

def raise_facts(repo):
    bases = collections.defaultdict(set)
    for tree in repo.trees.values():
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                bases[node.name] |= {ast.unparse(b).split('.')[-1] for b in node.bases}

    def is_kind(name, parent):
        builtin, wanted = getattr(builtins, name, None), getattr(builtins, parent, None)
        if isinstance(builtin, type) and isinstance(wanted, type):
            return issubclass(builtin, wanted)
        return name == parent or any(is_kind(b, parent) for b in bases.get(name, ()))

    raised, items = {}, []
    for path, tree in repo.trees.items():
        for node in ast.walk(tree):
            if isinstance(node, ast.Raise):
                target = node.exc.func if isinstance(node.exc, ast.Call) else node.exc
                name = ast.unparse(target).split('.')[-1] if target else ''
                item = Item(f'the `raise` on line {node.lineno}', f'the `raise` on line {node.lineno} of `{path}`',
                            path, node.lineno)
                raised[path, node.lineno] = name
                items.append(item)
    items.sort(key=lambda i: (i.path, i.line))
    by_file = collections.defaultdict(list)
    for item in items:
        by_file[item.path].append(item)
    groups = [(1, f'in `{p}`', m) for p, m in by_file.items() if own(p)]
    groups += [(2, within(f), [dataclasses.replace(i, short=i.full) for i in m]) for f, m in scopes(items)]
    for level, where, members in groups:
        names = [raised[i.path, i.line] for i in members]
        if len(names) != len(set((i.path, i.line) for i in members)) or not all(n[:1].isupper() for n in names):
            continue
        for name in sorted(set(raised.values())):
            if not name[:1].isupper() or any(n != name and is_kind(n, name) for n in names):
                continue
            near = {n for (p, _), n in raised.items() if p.split('/')[0] == members[0].path.split('/')[0]}
            yield Fact('raises', level, f'raise:{name}', f'`raise` statement {where}', f'`raise` statements {where}',
                       tuple(members), tuple(n == name for n in names), *verb('raise', f'`{name}`'),
                       scope=members[0].path if level == 1 else where, grep_settles=True,
                       nearby=name in near and hasattr(builtins, name))


# ---------------------------------------------------------------- options

def options_of(tree):
    """The options a script declares, or [] when a name is computed, repeated or hidden in a subparser."""
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr in ('add_subparsers', 'add_mutually_exclusive_group'):
                return []
            if node.func.attr == 'add_argument':
                names = [a.value for a in node.args if isinstance(a, ast.Constant) and isinstance(a.value, str)]
                if not names or len(names) != len(node.args) or any(k.arg is None for k in node.keywords):
                    return []
                long = [n for n in names if n.startswith('--')]
                found.append((long[0] if long else names[0], node))
    names = [n for n, _ in found]
    return sorted(found, key=lambda f: f[1].lineno) if len(set(names)) == len(names) else []


def option_facts(repo):
    declared = {p: options_of(t) for p, t in repo.trees.items() if own(p)}
    declared = {p: o for p, o in declared.items() if o}

    def setting(node, name):
        return next((k.value for k in node.keywords if k.arg == name), None)

    def constant(node, name, value):
        found = setting(node, name)
        return isinstance(found, ast.Constant) and type(found.value) is type(value) and found.value == value

    settings = {
        'help': (verb('have', 'help text'), lambda n: setting(n, 'help') is not None),
        'default': (verb('have', 'an explicit `default=`'), lambda n: setting(n, 'default') is not None),
        'int': (verb('be', 'declared with `type=int`'), lambda n: getattr(setting(n, 'type'), 'id', '') == 'int'),
        'flag': (verb('be', 'declared with `action=\'store_true\'`'), lambda n: constant(n, 'action', 'store_true')),
        'choices': (verb('have', 'a fixed list of `choices`'), lambda n: setting(n, 'choices') is not None),
        'required': (verb('be', 'declared with `required=True`'), lambda n: constant(n, 'required', True)),
    }
    nodes, items = {}, []
    for path, options in declared.items():
        for name, node in options:
            if name.startswith('-'):
                item = Item(f'`{name}`', f'the `{name}` option of `{path}`', path, node.func.end_lineno,
                            node.lineno == node.end_lineno)
                nodes[path, name] = node
                items.append((item, name))
    by_file = collections.defaultdict(list)
    for item, name in items:
        by_file[item.path].append(item)
    groups = [(1, f'declared in `{p}`', m) for p, m in by_file.items()]
    skipped = {p for p, t in repo.trees.items() if p not in declared and 'add_argument(' in repo.text[p]}
    for folder, members in scopes([i for i, _ in items]):
        if not any(p.startswith(f'{folder}/' if folder else '') for p in skipped):
            groups.append((2, f'declared {within(folder)}', [dataclasses.replace(i, short=i.full) for i in members]))
    names = {i.full: n for i, n in items}
    for level, where, members in groups:
        has_positional = any(not n.startswith('-') for i in members for n, _ in declared[i.path])
        for topic, (verbs, test) in settings.items():
            if topic == 'required' and has_positional:
                continue
            holds = tuple(test(nodes[i.path, names[i.full]]) for i in members)
            yield Fact('options', level, f'option:{topic}', f'command-line option {where}',
                       f'command-line options {where}', tuple(members), holds, *verbs,
                       scope=members[0].path if level == 1 else where, grep_settles=all(i.one_line for i in members))
    for path, members in by_file.items():
        base = f'command-line option declared in `{path}`', f'command-line options declared in `{path}`'
        folder = posixpath.dirname(path)
        for doc in repo.ending('.md'):
            if posixpath.dirname(doc) not in (folder, posixpath.dirname(folder)) or not own(doc):
                continue
            if not names_file(repo, doc, path):
                continue
            holds = tuple(bool(re.search(rf'(?<![\w-]){names[i.full]}(?![\w-])', repo.text[doc])) for i in members)
            if sum(holds):
                yield Fact('options', 3, f'option-named-in:{doc}', *base, tuple(members), holds,
                           *verb('be', f'named in `{doc}`'), scope=path)
        for other in by_file:
            if other != path and posixpath.dirname(other) == folder:
                theirs = {names[i.full] for i in by_file[other]}
                holds = tuple(names[i.full] in theirs for i in members)
                yield Fact('options', 3, 'option-shared:' + '+'.join(sorted((path, other))), *base, tuple(members),
                           holds, 'is also declared in `%s`' % other, 'are also declared in `%s`' % other,
                           'is not declared in `%s`' % other, scope=path, joined=True)


# ---------------------------------------------------------------- functions and tests

def uses_of(tree, stem):
    """Names a file takes from the module `stem`, through `stem.name`, a loaded alias or `from stem import`."""
    aliases, taken, loaded, bound = set(), set(), set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            aliases |= {a.asname or a.name for a in node.names if a.name == stem}
        elif isinstance(node, ast.ImportFrom) and node.module == stem:
            taken |= {a.name for a in node.names if not a.asname}
        elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
            given = [a.value for a in node.value.args if isinstance(a, ast.Constant) and isinstance(a.value, str)]
            if stem in {pathlib.PurePosixPath(g).stem for g in given}:
                aliases |= {t.id for t in node.targets if isinstance(t, ast.Name)}
        if isinstance(node, ast.Name):
            (loaded if isinstance(node.ctx, ast.Load) else bound).add(node.id)
        elif isinstance(node, (ast.arg, ast.FunctionDef)):
            bound.add(node.arg if isinstance(node, ast.arg) else node.name)
    through = {n.attr for n in ast.walk(tree)
               if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in aliases}
    return through | (taken & loaded) - bound


def body_facts(family, path, noun, functions, others, module_calls, known):
    """Claims about which functions (or tests) of one file call a given name, alone and joined in pairs."""
    calls = {f.name: direct_calls(f) for f in functions}
    items = tuple(Item(f'`{f.name}`', f'the {noun} `{f.name}` in `{path}`', path, f.lineno) for f in functions)
    blocked = set(module_calls)
    for other in others:
        mine, nested = direct_calls(other)
        blocked |= mine | nested
    for _, nested in calls.values():
        blocked |= nested
    names = sorted(n for n in {n for mine, _ in calls.values() for n in mine} - blocked
                   if n.split('.')[0] in known)
    for name in names:
        holds = tuple(name in calls[f.name][0] for f in functions)
        yield Fact(family, 1, f'calls:{path}:{name}', f'{noun} in `{path}`', f'{noun}s in `{path}`', items, holds,
                   *verb('call', f'`{name}`'), scope=path)
    for first, second in itertools.permutations(names, 2):
        members = [i for i, f in enumerate(functions) if first in calls[f.name][0]]
        yield Fact(family, 3, f'calls:{path}:{"+".join(sorted((first, second)))}',
                   f'{noun} in `{path}` that calls `{first}`', f'{noun}s in `{path}` that call `{first}`',
                   tuple(dataclasses.replace(items[i], full=f'{items[i].full}, which calls `{first}`,')
                         for i in members),
                   tuple(second in calls[functions[i].name][0] for i in members),
                   *also('call', f'`{second}`'), scope=path, joined=True)


def module_level_calls(tree):
    body = [n for n in tree.body if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
    return {name for top in body for n in ast.walk(top) if isinstance(n, ast.Call) and (name := dotted(n.func))}


def passed_around(tree):
    """Names used without being called, so that 'calls' would depend on the reader."""
    called = {id(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)}
    return {dotted(n) for n in ast.walk(tree) if isinstance(n, (ast.Name, ast.Attribute)) and id(n) not in called
            and isinstance(n.ctx, ast.Load)} - {None}


def function_facts(repo):
    for path, tree in repo.trees.items():
        functions = top_functions(tree)
        if not own(path) or not functions:
            continue
        methods = [m for c in tree.body if isinstance(c, ast.ClassDef) for m in c.body
                   if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))]
        tests = [m for m in methods if m.name.startswith('test_')]
        loose = module_level_calls(tree) | passed_around(tree)
        known = {'self', 'print', 'open'} | {f.name for f in functions} | {
            (a.asname or a.name).split('.')[0] for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))
            for a in n.names}
        if tests and len({t.name for t in tests}) == len(tests):
            rest = [m for m in methods if m not in tests] + functions
            yield from body_facts('tests', path, 'test', tests, rest, loose, known)
        if path.startswith('tests/') or posixpath.basename(path).startswith('test_'):
            continue
        yield from body_facts('functions', path, 'top-level function', functions, methods, loose, known)
        items = tuple(Item(f'`{f.name}`', f'the top-level function `{f.name}` in `{path}`', path, f.lineno)
                      for f in functions)
        noun = f'top-level function in `{path}`', f'top-level functions in `{path}`'
        yield Fact('functions', 1, f'docstring:{path}', *noun, items,
                   tuple(ast.get_docstring(f) is not None for f in functions), *verb('have', 'a docstring'),
                   scope=path)
        parameters = {f.name: {a.arg for a in f.args.posonlyargs + f.args.args + f.args.kwonlyargs}
                      for f in functions}
        for name in sorted(set().union(*parameters.values())):
            yield Fact('functions', 1, f'parameter:{path}:{name}', *noun, items,
                       tuple(name in parameters[f.name] for f in functions),
                       *verb('take', f'a parameter named `{name}`'), scope=path,
                       grep_settles=all(a.end_lineno == f.lineno for f in functions for a in ast.walk(f.args)
                                        if isinstance(a, ast.arg)))
    yield from shared_function_facts(repo)
    yield from caller_facts(repo)


def shared_function_facts(repo):
    for path, tree in repo.trees.items():
        functions = [f for f in top_functions(tree) if f.name != 'main']
        stem = pathlib.PurePosixPath(path).stem
        if not own(path) or len(functions) == 0 or '_' == stem[:1]:
            continue
        suffix = ' other than `main`' if len(functions) < len(top_functions(tree)) else ''
        for user, theirs in repo.trees.items():
            if user == path or not own(user) or not re.search(rf'\b{stem}\b', repo.text[user]):
                continue
            folder = posixpath.dirname(path)
            if user.startswith('tests/') and folder not in repo.text[user]:
                continue
            if not user.startswith('tests/') and (posixpath.dirname(user) != folder or 'sys.path' in repo.text[user]):
                continue
            used, names = uses_of(theirs, stem), [f.name for f in functions]
            if not used or any(n not in used and re.search(rf'\b{n}\b', repo.text[user]) for n in names):
                continue
            yield Fact('functions', 3, f'used-in:{path}:{user}',
                       f'top-level function{suffix} in `{path}`', f'top-level functions{suffix} in `{path}`',
                       tuple(Item(f'`{f.name}`', f'the top-level function `{f.name}` in `{path}`', path, f.lineno)
                             for f in functions),
                       tuple(n in used for n in names), *verb('be', f'used in `{user}`'), scope=path)


def caller_facts(repo):
    defined, callers, loose = collections.defaultdict(list), collections.defaultdict(dict), set()
    for path, tree in repo.trees.items():
        called = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                defined[node.name].append(path)
            elif isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute)):
                name = node.func.id if isinstance(node.func, ast.Name) else node.func.attr
                callers[name].setdefault(path, node.func.end_lineno)
                callers[name][path] = min(callers[name][path], node.func.end_lineno)
                called.add(id(node.func))
        for node in ast.walk(tree):
            if isinstance(node, (ast.Name, ast.Attribute)) and id(node) not in called:
                loose.add(node.id if isinstance(node, ast.Name) else node.attr)
    items = tuple(file_item(p) for p in repo.ending('.py'))
    for name, homes in sorted(defined.items()):
        if len(homes) > 1 or not own(homes[0]) or name in loose or '_' not in name.strip('_') or len(name) < 8 \
                or name.startswith(('test_', '_')):
            continue
        lines = callers.get(name, {})
        yield Fact('functions', 2, f'callers:{name}', 'Python file in the repository',
                   'Python files in the repository', items, tuple(i.path in lines for i in items),
                   *verb('call', f'`{name}()`'), scope=homes[0],
                   evidence=tuple(lines.get(i.path) for i in items), grep_settles=True)


# ---------------------------------------------------------------- JSON data

def scalar(value):
    if isinstance(value, bool) or isinstance(value, int):
        return f'`{json.dumps(value)}`'
    if isinstance(value, str) and re.fullmatch(r'[\w./ -]{1,30}', value):
        return f'`"{value}"`'
    return None


def field_tests(records):
    """Field properties of a list of objects: has a field, or has it set to one plain value."""
    for field in sorted({k for r in records for k in r}):
        if field in ('id', 'cluster') or not re.fullmatch(r'[\w-]+', field):
            continue
        if any(r.get(field, 0) is None for r in records):
            continue
        present = tuple(field in r for r in records)
        if not all(present) or len(records) < 40:
            yield field, None, verb('have', f'a top-level `{field}` field'), present
        shown = {scalar(r[field]): r[field] for r in records if field in r and scalar(r[field])}
        if 1 < len(shown) <= 12 or (len(shown) == 1 and not all(present)):
            for text, value in sorted(shown.items()):
                shown_as = f'top-level `{field}` set to {text}'
                verbs = f'has its {shown_as}', f'have their {shown_as}', f'does not have its {shown_as}'
                yield field, text, verbs, tuple(
                    field in r and type(r[field]) is type(value) and r[field] == value for r in records)


def json_facts(repo):
    parsed = {p: json.loads(repo.text[p]) for p in repo.ending('.json')}
    for path, data in parsed.items():
        if not own(path) or not path.startswith('bench'):
            continue
        lists = [('', data)] + (sorted(data.items()) if isinstance(data, dict) else [])
        for name, records in lists:
            if not isinstance(records, list) or not all(isinstance(r, dict) for r in records):
                continue
            ids = [r.get('id') for r in records]
            if not all(isinstance(i, str) for i in ids) or len(set(ids)) != len(ids):
                continue
            rows = [repo.text[path].count('\n', 0, repo.text[path].find(f'"{i}"')) + 1 for i in ids]
            place = f'in the `{name}` list of `{path}`' if name else f'in `{path}`'
            items = tuple(Item(f'`{i}`', f'the entry `{i}` {place}', path, row) for i, row in zip(ids, rows))
            for field, text, verbs, holds in field_tests(records):
                yield Fact('json', 1, f'field:{path}:{name}:{field}={text}', f'entry {place}', f'entries {place}',
                           items, holds, *verbs, scope=path)
    folders = collections.defaultdict(list)
    for path in parsed:
        folders[posixpath.dirname(path)].append(path)
    for folder, paths in sorted(folders.items()):
        if any(other.startswith(f'{folder}/') for other in folders) or not folder.startswith('benchmarks/'):
            continue
        if not all(isinstance(parsed[p], dict) for p in paths):
            continue
        items = [file_item(p) for p in paths]
        tests = list(field_tests([parsed[p] for p in paths]))
        for field, text, verbs, holds in tests:
            yield Fact('json', 2, f'field:{folder}:{field}={text}', f'JSON file in `{folder}/`',
                       f'JSON files in `{folder}/`', tuple(items), holds, *verbs, scope=folder, grep_settles=True)
        for (field, text, verbs, holds), (other, shown, theirs, held) in itertools.permutations(tests, 2):
            if field == other or text is None or not len(items) > sum(holds) >= FLOORS[3]:
                continue
            members = [i for i, h in enumerate(holds) if h]
            noun = f'in `{folder}/` with top-level `{field}` set to {text}'
            yield Fact('json', 3, f'field:{folder}:' + '+'.join(sorted((f'{field}={text}', f'{other}={shown}'))),
                       f'JSON file {noun}', f'JSON files {noun}',
                       tuple(dataclasses.replace(items[i], full=f'`{paths[i]}`, whose top-level `{field}` is {text},')
                             for i in members),
                       tuple(held[i] for i in members), f'also {theirs[0]}', f'also {theirs[1]}', theirs[2],
                       scope=folder, joined=True)


# ---------------------------------------------------------------- Markdown links

LINK = re.compile(r'(?<!!)\[[^\]\n]*\]\(([^)\s]+)\)')


def links_of(repo, path):
    """(line, target, resolved path) of each relative link, or None when the document has an unclear one."""
    found, fenced = [], False
    for number, line in enumerate(repo.text[path].split('\n'), 1):
        if re.match(r'\s*(```|~~~)', line):
            fenced = not fenced
            continue
        for match in LINK.finditer(line):
            target = match[1]
            if re.match(r'[a-z]+:', target):
                continue
            if fenced or line[:match.start()].count('`') % 2 or target.startswith('#'):
                return None
            resolved = posixpath.normpath(posixpath.join(posixpath.dirname(path), target.split('#')[0]))
            found.append((number, target, resolved))
    return found


def link_facts(repo):
    docs = {p: links_of(repo, p) for p in repo.ending('.md')}
    clear = {p: l for p, l in docs.items() if l is not None}
    for path, links in clear.items():
        if not own(path):
            continue
        items = tuple(Item(f'the link to `{t}`', f'the link to `{t}` in `{path}`', path, n) for n, t, _ in links)
        folder = posixpath.dirname(path)
        tests = {
            'markdown': (verb('point', 'to a Markdown file'), lambda t, r: r.endswith('.md')),
            'skill': (verb('point', 'to a file named `SKILL.md`'), lambda t, r: posixpath.basename(r) == 'SKILL.md'),
            'section': (verb('name', 'a `#section`'), lambda t, r: '#' in t),
        }
        for top in sorted({r.split('/')[0] for _, _, r in links if '/' in r} | ({folder} if folder else set())):
            tests[f'into:{top}'] = (verb('resolve', f'to a path under `{top}/`'),
                                    lambda t, r, top=top: r.startswith(f'{top}/'))
        for topic, (verbs, test) in tests.items():
            yield Fact('links', 1, f'link:{path}:{topic}', f'relative link in `{path}`',
                       f'relative links in `{path}`', items, tuple(test(t, r) for _, t, r in links), *verbs, scope=path,
                       grep_settles=True)
    targets = collections.defaultdict(dict)
    for path, links in clear.items():
        for number, _, resolved in links:
            targets[resolved].setdefault(path, number)
    unclear = {p for p in docs if p not in clear}
    absolute = {t for p in docs for t in re.findall(r'/skills/(?:blob|tree|raw)/[^/\s)]+/([^\s)#"`]+)', repo.text[p])}
    skills = [p for p in repo.ending('SKILL.md') if not p.startswith('archive/')]
    everything = repo.ending('.md')
    targets = {t: sources for t, sources in targets.items() if t not in absolute}
    for target, sources in sorted(targets.items()):
        name = posixpath.basename(target)
        if target not in repo.paths or any(name in repo.text[p] for p in unclear):
            continue
        for noun, members in ((('`SKILL.md` file outside `archive/`', '`SKILL.md` files outside `archive/`'), skills),
                              (('Markdown file in the repository', 'Markdown files in the repository'), everything)):
            yield Fact('links', 2, f'links-to:{target}', *noun, tuple(file_item(p) for p in members),
                       tuple(p in sources for p in members), *verb('link', f'to `{target}`'),
                       scope=target, evidence=tuple(sources.get(p) for p in members), grep_settles=True,
                       nearby=members is everything or (len(sources) > 1 and own(target)
                                                        and not target.startswith('benchmarks/')))
        linkers = sorted(sources)
        noun = f'Markdown file that links to `{target}`', f'Markdown files that link to `{target}`'
        for folder in sorted({p.split('/')[0] for p in linkers if '/' in p}):
            yield Fact('links', 2, f'links-to:{target}', *noun, tuple(file_item(p) for p in linkers),
                       tuple(p.startswith(f'{folder}/') for p in linkers), *verb('be', f'under `{folder}/`'),
                       scope=target, joined=True, grep_settles=True)
        full = tuple(dataclasses.replace(file_item(p), full=f'`{p}`, which links to `{target}`,') for p in linkers)
        for other, theirs in sorted(targets.items()):
            if other == target or other not in repo.paths or any(
                    posixpath.basename(other) in repo.text[p] for p in unclear):
                continue
            yield Fact('links', 3, 'links-to:' + '+'.join(sorted((target, other))), *noun, full,
                       tuple(p in theirs for p in linkers), *also('link', f'to `{other}`'), scope=target,
                       joined=True, evidence=tuple(theirs.get(p) for p in linkers), nearby=len(theirs) > 1)


# ---------------------------------------------------------------- shell scripts and file mentions

COMMANDS = ('jq', 'mktemp', 'curl', 'git', 'python3', 'node', 'trap', 'awk', 'sed', 'grep', 'docker', 'apt-get',
            'claude', 'gh', 'find', 'sort', 'cp', 'ln', 'chmod', 'systemctl', 'tar', 'date', 'cat', 'rm', 'mkdir')
BEFORE = r'(?:^|[|;&({`]|\$\(|\b(?:if|then|do|else|elif|while|until|exec|env|xargs|sudo|time)\b|!)\s*'


def shell_lines(text):
    """(number, line without its comment, the same line without quoted text) outside heredocs and, last, inside."""
    lines, inside, ends = [], [], []
    for number, line in enumerate(text.split('\n'), 1):
        if ends:
            inside.append((number, line, ''))
            if line.strip() == ends[0]:
                ends.pop(0)
            continue
        ends = re.findall(r'(?<!<)<<-?\s*[\'"]?(\w+)', line)
        bare = re.sub(r'(^|\s)#.*', '', line)
        lines.append((number, bare, re.sub(r'\'[^\']*\'|"(?:[^"$`\\]|\\.|\$(?!\())*"', 'Q', bare)))
    return lines + inside


def shell_facts(repo):
    items = [file_item(p) for p in repo.ending('.sh')]
    code = {i.path: shell_lines(repo.text[i.path]) for i in items}
    for folder, members in scopes(items):
        where = within(folder)
        noun = f'shell script {where}', f'shell scripts {where}'
        for command in COMMANDS:
            lines = []
            for item in members:
                run = [n for n, _, text in code[item.path] if re.search(rf'{BEFORE}{command}(?=\s|$)', text)]
                seen = [n for n, text, _ in code[item.path] if re.search(rf'(?<![\w./-]){command}(?![\w./-])', text)]
                lines.append(run[0] if run else None if not seen else 0)
            if 0 not in lines:
                yield Fact('shell', 2, f'command:{command}', *noun, tuple(members), tuple(n is not None for n in lines),
                           *verb('run', f'`{command}`'), scope=where, evidence=tuple(lines), grep_settles=True)
        strict = [next((n for n, _, t in code[i.path] if t.strip() == 'set -euo pipefail'), None) for i in members]
        if not any(n is None and re.search(r'\bset -\w*[eu]|pipefail', repo.text[i.path])
                   for n, i in zip(strict, members)):
            yield Fact('shell', 2, 'strict-mode', *noun, tuple(members), tuple(n is not None for n in strict),
                       *verb('have', 'the line `set -euo pipefail`'), scope=where, evidence=tuple(strict),
                       grep_settles=True)
        first = [repo.text[i.path].split('\n')[0] == '#!/usr/bin/env bash' for i in members]
        yield Fact('shell', 2, 'shebang', *noun, tuple(members), tuple(first),
                   *verb('start', 'with `#!/usr/bin/env bash`'), scope=where,
                   evidence=tuple(1 if f else None for f in first), grep_settles=True)
        if folder and CHECKS in repo.text:
            yield Fact('shell', 3, f'ci:{folder}', *noun, tuple(members),
                       tuple(i.path in repo.text[CHECKS] for i in members), *verb('be', f'named by path in `{CHECKS}`'),
                       scope=where)
    kinds = {'.py': 'Python file', '.sh': 'shell script', '.js': 'JavaScript file', '.mjs': '`.mjs` file'}
    folders = collections.defaultdict(list)
    for path in repo.paths:
        suffix = posixpath.splitext(path)[1]
        if suffix in kinds and own(path):
            folders[posixpath.dirname(path), suffix].append(path)
    for (folder, suffix), paths in sorted(folders.items()):
        if any(p.startswith(f'{folder}/') and p.endswith(suffix) and p not in paths for p in repo.paths) or not folder:
            continue
        members = tuple(file_item(p) for p in paths)
        for doc in repo.ending('.md'):
            if posixpath.dirname(doc) not in (folder, posixpath.dirname(folder)) or not own(doc):
                continue
            holds = tuple(names_file(repo, doc, p) for p in paths)
            if any(holds) and None not in holds:
                yield Fact('shell' if suffix == '.sh' else 'imports', 3, f'named-in:{folder}:{doc}',
                           f'{kinds[suffix]} in `{folder}/`', f'{kinds[suffix]}s in `{folder}/`', members, holds,
                           *verb('be', f'named in `{doc}`'), scope=folder)


# ---------------------------------------------------------------- imports

def import_facts(repo):
    imported, odd = collections.defaultdict(dict), set()
    dynamic = {(path, name) for path in repo.trees for name in
               re.findall(r'(?:__import__|import_module)\([\'"](\w+)', repo.text[path])}
    for path, tree in repo.trees.items():
        for node in ast.walk(tree):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module] if isinstance(node, ast.ImportFrom) and node.module and not node.level else []
            for name in names:
                if '.' in name:
                    odd.add(name.split('.')[0])
                imported[name].setdefault(path, node.lineno)
                imported[name][path] = min(node.lineno, imported[name][path])
    odd |= {name for path, name in dynamic if path not in imported[name]}
    modules = sorted(m for m in imported if m in sys.stdlib_module_names and m not in odd)
    for folder, members in scopes([file_item(p) for p in repo.trees]):
        where = within(folder)
        noun = f'Python file {where}', f'Python files {where}'
        for module in modules:
            lines = tuple(imported[module].get(i.path) for i in members)
            yield Fact('imports', 2, f'import:{module}', *noun, tuple(members), tuple(n is not None for n in lines),
                       *verb('import', f'`{module}`'), scope=where, evidence=lines, grep_settles=True,
                       nearby=any(p.startswith(posixpath.dirname(folder)) for p in imported[module]))
            chosen = [i for i, n in zip(members, lines) if n is not None]
            if len(chosen) < FLOORS[3] or len(chosen) == len(members):
                continue
            for other in modules:
                if other != module:
                    theirs = tuple(imported[other].get(i.path) for i in chosen)
                    yield Fact('imports', 3, 'import:' + '+'.join(sorted((module, other))),
                               f'{noun[0]} that imports `{module}`', f'{noun[1]} that import `{module}`',
                               tuple(dataclasses.replace(i, full=f'{i.full}, which imports `{module}`,')
                                     for i in chosen),
                               tuple(n is not None for n in theirs), *also('import', f'`{other}`'), scope=where,
                               joined=True, evidence=theirs,
                               nearby=any(i.path in imported[other] for i in members))
    for module in modules:
        paths = sorted(imported[module])
        for folder in sorted({p.split('/')[0] for p in paths}):
            yield Fact('imports', 2, f'importers:{module}', f'Python file that imports `{module}`',
                       f'Python files that import `{module}`', tuple(file_item(p) for p in paths),
                       tuple(p.startswith(f'{folder}/') for p in paths), *verb('be', f'under `{folder}/`'),
                       scope=module, joined=True, grep_settles=True)


# ---------------------------------------------------------------- claims

FAMILIES = (call_facts, raise_facts, option_facts, function_facts, json_facts, link_facts, shell_facts, import_facts)


def all_facts(repo, floors=None):
    floors = floors or FLOORS
    facts = []
    for family in FAMILIES:
        for fact in family(repo):
            if not floors[fact.level] <= len(fact.items) <= CEILINGS.get(fact.level, len(fact.items)):
                continue
            if fact.level == 2 and len({i.path for i in fact.items}) < MIN_FILES_LEVEL_2:
                continue
            facts.append(fact)
    return facts


def capital(text):
    return text[0].upper() + text[1:]


def distance(fact, exception, named):
    others = [i.path for i in fact.items if i is not exception]
    obvious = named.path if named else collections.Counter(others).most_common(1)[0][0]
    if exception.path == obvious:
        return 'same file'
    same = posixpath.dirname(exception.path) == posixpath.dirname(obvious)
    return 'same folder' if same else 'other folder'


def claims(fact, rng):
    """Every claim this fact supports, with its key. Wording and load-bearing line never see the answer."""
    held = [i for i, h in enumerate(fact.holds) if h]
    missing = [i for i, h in enumerate(fact.holds) if not h]
    total = len(fact.items)

    def make(form, stratum, texts, exception=None, named=None, narrowed=None):
        hit = fact.items[exception] if exception is not None else None
        why = rng.choice(SHARED_LINES + LINES[fact.family])
        return {
            'case': {'level': fact.level, 'cluster': f'{fact.family}: {fact.scope}', 'claim': rng.choice(texts),
                     'whyLoadBearing': why},
            'key': {'status': 'confirmed' if stratum.startswith('true') else 'refuted', 'stratum': stratum,
                    'level': fact.level, 'family': fact.family, 'form': form,
                    'fact': f'{fact.topic} | {fact.one}',
                    'exception': hit and {'path': hit.path, 'line': fact.where(exception), 'what': hit.short},
                    'narrowed': narrowed,
                    'knobs': {'places': total, 'files': len({i.path for i in fact.items}),
                              'facts_combined': 2 if fact.level == 3 else 1, 'grep_settles': fact.grep_settles,
                              'exception_distance': hit and distance(fact, hit, named)}},
        }

    def usable(index):
        item = fact.items[index]
        if sum(i.short == item.short for i in fact.items) > 1:
            return False
        return own(item.path) or fact.family == 'json'

    every = [f'Every {fact.one} {fact.does}.', f'All {fact.many} {fact.do}.']
    if not missing:
        yield make('every', 'true_broad', every)
    elif len(missing) == 1 and usable(missing[0]):
        short = fact.items[missing[0]].short
        yield make('every', 'overstated', every, missing[0],
                   narrowed=f'Every {fact.one} except {short} {fact.does}.')
    if len(held) in (1, 2) and all(map(usable, held)):
        shown, *hidden = rng.sample(held, len(held))
        short = fact.items[shown].short
        only = [f'Among the {fact.many}, only {short} {fact.does}.']
        if not fact.joined:
            only.append(f'{capital(short)} is the only {fact.one} that {fact.does}.')
        if not hidden:
            yield make('only', 'true_broad', only)
        else:
            pair = f'{short} and {fact.items[hidden[0]].short}'
            yield make('only', 'overstated', only, hidden[0], fact.items[shown],
                       f'Among the {fact.many}, only {pair} {fact.do}.')
    none = [f'No {fact.one} {fact.does}.', f'None of the {fact.many} {fact.do}.']
    if not held and fact.nearby:
        yield make('no', 'true_broad', none)
    if len(held) == 1 and fact.nearby and usable(held[0]):
        short = fact.items[held[0]].short
        yield make('no', 'overstated', none, held[0], narrowed=f'No {fact.one} except {short} {fact.does}.')
    if len(held) >= 2 and len(missing) >= 2:
        yield make('count', 'true_plain', [f'Exactly {len(held)} of the {total} {fact.many} {fact.do}.'])
        step = rng.randint(2, max(2, len(held) // 3))
        wrong = [n for n in (len(held) - step, len(held) + step) if 1 <= n <= total - 1]
        if wrong:
            yield make('count', 'false_plain', [f'Exactly {rng.choice(wrong)} of the {total} {fact.many} {fact.do}.'])
    if fact.level != 2 and held and missing:
        for true in (True, False):
            said = rng.random() < 0.5
            pool = [i for i in (held if said == true else missing) if usable(i)]
            if pool:
                item = fact.items[rng.choice(pool)]
                yield make('lookup', 'true_plain' if true else 'false_plain',
                           [f'{capital(item.full)} {fact.does if said else fact.does_not}.'])


def pool(repo, seed=SEED, floors=None):
    """All candidate claims, each with the fact it came from."""
    found = []
    for number, fact in enumerate(all_facts(repo, floors)):
        for claim in claims(fact, random.Random(f'{seed}:{fact.topic}:{fact.one}')):
            if claim['key']['knobs']['exception_distance'] == 'same file' and fact.level == 2:
                continue
            claim['key']['id'] = claim['case']['id'] = f'p{number}-{claim["key"]["form"]}-{claim["key"]["stratum"]}'
            found.append((fact, claim))
    return found


class Selection:
    """Picks true and false claims in pairs from the same family and form, so neither predicts the answer."""

    def __init__(self, found, seed):
        self.rng = random.Random(seed)
        self.cells = collections.defaultdict(list)
        for fact, claim in found:
            key = claim['key']
            kind = 'plain' if key['stratum'].endswith('plain') else 'broad'
            self.cells[key['level'], kind, key['family'], key['form'], key['status']].append((fact, claim))
        for cell in self.cells.values():
            self.rng.shuffle(cell)
        self.seen_items, self.seen_shape, self.split_of = collections.defaultdict(set), set(), {}
        self.per_cluster, self.cap = collections.Counter(), CLUSTER_CAP

    def fits(self, fact, claim, split):
        cluster = claim['case']['cluster']
        return (self.split_of.get(cluster, split) == split
                and self.per_cluster[cluster, fact.level] < self.cap
                and not (fact.topic in self.seen_items and fact.places & self.seen_items[fact.topic])
                and fact.shape not in self.seen_shape)

    def take(self, fact, claim, split):
        cluster = claim['case']['cluster']
        self.split_of[cluster] = split
        self.per_cluster[cluster, fact.level] += 1
        self.seen_items[fact.topic] |= fact.places
        self.seen_shape.add(fact.shape)

    def pair(self, level, kind, family, form, split):
        for fact, claim in self.cells[level, kind, family, form, 'confirmed']:
            if self.fits(fact, claim, split):
                break
        else:
            return None
        for other, false in self.cells[level, kind, family, form, 'refuted']:
            same = other.topic == fact.topic or false['case']['cluster'] == claim['case']['cluster']
            if not same and self.fits(other, false, split):
                self.take(fact, claim, split)
                self.take(other, false, split)
                return [claim, false]
        return None

    def draw(self, level, kind, wanted):
        """(split, claim) for all splits at once; each gets its share of every family and form."""
        left, taken = dict(wanted), collections.Counter()

        def shortfall(split, part):
            count = sum(taken[part, s] for s in wanted) + 1
            return count * wanted[split] / sum(wanted.values()) - taken[part, split]

        families = sorted({c[2] for c in self.cells if c[:2] == (level, kind)})
        forms = {f: sorted({c[3] for c in self.cells if c[:3] == (level, kind, f)}) for f in families}
        self.rng.shuffle(families)
        chosen = []
        while any(left.values()):
            before = len(chosen)
            for family in families:
                if not any(left.values()):
                    break
                for _ in forms[family]:
                    form = forms[family].pop(0)
                    forms[family].append(form)
                    split = max((s for s in left if left[s]),
                                key=lambda s: 2 * shortfall(s, family) + shortfall(s, form))
                    if found := self.pair(level, kind, family, form, split):
                        chosen += [(split, claim) for claim in found]
                        left[split] -= 1
                        taken.update([(family, split), (form, split)])
                        break
            if len(chosen) == before:
                raise SystemExit(f'level {level} {kind}: not enough pairs for {left}')
        return chosen


def select(found, seed=SEED, pairs=None):
    pairs = pairs or PAIRS
    selection, suites = Selection(found, seed), {split: [] for split in pairs}
    for level in FLOORS:
        drawn = [d for kind in ('broad', 'plain')
                 for d in selection.draw(level, kind, {split: wanted[kind] for split, wanted in pairs.items()})]
        selection.rng.shuffle(drawn)
        for split, suite in suites.items():
            for number, claim in enumerate((c for s, c in drawn if s == split), 1):
                name = f'{split[0]}{level}-{number:02d}'
                suite.append({part: {**claim[part], 'id': name} for part in ('case', 'key')})
    return suites


def write(path, value):
    path.write_text(json.dumps(value, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--repo', default=str(HERE), help='a clone that holds the pinned commit')
    parser.add_argument('--commit', default=COMMIT)
    parser.add_argument('--seed', type=int, default=SEED)
    parser.add_argument('--floors', type=int, nargs=3, default=list(FLOORS.values()), metavar='N',
                        help='the fewest places a claim covers at levels 1, 2 and 3')
    parser.add_argument('--rejected', type=pathlib.Path, default=HERE / 'rejected.json',
                        help='claims the checker refused; they are never selected')
    parser.add_argument('--pool', type=pathlib.Path, help='write every candidate claim here and stop')
    parser.add_argument('--out', type=pathlib.Path, default=HERE)
    args = parser.parse_args(argv)
    found = pool(Repo(args.repo, args.commit), args.seed, dict(zip(FLOORS, args.floors)))
    if args.pool:
        write(args.pool, {'commit': args.commit, 'cases': [c['case'] for _, c in found],
                          'keys': [c['key'] for _, c in found]})
        print(f'{len(found)} candidate claims')
        return 0
    refused = {r['claim'] for r in json.loads(args.rejected.read_text(encoding='utf-8'))['rejected']}
    suites = select([(f, c) for f, c in found if c['case']['claim'] not in refused], args.seed)
    for split, chosen in suites.items():
        write(args.out / f'cases-{split}.json', {'commit': args.commit, 'seed': args.seed,
                                                'cases': [c['case'] for c in chosen]})
        write(args.out / f'keys-{split}.json', {'commit': args.commit, 'keys': [c['key'] for c in chosen]})
        print(f'{split}: {len(chosen)} claims')
    return 0


if __name__ == '__main__':
    sys.exit(main())
