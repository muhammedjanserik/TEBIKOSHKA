"""Chrome checks for live qualification against a separate local SQLite server."""
import os
import time

from playwright.sync_api import expect, sync_playwright

BASE = os.environ.get('TEBIKOSHKA_TEST_URL', 'http://127.0.0.1:8018')


def verify(browser, fmt, count):
    page = browser.new_page(viewport={'width': 390, 'height': 844})
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(BASE)
    page.locator('#toggle').click()
    page.locator('[name=login]').fill(f'live-{fmt}-{time.time_ns()}')
    page.locator('[name=password]').fill('secret123')
    page.locator('#auth button').click()
    page.locator('#create').click()
    page.locator('#setup').wait_for()

    def state():
        return page.request.get(BASE + '/api/state').json()

    def post(action, ok=True, **data):
        response = page.request.post(BASE + '/api/' + action,
                                     data=dict(data, revision=state()['tournament']['revision']))
        assert response.ok == ok, response.text()
        return response.json()

    settings = dict(name='Сынақ', format=fmt, count=2, score_min=68, score_max=75)
    post('settings', **settings)
    for i in range(count):
        post('team', name=f'T{i}', club='Клуб', speaker1=f'A{i}', speaker2=f'B{i}',
             clashes='Judge One' if i == 1 else '')
    page.reload()
    page.locator('#judges-tab').click()
    page.get_by_role('button', name='Мәтін арқылы тіркеу').click()
    text = page.locator('#judge-import textarea')
    expect(page.locator('dialog button')).to_have_text(['Жабу', 'Тіркеу'])
    text.fill('Temporary')
    expect(page.locator('#save-judges')).to_be_enabled()
    text.clear()
    expect(page.locator('#judge-preview')).to_be_empty()
    expect(page.locator('#save-judges')).to_be_disabled()
    text.fill('Judge One | T0, Later\nJudge Two |\njudge  one\nBad|A|B')
    expect(page.locator('#judge-import .form-error')).to_contain_text('4-жол')
    expect(page.locator('#save-judges')).to_be_disabled()
    text.fill('Judge One | T0, Later\nJudge Two |\njudge  one')
    expect(page.locator('#judge-preview')).to_contain_text('фракция табылмады')
    expect(page.locator('#judge-preview')).to_contain_text('Мәтінде қайталанған')
    page.locator('#save-judges').click()
    expect(page.locator('dialog[open]')).to_have_count(0)
    expect(page.locator('#judges-tab')).to_be_visible()
    page.get_by_role('button', name='Мәтін арқылы тіркеу').click()
    text.fill('judge one')
    expect(page.locator('#judge-preview')).to_contain_text('Бұрын тіркелген')
    expect(page.locator('#save-judges')).to_be_disabled()
    text.fill('Not saved')
    expect(page.locator('#save-judges')).to_be_enabled()
    page.locator('#judge-import .secondary').click()
    judges = state()['tournament']['judges']
    assert [j['name'] for j in judges] == ['Judge One', 'Judge Two']
    assert [c['name'] for c in judges[0]['team_clashes']] == ['T0', 'Later']
    if fmt == 'APF':
        post('team', name='Later', speaker1='After A', speaker2='After B')
        page.reload()
        page.locator('#teams-tab').click()
        page.locator('[name=allow_bye]').check()
        late = next(x for x in state()['tournament']['teams'] if x['name'] == 'Later')
        post('team', id=late['id'], name='Later renamed', speaker1='After A', speaker2='After B')
        page.reload()
        page.locator('[name=allow_bye]').check()
        clashes = state()['tournament']['judges'][0]['team_clashes']
        assert late['id'] in clashes[1]['ids']
    page.locator('#setup-next').click()
    expect(page.locator('.ready-grid .card')).to_have_count(5)
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    page.get_by_role('button', name='1. Баптаулар', exact=True).click()
    page.locator('[name=name]').fill('Дайындық')
    page.locator('#setup-next').click()
    page.get_by_role('button', name='3. Турнирді бастау').click()
    page.get_by_role('button', name='Бірінші раундты бастау').click()
    page.locator('#redraw').wait_for()
    t = state()['tournament']
    r = t['rounds'][0]
    post('settings', ok=False, **dict(settings, format='BPF' if fmt == 'APF' else 'APF'))
    post('team', ok=False, name='Blocked', speaker1='A', speaker2='B')
    post('delete_team', ok=False, id=t['teams'][0]['id'])
    post('import_teams', ok=False, text='Blocked | Club | A | B')
    page.get_by_role('button', name='1. Баптаулар', exact=True).click()
    expect(page.locator('dialog [name=format]')).to_be_disabled()
    page.locator('dialog [name=name]').fill('Жаңарған турнир')
    page.locator('dialog [name=high]').select_option('all')
    page.locator('#live-settings button').click()
    expect(page.locator('header')).to_contain_text('Жаңарған турнир')
    assert state()['tournament']['rounds'][0] == r
    r['rooms'][0]['cabinet'] = 'Custom'
    r['rooms'][0]['judges'] = [t['judges'][0]['id']]
    post('draft', number=1, rooms=r['rooms'])
    page.reload()
    page.once('dialog', lambda dialog: dialog.accept())
    page.locator('#redraw').click()
    expect(page.locator('[name=cabinet0]')).not_to_have_value('Custom')
    r = state()['tournament']['rounds'][0]
    assert r['number'] == 1 and not r['rooms'][0]['judges']
    for i, room in enumerate(r['rooms']):
        room['judges'] = [t['judges'][i]['id']]
    post('draft', number=1, rooms=r['rooms'])
    page.reload()
    if fmt == 'BPF':
        expect(page.locator('[data-clash-team] .clash-badge')).to_have_count(2)
        expect(page.locator('[data-clash-judge] .clash-badge')).to_have_count(1)
        page.locator('[data-clash-judge] .clash-badge').click()
        expect(page.locator('dialog')).to_contain_text('Judge One')
        page.locator('dialog > button').click()
    page.locator('#confirm').click()
    page.locator('tr.clickable').first.click()
    fields = page.locator('#result input[inputmode=decimal]')
    page.locator('#by-score').click()
    expect(page.locator('#result-error')).to_contain_text('Әр спикердің балын')
    for i, field in enumerate(fields.all()):
        field.fill(['68.01', '68.01', '68.02', '68'][i % 4])
    page.locator('#by-score').click()
    expect(page.locator('#result-error')).to_contain_text('Қосындысы тең')
    assert not state()['tournament']['rounds'][0]['results']
    for i, field in enumerate(fields.all()):
        field.fill(str(68 + i // 2) + '.01')
    page.locator('#by-score').click()
    picks = page.locator('#result select').evaluate_all('(xs)=>xs.map(x=>x.value)')
    expected = ['4', '3', '2', '1'] if fmt == 'BPF' else [str(r['rooms'][0]['teams'][1])]
    assert picks == expected
    page.locator('#result button:not([type])').click()
    expect(page.locator('dialog[open]')).to_have_count(0)
    page.get_by_role('button', name='1. Баптаулар', exact=True).click()
    page.locator('dialog [name=score_min]').fill('70')
    page.locator('#live-settings button').click()
    expect(page.locator('#notice')).to_contain_text('жаңа аралықтан тыс')
    page.locator('tr.clickable').first.click()
    page.locator('#result button:not([type])').click()
    expect(page.locator('dialog[open]')).to_have_count(0)
    page.get_by_role('button', name='1. Баптаулар', exact=True).click()
    page.locator('dialog [name=score_min]').fill('65')
    page.locator('#live-settings button').click()
    expect(page.locator('dialog[open]')).to_have_count(0)
    page.reload()
    page.locator('tr.clickable').first.click()
    expect(page.locator('dialog')).to_contain_text('65–75')
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    assert not errors, errors
    page.close()


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(
        executable_path='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless=True)
    verify(browser, 'APF', 2)
    verify(browser, 'BPF', 4)
    browser.close()
    print('PASS: APF/BPF, live settings and redraw, judge import/clashes, score assistant, reload, mobile')
