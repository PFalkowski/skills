import importlib.util
import io
import json
import pathlib
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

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

    def test_no_arm_saves_anything(self):
        measured = self.measured({'a': 1000, 'b': 1200}, {'a': 23, 'b': 23})
        self.assertEqual(score.savings_scores(measured), {'a': 1.0, 'b': 1.0})

    def test_quality_loses_a_point_per_pass_below_baseline_with_floor_one(self):
        measured = self.measured({'up': 900, 'same': 900, 'minus2': 900, 'gone': 900},
                                 {'up': 24, 'same': 23, 'minus2': 21, 'gone': 2})
        self.assertEqual(score.quality_scores(measured), {'up': 5.0, 'same': 5.0, 'minus2': 3.0, 'gone': 1.0})

    def test_nearest_half(self):
        self.assertEqual([score.nearest_half(x) for x in (1.2, 1.25, 1.74, 1.75, 4.51)], [1.0, 1.5, 1.5, 2.0, 4.5])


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

    def test_first_run_key_names_the_same_arms(self):
        arms = {a['id'] for a in json.loads((BENCH / 'arms.json').read_text(encoding='utf-8'))['arms']}
        key = json.loads((FIRST_RUN / 'key.json').read_text(encoding='utf-8'))['labels']
        self.assertEqual(set(key.values()), arms)


if __name__ == '__main__':
    unittest.main()
