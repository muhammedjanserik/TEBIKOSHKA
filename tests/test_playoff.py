import os
import unittest
from copy import deepcopy
from unittest.mock import patch

from app import mutate
from playoff import advance_stage, finish_ready, make_stage, operate, start, workbook_sheets


def section(fmt='APF', count=16, advance=1):
    return dict(format=fmt, count=count, rounds=[], teams=[], champion=None,
                method='random' if fmt=='BPF' else 'seeded', advance=advance)


def save_stage(s):
    stage = s['rounds'][-1]
    stage['confirmed'] = True
    for i, room in enumerate(stage['rooms']):
        stage['results'][str(i)] = {str(id_): {'rank': rank, 'scores': []}
                                    for rank, id_ in enumerate(sorted(room['teams']), 1)}
    return stage


class Playoff(unittest.TestCase):
    def test_seeded_paths_apf_and_ld(self):
        for fmt in ('APF', 'LD'):
            with self.subTest(fmt=fmt):
                s = section(fmt)
                make_stage(s, list(range(1, 17)))
                self.assertEqual(
                    {frozenset(room['teams']) for room in s['rounds'][0]['rooms']},
                    {frozenset((a, 17-a)) for a in range(1, 9)})
                for expected in (16, 8, 4, 2):
                    r = save_stage(s)
                    self.assertEqual(sum(len(room['teams']) for room in r['rooms']), expected)
                    if expected == 2:
                        self.assertEqual(r['rooms'][0]['teams'], [1, 2])
                    advance_stage(s, r)
                    if expected > 2:
                        with self.assertRaises(ValueError):
                            advance_stage(s, r)
                self.assertEqual(s['champion'], 1)

    def test_bpf_advancement(self):
        for advance, sequence in [(1, [16, 4]), (2, [16, 8, 4])]:
            s = section('BPF', advance=advance)
            make_stage(s, list(range(1, 17)))
            for expected in sequence:
                stage = s['rounds'][-1]
                current = {id_ for room in stage['rooms'] for id_ in room['teams']}
                self.assertEqual(len(current), expected)
                save_stage(s)
                advance_stage(s, stage)
                if expected > 4:
                    winners = {int(id_) for results in stage['results'].values()
                               for id_, value in results.items() if value['rank'] <= advance}
                    self.assertEqual(winners, {id_ for room in s['rounds'][-1]['rooms'] for id_ in room['teams']})
                else:
                    self.assertEqual(s['champion'], min(current))

    def test_sections_lock_and_finish_independently(self):
        p = dict(sections=dict(alpha=section(count=8), beta=section(count=16), ld=section('LD', 2)),
                 teams=[dict(id=i) for i in range(1, 25)], speakers=[dict(id=25),dict(id=26)])
        t = dict(postseason=p)
        start(p, 'beta')
        self.assertEqual([x['id'] for x in p['sections']['beta']['teams']], list(range(9, 25)))
        with self.assertRaises(ValueError):
            operate(t, 'po_order', {'section':'alpha','ids':list(range(24, 0, -1))})
        before = deepcopy(p['sections']['alpha'])
        start(p, 'ld')
        stage = save_stage(p['sections']['ld'])
        operate(t, 'po_next', {'section':'ld','number':stage['number']})
        self.assertEqual(p['sections']['alpha'], before)
        self.assertFalse(finish_ready(t))
        with self.assertRaises(ValueError):
            operate(t, 'po_next', {'section':'ld','number':stage['number']})
        for key in ('alpha','beta'):
            p['sections'][key]['champion'] = p['sections'][key]['teams'][0]['id']
        self.assertTrue(finish_ready(t))

    def test_legacy_results_and_locked_previous_stage(self):
        s = section(count=4)
        s['teams'] = [dict(id=i, name=str(i), club='', speakers=[]) for i in range(1, 5)]
        make_stage(s, [1, 2, 3, 4])
        stage = save_stage(s)
        for result in stage['results'].values():
            for value in result.values():
                value['scores'] = [72, 73]
        t = dict(postseason=dict(sections=dict(main=s)))
        operate(t, 'po_next', dict(section='main', number=1))
        final = s['rounds'][-1]
        self.assertEqual(final['rooms'][0]['teams'], [1, 2])
        final['confirmed'] = True
        with self.assertRaisesRegex(ValueError, 'нәтижесін өзгертуге болмайды'):
            operate(t, 'po_result', dict(section='main', number=1, room=0, values={}))
        with self.assertRaises(ValueError):
            operate(t, 'po_result', dict(section='main', number=2, room=0,
                                         values={'1':{'rank':1}, '2':{'rank':1}}))
        operate(t, 'po_result', dict(section='main', number=2, room=0,
                                     values={'1':{'rank':2}, '2':{'rank':1}}))
        operate(t, 'po_next', dict(section='main', number=2))
        self.assertEqual(s['champion'], 2)
        _, rows = next(workbook_sheets(t))
        self.assertNotIn('Спикерлік балдар', rows[0])
        self.assertEqual(rows[-1], ['Жеңімпаз', '2'])

    def test_random_fill_checks_stage_and_preserves_saved_results(self):
        stage = dict(number=1, confirmed=False, bye=5,
                     rooms=[{'teams':[1, 2]}, {'teams':[3, 4]}], results={})
        t = dict(status='active', format='APF', rounds=[stage], score_min=72.5, score_max=74)
        with patch.dict(os.environ, {'VERCEL':'1'}):
            with self.assertRaisesRegex(ValueError, 'Жеребені растаңыз'):
                mutate(t, 'random_results', {'number':1})
            stage['confirmed'] = True
            saved = {'1':{'rank':1,'scores':[72.5,72.5]},'2':{'rank':2,'scores':[74,74]}}
            mutate(t, 'result', {'number':1,'room':'0','values':saved})
            with patch('app.random.randint', side_effect=lambda first,last: last):
                self.assertEqual(mutate(t, 'random_results', {'number':1}), 2)
            self.assertEqual(stage['results']['0'], saved)
            self.assertEqual(stage['results']['bye']['5']['rank'], 1)
            for room in ('1', 'bye'):
                for value in stage['results'][room].values():
                    self.assertEqual(value['scores'], [73.01,73.01])
            self.assertEqual(mutate(t, 'random_results', {'number':1}), 0)

    def test_empty_marker_range_rejects_fill(self):
        stage = dict(number=1, confirmed=True, bye=None, rooms=[{'teams':[1,2]}], results={})
        t = dict(status='active', format='APF', rounds=[stage], score_min=99.02, score_max=100)
        with self.assertRaisesRegex(ValueError, r'\.01-мен'):
            mutate(t, 'random_results', {'number':1})
        self.assertEqual(stage['results'], {})
