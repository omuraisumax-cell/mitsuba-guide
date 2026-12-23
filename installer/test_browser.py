"""Run against an operator-started local test installation (Playwright + Edge)."""
import re,sys
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
u=sys.argv[1].rstrip("/")
assert urlsplit(u).hostname=="127.0.0.1"
with sync_playwright() as p:
    browser=p.chromium.launch(channel="msedge",headless=True)
    errors=[]; outside=[]
    for width in (1280,393):
        ctx=browser.new_context(viewport={"width":width,"height":852}); page=ctx.new_page()
        page.on("pageerror",lambda e:errors.append(str(e)))
        def route(req):
            if req.request.url.startswith(u+"/"): req.continue_()
            else: outside.append(req.request.url); req.abort()
        ctx.route("**/*",route)
        assert page.goto(u).ok
        page.locator("#question").fill("\u533b\u7642\u8cbb\u63a7\u9664\u3063\u3066\u306a\u306b\uff1f")
        with page.expect_response(lambda r:r.url==u+"/api/ask") as res: page.locator("#send").click()
        answer=res.value.json()
        assert answer["decision"]=="ANSWER" and any(s["code"]=="1120" for s in answer["sources"])
        expect(page.locator("#chat article").last.locator(".answer-sources a").first).to_have_attribute("href",re.compile("1120.htm"))
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.locator("#clear").click()
        page.locator("#guided-start summary").click()
        with page.expect_response(lambda r:r.url==u+"/api/ask") as res: page.locator("[data-starter='medical']").click()
        assert res.value.json()["decision"]=="CLARIFY"
        year=page.locator(".clarification-form .interview-picks button").filter(has_text="2025")
        with page.expect_response(lambda r:r.url==u+"/api/followup") as res: year.click()
        nextq=res.value.json()
        assert nextq["decision"]=="CLARIFY" and nextq["requested_year"]==2025
        expect(page.locator(".clarification-form .interview-picks button").first).to_be_visible()
        print("PASS width",width,"No.1120 and current year-selection control")
        ctx.close()
    assert not errors and not outside,(errors,outside)
    browser.close()
