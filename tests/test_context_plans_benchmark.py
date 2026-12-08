import importlib.util
import io
import json
import os
import pathlib
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from fractions import Fraction

BENCH = pathlib.Path(__file__).resolve().parents[1] / 'benchmarks/context-plans'
FIRST_RUN = BENCH / 'first-run'


def load(name):
    spec = importlib.util.spec_from_file_location(f'context_plans_{name}', BENCH / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


blind = load('blind')
score = load('score')


def run(module, argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = module.main(argv)
    return code, out.getvalue(), err.getvalue()


def make_arms(count):
    return [{'id': f'agent-{i}', 'first_prompt': 'Plan it.'} for i in range(count)]


class AssignTests(unittest.TestCase):
    def test_same_seed_same_letters(self):
        ids = ['b', 'a', 'd', 'c']
        self.assertEqual(blind.assign(ids, 3), blind.assign(list(reversed(ids)), 3))

    def test_every_arm_gets_one_letter(self):
        letters = blind.assign(['a', 'b', 'c'], 1)
        self.assertEqual(sorted(letters.values()), ['a', 'b', 'c'])
        self.assertEqual(sorted(letters), ['K', 'L', 'M'])

    def test_seed_changes_the_draw(self):
        ids = [f'arm-{i}' for i in range(6)]
        draws = {tuple(blind.assign(ids, seed).values()) for seed in range(10)}
        self.assertGreater(len(draws), 1)


    def test_sixteen_arms_fit_and_seventeen_are_refused(self):
        self.assertEqual(len(blind.assign([f'arm-{i:02d}' for i in range(16)], 7)), 16)
        with self.assertRaises(ValueError) as caught:
            blind.assign([f'arm-{i:02d}' for i in range(17)], 7)
        self.assertIn('17', str(caught.exception))


class ScrubTests(unittest.TestCase):
    def test_the_longest_find_runs_first_whatever_the_list_order(self):
        text, counts = blind.scrub('Written by Model-X 2.0 and X.', [['X', '[m]'], ['Model-X 2.0', '[author]']])
        self.assertEqual(text, 'Written by [author] and [m].')
        self.assertEqual(counts, [1, 1])

    def test_a_find_that_starts_another_find_does_not_cut_it_short(self):
        text, counts = blind.scrub('Model-X ran', [['Model', '[a]'], ['Model-X', '[b]']])
        self.assertEqual((text, counts), ('[b] ran', [0, 1]))

    def test_a_shorter_find_that_starts_earlier_cannot_cut_into_a_longer_one(self):
        text, counts = blind.scrub('Written by Claude Opus 5.5.', [['by Claude', 'by [author]'], ['Claude Opus 5.5', '[author]']])
        self.assertEqual((text, counts), ('Written by [author].', [0, 1]))

    def test_a_replacement_is_never_replaced_again(self):
        text, counts = blind.scrub('a b', [['a', 'b'], ['b', 'c']])
        self.assertEqual(text, 'b c')
        self.assertEqual(counts, [1, 1])


class OrderTests(unittest.TestCase):
    def test_nobody_is_first_or_last_twice(self):
        for count in range(2, 8):
            for judges in range(2, count + 1):
                labels = {chr(75 + i): str(i) for i in range(count)}
                result = blind.orders(labels, judges)
                self.assertEqual(len(result), judges)
                for order in result.values():
                    self.assertEqual(sorted(order), sorted(labels))
                firsts = [order[0] for order in result.values()]
                lasts = [order[-1] for order in result.values()]
                self.assertEqual(len(set(firsts)), judges, (count, judges))
                self.assertEqual(len(set(lasts)), judges, (count, judges))

    def test_first_run_shape(self):
        result = blind.orders({'K': 1, 'L': 2, 'M': 3, 'N': 4}, 2)
        self.assertEqual(result, {'judge-1': ['K', 'L', 'M', 'N'], 'judge-2': ['M', 'N', 'K', 'L']})

    def test_one_judge_or_too_many_is_refused(self):
        with self.assertRaises(ValueError):
            blind.orders({'K': 1, 'L': 2}, 1)
        with self.assertRaises(ValueError):
            blind.orders({'K': 1, 'L': 2}, 3)


class WordingTests(unittest.TestCase):
    def test_equal_prompts_collapse_to_one_statement(self):
        text = blind.wordings(make_arms(3), {'K': 'agent-0', 'L': 'agent-1', 'M': 'agent-2'})
        self.assertIn('same wording', text)
        self.assertEqual(text.count('Plan it.'), 1)

    def test_different_prompts_group_their_letters(self):
        arms = make_arms(3)
        arms[2]['first_prompt'] = 'Plan it narrowly.'
        text = blind.wordings(arms, {'K': 'agent-0', 'L': 'agent-2', 'M': 'agent-1'})
        self.assertIn('| K, M | Plan it. |', text)
        self.assertIn('| L | Plan it narrowly. |', text)


class BlindRunTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        self.arms = make_arms(4)
        (self.root / 'plans').mkdir()
        (self.root / 'facts').mkdir()
        for arm in self.arms:
            (self.root / 'plans' / f"{arm['id']}.md").write_text(
                f"# Plan by Model-{arm['id']}\nWritten by Model-{arm['id']}. Cut the tools list.\n", encoding='utf-8')
            (self.root / 'facts' / f"{arm['id']}.md").write_text(
                f"Fact sheet. Lever 1 is REAL. Source: Model-{arm['id']}.\n", encoding='utf-8')
        (self.root / 'arms.json').write_text(json.dumps({'arms': self.arms}), encoding='utf-8')
        self.pairs = [[f"Model-{arm['id']}", '[author]'] for arm in self.arms]
        (self.root / 'replace.json').write_text(json.dumps(self.pairs), encoding='utf-8')

    def tearDown(self):
        self.tmp.cleanup()

    def argv(self, **override):
        values = {
            '--arms': self.root / 'arms.json', '--plans': self.root / 'plans', '--facts': self.root / 'facts',
            '--replace': self.root / 'replace.json', '--seed': 7, '--judges': 2,
            '--out': self.root / 'judging', '--key': self.root / 'private' / 'key.json',
        }
        values.update(override)
        return [item for pair in values.items() for item in (pair[0], str(pair[1]))]

    def test_builds_clean_judge_folders_and_a_key_outside(self):
        code, out, err = run(blind, self.argv())
        self.assertEqual((code, err), (0, ''), out)
        key = json.loads((self.root / 'private' / 'key.json').read_text(encoding='utf-8'))
        self.assertEqual(sorted(key['labels'].values()), sorted(a['id'] for a in self.arms))
        self.assertEqual(sorted(p.name for p in (self.root / 'judging').iterdir()), ['judge-1', 'judge-2'])
        everything = ''
        for judge in ('judge-1', 'judge-2'):
            folder = self.root / 'judging' / judge
            expected = ['BRIEF.md', 'RUBRIC.md'] + [f'{kind}-{x}.md' for x in 'KLMN' for kind in ('facts', 'plan')]
            self.assertEqual(sorted(p.name for p in folder.iterdir()), sorted(expected))
            for path in folder.iterdir():
                everything += path.read_text(encoding='utf-8')
        for arm in self.arms:
            self.assertNotIn(arm['id'], everything)
            self.assertNotIn(f"Model-{arm['id']}", everything)
        self.assertNotIn('{{', everything)
        self.assertIn('[author]', everything)
        for secret in ('labels', 'seed'):
            self.assertNotIn(f'"{secret}"', everything)

    def test_judge_folders_differ_only_in_brief(self):
        run(blind, self.argv())
        first, second = (self.root / 'judging' / j for j in ('judge-1', 'judge-2'))
        for name in ('RUBRIC.md', 'plan-K.md', 'facts-N.md'):
            self.assertEqual((first / name).read_text(encoding='utf-8'), (second / name).read_text(encoding='utf-8'))
        self.assertNotEqual((first / 'BRIEF.md').read_text(encoding='utf-8'), (second / 'BRIEF.md').read_text(encoding='utf-8'))
        self.assertIn(str(first.resolve()), (first / 'BRIEF.md').read_text(encoding='utf-8'))

    def test_key_records_orders_and_replacement_counts(self):
        run(blind, self.argv())
        key = json.loads((self.root / 'private' / 'key.json').read_text(encoding='utf-8'))
        self.assertEqual(key['seed'], 7)
        self.assertEqual(sorted(key['orders']), ['judge-1', 'judge-2'])
        letter = sorted(key['labels'])[0]
        self.assertEqual(sum(key['replacements'][f'plan-{letter}'].values()), 2)

    def test_key_inside_the_judging_folder_is_refused(self):
        code, _, err = run(blind, self.argv(**{'--key': self.root / 'judging' / 'key.json'}))
        self.assertEqual(code, 2)
        self.assertIn('outside', err)
        self.assertFalse((self.root / 'judging').exists())

    def test_existing_key_is_never_overwritten(self):
        (self.root / 'private').mkdir()
        (self.root / 'private' / 'key.json').write_text('keep', encoding='utf-8')
        code, _, _ = run(blind, self.argv())
        self.assertEqual(code, 2)
        self.assertEqual((self.root / 'private' / 'key.json').read_text(encoding='utf-8'), 'keep')

    def test_an_arm_id_left_in_a_plan_is_refused(self):
        path = self.root / 'plans' / 'agent-1.md'
        path.write_text(path.read_text(encoding='utf-8') + 'Branch: docs/plan-context-agent-1.md\n', encoding='utf-8')
        code, _, err = run(blind, self.argv())
        self.assertEqual(code, 2)
        self.assertIn('agent-1', err)
        self.assertFalse((self.root / 'private' / 'key.json').exists())

    def test_a_missing_plan_is_refused(self):
        (self.root / 'plans' / 'agent-2.md').unlink()
        code, _, err = run(blind, self.argv())
        self.assertEqual(code, 2)
        self.assertIn('agent-2', err)

    def test_one_judge_is_refused(self):
        code, _, _ = run(blind, self.argv(**{'--judges': 1}))
        self.assertEqual(code, 2)

    def set_pairs(self, pairs):
        (self.root / 'replace.json').write_text(json.dumps(pairs), encoding='utf-8')

    def test_a_pair_that_matches_nothing_is_refused_by_its_index_not_its_text(self):
        self.set_pairs(self.pairs + [['Secret-Author-Name', '[x]']])
        code, out, err = run(blind, self.argv())
        self.assertEqual(code, 2)
        self.assertIn('pair 5', err)
        self.assertNotIn('Secret-Author-Name', err + out)
        self.assertFalse((self.root / 'judging').exists())
        self.assertFalse((self.root / 'private').exists())

    def test_a_pair_eaten_by_a_longer_pair_matches_nothing_and_is_refused(self):
        for arm in self.arms:
            (self.root / 'plans' / f"{arm['id']}.md").write_text('Written by Model-X 2.0.\n', encoding='utf-8')
            (self.root / 'facts' / f"{arm['id']}.md").write_text('Fact sheet.\n', encoding='utf-8')
        self.set_pairs([['X', '[model]'], ['Model-X 2.0', '[author]']])
        code, _, err = run(blind, self.argv())
        self.assertEqual(code, 2)
        self.assertIn('pair 1', err)
        self.assertNotIn('pair 2', err)

    def test_a_short_pair_cannot_cut_into_a_longer_one(self):
        for arm in self.arms:
            (self.root / 'plans' / f"{arm['id']}.md").write_text('Written by Model-X 2.0. X marks it.\n', encoding='utf-8')
            (self.root / 'facts' / f"{arm['id']}.md").write_text('Fact sheet.\n', encoding='utf-8')
        self.set_pairs([['X', '[model]'], ['Model-X 2.0', '[author]'], [self.arms[0]['id'], '[id]']] )
        code, _, err = run(blind, self.argv())
        self.assertEqual(code, 2, err)
        self.assertIn('pair 3', err)
        self.set_pairs([['X', '[model]'], ['Model-X 2.0', '[author]']])
        code, _, err = run(blind, self.argv())
        self.assertEqual((code, err), (0, ''))
        text = (self.root / 'judging' / 'judge-1' / 'plan-K.md').read_text(encoding='utf-8')
        self.assertEqual(text, 'Written by [author]. [model] marks it.\n')

    def test_a_malformed_pair_is_refused(self):
        for pairs in ([['only-one']], [['', 'x']], [['a', 3]], {'a': 'b'}, [['a', 'b'], ['a', 'c']]):
            self.set_pairs(pairs)
            code, _, err = run(blind, self.argv())
            self.assertEqual(code, 2, pairs)
            self.assertIn('blind refused', err)
            self.assertFalse((self.root / 'judging').exists())

    def test_the_count_per_pair_is_printed_by_index(self):
        code, out, _ = run(blind, self.argv())
        self.assertEqual(code, 0)
        self.assertIn('pair 1: 3 replacements', out)
        self.assertNotIn('Model-agent', out)

    def test_an_existing_judge_folder_stops_the_run_before_anything_is_written(self):
        (self.root / 'judging' / 'judge-2').mkdir(parents=True)
        code, _, err = run(blind, self.argv())
        self.assertEqual(code, 2)
        self.assertIn('judge-2', err)
        self.assertEqual([p.name for p in (self.root / 'judging').iterdir()], ['judge-2'])
        self.assertEqual(list((self.root / 'judging' / 'judge-2').iterdir()), [])
        self.assertFalse((self.root / 'private').exists())

    def test_a_key_path_under_a_file_is_refused_before_anything_is_written(self):
        (self.root / 'private').write_text('a file', encoding='utf-8')
        code, _, err = run(blind, self.argv())
        self.assertEqual(code, 2)
        self.assertIn('blind refused', err)
        self.assertFalse((self.root / 'judging').exists())

    def test_the_wording_table_is_scrubbed_too(self):
        arms = make_arms(4)
        arms[0]['first_prompt'] = 'Plan it, says Model-agent-0.'
        (self.root / 'arms.json').write_text(json.dumps({'arms': arms}), encoding='utf-8')
        code, _, err = run(blind, self.argv())
        self.assertEqual((code, err), (0, ''))
        rubric = (self.root / 'judging' / 'judge-1' / 'RUBRIC.md').read_text(encoding='utf-8')
        self.assertIn('Plan it, says [author].', rubric)
        self.assertNotIn('Model-agent-0', rubric)

    def test_three_judges_get_three_folders(self):
        code, _, err = run(blind, self.argv(**{'--judges': 3}))
        self.assertEqual((code, err), (0, ''))
        self.assertEqual(sorted(p.name for p in (self.root / 'judging').iterdir()), ['judge-1', 'judge-2', 'judge-3'])

    def arms_of(self, count):
        arms = make_arms(count)
        for arm in arms:
            (self.root / 'plans' / f"{arm['id']}.md").write_text(f"Plan by Model-{arm['id']}\n", encoding='utf-8')
            (self.root / 'facts' / f"{arm['id']}.md").write_text(f"Sheet by Model-{arm['id']}\n", encoding='utf-8')
        (self.root / 'arms.json').write_text(json.dumps({'arms': arms}), encoding='utf-8')
        self.set_pairs([['Model-agent-', '[author]-']])

    def test_seventeen_arms_are_refused_with_nothing_written(self):
        self.arms_of(17)
        code, _, err = run(blind, self.argv())
        self.assertEqual(code, 2)
        self.assertIn('17', err)
        self.assertFalse((self.root / 'judging').exists())
        self.assertFalse((self.root / 'private').exists())

    def test_sixteen_arms_are_built(self):
        self.arms_of(16)
        code, _, err = run(blind, self.argv())
        self.assertEqual((code, err), (0, ''))
        key = json.loads((self.root / 'private' / 'key.json').read_text(encoding='utf-8'))
        self.assertEqual(sorted(key['labels']), list('KLMNOPQRSTUVWXYZ'))

    def test_the_reviewers_case_leaves_no_part_of_the_author_name(self):
        for arm in self.arms:
            (self.root / 'plans' / f"{arm['id']}.md").write_text(
                '# Plan (Claude Opus 5.5)\nWritten by Claude Opus 5.5 from measurements. Reviewed by Claude.\n', encoding='utf-8')
            (self.root / 'facts' / f"{arm['id']}.md").write_text('Fact sheet.\n', encoding='utf-8')
        self.set_pairs([['by Claude', 'by [author]'], ['Claude Opus 5.5', '[author]']])
        code, _, err = run(blind, self.argv())
        self.assertEqual((code, err), (0, ''))
        text = (self.root / 'judging' / 'judge-1' / 'plan-K.md').read_text(encoding='utf-8')
        self.assertEqual(text, '# Plan ([author])\nWritten by [author] from measurements. Reviewed by [author].\n')

    def test_a_find_string_that_is_still_in_a_file_after_replacing_is_refused_by_number(self):
        self.set_pairs(self.pairs + [['Cut', 'Cut!']])
        code, out, err = run(blind, self.argv())
        self.assertEqual(code, 2)
        self.assertIn('pair 5', err)
        self.assertFalse((self.root / 'judging').exists())
        self.assertFalse((self.root / 'private').exists())

    def test_a_find_that_matches_only_the_wording_table_counts(self):
        arms = make_arms(4)
        arms[0]['first_prompt'] = 'Plan it, says Only-In-Wording.'
        (self.root / 'arms.json').write_text(json.dumps({'arms': arms}), encoding='utf-8')
        self.set_pairs(self.pairs + [['Only-In-Wording', '[w]']])
        code, _, err = run(blind, self.argv())
        self.assertEqual((code, err), (0, ''))

    def test_a_repeated_find_string_is_refused(self):
        with self.assertRaises(ValueError) as caught:
            blind.check_pairs([['a', 'b'], ['c', 'd'], ['a', 'e']])
        self.assertIn('pair 3', str(caught.exception))

    def test_two_arms_with_the_same_id_are_refused(self):
        arms = make_arms(4)
        arms[1]['id'] = arms[0]['id']
        (self.root / 'arms.json').write_text(json.dumps({'arms': arms}), encoding='utf-8')
        code, _, err = run(blind, self.argv())
        self.assertEqual(code, 2)
        self.assertIn('agent-0', err)
        self.assertFalse((self.root / 'judging').exists())

    @unittest.skipIf(hasattr(os, 'geteuid') and os.geteuid() == 0, 'root can write anywhere')
    def test_a_key_folder_that_cannot_be_written_is_refused_before_anything_is_written(self):
        (self.root / 'private').mkdir()
        (self.root / 'private').chmod(0o500)
        try:
            code, _, err = run(blind, self.argv())
        finally:
            (self.root / 'private').chmod(0o700)
        self.assertEqual(code, 2)
        self.assertIn('blind refused', err)
        self.assertFalse((self.root / 'judging').exists())

    def test_a_missing_arms_file_is_refused_not_a_traceback(self):
        code, _, err = run(blind, self.argv(**{'--arms': self.root / 'nope.json'}))
        self.assertEqual(code, 2)
        self.assertIn('blind refused', err)


class ScoreRuleTests(unittest.TestCase):
    def measured(self, tokens, passes, baseline=(1000, 23)):
        return {'baseline': {'first_request_tokens': baseline[0], 'passes': baseline[1]},
                'arms': {arm: {'first_request_tokens': t, 'passes': passes[arm]} for arm, t in tokens.items()}}

    def test_savings_scale_to_the_best_arm_and_round_to_half_points(self):
        measured = self.measured({'best': 600, 'half': 800, 'none': 1000, 'worse': 1100},
                                 {'best': 23, 'half': 23, 'none': 23, 'worse': 23})
        self.assertEqual(score.savings_scores(measured), {'best': 5.0, 'half': 3.0, 'none': 1.0, 'worse': 1.0})

    def test_savings_round_up_at_a_quarter(self):
        measured = self.measured({'best': 800, 'part': 1550}, {'best': 23, 'part': 23}, baseline=(1600, 23))
        self.assertEqual(score.savings_scores(measured)['part'], 1.5)

    def test_a_saving_exactly_on_a_quarter_rounds_up_whatever_the_float_arithmetic(self):
        measured = self.measured({'best': 600, 'x': 925}, {'best': 23, 'x': 23})
        self.assertEqual(score.savings_scores(measured), {'best': 5, 'x': 2})

    def test_every_exact_quarter_of_a_1000_token_baseline_rounds_up(self):
        for tokens in range(601, 1000):
            measured = self.measured({'best': 600, 'x': tokens}, {'best': 23, 'x': 23})
            exact = 1 + Fraction(4 * (1000 - tokens), 400)
            expected = Fraction(int(exact * 2 + Fraction(1, 2)) , 2)
            self.assertEqual(score.savings_scores(measured)['x'], expected, tokens)

    def test_a_half_token_median_scores_exactly(self):
        measured = {'baseline': {'first_request_tokens': Fraction('1000.5'), 'passes': 23},
                    'arms': {'best': {'first_request_tokens': Fraction('600.5'), 'passes': 23},
                             'x': {'first_request_tokens': '925.5', 'passes': 23}}}
        score.check_measured(measured)
        self.assertEqual(score.savings_scores(measured), {'best': 5, 'x': 2})

    def test_a_token_count_that_is_not_a_positive_finite_number_is_refused(self):
        for bad in (0, -5, float('nan'), float('inf'), 'abc', 'nan', True, None, [3], 0.0):
            measured = {'baseline': {'first_request_tokens': 1000, 'passes': 23},
                        'arms': {'a': {'first_request_tokens': bad, 'passes': 23}}}
            with self.assertRaises(ValueError, msg=repr(bad)):
                score.check_measured(measured)

    def test_display_rounds_to_two_decimals(self):
        self.assertEqual([score.fmt(Fraction(13, 3)), score.fmt(Fraction(26)), score.fmt(Fraction(9, 2))], ['4.33', '26', '4.5'])

    def test_a_baseline_of_zero_tokens_or_a_null_pass_count_is_refused(self):
        for bad in ({'baseline': {'first_request_tokens': 0, 'passes': 23}, 'arms': {'a': {'first_request_tokens': 1, 'passes': 23}}},
                    {'baseline': {'first_request_tokens': 1000, 'passes': 23}, 'arms': {'a': {'first_request_tokens': 900, 'passes': None}}},
                    {'baseline': {'first_request_tokens': 1000, 'passes': None}, 'arms': {'a': {'first_request_tokens': 900, 'passes': 23}}},
                    {'baseline': {'first_request_tokens': 1000}, 'arms': {'a': {'first_request_tokens': 900, 'passes': 23}}}):
            with self.assertRaises(ValueError):
                score.check_measured(bad)

    def test_no_arm_saves_anything(self):
        measured = self.measured({'a': 1000, 'b': 1200}, {'a': 23, 'b': 23})
        self.assertEqual(score.savings_scores(measured), {'a': 1.0, 'b': 1.0})

    def test_quality_loses_a_point_per_pass_below_baseline_with_floor_one(self):
        measured = self.measured({'up': 900, 'same': 900, 'minus2': 900, 'gone': 900},
                                 {'up': 24, 'same': 23, 'minus2': 21, 'gone': 2})
        self.assertEqual(score.quality_scores(measured), {'up': 5.0, 'same': 5.0, 'minus2': 3.0, 'gone': 1.0})

    def test_nearest_half(self):
        self.assertEqual([score.nearest_half(x) for x in (1.2, 1.25, 1.74, 1.75, 4.51)], [1.0, 1.5, 1.5, 2.0, 4.5])


ALL_FIELDS = list(score.FIELDS)


def write_judge(path, per_letter, order):
    plans = {letter: {'scores': {field: {'score': value} for field, value in zip(ALL_FIELDS, values)}}
             for letter, values in per_letter.items()}
    pathlib.Path(path).write_text(json.dumps({'plans': plans, 'overall_ordering': {'order': order}}), encoding='utf-8')


class ThreeJudgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        (self.root / 'key.json').write_text(json.dumps({'labels': {'K': 'one', 'L': 'two'}}), encoding='utf-8')

    def tearDown(self):
        self.tmp.cleanup()

    def judges(self, k_scores, l_scores, orders=None):
        files = []
        for i, (k, l) in enumerate(zip(k_scores, l_scores), 1):
            path = self.root / f'judge-{i}.json'
            write_judge(path, {'K': k, 'L': l}, (orders or ['K', 'L'])[:2])
            files.append(str(path))
        return files

    def test_equal_totals_print_alike_and_share_a_rank_with_three_judges(self):
        k_scores = [[v] * 6 + [4, 4] for v in (4, 4, 5)]
        l_scores = [[4, 4, 5, 4, 4, 5, 4, 4]] * 3
        code, out, err = run(score, ['--key', str(self.root / 'key.json'), *self.judges(k_scores, l_scores)])
        self.assertEqual((code, err), (0, ''))
        rows = [line for line in out.splitlines() if line.startswith('| 1 | ')]
        self.assertEqual(len(rows), 2, out)
        for row in rows:
            self.assertIn(' | 26 | ', row)

    def test_the_total_is_the_exact_sum_not_the_sum_of_rounded_means(self):
        k_scores = [[v] * 6 + [4, 4] for v in (4, 4, 5)]
        l_scores = [[4, 4, 5, 4, 4, 5, 4, 4]] * 3
        labels = {'K': 'one', 'L': 'two'}
        files = self.judges(k_scores, l_scores)
        rows, summed, _, _ = score.score(labels, files)
        self.assertEqual(rows['one']['total'], rows['two']['total'])
        self.assertEqual(rows['one']['total'], 26)

    def test_a_tie_gets_one_rank_and_the_next_arm_skips(self):
        (self.root / 'key.json').write_text(json.dumps({'labels': {'K': 'one', 'L': 'two', 'M': 'three'}}), encoding='utf-8')
        files = []
        for i in (1, 2):
            path = self.root / f'judge-{i}.json'
            write_judge(path, {'K': [4] * 8, 'L': [4] * 8, 'M': [2] * 8}, ['K', 'L', 'M'])
            files.append(str(path))
        code, out, err = run(score, ['--key', str(self.root / 'key.json'), *files])
        self.assertEqual((code, err), (0, ''))
        self.assertIn('| 1 | one |', out)
        self.assertIn('| 1 | two |', out)
        self.assertIn('| 3 | three |', out)

    def test_three_judges_are_all_read(self):
        k_scores = [[5] * 8, [4] * 8, [3] * 8]
        l_scores = [[1] * 8] * 3
        rows, _, judged, judges = score.score({'K': 'one', 'L': 'two'}, self.judges(k_scores, l_scores))
        self.assertEqual(len(judges), 3)
        self.assertEqual(rows['one']['clarity'], 4)
        self.assertEqual(judged['one']['clarity'], [5, 4, 3])


class ScoreFirstRunTests(unittest.TestCase):
    def table(self, *extra):
        code, out, err = run(score, ['--key', str(FIRST_RUN / 'key.json'), *extra,
                                     str(FIRST_RUN / 'judge-1.json'), str(FIRST_RUN / 'judge-2.json')])
        self.assertEqual((code, err), (0, ''))
        return out

    def test_first_run_totals_and_order(self):
        out = self.table('--measured', str(FIRST_RUN / 'measured.json'))
        rows = [line.split(' | ') for line in out.splitlines() if line.startswith('| ') and line[2].isdigit()]
        totals = [(r[0].lstrip('| '), r[1], r[-3]) for r in rows]
        self.assertEqual(totals, [
            ('1', 'claude-code-opus-5.5', '37'),
            ('2', 'opencode-deepseek-v4.1-flash', '31.5'),
            ('3', 'opencode-qwen3.8-27b', '28'),
            ('4', 'opencode-qwen3.6-35b-a3b', '21.5'),
        ])

    def test_first_run_axes(self):
        out = self.table('--measured', str(FIRST_RUN / 'measured.json'))
        self.assertIn('| 2 | opencode-deepseek-v4.1-flash | 4.5 | 4 | 3 | 4 | 5 | 3 | 4 | 4 | 31.5 | 4 | 4 |', out)
        self.assertIn('| 4 | opencode-qwen3.6-35b-a3b | 2 | 5 | 2 | 2 | 2 | 3 | 3 | 2.5 | 21.5 | 3 | 2 |', out)

    def test_results_file_shows_what_the_scorer_prints(self):
        out = self.table('--measured', str(FIRST_RUN / 'measured.json'))
        results = (BENCH / 'RESULTS.md').read_text(encoding='utf-8')
        table = out.split('\n\n')[0]
        self.assertIn(table, results)

    def test_without_measured_results_two_axes_drop_out(self):
        out = self.table()
        self.assertIn('Total (of 30)', out)
        self.assertNotIn('Savings', out)
        self.assertIn('| 1 | claude-code-opus-5.5 | 5 | 5 | 4 | 5 | 3 | 5 | 27 | 4.5 | 5 |', out)

    def test_judges_disagreement_is_reported(self):
        out = self.table('--measured', str(FIRST_RUN / 'measured.json'))
        self.assertIn('| Evidence | 1 | none |', out)
        self.assertIn('| Safety | 0 | none |', out)
        self.assertEqual(out.count(' overall order: claude-code-opus-5.5 > opencode-deepseek-v4.1-flash > '), 2)


class ScoreRefusalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def judge_with(self, mutate):
        data = json.loads((FIRST_RUN / 'judge-1.json').read_text(encoding='utf-8'))
        mutate(data)
        path = self.root / 'judge.json'
        path.write_text(json.dumps(data), encoding='utf-8')
        return path

    def refused(self, path, *extra):
        code, _, err = run(score, ['--key', str(FIRST_RUN / 'key.json'), *extra, str(path)])
        self.assertEqual(code, 2)
        return err

    def test_score_out_of_range_is_refused(self):
        path = self.judge_with(lambda d: d['plans']['K']['scores']['clarity'].update(score=6))
        self.assertIn('clarity', self.refused(path))

    def test_fractional_score_is_refused(self):
        path = self.judge_with(lambda d: d['plans']['K']['scores']['clarity'].update(score=4.5))
        self.assertIn('whole number', self.refused(path))

    def test_missing_plan_is_refused(self):
        path = self.judge_with(lambda d: d['plans'].pop('M'))
        self.assertIn('M', self.refused(path))

    def test_a_score_written_as_a_bare_number_is_refused(self):
        path = self.judge_with(lambda d: d['plans']['K']['scores'].update(clarity=4))
        self.assertIn('clarity', self.refused(path))

    def test_an_order_letter_that_is_not_in_the_key_is_refused(self):
        path = self.judge_with(lambda d: d['overall_ordering'].update(order=['K', 'Q', 'M', 'L']))
        self.assertIn('Q', self.refused(path))

    def test_a_baseline_of_zero_tokens_is_refused(self):
        measured = json.loads((FIRST_RUN / 'measured.json').read_text(encoding='utf-8'))
        measured['baseline']['first_request_tokens'] = 0
        path = self.root / 'measured.json'
        path.write_text(json.dumps(measured), encoding='utf-8')
        self.assertIn('first_request_tokens', self.refused(FIRST_RUN / 'judge-1.json', '--measured', str(path)))

    def test_a_null_pass_count_is_refused(self):
        measured = json.loads((FIRST_RUN / 'measured.json').read_text(encoding='utf-8'))
        measured['arms']['opencode-qwen3.8-27b']['passes'] = None
        path = self.root / 'measured.json'
        path.write_text(json.dumps(measured), encoding='utf-8')
        self.assertIn('passes', self.refused(FIRST_RUN / 'judge-1.json', '--measured', str(path)))

    def test_a_half_token_median_in_the_file_is_scored(self):
        path = self.root / 'measured.json'
        path.write_text((FIRST_RUN / 'measured.json').read_text(encoding='utf-8').replace('15587', '15587.5'), encoding='utf-8')
        code, out, err = run(score, ['--key', str(FIRST_RUN / 'key.json'), '--measured', str(path),
                                     str(FIRST_RUN / 'judge-1.json'), str(FIRST_RUN / 'judge-2.json')])
        self.assertEqual((code, err), (0, ''))
        self.assertIn('| 1 | claude-code-opus-5.5 |', out)

    def test_nan_in_the_measured_file_is_refused(self):
        path = self.root / 'measured.json'
        path.write_text((FIRST_RUN / 'measured.json').read_text(encoding='utf-8').replace('15587', 'NaN'), encoding='utf-8')
        self.assertIn('first_request_tokens', self.refused(FIRST_RUN / 'judge-1.json', '--measured', str(path)))

    def test_an_empty_measured_file_is_refused_not_scored_as_no_file(self):
        path = self.root / 'measured.json'
        path.write_text('{}', encoding='utf-8')
        self.assertIn('measured.json', self.refused(FIRST_RUN / 'judge-1.json', '--measured', str(path)))

    def test_an_order_holding_a_nested_list_is_refused(self):
        path = self.judge_with(lambda d: d['overall_ordering'].update(order=[['K'], 'L']))
        self.assertIn('order', self.refused(path))

    def test_a_key_file_holding_a_list_is_refused(self):
        key = self.root / 'key.json'
        key.write_text('["K"]', encoding='utf-8')
        code, _, err = run(score, ['--key', str(key), str(FIRST_RUN / 'judge-1.json')])
        self.assertEqual(code, 2)
        self.assertIn('score refused', err)

    def test_measured_file_must_list_the_key_arms(self):
        measured = json.loads((FIRST_RUN / 'measured.json').read_text(encoding='utf-8'))
        measured['arms'].pop('opencode-qwen3.8-27b')
        path = self.root / 'measured.json'
        path.write_text(json.dumps(measured), encoding='utf-8')
        self.assertIn('exactly the arms', self.refused(FIRST_RUN / 'judge-1.json', '--measured', str(path)))


class ArmsFileTests(unittest.TestCase):
    def test_every_arm_has_the_recorded_fields(self):
        arms = json.loads((BENCH / 'arms.json').read_text(encoding='utf-8'))['arms']
        self.assertEqual(len(arms), 4)
        for arm in arms:
            for field in ('id', 'agent', 'agent_version', 'model', 'provider', 'harness', 'instruction_files',
                          'first_prompt', 'follow_ups', 'counts', 'contamination'):
                self.assertIn(field, arm, arm['id'])
            self.assertIn(arm['provider'], ('local', 'hosted'))
            self.assertEqual(sorted(arm['harness']), ['effort_or_variant', 'mode', 'permission_mode'])
            self.assertEqual(sorted(arm['counts']), ['assistant_turns', 'tokens_in', 'tokens_out', 'tool_calls'])

    def test_first_run_key_records_the_draw_and_the_judges(self):
        key = json.loads((FIRST_RUN / 'key.json').read_text(encoding='utf-8'))
        self.assertEqual(key['seed'], 20261208)
        self.assertEqual(key['orders'], {'judge-1': ['K', 'L', 'M', 'N'], 'judge-2': ['M', 'N', 'K', 'L']})
        self.assertEqual(key['judges']['model'], 'Claude Fable 5.2')
        for name in ('judge-1', 'judge-2'):
            judge = json.loads((FIRST_RUN / f'{name}.json').read_text(encoding='utf-8'))
            self.assertEqual(judge['reading_order'], key['orders'][name])

    def test_first_run_key_names_the_same_arms(self):
        arms = {a['id'] for a in json.loads((BENCH / 'arms.json').read_text(encoding='utf-8'))['arms']}
        key = json.loads((FIRST_RUN / 'key.json').read_text(encoding='utf-8'))['labels']
        self.assertEqual(set(key.values()), arms)


if __name__ == '__main__':
    unittest.main()
