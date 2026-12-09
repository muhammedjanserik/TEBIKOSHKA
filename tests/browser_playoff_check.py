"""Exercise playoff registration, draws, results and export through Chrome."""
import os
import time
import zipfile

from playwright.sync_api import expect, sync_playwright


BASE = os.environ.get('TEBIKOSHKA_TEST_URL', 'http://127.0.0.1:8018')
PASSWORD = 'secret123'


class Tournament:
    def __init__(self, page, mode):
        self.page = page
        self.login = 'playoff-check-' + str(time.time_ns())
        page.goto(BASE)
        page.locator('#toggle').click()
        self.sign_in()
        page.locator('#tournament-mode').select_option(mode)
        page.locator('#create').click()

    def sign_in(self):
        self.page.locator('[name=login]').fill(self.login)
        self.page.locator('[name=password]').fill(PASSWORD)
        self.page.locator('#auth button').click()

    def state(self):
        return self.page.request.get(BASE+'/api/state').json()['tournament']

    def button(self, name):
        return self.page.get_by_role('button', name=name, exact=True)

    def settings(self, name=None, fmt='APF', second=False, ld=False, sections=None):
        form = self.page.locator('#playoff-settings')
        if name:
            form.locator('[name=name]').fill(name)
        form.locator('[name=format]').select_option(fmt)
        form.locator('[name=second]').set_checked(second)
        form.locator('[name=ld]').set_checked(ld)
        for key, (count, method, advance) in (sections or {}).items():
            group = form.locator(f'[data-section={key}]')
            if fmt=='BPF' and key!='ld':
                group.locator('[name=advance]').select_option(str(advance))
            group.locator('[name=count]').select_option(str(count))
            group.locator('[name=method]').select_option(method)
        form.get_by_role('button', name='Сақтау').click()
        expect(self.page.locator('#playoff-start')).to_be_visible()

    def bulk(self, size):
        self.button('Мәтіннен импорттау').click()
        self.page.locator('#import-text').fill('\n'.join(
            f'Фракция {i+1} | Клуб | Айым {i+1} | Әли {i+1}' for i in range(size)))
        self.page.locator('#import-save').click()
        expect(self.page.locator('dialog')).not_to_be_visible()

    def judge(self, name):
        self.button('Төреші қосу').click()
        self.page.locator('#judge [name=name]').fill(name)
        self.page.locator('#judge button').click()
        expect(self.page.locator('dialog')).not_to_be_visible()

    def confirm(self):
        rooms=self.page.locator('.room')
        rooms.first.wait_for()
        for i in range(rooms.count()):
            rooms.nth(i).locator('.assign-judge').click()
            self.page.locator('dialog [data-judge]').first.click()
            expect(self.page.locator('dialog')).not_to_be_visible()
        expect(self.page.locator('#random-results')).to_have_count(0)
        self.page.locator('#confirm').click()
        expect(self.page.locator('.round-result-actions #random-results + #next')).to_be_visible()

    def random(self, filled):
        self.page.get_by_role('button', name='Рандом нәтижелер', exact=True).click()
        expect(self.page.locator('#notice')).to_have_text(f'{filled} румның нәтижесі сақталды')

    def manual_result(self, ranks=None):
        playoff = self.page.locator('.bracket-game.editable').count() > 0
        game=self.page.locator('.bracket-game.editable' if playoff else 'tr.clickable').first
        game.click()
        form=self.page.locator('#result')
        form.get_by_role('button',name='Сақтау').click()
        expect(form.locator('.form-error')).not_to_be_empty()
        scores=form.locator('input[type=number]')
        if playoff:
            expect(scores).to_have_count(0)
        if ranks:
            for i, rank in enumerate(ranks):
                form.locator('select').nth(i).select_option(str(rank))
        elif playoff:
            form.locator('.playoff-winner').first.click()
        else:
            expect(scores).to_have_count(4)
            form.locator('[name=winner]').select_option(index=1)
        for score in scores.all():
            score.fill('72.5')
        form.get_by_role('button',name='Сақтау').click()
        expect(form).not_to_be_visible()
        if playoff:
            expect(game.locator('.winner')).to_have_count(1)
            self.page.reload()
            game.click()
            if ranks:
                expect(form.locator('select').first).to_have_value(str(ranks[0]))
            else:
                expect(form.locator('input[type=radio]').first).to_be_checked()
            self.page.locator('dialog > button').click()

    def finish(self):
        self.page.locator('#finish').click()
        self.page.locator('#finish-password [name=password]').fill(PASSWORD)
        self.page.locator('#finish-password button').click()
        with self.page.expect_download() as downloaded:
            self.page.locator('[data-choice=download]').click()
        with zipfile.ZipFile(downloaded.value.path()) as book:
            assert book.testzip() is None
            workbook=book.read('xl/workbook.xml').decode()
        expect(self.page.locator('#create')).to_be_visible()
        return workbook

    def advance(self):
        self.page.locator('#next').click()


