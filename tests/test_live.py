import unittest
from copy import deepcopy
from unittest.mock import patch

from app import history, judge_preview, mutate, rankings


class LiveQualification(unittest.TestCase):
    def tournament(self, size=4):
        t = dict(name='Test', format='APF', status='setup', step=5, count=3,
                 score_min=65, score_max=75, high='none', high_rounds=[], allow_bye=True,
                 teams=[dict(id=i+1, name=f'T{i}', club='Club', speakers=[f'A{i}', f'B{i}'])
                        for i in range(size)],
                 judges=[dict(id=i+100, name=f'J{i}') for i in range(size//2)], rounds=[])
        mutate(t, 'start', {})
        return t

    def settings(self, t, **changes):
        data = {k: t[k] for k in ('name', 'format', 'count', 'score_min', 'score_max', 'high', 'high_rounds')}
        return mutate(t, 'settings', dict(data, **changes))

    def confirm(self, t):
        r = t['rounds'][-1]
        for room, judge in zip(r['rooms'], t['judges']):
            room['judges'] = [judge['id']]
        mutate(t, 'confirm', dict(number=r['number'], rooms=r['rooms']))
        return r

    def test_redraw_excludes_draft_and_applies_high_low(self):
        t = self.tournament()
        r = self.confirm(t)
        mutate(t, 'random_results', dict(number=1))
        mutate(t, 'next', dict(number=1))
        old = deepcopy(t['rounds'])
        self.settings(t, high='all')
        self.assertEqual(old, t['rounds'])
        prior = history(dict(t, rounds=t['rounds'][:-1]))
        winners = {int(id_) for group in r['results'].values() for id_, value in group.items() if value['rank']==1}
        for _ in range(3):
            mutate(t, 'redraw', dict(number=2))
            self.assertEqual(t['rounds'][0], old[0])
            self.assertEqual(history(t), prior)
            self.assertIn(winners, [set(room['teams']) for room in t['rounds'][-1]['rooms']])
        with patch('app.draw', side_effect=ValueError('simulated failure')):
            old = deepcopy(t)
            with self.assertRaises(ValueError):
                mutate(t, 'redraw', dict(number=2))
            self.assertEqual(old, t)

    def test_reduction_protects_saved_bye_and_can_extend_again(self):
        t = self.tournament(3)
        self.confirm(t)
        mutate(t, 'random_results', dict(number=1))
        mutate(t, 'next', dict(number=1))
        old = t['rounds'][1]
        with self.assertRaisesRegex(ValueError, 'растаңыз'):
            self.settings(t, count=1)
        self.settings(t, count=1, remove_draw=True)
        self.assertTrue(t['qualification_summary_pending'])
        mutate(t, 'next', dict(number=1))
        self.assertEqual(t['status'], 'results')
        self.settings(t, count=3)
        self.assertIsNot(t['rounds'][1], old)
        self.assertEqual(t['rounds'][1]['number'], 2)
        r = self.confirm(t)
        mutate(t, 'result', dict(number=2, room='bye',
                                 values={str(r['bye']): dict(rank=1, scores=[65,75])}))
        with self.assertRaisesRegex(ValueError, '2-раунд'):
            self.settings(t, count=1, remove_draw=True)
        self.assertEqual(t['count'], 3)

    def test_limits_history_and_speaker_rename(self):
        t = self.tournament()
        r = self.confirm(t)
        ids = r['rooms'][0]['teams']
        values = {str(id_): dict(rank=i+1,scores=[65,75]) for i,id_ in enumerate(ids)}
        result = dict(number=1, room=0, values=values)
        mutate(t, 'result', result)
        self.assertTrue(self.settings(t, name='Renamed', score_min=68)['outside_scores'])
        mutate(t, 'result', result)
        bad = deepcopy(result)
        bad['values'][str(ids[0])]['scores'][0] = 66
        with self.assertRaises(ValueError):
            mutate(t, 'result', bad)
        team = next(team for team in t['teams'] if team['id']==ids[0])
        edit = dict(id=team['id'], name=team['name'], speaker1='Corrected', speaker2=team['speakers'][1])
        old_name=team['speakers'][0]
        old_id=next(row['id'] for row in rankings(t)[1] if row['name']==old_name)
        mutate(t, 'team', edit)
        mutate(t, 'random_results', dict(number=1))
        mutate(t, 'next', dict(number=1))
        self.settings(t, score_min=70)
        historical = deepcopy(result)
        historical['values'][str(ids[0])]['scores'][0] = 69
        with self.assertRaisesRegex(ValueError, 'құлыпталған'):
            mutate(t, 'result', historical)
        self.confirm(t)
        mutate(t, 'random_results', dict(number=2))
        ranked = {row['name']: row for row in rankings(t)[1]}
        self.assertEqual(ranked['Corrected']['id'], old_id)
        self.assertEqual(ranked['Corrected']['cells'][0],65)
        self.assertGreaterEqual(ranked['Corrected']['cells'][1],70)
        self.assertNotIn(old_name,ranked)

    def test_correction_bounds_atomicity_and_playoff(self):
        from playoff import open_playoff
        from app import export
        t = self.tournament(3)
        r = self.confirm(t)
        mutate(t, 'random_results', dict(number=1))
        mutate(t, 'next', dict(number=1))
        self.settings(t, score_min=70)
        values = deepcopy(r['results']['bye'])
        value = values[str(r['bye'])]
        data = dict(number=1, room='bye', values=values)
        original = deepcopy(t)
        for rank, score in [(2,71), (1,'72.001'), (1,76), (1,64)]:
            value.update(rank=rank, scores=[score,72])
            with self.assertRaises(ValueError):
                mutate(t, 'correct_result', data)
            self.assertEqual(t, original)
        value.update(rank=1, scores=[66.25,72])
        mutate(t, 'correct_result', data)
        self.assertEqual(r['results']['bye'], values)
        self.assertEqual(original['rounds'][1], t['rounds'][1])
        self.settings(t, count=1, remove_draw=True)
        mutate(t, 'next', dict(number=1))
        open_playoff(t)
        bracket = deepcopy(t['postseason'])
        old = export(t, qualification_only=True)
        value['scores'][0] = 68
        mutate(t, 'correct_result', data)
        self.assertEqual(bracket, t['postseason'])
        self.assertNotEqual(old, export(t, qualification_only=True))

    def test_corrected_high_low_inputs(self):
        from app import bp_groups, draw
        t = self.tournament(8)
        t.update(format='BPF', rounds=[], high='all')
        t['rounds'].append(draw(t))
        r = self.confirm(t)
        mutate(t, 'random_results', dict(number=1))
        mutate(t, 'next', dict(number=1))
        self.confirm(t)
        mutate(t, 'random_results', dict(number=2))
        prior = history(t)
        values = deepcopy(r['results']['0'])
        a,b = list(values.values())[:2]
        a['rank'], b['rank'] = b['rank'], a['rank']
        mutate(t, 'correct_result', dict(number=1, room=0, values=values))
        self.assertEqual(history(t), prior)
        expected = {row['id']:row['points'] for row in rankings(t)[0]}
        with patch('app.bp_groups', wraps=bp_groups) as groups:
            mutate(t, 'next', dict(number=2))
            self.assertEqual(groups.call_args.args[1], expected)

    def test_rename_preserves_legacy_roster_entries(self):
        t = self.tournament()
        team = t['teams'][0]
        team['roster'] = [[{'name':'Former', 'from':1, 'id':'former'},
                          {'name':'Current', 'from':2, 'id':'current'}],
                         [{'name':'B0', 'from':1, 'id':'second'}]]
        team['speakers'][0] = 'Current'
        mutate(t,'team',dict(id=team['id'],name=team['name'],speaker1='Renamed',speaker2='B0'))
        self.assertEqual(team['roster'][0],[{'name':'Former','from':1,'id':'former'},
                                           {'name':'Renamed','from':2,'id':'current'}])

    def test_import_preview_and_qualified_count(self):
        t = self.tournament()
        text = '  j0  | T0\nFresh | T0, Future\n fresh \n | Bad'
        preview = judge_preview(t,text)
        self.assertEqual(preview['count'],1)
        self.assertEqual(len(preview['errors']),1)
        with self.assertRaisesRegex(ValueError, '4-жол'):
            mutate(t, 'import_judges', dict(text=text))
        self.assertEqual(len(t['judges']),2)
        mutate(t, 'import_judges', dict(text=text.rsplit('\n',1)[0]))
        self.assertEqual(t['judges'][-1]['team_clashes'][0]['ids'],[1])
        self.assertEqual(t['judges'][-1]['team_clashes'][1]['ids'],[])
        with self.assertRaises(ValueError):
            mutate(t, 'team', dict(name='New', speaker1='A', speaker2='B'))

    def test_random_interval_without_point_01(self):
        t = self.tournament()
        self.confirm(t)
        self.settings(t, score_min=65.02, score_max=65.99)
        with self.assertRaisesRegex(ValueError, r'\.01'):
            mutate(t,'random_results',dict(number=1))
        self.assertEqual(t['rounds'][0]['results'],{})

    def test_legacy_float_display_ranking_and_storage(self):
        t = self.tournament()
        r = self.confirm(t)
        team_ids = r['rooms'][0]['teams']
        r['results']['0'] = {
            str(team_ids[0]): dict(rank=1,scores=[63.010000000000005,64.01]),
            str(team_ids[1]): dict(rank=2,scores=[63.02,64]),
        }
        stored = deepcopy(r['results'])
        ranked, speakers = rankings(t)
        played = [row for row in ranked if row['id'] in team_ids]
        self.assertEqual([row['total'] for row in played],[127.02,127.02])
        self.assertEqual(max(row['total'] for row in speakers),64.01)
        self.assertEqual(r['results'],stored)
