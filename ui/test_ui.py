from pathlib import Path
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium', args=['--no-sandbox'])
    for w,h in [(1440,960),(768,1024),(390,844),(320,640)]:
        page=browser.new_page(viewport=dict(width=w,height=h))
        page.set_default_timeout(2500)
        page.route('**/api/**',lambda route:route.fulfill(json=[]))
        page.route('http://localhost/',lambda route:route.fulfill(path='dist/index.html'))
        page.goto('http://localhost/')
        page.locator('nav button').nth(1).click()
        page.wait_for_selector('article')
        page.evaluate('document.fonts.ready')
        page.screenshot(path=f'/workspace/muse-{w}.jpg',quality=90)
        for i in [2,0,1]:
            page.locator('nav button').nth(i).click()
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.locator('.like').first.click()
        page.locator('nav button').last.click()
        assert page.locator('article').count()==1
        page.locator('.photo').first.click()
        page.locator('dialog .primary').click()
        page.locator('input[type=checkbox]').check()
        page.locator('form .secondary').click()
        page.locator('.entry').first.click()
        assert page.locator('input[type=checkbox]').is_checked()
        page.locator('.close').click()
        page.locator('nav button').nth(1).click()
        page.locator('header .primary').click()
        page.locator('form input').first.fill('Мира')
        page.locator('form input[type=number]').fill('32')
        page.get_by_label('Цвет глаз').select_option('green')
        assert page.locator('dialog').evaluate('(d)=>d.scrollWidth<=d.clientWidth')
        if w==390: page.screenshot(path='/workspace/character.jpg',quality=92)
        requests=[]
        def intercept(route):
            requests.append(route.request.post_data_json)
            route.fulfill(status=502,json={'detail':'RunPod отказал в доступе (403)'})
        page.route('**/api/jobs',intercept)
        page.locator('form .primary').click()
        page.locator('[role=alert]').wait_for()
        assert len(requests)==1 and requests[0]['eyes']=='green' and requests[0]['age']==32
        assert requests[0]['private'] and requests[0]['portrait']
        page.close()
        print(w,'OK')
