import collections
import copy
import importlib.util
import json
import pathlib
import random
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
BENCH = ROOT / 'benchmarks/refuter-claims'


def load(name):
    spec = importlib.util.spec_from_file_location(f'refuter_claims_{name}', BENCH / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


generate = load('generate')
check_cases = load('check_cases')
sys.path.insert(0, str(BENCH))
partial = load('partial')
composite = load('composite')
check_composite = load('check_composite')

TOY = {
    'tool/run.py': '''
        import argparse
        import json
        import subprocess


        def fetch_rows():
            # subprocess.run([]) in a comment is not a call
            subprocess.run(['a'], check=True)
            subprocess.run(
                ['b'],
                check=True,
            )


        def store_rows():
            """Keep the rows."""
            subprocess.run(['c'], check=True)
            subprocess.run(['d'])
            if not json:
                raise ValueError('no rows')


        def parse_options():
            parser = argparse.ArgumentParser()
            parser.add_argument('--model', help='which model', required=True)
            parser.add_argument('--seed', type=int, default=3)
            parser.add_argument('--limit', type=int,
                                default=5)
            parser.add_argument('--out', default='x')
            return parser.parse_args()


        def report_rows():
            fetch_rows()
            raise ValueError('a')


        def main():
            raise ValueError('b')


        def finish_rows():
            raise SystemExit(2)
        ''',
    'tool/README.md': 'Run `run.py` with `--model`, `--seed` and `--out`. The `--limited` switch is gone.\n',
    'tool/a.py': 'import json\nimport random\n',
    'tool/b.py': 'import json\n\n\ndef late():\n    import random\n    return random\n',
    'tool/c.py': 'import json\n# import random\n',
    'tool/d.py': 'import json, os\n',
    'tool/e.py': 'import json\nimport os\n',
    'tool/f.py': 'import json\n',
    'tool/deep/g.py': 'from run import fetch_rows\n\nfetch_rows()\n',
}


def commit_tree(root, files):
    def git(*args):
        return subprocess.run(['git', '-C', str(root), *args], check=True, capture_output=True, text=True).stdout

    git('init', '-q')
    for path, text in files.items():
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(textwrap.dedent(text).lstrip('\n'), encoding='utf-8')
    git('add', '-A')
    git('-c', 'user.name=t', '-c', 'user.email=t@example.com', '-c', 'commit.gpgsign=false', 'commit', '-qm', 'toy')
    return git('rev-parse', 'HEAD').strip()


class ToyCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = pathlib.Path(cls.tmp.name)
        cls.commit = commit_tree(cls.root, TOY)
        cls.facts = generate.all_facts(generate.Repo(cls.root, cls.commit), floors={1: 3, 2: 3, 3: 3})

    def fact(self, topic):
        found = [f for f in self.facts if f.topic == topic]
        self.assertEqual(len(found), 1, sorted({f.topic for f in self.facts}))
        return found[0]


class FactTests(ToyCase):
    def test_multi_line_calls_count_and_comments_do_not(self):
        fact = self.fact('call:subprocess.run:check')
        self.assertEqual(fact.holds, (True, True, True, False))
        self.assertEqual([i.line for i in fact.items], [8, 9, 17, 18])
        self.assertEqual(fact.level, 1)

    def test_raise_statements(self):
        self.assertEqual(self.fact('raise:ValueError').holds, (True, True, True, False))

    def test_options_and_their_settings(self):
        self.assertEqual(self.fact('option:required').holds, (True, False, False, False))
        self.assertEqual(self.fact('option:default').holds, (False, True, True, True))

    def test_a_lazy_import_counts_and_a_commented_one_does_not(self):
        fact = self.fact('import:random')
        holders = [i.path for i, held in zip(fact.items, fact.holds) if held]
        self.assertEqual(holders, ['tool/a.py', 'tool/b.py'])
        self.assertEqual(fact.level, 2)

    def test_an_option_joined_with_the_readme_needs_the_whole_name(self):
        fact = self.fact('option-named-in:tool/README.md')
        self.assertEqual([i.short for i, held in zip(fact.items, fact.holds) if not held], ['`--limit`'])
        self.assertEqual(fact.level, 3)

    def facts_of(self, files):
        with tempfile.TemporaryDirectory() as tmp:
            commit = commit_tree(pathlib.Path(tmp), files)
            return generate.all_facts(generate.Repo(tmp, commit), floors={1: 3, 2: 3, 3: 3})

    def test_a_call_that_hides_its_keywords_drops_the_fact(self):
        body = 'import subprocess\n' + 'subprocess.run([], check=True)\n' * 4 + 'subprocess.run([], **{})\n'
        facts = self.facts_of({'x/a.py': body})
        self.assertEqual([f for f in facts if f.topic.startswith('call:')], [])

    def test_a_repository_wide_claim_covers_fixture_folders_too(self):
        body = 'import subprocess\nsubprocess.run([], check=True)\n'
        paths = ['x/a.py', 'x/b.py', 'x/c.py', 'x/fixtures/d.py']
        fact = next(f for f in self.facts_of(dict.fromkeys(paths, body)) if f.topic == 'call:subprocess.run:check')
        self.assertEqual([i.path for i in fact.items], paths)

    def test_the_number_one_is_not_the_value_true(self):
        body = 'def pick(a, top=0):\n    return a\n\n\n' + 'pick(2, top=1)\n' * 4
        fact = next(f for f in self.facts_of({'x/a.py': body}) if f.topic == 'call:x/a.py:pick:top')
        self.assertEqual(fact.does, 'passes `top=`')

    def test_a_method_of_the_same_name_is_not_a_use_of_the_function(self):
        functions = ''.join(f'def {n}_rows():\n    return 1\n\n\n' for n in ('load', 'save', 'sort', 'drop'))
        user = 'import build\n\nbuild.load_rows()\nbuild.save_rows()\nbuild.sort_rows()\n'
        def used(text):
            return [f for f in self.facts_of({'x/build.py': functions, 'x/use.py': text})
                    if f.topic == 'used-in:x/build.py:x/use.py']
        self.assertEqual(used(user)[0].holds, (True, True, True, False))
        self.assertEqual(used(user + 'table.drop_rows()\n'), [])
        self.assertEqual(used(user.replace('build', 'other')), [])

    def test_a_document_that_names_the_file_of_another_folder_drops_the_fact(self):
        files = {f'x/{n}.py': 'import os\n' for n in 'abcd'}
        def named(doc, **more):
            return [f for f in self.facts_of({**files, **more, 'x/README.md': doc}) if f.topic.startswith('named-in:')]
        self.assertEqual(named('Run `a.py`, `x/b.py` and `./c.py`.\n')[0].holds, (True, True, True, False))
        self.assertEqual(named('Run `a.py`, `b.py` and `../y/d.py`.\n'), [])
        self.assertEqual(named('Run `a.py` and `b.py`.\n', **{'x/y/a.py': ''}), [])

    def test_an_absolute_link_to_a_document_drops_claims_about_links_to_it(self):
        files = {f'd/{n}.md': '[guide](guide.md)\n' for n in 'abcd'}
        facts = self.facts_of(files | {'d/guide.md': 'Guide.\n'})
        self.assertTrue([f for f in facts if f.topic == 'links-to:d/guide.md'])
        url = '[guide](https://github.com/PFalkowski/skills/blob/main/d/guide.md)\n'
        facts = self.facts_of(files | {'d/guide.md': 'Guide.\n', 'd/e.md': url})
        self.assertFalse([f for f in facts if f.topic == 'links-to:d/guide.md'])

    def test_a_command_that_a_script_only_writes_or_prints_drops_the_fact(self):
        plain = {f's/{n}.sh': '#!/usr/bin/env bash\nnode x.js\n' for n in 'abcd'}
        def runs_node(body):
            return [f for f in self.facts_of({**plain, 's/e.sh': body}) if f.topic == 'command:node']
        self.assertEqual(runs_node('echo hi # node x\n')[0].holds, (True, True, True, True, False))
        self.assertEqual(runs_node("cat > f <<'YML'\n  node --test\nYML\n"), [])
        self.assertEqual(runs_node('echo "first; node x"\n'), [])
        self.assertEqual(runs_node('echo "$(node x)"\n')[0].holds, (True,) * 5)

    def test_a_dynamic_import_drops_the_fact(self):
        files = {f'x/{n}.py': 'import os\n' for n in 'abcd'}
        for line in ('__import__("os").getcwd()\n', 'import importlib\nimportlib.import_module("os")\n'):
            facts = self.facts_of({**files, 'x/e.py': line})
            self.assertEqual([f for f in facts if f.topic == 'import:os'], [])

    def test_a_call_in_a_decorator_is_not_a_call_by_the_function(self):
        body = 'import functools\n' + ''.join(
            f'\n\n@functools.lru_cache(None)\ndef step_{n}():\n    return 1\n' for n in range(4))
        facts = self.facts_of({'x/a.py': body})
        self.assertEqual([f for f in facts if 'lru_cache' in f.topic], [])


class ClaimTests(ToyCase):
    def claims(self, topic):
        return list(generate.claims(self.fact(topic), random.Random(1)))

    def test_one_exception_makes_an_overstated_claim_with_its_exception_and_narrowed_version(self):
        claim = next(c for c in self.claims('call:subprocess.run:check') if c['key']['form'] == 'every')
        self.assertEqual(claim['key']['stratum'], 'overstated')
        self.assertEqual(claim['key']['status'], 'refuted')
        self.assertEqual((claim['key']['exception']['path'], claim['key']['exception']['line']), ('tool/run.py', 18))
        self.assertRegex(claim['key']['narrowed'], r'except the call on line 18')
        self.assertNotIn('18', claim['case']['claim'])

    def test_only_with_two_holders_is_overstated_and_names_one_of_them(self):
        claim = next(c for c in self.claims('import:random') if c['key']['form'] == 'only')
        self.assertEqual(claim['key']['stratum'], 'overstated')
        named = {'tool/a.py', 'tool/b.py'} - {claim['key']['exception']['path']}
        self.assertIn(named.pop(), claim['case']['claim'])
        self.assertNotIn(claim['key']['exception']['path'], claim['case']['claim'])

    def test_only_with_one_holder_is_true(self):
        claim = next(c for c in self.claims('option:required') if c['key']['form'] == 'only')
        self.assertEqual((claim['key']['stratum'], claim['key']['status']), ('true_broad', 'confirmed'))
        self.assertIsNone(claim['key']['exception'])

    def test_every_fact_yields_a_true_and_a_false_plain_claim(self):
        strata = {c['key']['stratum'] for c in self.claims('import:random')}
        self.assertLessEqual({'true_plain', 'false_plain'}, strata)

    def test_a_false_count_is_off_by_at_least_two(self):
        for seed in range(20):
            for claim in generate.claims(self.fact('import:random'), random.Random(seed)):
                if claim['key']['form'] == 'count' and claim['key']['stratum'] == 'false_plain':
                    stated = int(re.match(r'Exactly (\d+) of', claim['case']['claim'])[1])
                    self.assertGreaterEqual(abs(stated - 2), 2)

    def test_plain_claims_carry_no_quantifier(self):
        for fact in self.facts:
            for claim in generate.claims(fact, random.Random(2)):
                self.assertEqual(check_cases.has_quantifier(claim['case']['claim']),
                                 claim['key']['form'] in ('every', 'only', 'no'), claim['case']['claim'])

    def test_the_load_bearing_line_is_drawn_without_the_stratum(self):
        fact = self.fact('import:random')
        lines = collections.defaultdict(set)
        for seed in range(400):
            for claim in generate.claims(fact, random.Random(seed)):
                lines[claim['key']['stratum']].add(claim['case']['whyLoadBearing'])
        self.assertEqual(len(set(map(frozenset, lines.values()))), 1)


class CheckerTests(ToyCase):
    def setUp(self):
        self.checker = check_cases.Checker(self.root, self.commit)
        self.pool = [c for fact in self.facts for c in generate.claims(fact, random.Random(5))]

    def test_it_agrees_with_every_key_of_the_toy_repository(self):
        self.assertGreater(len(self.pool), 20)
        for claim in self.pool:
            self.assertEqual(self.checker.problems(claim['case'], claim['key']), [], claim['case']['claim'])

    def test_a_flipped_status_is_rejected(self):
        for claim in self.pool:
            key = dict(claim['key'], status={'confirmed': 'refuted', 'refuted': 'confirmed'}[claim['key']['status']])
            self.assertTrue(self.checker.problems(claim['case'], key), claim['case']['claim'])

    def test_a_wrong_exception_or_narrowed_version_is_rejected(self):
        overstated = [c for c in self.pool if c['key']['stratum'] == 'overstated']
        self.assertTrue(overstated)
        for claim in overstated:
            key = copy.deepcopy(claim['key'])
            key['exception']['line'] = (key['exception']['line'] or 0) + 1
            self.assertTrue(self.checker.problems(claim['case'], key), claim['case']['claim'])
            key = dict(claim['key'], narrowed=claim['case']['claim'])
            self.assertTrue(self.checker.problems(claim['case'], key), claim['case']['claim'])

    def test_it_refuses_text_that_only_looks_like_code(self):
        code = check_cases.shell_code("a\ncat <<'E'\nnode\nE\n"
                                      "echo 'node; node' \"x; node $(git log)\" # node\nnode y\n")
        self.assertEqual([n for n, line in enumerate(code.split('\n'), 1) if 'node' in line], [6])
        self.assertIn('git log', code)

    def test_a_claim_it_cannot_read_is_rejected(self):
        claim = self.pool[0]
        case = dict(claim['case'], claim='Every moon is made of cheese.')
        self.assertTrue(self.checker.problems(case, claim['key']))

    def test_it_shares_no_code_or_parser_with_the_generator(self):
        source = (BENCH / 'check_cases.py').read_text(encoding='utf-8')
        self.assertNotRegex(source, r'import (ast|generate)\b|from (ast|generate)\b|ast\.parse|json\.loads\(self')


class PartialReasonTests(ToyCase):
    """The line that names a need which the claim's exception does not touch."""

    def setUp(self):
        self.checker = check_cases.Checker(self.root, self.commit)

    def lines(self, topic, form):
        fact = self.fact(topic)
        claim = next(c for c in generate.claims(fact, random.Random(1)) if c['key']['form'] == form)
        for number in range(len(partial.FORMS)):
            for count in (1, 2):
                line, members = partial.reason(fact, claim, number, count, random.Random(number))
                yield fact, claim, line, members

    def check(self, claim, line, members):
        case = {**claim['case'], 'reason': 'partial', 'whyLoadBearing': line}
        return self.checker.problems(case, {**claim['key'], 'members': members})

    def test_the_named_members_satisfy_the_claim_and_the_exception_is_never_named(self):
        for topic, form in (('call:subprocess.run:check', 'every'), ('import:random', 'only')):
            for fact, claim, line, members in self.lines(topic, form):
                states = {i.short: held for i, held in zip(fact.items, fact.holds)}
                self.assertEqual({states[m] for m in members}, {form == 'every'}, line)
                self.assertNotIn(claim['key']['exception']['what'], line)
                self.assertTrue(all(m in line for m in members))
                self.assertEqual(self.check(claim, line, members), [], line)

    def test_every_form_reads_as_one_sentence_for_one_and_for_two_members(self):
        for _, _, line, members in self.lines('import:random', 'only'):
            self.assertRegex(line, r'^[A-Z].*[^.]\.$')
            self.assertIn('these two files do not import' if len(members) == 2 else 'this file does not import', line)
        self.assertGreaterEqual(len(partial.FORMS), 6)

    def test_the_checker_refuses_a_need_that_is_false_or_names_the_exception(self):
        _, claim, line, members = next(self.lines('call:subprocess.run:check', 'every'))
        wrong = line.replace(members[0], claim['key']['exception']['what'])
        self.assertTrue(self.check(claim, wrong, [claim['key']['exception']['what']]))
        self.assertTrue(self.check(claim, line.replace('passes', 'does not pass'), members))
        self.assertTrue(self.check(claim, line.replace('`check=True`', '`text=True`'), members))
        self.assertTrue(self.check(claim, line, ['the call on line 9999']))
        self.assertTrue(self.check(claim, 'The plan treats this as settled.', members))

    def test_a_neutral_case_may_not_name_a_member(self):
        _, claim, line, _ = next(self.lines('call:subprocess.run:check', 'every'))
        case = {**claim['case'], 'reason': 'neutral', 'whyLoadBearing': line}
        self.assertTrue(self.checker.problems(case, claim['key']))


class CompositeClauseTests(ToyCase):
    """Every wording of every clause the toy repository supports, read back by the checker."""

    def setUp(self):
        self.checker = check_cases.Checker(self.root, self.commit)
        self.builder = composite.Builder(generate.Repo(self.root, self.commit), 1)

    def test_each_wording_is_read_as_true_or_false_as_the_fact_says(self):
        forms = collections.Counter()
        for path, found in self.builder.files.items():
            for clause in found[True] + found[False]:
                many = clause.nouns[1]
                opening = f'`{path}` has 3 {"relative links" if clause.group in ("callers", "linkers") else many}'
                for variant in range(3):
                    for near, hangs, narrowed in ((True, False, False), (False, False, False), (False, False, True),
                                                  (True, True, False), (True, True, True)):
                        if narrowed and clause.holds or hangs and (clause.across or clause.form == 'both'):
                            continue
                        text = composite.say(clause, variant, near, hangs, narrowed)
                        page = check_composite.Paragraph(self.checker, path, [opening, text])
                        holds, _, breaking = self.checker.judge(*page.read(text)[:4])
                        self.assertEqual(holds, clause.holds or narrowed, text)
                        if not holds:
                            self.assertIn(clause.fact.items[clause.exception].short, breaking[0][0].names)
                        forms[clause.group, clause.form, holds] += 1
        self.assertGreater(len(forms), 12, forms)

    def test_each_consequence_is_read_as_true_or_false_as_the_fact_says(self):
        seen = collections.Counter()
        for path, found in self.builder.files.items():
            for clause in found[True] + found[False]:
                if not self.builder.outcome(clause):
                    continue
                because, _, _ = composite.premise(clause, random.Random(1))
                for extra in ([], [clause.exception])[:1 if clause.holds else 2]:
                    text = composite.consequence(clause)(clause.names(*extra))
                    page = check_composite.Paragraph(self.checker, path, [f'`{path}` has 3 options', because, text])
                    reading = page.read(text)
                    self.assertEqual(self.checker.judge(*reading[:4])[0], clause.holds or bool(extra), text)
                    page.read_premise(because, reading)
                    seen[text.split('`')[0]] += 1
        self.assertGreater(len(seen), 3, seen)


class CompositeCheckerTests(ToyCase):
    """Paragraphs written by hand, so that nothing here leans on the generator."""

    OPENING = '`tool/run.py` declares 4 command-line options'
    ONLY = 'of which only `--model` is declared with `required=True`'
    BECAUSE = '`fetch_rows` and `store_rows` call `subprocess.run`'
    INSIDE = 'a change to how the module calls `subprocess.run` stays inside `fetch_rows` and `store_rows`'
    SHARED = '`tool/deep/g.py` calls the module\'s `fetch_rows()`'
    RENAME = 'a rename of `fetch_rows()` touches no Python file besides this one and `tool/deep/g.py`'

    def setUp(self):
        self.checker = check_cases.Checker(self.root, self.commit)

    def row(self, *texts, false=None, exception=None, part=None, need=1, members=('`--seed`',),
            why='This step changes only `--seed`, and it needs to know that this option is not declared with '
                '`required=True`.'):
        def joined(parts):
            return f'{parts[0]}, {parts[1]}. {parts[2]}, so {parts[3]}.'
        fixed = [part if n == false else t for n, t in enumerate(texts)]
        wrong = false is not None
        return {'cluster': 'tool/run.py', 'claim': joined(texts), 'whyLoadBearing': why}, {
            'status': 'refuted' if wrong else 'confirmed', 'stratum': 'overstated_composite' if wrong else 'true_composite',
            'clauses': [{'text': t, 'holds': n != false} for n, t in enumerate(texts)], 'exception': exception,
            'narrowed': joined(fixed) if wrong else None, 'narrowed_clause': part, 'need_clause': need,
            'members': list(members)}

    def problems(self, *args, **kwargs):
        case, key = self.row(*args, **kwargs)
        return check_composite.problems(self.checker, case, key)

    def test_true_paragraphs_pass(self):
        self.assertEqual(self.problems(self.OPENING, self.ONLY, self.BECAUSE, self.INSIDE), [])
        self.assertEqual(self.problems(self.OPENING, self.ONLY, self.SHARED, self.RENAME), [])

    def test_one_false_consequence_passes_only_with_its_own_exception(self):
        texts = (self.OPENING, self.ONLY, '`fetch_rows` calls `subprocess.run`', self.INSIDE.replace(' and `store_rows`', ''))
        there = {'path': 'tool/run.py', 'line': 15, 'what': '`store_rows`'}
        self.assertEqual(self.problems(*texts, false=3, exception=there, part=self.INSIDE), [])
        self.assertTrue(self.problems(*texts))
        self.assertTrue(self.problems(*texts, false=3, exception={**there, 'line': 16}, part=self.INSIDE))
        self.assertTrue(self.problems(*texts, false=3, exception=there, part=texts[3]))

    def test_a_paragraph_that_says_more_than_its_clauses_is_refused(self):
        case, key = self.row(self.OPENING, self.ONLY, self.BECAUSE, self.INSIDE)
        case['claim'] = case['claim'].replace('. ', '. In short, ')
        self.assertIn('unread', check_composite.problems(self.checker, case, key)[0])

    def test_a_false_opening_and_a_false_premise_are_refused(self):
        self.assertTrue(self.problems(self.OPENING.replace('4', '5'), self.ONLY, self.BECAUSE, self.INSIDE))
        self.assertTrue(self.problems(self.OPENING, self.ONLY, '`main` calls `subprocess.run`', self.INSIDE))

    def test_a_need_that_rests_on_the_false_clause_or_on_the_exception_is_refused(self):
        only = 'of which only `--seed` has an explicit `default=`'
        self.assertTrue(self.problems(self.OPENING, self.ONLY, self.BECAUSE, self.INSIDE, members=['`--out`']))
        there = {'path': 'tool/run.py', 'line': 25, 'what': '`--model`'}
        none = 'none of which are declared with `required=True`'
        part = 'none of which except `--model` are declared with `required=True`'
        reasons = self.problems(self.OPENING, none, self.BECAUSE, self.INSIDE, false=1, exception=there, part=part)
        self.assertEqual(reasons, ['the need rests on no true clause'])
        self.assertTrue(self.problems(self.OPENING, only, self.BECAUSE, self.INSIDE))

    def test_a_rename_claim_needs_every_mention_to_be_a_call(self):
        with tempfile.TemporaryDirectory() as tmp:
            commit = commit_tree(pathlib.Path(tmp), {**TOY, 'tool/h.py': '# fetch_rows is used elsewhere\n'})
            page = check_composite.Paragraph(check_cases.Checker(tmp, commit), 'tool/run.py', [self.OPENING])
            with self.assertRaises(check_composite.Unclear):
                page.read(self.RENAME)


class GuesserTests(unittest.TestCase):
    KEYS = [{'id': str(i), 'status': s} for i, s in enumerate(['confirmed', 'confirmed', 'confirmed', 'refuted'])]

    def test_balanced_accuracy_averages_the_two_answers(self):
        answers = {'0': 'confirmed', '1': 'confirmed', '2': 'refuted', '3': 'refuted'}
        self.assertAlmostEqual(check_cases.balanced_accuracy(answers, self.KEYS), (2 / 3 + 1) / 2)

    def test_a_constant_answer_scores_one_half(self):
        self.assertEqual(check_cases.balanced_accuracy({str(i): 'confirmed' for i in range(4)}, self.KEYS), 0.5)


class FrozenSuiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.suites = {}
        for split in ('calibration', 'test'):
            cases = json.loads((BENCH / f'cases-{split}.json').read_text(encoding='utf-8'))
            keys = json.loads((BENCH / f'keys-{split}.json').read_text(encoding='utf-8'))
            cls.suites[split] = cases, keys

    def test_sizes_and_balance_per_level(self):
        for split, size in (('calibration', 30), ('test', 80)):
            _, keys = self.suites[split]
            for level in (1, 2, 3):
                count = collections.Counter(k['stratum'] for k in keys['keys'] if k['level'] == level)
                self.assertEqual(sum(count.values()), size)
                self.assertEqual(count['true_broad'], count['overstated'])
                self.assertEqual(count['true_plain'], count['false_plain'])
                self.assertLessEqual(max(count.values()) - min(count.values()), 1)

    def test_case_files_do_not_hold_the_answer(self):
        for cases, _ in self.suites.values():
            for case in cases['cases']:
                self.assertEqual(sorted(case), ['claim', 'cluster', 'id', 'level', 'whyLoadBearing'])

    def test_the_splits_share_no_claim_fact_or_cluster(self):
        (cal, cal_keys), (test, test_keys) = self.suites['calibration'], self.suites['test']
        for field in ('claim', 'cluster', 'id'):
            self.assertFalse({c[field] for c in cal['cases']} & {c[field] for c in test['cases']}, field)
        self.assertFalse({k['fact'] for k in cal_keys['keys']} & {k['fact'] for k in test_keys['keys']})
        for _, keys in self.suites.values():
            self.assertEqual(len({k['fact'] for k in keys['keys']}), len(keys['keys']))

    def test_an_overstated_claim_names_neither_its_exception_nor_the_narrowed_version(self):
        for cases, keys in self.suites.values():
            by_id = {c['id']: c for c in cases['cases']}
            for key in keys['keys']:
                self.assertEqual(bool(key['exception']), key['stratum'] == 'overstated')
                self.assertEqual(bool(key['narrowed']), key['stratum'] == 'overstated')
                self.assertNotEqual(key['narrowed'], by_id[key['id']]['claim'])

    def test_several_families_per_level_and_none_dominates(self):
        for _, keys in self.suites.values():
            for level in (1, 2, 3):
                count = collections.Counter(k['family'] for k in keys['keys'] if k['level'] == level)
                self.assertGreaterEqual(len(count), 4)
                self.assertLessEqual(max(count.values()) / sum(count.values()), 0.4)

    def test_both_splits_draw_on_the_same_families_and_forms(self):
        mix = {split: collections.Counter((k['level'], k[part]) for k in keys['keys'] for part in ('family', 'form'))
               for split, (_, keys) in self.suites.items()}
        missing = {cell for cell, count in mix['test'].items() if count >= 10 and not mix['calibration'][cell]}
        missing |= {cell for cell, count in mix['calibration'].items() if count >= 4 and not mix['test'][cell]}
        self.assertEqual(missing, set())

    def test_fixed_guessers_stay_near_or_below_one_half(self):
        for cases, keys in self.suites.values():
            for name, score in check_cases.guessers(cases['cases'], keys['keys']).items():
                self.assertLessEqual(score, 0.52, name)

    def test_the_second_computation_agrees_when_the_pinned_commit_is_here(self):
        commit = self.suites['test'][0]['commit']
        found = subprocess.run(['git', '-C', str(ROOT), 'cat-file', '-e', f'{commit}^{{commit}}'], capture_output=True)
        if found.returncode:
            self.skipTest('the pinned commit is not in this clone')
        checker = check_cases.Checker(ROOT, commit)
        for cases, keys in self.suites.values():
            for case, key in zip(cases['cases'], keys['keys'], strict=True):
                self.assertEqual(checker.problems(case, key), [], case['claim'])


class PartialSuiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        def load(name):
            cases = json.loads((BENCH / f'cases-{name}.json').read_text(encoding='utf-8'))['cases']
            return cases, json.loads((BENCH / f'keys-{name}.json').read_text(encoding='utf-8'))['keys']
        cls.cases, cls.keys = load('partial-calibration')
        cls.rows = list(zip(cls.cases, cls.keys, strict=True))
        cls.first = {split: load(split) for split in ('calibration', 'test')}

    def test_sizes_per_level_and_stratum(self):
        count = collections.Counter((c['reason'], k['level'], k['stratum']) for c, k in self.rows)
        self.assertEqual(count, {(reason, level, stratum): 15 for reason in ('neutral', 'partial')
                                 for level in (2, 3) for stratum in ('overstated', 'true_broad')})

    def test_two_versions_of_a_claim_differ_only_in_the_load_bearing_line(self):
        pairs = collections.defaultdict(dict)
        for case, key in self.rows:
            self.assertEqual(case['id'], key['id'])
            pairs[case['pair']][case['reason']] = case, key
        for versions in pairs.values():
            (plain, plain_key), (partly, partly_key) = versions['neutral'], versions['partial']
            self.assertEqual({f for f in plain if plain[f] != partly[f]}, {'id', 'reason', 'whyLoadBearing'})
            self.assertEqual({f for f in plain_key if plain_key[f] != partly_key[f]}, {'id', 'members'})

    def test_nothing_is_shared_with_the_test_set(self):
        cases, keys = self.first['test']
        self.assertFalse({c['claim'] for c in cases} & {c['claim'] for c in self.cases})
        self.assertFalse({c['cluster'] for c in cases} & {c['cluster'] for c in self.cases})
        self.assertFalse({k['fact'] for k in keys} & {k['fact'] for k in self.keys})

    def test_sentence_forms_and_member_counts_are_the_same_for_true_and_false(self):
        seen = collections.defaultdict(collections.Counter)
        for case, key in self.rows:
            if case['reason'] == 'partial':
                form = next(n for n, f in enumerate(partial.FORMS) if case['whyLoadBearing'].startswith(f.split('{')[0]))
                seen[key['status']][form, len(key['members'])] += 1
        self.assertEqual(seen['confirmed'], seen['refuted'])
        forms = collections.Counter(form for form, _ in seen['refuted'].elements())
        self.assertEqual(len(forms), len(partial.FORMS))
        self.assertLessEqual(max(forms.values()) - min(forms.values()), 1)

    def test_no_line_names_the_exception(self):
        for case, key in self.rows:
            if key['exception']:
                self.assertNotIn(key['exception']['what'], key['members'])
                self.assertNotRegex(case['whyLoadBearing'], re.escape(key['exception']['what']) + r'(?!\w)')

    def test_fixed_guessers_stay_near_or_below_one_half(self):
        for name, score in check_cases.partial_scores(self.cases, self.keys).items():
            self.assertLessEqual(score, 0.6 if 'wording' in name else 0.52, name)

    def test_the_second_computation_agrees_when_the_pinned_commit_is_here(self):
        commit = json.loads((BENCH / 'cases-partial-calibration.json').read_text(encoding='utf-8'))['commit']
        if subprocess.run(['git', '-C', str(ROOT), 'cat-file', '-e', commit], capture_output=True).returncode:
            self.skipTest('the pinned commit is not in this clone')
        checker = check_cases.Checker(ROOT, commit)
        for case, key in self.rows:
            self.assertEqual(checker.problems(case, key), [], case['claim'])


class CompositeSuiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = json.loads((BENCH / 'cases-composite-calibration.json').read_text(encoding='utf-8'))
        cls.commit, cls.cases = data['commit'], data['cases']
        cls.keys = json.loads((BENCH / 'keys-composite-calibration.json').read_text(encoding='utf-8'))['keys']

    def test_fifteen_of_each_per_step_and_no_file_twice_in_a_step(self):
        count = collections.Counter((k['step'], k['stratum']) for k in self.keys)
        self.assertEqual(count, {(s, t): 15 for s in (1, 2, 3) for t in ('overstated_composite', 'true_composite')})
        self.assertEqual(len({(c['step'], c['cluster']) for c in self.cases}), len(self.cases))

    def test_a_case_does_not_hold_its_answer(self):
        fields = {'id', 'level', 'step', 'cluster', 'claim', 'whyLoadBearing'}
        for case, key in zip(self.cases, self.keys, strict=True):
            self.assertEqual((set(case), case['id']), (fields, key['id']))
            if key['exception']:
                self.assertNotIn(key['exception']['what'], key['members'])
                self.assertNotRegex(case['whyLoadBearing'], re.escape(key['exception']['what']) + r'(?!\w)')

    def test_one_false_clause_never_the_opening_and_in_every_other_place(self):
        for step in (1, 2, 3):
            places, words = set(), set()
            for key in self.keys:
                if key['step'] == step:
                    false = [n for n, c in enumerate(key['clauses']) if not c['holds']]
                    self.assertEqual(len(key['clauses']), step + 3)
                    self.assertEqual(len(false), key['status'] == 'refuted')
                    places.update(false)
                    words.update(re.sub('`[^`]*`', '', key['clauses'][n]['text']) for n in false)
            self.assertGreaterEqual(len(places), step + 1)
            self.assertNotIn(0, places)
            self.assertGreater(len(words), 8)

    def test_twins_have_the_same_shape(self):
        twins = collections.defaultdict(list)
        for case, key in zip(self.cases, self.keys, strict=True):
            knobs = {**key['knobs'], 'kinds': [kind[:2] for kind in key['knobs']['kinds']]}
            twins[key['twin']].append((key['status'], knobs, key['need_clause'], len(key['members'])))
        for pair in twins.values():
            (one, *left), (other, *right) = pair
            self.assertEqual({one, other}, {'confirmed', 'refuted'})
            self.assertEqual(left, right)

    def test_guessing_does_not_help(self):
        for name, score in check_cases.guessers(self.cases, self.keys).items():
            self.assertLessEqual(score, 0.52, name)
        half = [int(k['twin'].split('.')[1]) % 2 for k in self.keys]
        self.assertLessEqual(check_cases.crossfit(self.cases, self.keys, half), 0.6)

    def test_the_checker_agrees_with_every_key(self):
        if subprocess.run(['git', '-C', str(ROOT), 'cat-file', '-e', self.commit], capture_output=True).returncode:
            self.skipTest('the pinned commit is not in this clone')
        checker = check_cases.Checker(ROOT, self.commit)
        for case, key in zip(self.cases, self.keys, strict=True):
            self.assertEqual(check_composite.problems(checker, case, key), [], case['claim'])


if __name__ == '__main__':
    unittest.main()
