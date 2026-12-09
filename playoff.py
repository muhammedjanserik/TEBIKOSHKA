"""Playoff registration, independent stages and workbook rows."""
from copy import deepcopy
import random

from app import POSITIONS, complete, ensure_club_emojis, mutate, rankings, require


def sizes(fmt, advance):
    if fmt != 'BPF':
        return [2, 4, 8, 16, 32]
    return [4, 16, 64] if advance == 1 else [4, 8, 16, 32, 64]


def stage_name(fmt, count):
    if fmt == 'BPF':
        return 'Финал' if count == 4 else f'{count} фракция · {count // 4} рум'
    return 'Финал' if count == 2 else f'1/{count // 2}'


def open_playoff(t, direct=False):
    require('postseason' not in t and t['status'] == ('setup' if direct else 'results'),
            'Плей-оффты қазір жасауға болмайды')
    teams, speakers = rankings(t) if not direct else ([], [])
    by_id = {team['id']: team for team in t['teams']}
    t['postseason'] = {
        'direct': direct,
        'teams': [deepcopy(by_id[row['id']]) for row in teams],
        'speakers': [
            dict(id=i, name=row['name'], club=by_id[row['team_id']]['club'],
                 clashes=by_id[row['team_id']].get('clashes', ''), speakers=[],
                 faction_id=row['team_id'], faction_name=row['team'])
            for i, row in enumerate(speakers, 1)
        ],
        'sections': {},
    }
    if direct:
        t['status'] = 'playoff'
    t.pop('export_token', None)


def configure(t, p, data):
    fmt, name = data['format'], data['name'].strip()
    require(fmt in ('APF', 'BPF') and name, 'Атау мен форматты енгізіңіз')
    enabled = ['alpha', 'beta'] if data.get('second') else ['main']
    if data.get('ld'):
        enabled.append('ld')
    previous = p['sections']
    require(not any(s['rounds'] for s in previous.values()) or enabled == list(previous),
            'Басталған плей-оффтың бөлімдерін өзгертуге болмайды')
    sections = {}
    for key in enabled:
        config = data['sections'][key]
        section_format = 'LD' if key == 'ld' else fmt
        advance, count, method = config['advance'], config['count'], config['method']
        require(type(advance) is int and advance in (1, 2) and
                (section_format == 'BPF' or advance == 1) and
                type(count) is int and count in sizes(section_format, advance),
                'Бастапқы кезең жарамсыз')
        require(method in ('random', 'manual') or
                (method == 'seeded' and section_format != 'BPF'), 'Жеребе тәсілі жарамсыз')
        section = dict(format=section_format, advance=advance, count=count, method=method)
        old = previous.get(key)
        if old and old['rounds']:
            require(all(old[k] == v for k, v in section.items()), 'Бөлім басталған')
            sections[key] = old
        else:
            sections[key] = dict(section, rounds=[], teams=[], champion=None)
    if p['direct']:
        t['name'] = name
    p['sections'] = sections


