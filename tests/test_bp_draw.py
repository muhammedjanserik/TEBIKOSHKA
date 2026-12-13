"""In-memory regression tests for qualification draws and saved game keys."""
import itertools
import json
import random
import unittest
from copy import deepcopy
from unittest.mock import patch

import app


def tournament(n, mode='all'):
    t = dict(name='Test', status='setup', step=5, format='BPF', count=5,
             teams=[dict(id=i, name=f'T{i}') for i in range(n)], rounds=[],
             high=mode, high_rounds=[2, 3, 4],
             judges=[dict(id=i, name=f'J{i}') for i in range(n//4+1)])
    app.mutate(t, 'start', {})
    return t


def confirm(t):
    r = t['rounds'][-1]
    rooms = deepcopy(r['rooms'])
    for j, room in enumerate(rooms):
        room['judges'] = [j]
    app.mutate(t, 'confirm', dict(number=r['number'], rooms=rooms))
    return r


def advance(t, rng):
    r = confirm(t)
    for j, room in enumerate(r['rooms']):
        ranks = rng.sample(range(1, 5), 4)
        values = {str(a): dict(rank=rank, scores=[75, 75])
                  for a, rank in zip(room['teams'], ranks)}
        app.mutate(t, 'result', dict(number=r['number'], room=j, values=values))
    app.mutate(t, 'next', dict(number=r['number']))


class Draw(unittest.TestCase):
    def test_original_seed_17_history(self):
        # Fixed pre-change draws. Regenerating them with the new solver
        # would miss the exact three-team conflict in the diagnostic.
        draws = [
            [36, 59, 45, 28, 10, 49, 13, 29, 55, 9, 2, 22, 60, 21, 46, 54, 26, 37, 57, 20, 31, 40, 41, 12, 16, 38, 6, 52, 43, 53, 42, 23, 5, 39, 27, 30, 50, 47, 35, 8, 14, 3, 44, 25, 1, 34, 17, 32, 58, 11, 24, 19, 15, 33, 18, 7, 48, 51, 56, 4],
            [30, 35, 29, 16, 53, 14, 33, 34, 54, 4, 19, 57, 40, 28, 55, 58, 2, 31, 47, 42, 27, 32, 26, 46, 59, 48, 10, 18, 3, 52, 22, 17, 37, 60, 8, 15, 41, 44, 23, 11, 56, 45, 49, 39, 38, 50, 25, 9, 7, 12, 1, 21, 20, 13, 51, 43, 6, 36, 5, 24],
            [35, 55, 4, 33, 19, 29, 14, 47, 18, 54, 30, 27, 46, 22, 31, 56, 28, 10, 3, 44, 49, 58, 53, 60, 11, 25, 32, 2, 12, 57, 36, 13, 34, 16, 40, 48, 17, 7, 37, 59, 42, 5, 52, 50, 51, 41, 15, 26, 8, 24, 39, 45, 9, 20, 21, 38, 23, 1, 43, 6],
        ]
        rng = random.Random(17)
        t = dict(format='BPF', high='all', count=4, rounds=[],
                 teams=[dict(id=i) for i in range(1,61)])
        for number, row in enumerate(draws, 1):
            rooms = [dict(teams=row[i:i+4], cabinet=str(i//4+1)) for i in range(0,60,4)]
            results = {str(i): {str(a): dict(rank=rank)
                                for a, rank in zip(room['teams'], rng.sample(range(1,5),4))}
                       for i, room in enumerate(rooms)}
            t['rounds'].append(dict(number=number, confirmed=True, bye=None, rooms=rooms, results=results))
        self.assertEqual(app.history(t)[0][14], [1, 1, 1, 0])
        with patch.object(app, 'random', random.Random(17)):
            r = app.draw(t)
        self.assertIn(14, [room['teams'][3] for room in r['rooms']])
        r['confirmed'] = True
        t['rounds'].append(r)
        self.assertTrue(all(v == [1,1,1,1] for v in app.history(t)[0].values()))

    def test_rotation(self):
        for n, mode, seed in itertools.product((4, 12, 60, 64), ('none', 'all', 'previous'), (0, 17, 41)):
            with self.subTest(n=n, mode=mode, seed=seed), patch.object(app, 'random', random.Random(seed)):
                rng = random.Random(seed)
                t = tournament(n, mode)
                for number in range(1, 5):
                    before = app.history(t)
                    if number == 4 and seed == 41:
                        app.mutate(t, 'redraw', dict(number=4))
                        self.assertEqual(app.history(t), before)
                    advance(t, rng)
                    t = json.loads(json.dumps(t))
                    self.assertTrue(all(max(v) == 1 and sum(v) == number
                                        for v in app.history(t)[0].values()))
                confirm(t)
                self.assertTrue(all(sorted(v) == [1, 1, 1, 2] for v in app.history(t)[0].values()))

    def test_high_low_optimum(self):
        # Exhaustively compare every possible upper room for fixed fourth-round slots.
        ids = list(range(8))
        pos = {i: [int(i//2 != p) for p in range(4)] for i in ids}
        for scores in ([9, 8, 8, 5, 8, 4, 7, 2], [9, 3, 9, 3, 9, 3, 9, 3]):
            ratings = dict(enumerate(scores))
            groups = app.bp_groups(ids[:], ratings, pos, {}, 4, 4)
            target = sorted(scores, reverse=True)
            def loss(upper):
                return sum((4*s-sum(target[:4] if i in upper else target[4:]))**2
                           for i, s in ratings.items())
            options = itertools.product(*[(i, i+1) for i in range(0, 8, 2)])
            self.assertEqual(loss(groups[0]), min(map(loss, options)))
            self.assertEqual(groups[0], [0, 2, 4, 6])

    def test_manual_and_saved_games(self):
        t = tournament(16)
        advance(t, random.Random(17))
        r = t['rounds'][-1]
        rooms = deepcopy(r['rooms'])
        a, b = [room['teams'] for room in rooms[:2]]
        a[0], b[0] = b[0], a[0]
        app.mutate(t, 'draft', dict(number=2, rooms=deepcopy(rooms)))
        who = a[0]
        prior = app.history(t)[0][who].index(1)
        a[0], a[prior] = a[prior], a[0]
        for action in ['draft', 'confirm']:
            for i, room in enumerate(rooms):
                room['judges'] = [i]
            with self.assertRaisesRegex(ValueError, f'T{who}.*{app.POSITIONS["BPF"][prior]}'):
                app.mutate(t, action, dict(number=2, rooms=rooms))
        r = confirm(t)
        order = r['public_order'][:]
        self.assertNotEqual(order, list(range(4)))
        i = order[0]
        values = {str(a): dict(rank=p+1, scores=[73.25, 74]) for p, a in enumerate(r['rooms'][i]['teams'])}
        app.mutate(t, 'result', dict(number=2, room=i, values=values))
        saved = deepcopy(r['results'])
        app.mutate(t, 'edit_draw', dict(number=2))
        with self.assertRaises(ValueError):
            app.mutate(t, 'redraw', dict(number=2))
        bad = deepcopy(r['rooms'])
        bad[i]['teams'].reverse()
        for action in ('draft', 'confirm'):
            with self.assertRaisesRegex(ValueError, 'бекітілген'):
                app.mutate(t, action, dict(number=2, rooms=bad))
        data = deepcopy(r['rooms'])
        for room, cab in zip(data, ['205', '353', '710', '221a']):
            room['cabinet'] = cab
        data[i]['judges'] = [4]
        x, y = [data[j]['teams'] for j in order[1:3]]
        x[1], y[1] = y[1], x[1]
        for action in ('draft', 'draft', 'confirm'):
            app.mutate(t, action, dict(number=2, rooms=data))
            t = json.loads(json.dumps(t))
            r = t['rounds'][-1]
            self.assertEqual((len(t['rounds']), r['rooms'], r['results'], r['public_order']),
                             (2, data, saved, order))

    def test_legacy(self):
        t = tournament(4, 'none')
        for k, teams in enumerate(([0,1,2,3], [0,1,2,3], [1,2,3,0]), 1):
            if k > 1:
                t['rounds'].append(app.draw(t))
            r = t['rounds'][-1]
            r.update(confirmed=True, rooms=[dict(teams=teams, cabinet='205', judges=[0])])
            if k == 2:
                app.mutate(t, 'edit_draw', dict(number=k))
                data = deepcopy(r['rooms'])
                data[0]['cabinet'] = '710'
                app.mutate(t, 'confirm', dict(number=k, rooms=data))
        prior = deepcopy(t)
        new = app.draw(t)
        self.assertEqual(t, prior)
        counts = app.history(t)[0]
        self.assertTrue(all(not counts[a][p] for p,a in enumerate(new['rooms'][0]['teams'])))
        # Three rounds, two teams both missing only closing opposition.
        for r, teams in zip(t['rounds'], [[0,1,2,3],[1,2,0,3],[2,0,1,3]]):
            r['rooms'][0]['teams'] = teams
        with self.assertRaisesRegex(ValueError, 'Жабушы оппозиция'):
            app.draw(t)
