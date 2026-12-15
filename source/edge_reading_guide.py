"""Phone-width browser acceptance against an isolated local Mitsuba server."""
import sys
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

url=sys.argv[1].rstrip("/")
assert urlsplit(url).hostname=="127.0.0.1"
with sync_playwright() as p:
    browser=p.chromium.launch(channel="msedge",headless=True)
    ctx=browser.new_context(viewport={"width":393,"height":852},is_mobile=True,has_touch=True)
    page=ctx.new_page()
    outside=[]
    def route(req):
        if req.request.url.startswith(url+"/"):
            req.continue_()
        else:
            outside.append(req.request.url)
            req.abort()
    ctx.route("**/*",route)
    errors=[]
    page.on("pageerror",lambda error: errors.append(str(error)))
    assert page.goto(url).ok
    expect(page.locator("#health")).to_contain_text("収録")
    def click_api(button,endpoint):
        with page.expect_response(lambda r:r.url==url+endpoint) as response:
            button.click()
        r=response.value
        assert r.ok
        page.wait_for_function("!document.querySelector('#send').disabled")
        return r.json(),r.request.post_data_json

    page.locator("#guided-start summary").click()
    draft="山林所得について教えて"
    page.locator("#question").fill(draft)
    medical=page.get_by_role("button",name="医療費控除を計算したい")
    medical.click()
    expect(page.locator("#guided-status")).to_be_visible()
    expect(page.locator("#question")).to_have_value(draft)
    assert page.locator("#chat article").count()==0
    page.locator("#question").fill("")
    result,sent=click_api(medical,"/api/ask")
    assert result["decision"]=="CLARIFY" and [f["id"] for f in result["qa_fields"]]==["year"],result
    assert sent["year"] is None and not sent["history"]
    expect(page.locator(".year-tabs input:checked")).to_have_count(0)
    reply=page.get_by_role("button",name="回答を確認する")
    next_button=page.get_by_role("button",name="次の質問へ")
    page.locator('label[for="followup-year-2025"]').click()
    result,_=click_api(reply,"/api/followup")
    assert {f["id"] for f in result["qa_fields"]}=={"total_income_yen","expenses","eligible_and_no_special_scheme"}
    form=page.locator(".clarification-form")
    posts=[]
    page.on("request",lambda r: posts.append(r.post_data_json) if r.method=="POST" and r.url.endswith("/api/followup") else None)
    def field(key):
        assert form.locator(".qa-item").count()==1
        return form.locator('[data-field="'+key+'"]')
    gate=field("eligible_and_no_special_scheme").locator("select")
    expect(gate).to_be_visible()
    gate.select_option("no")
    next_button.click()
    expect(form.get_by_role("status")).to_contain_text("金額は出さない")
    assert not posts
    gate.select_option("unknown")
    next_button.click()
    assert not posts
    gate.select_option("yes")
    next_button.click()
    income=field("total_income_yen").locator("input")
    income.fill("3900000")
    next_button.click()
    expenses=field("expenses")
    expect(expenses).to_be_visible()
    expenses.get_by_role("combobox",name="対応する補てん").select_option("none")
    expect(expenses.get_by_label("補てん額（円）")).to_be_hidden()
    page.get_by_role("button",name="前の質問へ").click()
    expect(income).to_have_value("3900000")
    income.fill("4000000")
    next_button.click()
    expenses.get_by_label("支払った対象医療費（円）").fill("250000")
    expenses.get_by_role("combobox",name="対応する補てん").select_option("yes")
    expenses.get_by_label("補てん額（円）").fill("30000")
    page.get_by_role("button",name="今はわからない").click()
    expect(form.get_by_role("status")).to_contain_text("保留")
    assert not posts
    result,sent=click_api(reply,"/api/followup")
    assert sent["steps"][-1]["total_income_yen"]==4000000 and len(posts)==1
    assert result["rule_values"]["deduction_yen"]==120000 and result["requested_year"]==2025
    last=page.locator("#chat article").last
    quote=last.locator("blockquote").first
    link=last.locator(".answer-sources a").first
    original=(quote.inner_text(),link.get_attribute("href"),last.locator(".conclusion").inner_text())
    assert original[0] and "1120.htm" in original[1]
    assert not last.locator(".reading-glossary").is_visible()
    page.locator("#reading-settings summary").click()
    page.locator("#reading-size").select_option("extra")
    page.locator("#reading-plain").check()
    expect(last.locator(".reading-glossary")).to_be_visible()
    assert original==(quote.inner_text(),link.get_attribute("href"),last.locator(".conclusion").inner_text())
    for width in [393,320]:
        page.set_viewport_size({"width":width,"height":852})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert page.evaluate("parseFloat(getComputedStyle(document.documentElement).fontSize)")==20
    assert page.evaluate("Object.entries(localStorage)")==[["mitsuba.reading.v1",'{"size":"extra","plain":true}']]
    assert page.reload().ok
    expect(page.locator("html")).to_have_attribute("data-reading-size","extra")
    expect(page.locator("html")).to_have_attribute("data-explain-terms","yes")
    expect(page.locator("#chat article")).to_have_count(0)
    page.locator("#guided-start summary").click()
    result,_=click_api(page.get_by_role("button",name="給与所得控除を計算したい"),"/api/ask")
    assert result["decision"]=="CLARIFY" and result["qa_fields"][0]["id"]=="year",result
    page.locator('label[for="followup-year-2025"]').click()
    result,_=click_api(reply,"/api/followup")
    assert [f["id"] for f in result["qa_fields"]]==["gross_salary_yen"]
    page.locator('.clarification-form input').fill("1500000")
    result,_=click_api(reply,"/api/followup")
    assert result["requested_year"]==2025 and result["rule_values"]["salary_deduction_yen"]==650000
    page.locator("#clear").click()
    page.locator("#guided-start summary").click()
    result,_=click_api(page.get_by_role("button",name="基礎控除の仕組みを知りたい"),"/api/ask")
    assert result["answer_kind"]=="overview" and any(s.get("code")=="1199" for s in result["sources"]),result
    page.locator("#clear").click()
    page.locator("#question").fill("令和6年分の医療費控除を教えて。所得が400万、医療費は20万だったよ")
    result,_=click_api(page.locator("#send"),"/api/ask")
    assert result["decision"]=="CLARIFY"
    expect(form.locator(".qa-item")).to_have_count(3)
    assert page.get_by_role("button",name="回答を送る").is_visible()
    page.locator("#clear").click()
    page.locator("#guided-start summary").click()
    _,sent=click_api(medical,"/api/ask")
    assert sent["year"] is None and sent["history"]==[]
    page.get_by_role("button",name="聞き取りを終了").click()
    expect(page.locator("#chat article")).to_have_count(0)
    assert not errors and not outside,(errors,outside)
    ctx.close()
    browser.close()
print("PASS: interview order, hold, back/edit, cancel, two calculations, standard chat, unchanged evidence, 320/393px, no outside requests")