def make_stage(section, ids):
    size = 4 if section['format'] == 'BPF' else 2
    if section['method'] == 'seeded' and not section['rounds']:
        seeds = [1]
        while len(seeds) < len(ids):
            seeds = [seed for rank in seeds for seed in (rank, len(seeds) * 2 + 1 - rank)]
        ids = [ids[seed - 1] for seed in seeds]
    elif section['method'] == 'random':
        random.shuffle(ids)
    previous = section['rounds'][-1]['rooms'] if section['rounds'] else []
    rooms = [
        dict(cabinet=previous[i // size]['cabinet'] if i // size < len(previous)
             else str(i // size + 1), teams=ids[i:i + size], judges=[])
        for i in range(0, len(ids), size)
    ]
    section['rounds'].append(dict(number=len(section['rounds']) + 1, rooms=rooms,
                                  bye=None, confirmed=False, results={},
                                  name=stage_name(section['format'], len(ids))))


def start(p, key):
    keys = ['ld'] if key == 'ld' else [k for k in p['sections'] if k != 'ld']
    sections = [p['sections'][k] for k in keys]
    rows = p['speakers' if key == 'ld' else 'teams']
    require(sections and not any(s['rounds'] for s in sections), 'Бөлім басталған')
    missing = sum(s['count'] for s in sections) - len(rows)
    require(missing <= 0, f'{missing} қатысушы жетіспейді')
    offset = 0
    for section in sections:
        end = offset + section['count']
        section['teams'] = deepcopy(rows[offset:end])
        make_stage(section, [row['id'] for row in section['teams']])
        offset = end


def edit_registration(t, p, action, data):
    is_ld = data.get('section') == 'ld'
    relevant = [s for k, s in p['sections'].items() if (k == 'ld') == is_ld]
    require(relevant and not any(s['rounds'] for s in relevant), 'Құрам бекітілген')
    rows = p['speakers' if is_ld else 'teams']
    if action == 'po_order':
        ids = data['ids']
        by_id = {x['id']: x for x in rows}
        require(len(ids) == len(by_id) and set(ids) == by_id.keys(), 'Қатысушылар тізімі өзгерген')
        rows[:] = [by_id[i] for i in ids]
        return
    index = next((i for i, x in enumerate(rows) if x['id'] == data.get('id')), len(rows))
    require(data.get('id') is None or index < len(rows), 'Қатысушы табылмады')
    existing = rows[index:index + 1]
    if is_ld:
        name = data['name'].strip()
        require(name, 'Спикердің атын енгізіңіз')
        item = dict(existing[0] if existing else {}, id=data.get('id') or max((x['id'] for x in rows), default=0) + 1,
                    name=name, club=data.get('club', '').strip(),
                    clashes=data.get('clashes', '').strip(), speakers=[])
    else:
        registration = dict(status='setup', teams=existing, club_emojis=t['club_emojis'])
        mutate(registration, 'import_teams' if action == 'po_import' else 'team', data)
        if action == 'po_import':
            names = [x['name'] for x in rows + registration['teams']]
            require(len(names) == len(set(names)), 'Фракция атауы қайталанады')
            rows.extend(registration['teams'])
            return
        item = registration['teams'][0]
    rows[index:index + 1] = [item]
    ensure_club_emojis(dict(teams=[item], club_emojis=t['club_emojis']))


def advance_stage(section, data):
    stage = section['rounds'][-1]
    require(data['number'] == stage['number'] and stage['confirmed'] and complete(stage),
            'Барлық нәтижені сақтаңыз немесе бетті жаңартыңыз')
    winners = []
    for i in range(len(stage['rooms'])):
        result = stage['results'][str(i)]
        winners.extend(int(id_) for id_, value in sorted(result.items(), key=lambda pair: pair[1]['rank'])
                       if value['rank'] <= section['advance'])
    if len(stage['rooms']) == 1:
        section['champion'] = winners[0]
    else:
        make_stage(section, winners)


def operate(t, action, data):
    if action == 'po_open':
        open_playoff(t)
        return None
    p = t['postseason']
    if action == 'po_settings':
        configure(t, p, data)
    elif action in ('po_order', 'po_team', 'po_import'):
        edit_registration(t, p, action, data)
    elif action == 'po_start':
        start(p, data['section'])
    else:
        section = p['sections'][data['section']]
        require(section['rounds'] and section['champion'] is None, 'Белсенді кезең жоқ')
        if action == 'po_next':
            advance_stage(section, data)
        else:
            require(action in ('po_draft', 'po_confirm', 'po_result', 'po_random_results'),
                    'Белгісіз әрекет')
            stage = section['rounds'][-1]
            ids = {id_ for room in stage['rooms'] for id_ in room['teams']}
            view = dict(t, teams=[x for x in section['teams'] if x['id'] in ids],
                        rounds=section['rounds'], format=section['format'],
                        status='active', playoff_result=True)
            return mutate(view, action.removeprefix('po_'), data)
    return None


def finish_ready(t):
    p = t.get('postseason')
    if p is None:
        return t['status'] == 'results' and complete(t['rounds'][-1])
    return bool(p['sections']) and all(s['champion'] is not None for s in p['sections'].values())


LABELS = dict(main='Негізгі плей-офф', alpha='Альфа', beta='Бэтта', ld='ЛД')


def workbook_sheets(t):
    for key, section in t.get('postseason', {}).get('sections', {}).items():
        teams = {x['id']: x for x in section['teams']}
        rows = [['Кезең', 'Кабинет', 'Позиция', 'Қатысушы', 'Клуб', 'Спикерлер',
                 'Төрешілер', 'Ранг' if section['format']=='BPF' else 'Нәтиже']]
        for stage in section['rounds']:
            for i, room in enumerate(stage['rooms']):
                for pos, id_ in enumerate(room['teams']):
                    item = teams[id_]
                    result = stage['results'].get(str(i), {}).get(str(id_), {})
                    judges = [stage.get('judge_names', {}).get(str(j), '') for j in room['judges']]
                    rank = result.get('rank')
                    outcome = rank if section['format']=='BPF' else ('Жеңімпаз' if rank==1 else '')
                    rows.append([stage['name'], room['cabinet'], POSITIONS[section['format']][pos],
                                 item['name'], item['club'], ', '.join(item['speakers']),
                                 ', '.join(judges), outcome])
        if section['champion'] is not None:
            rows.append(['Жеңімпаз', teams[section['champion']]['name']])
        yield LABELS[key], rows
