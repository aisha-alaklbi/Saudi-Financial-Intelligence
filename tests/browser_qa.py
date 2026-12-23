import asyncio,json,os,time
from pathlib import Path
from playwright.async_api import async_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
AR=json.loads((ROOT/"locales/ar.json").read_text())
PAGES=["Overview","Document Center","Sentiment Analysis","Financial Indicators","AI Research Assistant","About"]
BASE=os.getenv("QA_URL","http://localhost:8501")
SHOTS=ROOT/"docs/screenshots/final-qa"
SIZE=[("desktop",1440,1000),("tablet",820,1180),("mobile",390,844)]

def label(lang,text):
    return AR.get(text,text) if lang=="ar" else text

async def ready(page,lang):
    await expect(page.locator("html")).to_have_attribute("dir","rtl" if lang=="ar" else "ltr",timeout=30000)
    await page.locator('[data-test-script-state="notRunning"]').first.wait_for(state="attached",timeout=30000)

async def nav(page,lang,name):
    if await page.get_by_test_id("stExpandSidebarButton").is_visible():
        await page.get_by_test_id("stExpandSidebarButton").click()
    await page.get_by_test_id("stSidebar").get_by_text(label(lang,name),exact=True).click()
    if name=="Overview":
        await page.get_by_role("heading",name=label(lang,"Saudi Financial Intelligence"),exact=True).wait_for(timeout=30000)
    else:
        await page.get_by_role("heading",name=label(lang,name),exact=True).wait_for(timeout=30000)
    await ready(page,lang)
    toggle = page.get_by_test_id("stSidebarCollapseButton")
    if page.viewport_size["width"] <= 900 and await toggle.is_visible():
        await toggle.click()
        await page.get_by_test_id("stExpandSidebarButton").wait_for()

async def ask(page,question,answer):
    textbox=page.get_by_test_id("stChatInput").locator("textarea")
    await textbox.fill(question)
    await textbox.press("Enter")
    last=page.get_by_test_id("stChatMessage").last
    await expect(last).to_contain_text(answer,timeout=60000)

async def workflow(engine,lang,device):
    size,w,h=device
    page=await engine.new_page(viewport={"width":w,"height":h},locale="ar-SA" if lang=="ar" else "en-US")
    page.on("pageerror",lambda e: print(f"browser JS {lang}/{size}: {e}",flush=True))
    t=lambda name:label(lang,name)
    measurements={}
    start=time.perf_counter()
    await page.goto(BASE)
    await page.get_by_role("button",name=t("Analyze Demo Data"),exact=True).wait_for(timeout=35000)
    await ready(page,lang)
    measurements["first_ready_seconds"]=round(time.perf_counter()-start,2)
    start=time.perf_counter()
    await page.get_by_role("button",name=t("Analyze Demo Data"),exact=True).click()
    await page.get_by_text("12,480",exact=True).wait_for()
    measurements["demo_action_seconds"]=round(time.perf_counter()-start,2)
    await nav(page,lang,"Document Center")
    await expect(page.locator('input[type="file"]')).to_have_count(0,timeout=30000)
    await page.get_by_role("button",name=t("Analyze Demo Data"),exact=True).click()
    await page.get_by_text("12,480",exact=True).wait_for()
    await nav(page,lang,"Financial Indicators")
    await page.get_by_text(t("Dashboard filters"),exact=True).click()
    period_group=page.get_by_test_id("stRadio").filter(has_text=t("Reporting period"))
    await period_group.get_by_text("2024-FY",exact=True).click()
    await ready(page,lang)
    await page.get_by_text("11,240",exact=True).wait_for()
    await page.get_by_role("tab",name=t("Company comparison")).click()
    await page.get_by_text(t("Compare company"),exact=True).wait_for()
    await page.get_by_role("tab",name=t("Data and evidence")).click()
    await page.get_by_text(t("Inspect and review evidence"),exact=True).click()
    await page.get_by_text(t("Source record"),exact=True).wait_for()
    start=time.perf_counter()
    async with page.expect_download() as download:
        await page.get_by_role("button",name=t("Export financial CSV")).click()
    data=(await (await download.value).path()).read_bytes()
    assert data.startswith(b"\xef\xbb\xbf") and "2024-FY" in data.decode("utf-8-sig"),repr(data[:340])
    measurements["export_seconds"]=round(time.perf_counter()-start,2)
    print("dashboard CSV passed",lang,measurements,flush=True)
    await nav(page,lang,"AI Research Assistant")
    await ask(page,"كم بلغ صافي الربح للمصرف الافتراضي أ في ٢٠٢٥؟" if lang=="ar"
              else "What was net profit for Illustrative Bank A in 2025?","4910000000")
    await expect(page.get_by_text(f"[1] {t('Illustrative Bank A')} · {t('Page')} 1",exact=True)).to_be_visible()
    await ask(page,"What was net profit for Apple in 2025?",
              t("No unique matching financial record. Specify one company, indicator and reporting period."))
    await ask(page,"What was net profit for Illustrative Bank A in 2028?",
              t("No unique matching financial record. Specify one company, indicator and reporting period."))
    await ask(page,"ما مخاطر أسعار السلع؟" if lang=="ar" else "What commodity risks were mentioned?",
              "commodity price volatility")
    await ask(page,"ماذا يذكر التقرير عن الإيرادات؟" if lang=="ar" else "What does the report say about revenue?",
              "Revenue increased")
    await nav(page,lang,"Document Center")
    await page.get_by_text(t("Uploaded disclosures"),exact=True).click()
    await page.locator('input[type="file"]').wait_for(state="attached")
    start=time.perf_counter()
    await page.locator('input[type="file"]').set_input_files([
        str(ROOT/"docs/analytics/fixture-en.pdf"),str(ROOT/"docs/analytics/fixture-ar.pdf")])
    await page.get_by_text("fixture-ar.pdf",exact=True).wait_for()
    await page.get_by_role("button",name=t("Process PDFs")).click()
    await page.get_by_role("heading",name="fixture-ar.pdf",exact=True).wait_for(timeout=35000)
    measurements["two_pdf_upload_seconds"]=round(time.perf_counter()-start,2)
    print("upload passed",lang,measurements,flush=True)
    await page.locator('input[type="file"]').set_input_files(str(ROOT/"docs/analytics/fixture-ar.pdf"))
    await page.get_by_role("button",name=t("Process PDFs")).click()
    await page.get_by_text(t("Duplicate PDF already in this workspace."),exact=False).first.wait_for()
    await page.get_by_text(t("Synthetic demo"),exact=True).click()
    await ready(page,lang)
    await expect(page.locator('input[type="file"]')).to_have_count(0,timeout=30000)
    await expect(page.get_by_role("heading",name="fixture-ar.pdf",exact=True)).to_have_count(0,timeout=30000)
    await page.get_by_text(t("Uploaded disclosures"),exact=True).click()
    await page.get_by_role("heading",name="fixture-ar.pdf",exact=True).wait_for()
    other="en" if lang=="ar" else "ar"
    await page.get_by_text("English" if other=="en" else "العربية",exact=True).click()
    await ready(page,other)
    await page.get_by_role("heading",name="fixture-ar.pdf",exact=True).wait_for()
    await nav(page,other,"Financial Indicators")
    await page.get_by_text("12,400",exact=True).wait_for()
    assert not await page.get_by_text("12,480",exact=True).count()
    await nav(page,other,"AI Research Assistant")
    await ask(page,"What was net profit for fixture-ar in 2025?","-4900000000")
    await page.close()
    return {"lang":lang,"viewport":size,**measurements}

