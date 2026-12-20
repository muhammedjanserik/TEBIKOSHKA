"""Run with a dedicated local server on port 8327 and Playwright."""
from time import time_ns
from playwright.sync_api import sync_playwright

base = 'http://127.0.0.1:8327'
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel='chrome', headless=True)
    for fmt, size in [('BPF',60), ('APF',5)]:
        page = browser.new_page()
        page.on('pageerror', lambda e: print(e))
        page.set_default_timeout(3500)
        page.goto(base)
        def state():
            return page.request.get(base+'/api/state').json()
        def post(action, **data):
            if action != 'register':
                data['revision'] = (state()['tournament'] or {}).get('revision')
            res = page.request.post(base+'/api/'+action, data=data)
            assert res.ok, (action,res.text())
        post('register',login='check'+str(time_ns()),password='local8327')
        post('create')
        post('setup',step=0,name=fmt,format=fmt)
        post('setup',step=1,count=2)
        for i in range(size):
            post('team',name=f'T{i}',club='Club',speaker1=f'A{i}',speaker2=f'B{i}')
        post('setup',step=2,allow_bye=True)
        post('setup',step=3,high='all',high_rounds=[])
        for i in range(size//(4 if fmt=='BPF' else 2)):
            post('judge',name=f'J{i}')
        post('setup',step=4)
        post('start')
        for number in [1,2]:
            t=state()['tournament']
            rooms=t['rounds'][-1]['rooms']
            for room,j in zip(rooms,t['judges']):
                room['judges']=[j['id']]
            post('confirm',number=number,rooms=rooms)
            if number==2:
                page.reload()
                page.locator('#next').wait_for()
                page.evaluate('results(true)')
                page.locator('.balance-link').click()
                assert 'Есеп жоқ' in page.inner_text('dialog')
                page.keyboard.press('Escape')
                ids=rooms[0]['teams']
                post('result',number=2,room=0,values={str(x):dict(rank=i+1,scores=[70,70]) for i,x in enumerate(ids)})
                page.reload()
                page.locator('#next').wait_for()
                page.evaluate('results(true)')
                page.locator('.balance-link').click()
                assert 'Аяқталмаған' in page.inner_text('dialog') and '1/'+str(len(rooms)) in page.inner_text('dialog')
                page.keyboard.press('Escape')
            post('random_results',number=number)
            post('next',number=number)
        page.reload()
        def balance():
            page.locator('.balance-link').click()
            row=page.locator('dialog tbody tr').first.locator('td').all_text_contents()
            assert row[0]==f'{len(rooms)}/{len(rooms)}'
            assert page.evaluate('document.querySelector("dialog").getBoundingClientRect().right<=innerWidth')
            page.keyboard.press('Escape')
            assert page.evaluate('document.activeElement.matches(".balance-link")')
            return list(map(int,row[1:]))
        before=balance()
        assert sum(before)==(90 if fmt=='BPF' else 2)
        old=state()
        page.select_option('.past-round','1')
        page.locator('.clickable').first.click()
        page.locator('#result input').first.fill('71.25')
        page.locator('#result button').first.click()
        page.wait_for_selector('dialog',state='hidden')
        page.reload()
        assert before==balance() and old['rankings'][1]!=state()['rankings'][1]
        page.select_option('.past-round','1')
        page.locator('.clickable').first.click()
        if fmt=='APF':
            w=page.locator('[name=winner]')
            w.select_option(index=3-w.evaluate('x=>x.selectedIndex'))
        else:
            ranks=page.locator('#result select')
            a,b=[ranks.nth(i).input_value() for i in range(2)]
            ranks.first.select_option('')
            ranks.nth(1).select_option(a)
            ranks.first.select_option(b)
        page.locator('#result button').first.click()
        page.wait_for_selector('dialog',state='hidden')
        page.set_viewport_size(dict(width=360,height=740))
        page.reload()
        after=balance()
        new=state()
        assert after!=before and sum(after)==sum(before)
        assert old['tournament']['rounds'][1]==new['tournament']['rounds'][1]
        assert old['rankings'][0]!=new['rankings'][0]
        print(fmt,before,after)
        page.close()
    browser.close()