def drag_to(page, old, new):
    source=page.locator(f'[data-rank-index="{old}"] .reorder-handle')
    target=page.locator(f'[data-rank-index="{new}"]')
    # Hold the pointer at the upper scroll edge until the target becomes visible.
    source.scroll_into_view_if_needed()
    grip=source.bounding_box()
    page.mouse.move(grip['x']+grip['width']/2,grip['y']+grip['height']/2)
    page.mouse.down()
    page.mouse.move(grip['x']+grip['width']/2,grip['y']+grip['height']/2-30,steps=6)
    page.mouse.move(grip['x']+grip['width']/2,36,steps=12)
    page.wait_for_function('''i => {
        const y=document.querySelector('[data-rank-index="'+i+'"]').getBoundingClientRect().top;
        return y>85&&y<innerHeight-120;
    }''',arg=new)
    box=target.bounding_box()
    page.mouse.move(box['x']+120,box['y']+5,steps=12)
    page.mouse.up()


def check_draw_swaps(page):
    cards = page.locator('.slots .slot > [data-participant]')
    cards.first.wait_for()
    expect(page.locator('.slots select')).to_have_count(0)
    expect(cards).to_have_count(page.locator('.slots .slot').count())

    def lineup():
        return cards.evaluate_all('(items) => items.map(item => item.dataset.participant)')

    original = lineup()
    expected = original[:]
    next_room = page.locator('.slots').first.locator('.slot').count()
    for target in (1, next_room):
        cards.first.drag_to(cards.nth(target))
        expected[0], expected[target] = expected[target], expected[0]
        page.wait_for_function('!draftPending')
        assert lineup() == expected
    page.reload()
    cards.first.wait_for()
    assert lineup() == expected and len(set(lineup())) == len(original)