async def capture(engine,lang,device):
    size,w,h=device
    page=await engine.new_page(viewport={"width":w,"height":h},locale="ar-SA" if lang=="ar" else "en-US")
    await page.goto(BASE)
    for name in PAGES:
        if name!="Overview":
            await nav(page,lang,name)
        else:
            await ready(page,lang)
        collapse=page.get_by_test_id("stSidebarCollapseButton")
        if size!="desktop" and await collapse.is_visible():
            await collapse.click()
        await expect(page.get_by_text("العربية",exact=True)).to_be_visible(timeout=30000)
        if name in ("Overview","Financial Indicators"):
            await page.get_by_text("12,480",exact=True).wait_for()
        if name=="Document Center":
            await expect(page.locator('input[type="file"]')).to_have_count(0,timeout=30000)
        if name=="AI Research Assistant" and size=="desktop":
            await ask(page,"What was net profit for Illustrative Bank A in 2025?","4910000000")
        await page.evaluate("document.fonts.ready")
        await page.evaluate("document.querySelector('[data-testid=stMain]').scrollTop=0")
        await page.wait_for_timeout(350)
        if name in ("Overview","Financial Indicators"):
            await page.add_style_tag(content='[data-testid="stMain"],[data-testid="stApp"],[data-testid="stAppViewContainer"] {height:auto!important;overflow:visible!important}')
            await page.locator('[data-testid="stPlotlyChart"]').first.scroll_into_view_if_needed()
            await page.locator('[data-testid="stPlotlyChart"] svg.main-svg').first.wait_for(timeout=25000)
            await page.evaluate("window.scrollTo(0,0); document.querySelector('[data-testid=stMain]').scrollTop=0")
        await page.screenshot(path=SHOTS/f"{lang}-{size}-{name.lower().replace(' ','-')}.png",full_page=True,animations="disabled")
        print("capture",lang,size,name,flush=True)
    await page.close()

async def main():
    SHOTS.mkdir(exist_ok=True,parents=True)
    async with async_playwright() as p:
        if os.getenv("QA_WEBKIT"):
            engine=await p.webkit.launch()
        else:
            engine=await p.chromium.launch(executable_path="/usr/bin/chromium",args=["--no-sandbox","--disable-dev-shm-usage","--no-proxy-server"])
        results=[]
        if os.getenv("QA_CAPTURE"):
            await capture(engine,os.environ["QA_LANG"],next(s for s in SIZE if s[0]==os.environ["QA_SIZE"]))
        else:
            for lang,device in [("en", SIZE[0]),("ar", SIZE[1])]:
                if os.getenv("QA_LANG") and os.environ["QA_LANG"] != lang:
                    continue
                try:
                    results.append(await workflow(engine,lang,device))
                except BaseException as error:
                    results.append(error)
        for result in results:
            if isinstance(result,BaseException):
                import traceback
                traceback.print_exception(result)
            elif result:
                print(json.dumps(result),flush=True)
        assert not any(isinstance(r,BaseException) for r in results)
if __name__ == "__main__":
    asyncio.run(main())
