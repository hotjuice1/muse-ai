import os

from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(
        executable_path=os.getenv("CHROMIUM_PATH", "/usr/bin/chromium") or None, args=["--no-sandbox"]
    )
    for w, h in [(1440, 960), (768, 1024), (390, 844), (320, 640)]:
        page = browser.new_page(viewport={"width": w, "height": h})
        page.set_default_timeout(4500)
        errors = []
        page.on("pageerror", lambda error, errors=errors: errors.append(str(error)))
        page.route(
            "http://localhost/", lambda route: route.fulfill(path="preview/index.html")
        )
        page.goto("http://localhost/")
        page.wait_for_selector("article")
        page.evaluate("document.fonts.ready")
        for i in [2, 0, 1]:
            page.locator("nav button").nth(i).click()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.locator(".like").first.click()
        page.locator("nav button").last.click()
        assert page.locator("article").count() == 1
        page.locator(".photo").first.click()
        page.locator("dialog .primary").click()
        assert page.get_by_label("Референс лица").is_checked()
        page.get_by_label("Цвет верха").select_option("Emerald")
        assert page.locator("dialog").evaluate("(d)=>d.scrollWidth<=d.clientWidth")
        if os.getenv("CAPTURE"):
            page.screenshot(path=f"{os.environ['CAPTURE']}/studio-{w}.jpg", quality=92)
        page.get_by_role("button", name="Платье").click()
        page.locator("select[name=dresses]").select_option("Boho dress")
        page.get_by_label("Приватный снимок").check()
        page.locator("form .secondary").click()
        page.locator(".entry").first.click()
        assert page.get_by_label("Приватный снимок").is_checked()
        assert page.locator("select[name=dresses]").input_value() == "Boho dress"
        page.locator(".close").click()
        page.locator("nav button").nth(1).click()
        page.locator("header .primary").click()
        page.locator("form input").first.fill("Мира")
        page.locator("form input[type=number]").fill("32")
        page.get_by_label("Цвет глаз").select_option(label="Зелёные")
        assert page.locator("dialog").evaluate("(d)=>d.scrollWidth<=d.clientWidth")
        if os.getenv("CAPTURE") and w == 390:
            page.screenshot(path=f"{os.environ['CAPTURE']}/character.jpg", quality=92)
        page.locator("form .primary").click()
        page.locator("[role=alert]").wait_for()
        assert not errors, errors
        page.close()
        print(w, "OK")