def qualification_flow(page):
    run=Tournament(page,'qualification')
    page.locator('[name=name]').fill('Іріктеу және плей-офф')
    page.locator('[name=count]').fill('1')
    page.locator('#setup-next').click()
    run.bulk(5)
    page.locator('#judges-tab').click()
    for i in range(2):
        run.judge(f'Төреші {i+1}')
    page.locator('[name=allow_bye]').check()
    page.locator('#setup-next').click()
    page.locator('#setup-next').click()
    run.confirm()
    run.manual_result()
    original=run.state()['rounds'][0]['results']['0']
    run.random(2)
    run.random(0)
    state = run.state()
    assert len(state['rounds'])==1 and state['status']=='active'
    results = state['rounds'][0]['results']
    assert results['0']==original
    random_scores = [score for room in ('1','bye') for value in results[room].values()
                     for score in value['scores']]
    assert all(str(score).endswith('.01') and 0<=score<=100 for score in random_scores)
    page.reload()
    page.locator('tr.clickable').nth(1).click()
    form = page.locator('#result')
    scores = form.locator('input[type=number]')
    assert all(score.input_value().endswith('.01') for score in scores.all())
    scores.first.fill('71.25')
    form.get_by_role('button', name='Сақтау').click()
    expect(form).not_to_be_visible()
    edited = run.state()['rounds'][0]['results']['1']
    assert any(71.25 in value['scores'] for value in edited.values())
    run.advance()
    with page.expect_download() as download:
        run.button('Нәтижелерді жүктеу').click()
    with zipfile.ZipFile(download.value.path()) as book:
        scores_xml = book.read('xl/worksheets/sheet2.xml').decode()
        for score in results['bye'][str(state['rounds'][0]['bye'])]['scores']:
            assert f'<v>{score}</v>' in scores_xml
        assert '<v>71.25</v>' in scores_xml
    run.button('Плей-офф жасау').click()
    run.settings(ld=True)
    run.button('ЛД').click()
    page.locator('.qualifier').first.get_by_role('button',name='Өңдеу').click()
    page.locator('#team [name=name]').fill('Айша')
    page.locator('#team button').click()
    expect(page.locator('.qualifier').first).to_contain_text('Айша')
    run.button('Іріктеу рейтингтері').click()
    expect(page.get_by_text('Айша',exact=True)).to_have_count(0)
    assert len(page.get_by_text('Айым',exact=False).all())==5
    with page.expect_download():
        run.button('Нәтижелерді жүктеу').click()
    run.button('Плей-оффқа оралу').click()
    expect(page.locator('.qualifier').first).to_contain_text('Айша')
    for key in ('ЛД','Негізгі плей-офф'):
        run.button(key).click()
        page.locator('#playoff-start').click()
        page.locator('[name=cabinet0]').fill('101')
        # Leaving the edited cabinet and assigning a judge are separate actions.
        page.locator('[name=cabinet0]').press('Tab')
        page.wait_for_function('!cabinetSave')
        assert page.locator('[name=cabinet0]').input_value()=='101'
        run.confirm()
        run.random(1)
        run.advance()
        expect(page.get_by_role('heading',name='Жеңімпаз',exact=False)).to_be_visible()
    workbook=run.finish()
    for sheet in ('Фракциялар рейтингі','Спикерлер рейтингі','ЛД','Негізгі плей-офф'):
        assert sheet in workbook
    page.context.close()


def apf_flow(page):
    run=Tournament(page,'playoff')
    run.settings('АПФ плей-офф',second=True,ld=True,sections={
        'alpha':(16,'seeded',1),'beta':(16,'manual',1),'ld':(4,'seeded',1)})
    run.bulk(35)
    expect(page.locator('.cutoff')).to_have_text(['Альфа шегі','Бэтта шегі'])
    original=[x['id'] for x in run.state()['postseason']['teams']]
    drag_to(page,34,9)
    expect(page.locator('.qualifier').nth(9)).to_contain_text('Фракция 35')
    ordered=[x['id'] for x in run.state()['postseason']['teams']]
    assert ordered[9]==original[34] and ordered[16]==original[15] and ordered[32]==original[31]
    run.button('Фракция қосу').click()
    for name, val in [('name','Сыртқы фракция'),('club','Сыртқы клуб'),('speaker1','Айша'),('speaker2','Әлібек')]:
        page.locator(f'#team [name={name}]').fill(val)
    page.locator('#team button').click()
    expect(page.locator('.qualifier').last).to_contain_text('Сыртқы фракция')
    page.locator('.reorder-handle').last.click()
    page.locator('#order-position input').fill('1')
    page.locator('#order-position button').click()
    expect(page.locator('.qualifier').first).to_contain_text('Сыртқы фракция')
    for i in range(8):
        run.judge(f'Judge {i+1}')
    run.button('ЛД').click()
    for i in range(4):
        run.button('Спикер қосу').click()
        page.locator('#team [name=name]').fill(f'ЛД спикер {i+1}')
        page.locator('#team button').click()
        expect(page.locator('.qualifier')).to_have_count(i+1)
    run.button('Альфа').click()
    page.reload()
    expect(page.locator('.qualifier').first).to_contain_text('Сыртқы фракция')
    page.locator('#playoff-start').click()
    run.confirm()
    expect(page.locator('.bracket-links .projected')).to_have_count(14)
    run.manual_result()
    for count in (8,4,2,1):
        run.random(count-1 if count==8 else count)
        run.advance()
        if count==8:
            run.button('ЛД').click()
            page.locator('#playoff-start').click()
            check_draw_swaps(page)
            run.confirm()
            run.random(2)
            run.advance()
            run.confirm()
            run.manual_result()
            run.advance()
            expect(page.get_by_role('heading',name='Жеңімпаз',exact=False)).to_be_visible()
            run.button('Альфа').click()
        if count>1:
            run.confirm()
    expect(page.get_by_role('heading',name='Жеңімпаз',exact=False)).to_be_visible()
    expect(page.locator('#finish')).to_have_count(0)
    run.button('Бэтта').click()
    check_draw_swaps(page)
    for count in (8,4,2,1):
        run.confirm()
        run.random(count)
        run.advance()
    expect(page.locator('#finish')).to_be_visible()
    run.button('Шығу').click()
    run.sign_in()
    expect(page.locator('#finish')).to_be_visible()
    workbook=run.finish()
    for label in ('Альфа','Бэтта','ЛД'):
        assert label in workbook
    assert 'Фракциялар рейтингі' not in workbook
    page.context.close()


def assert_bpf_links(run, advance):
    stages = run.state()['postseason']['sections']['main']['rounds']
    expected = set()
    for index, (source, target) in enumerate(zip(stages, stages[1:])):
        for room, result in source['results'].items():
            qualifiers = {int(id_) for id_, value in result.items() if value['rank']<=advance}
            for destination, match in enumerate(target['rooms']):
                if qualifiers.intersection(match['teams']):
                    expected.add((f'{index}:{room}',f'{index+1}:{destination}'))
    paths = run.page.locator('.bracket-links path')
    expect(paths).to_have_count(len(expected))
    assert {tuple(pair) for pair in paths.evaluate_all(
        'paths => paths.map(path => [path.dataset.from,path.dataset.to])')} == expected


def bpf_flow(page, advance):
    run=Tournament(page,'playoff')
    run.settings(f'БПФ {advance}',fmt='BPF',sections={'main':(16,'random' if advance==1 else 'manual',advance)})
    run.bulk(16)
    for i in range(4):
        run.judge(f'Judge {i+1}')
    page.locator('#playoff-start').click()
    check_draw_swaps(page)
    for count in ([4,1] if advance==1 else [4,2,1]):
        run.confirm()
        assert_bpf_links(run, advance)
        run.manual_result([1,2,3,4])
        stage = lambda: run.state()['postseason']['sections']['main']['rounds'][-1]
        saved = stage()['results']['0']
        run.random(count-1)
        results = stage()['results']
        assert len(results) == count and results['0'] == saved
        assert all(set(value)=={'rank'} for room in results.values() for value in room.values())
        run.advance()
    expect(page.get_by_role('heading',name='Жеңімпаз',exact=False)).to_be_visible()
    assert 'Негізгі плей-офф' in run.finish()
    page.context.close()


if __name__=='__main__':
    with sync_playwright() as playwright:
        browser=playwright.chromium.launch(
            executable_path='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless=True)
        for name, scenario in (
            ('Qualification → ratings → playoff', qualification_flow),
            ('APF Alpha, Beta and LD', apf_flow),
            ('BPF rank 1 advances', lambda page:bpf_flow(page,1)),
            ('BPF ranks 1–2 advance', lambda page:bpf_flow(page,2)),
        ):
            errors=[]
            page=browser.new_page(viewport={'width':1366,'height':900})
            page.on('pageerror',lambda error:errors.append(str(error)))
            scenario(page)
            assert not errors, errors
            print('PASS',name,flush=True)
