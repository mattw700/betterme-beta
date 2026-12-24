import asyncio, subprocess, time, os
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SH = os.environ.get('SHOTS')
srv = subprocess.Popen(['python3', '-m', 'http.server', '8793'], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
res = []
def check(n, c, e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('' if c else ' -> ' + str(e)[:300]))
SRC = open(ROOT + '/join/index.html').read().replace('<script>\n{\n', '<script>\n').replace('\n}\n</script>', '\n</script>')
SIZES = [(320,640),(360,740),(375,812),(390,844),(430,932),(568,320),(844,390),(820,1180),(1024,768),(1280,800),(1440,900),(1920,1080)]
async def setup(pg):
    await pg.route('**/version.json*', lambda r: r.abort())
    await pg.route('**/index.html*', lambda r: r.fulfill(status=200, content_type='text/html', body=SRC))
    await pg.route('**/*.supabase.co/**', lambda r: r.fulfill(status=200, content_type='application/json', body='[]'))
async def ready(pg):
    await pg.wait_for_timeout(500)
    await pg.evaluate("document.getElementById('boot')&&document.getElementById('boot').remove()")
    await pg.add_style_tag(content='*{animation:none!important;transition:none!important}')
async def run(b, w, h):
    t = f'{w}x{h}: '
    pg = await (await b.new_context(viewport={'width': w, 'height': h}, is_mobile=w < 700, has_touch=w < 700)).new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e))); await setup(pg)
    await pg.goto('http://localhost:8793/join/index.html'); await pg.evaluate('localStorage.clear()'); await pg.reload(); await ready(pg)
    await pg.evaluate("S.guideSeen={coach:true,admin:true}; S.me='coach'; DB.save(); render()")
    check(t + 'starts on Today', await pg.evaluate("ui.tab") == 'today')
    await pg.evaluate("document.querySelector('[data-act=tab][data-t=schedule]').click()")
    day = await pg.evaluate("addDays(today(),3)")
    await pg.evaluate(f"ui.day='{day}'; render()")
    await pg.reload(); await ready(pg)
    check(t + 'tab kept after reload', await pg.evaluate("ui.tab") == 'schedule', await pg.evaluate("ui.tab"))
    check(t + 'day kept after reload', await pg.evaluate("ui.day") == day)
    if SH: await pg.screenshot(path=f'{SH}/persist_{w}x{h}.png')
    await pg.evaluate("document.querySelector('[data-act=signout]')&&0")
    check(t + 'no page errors', not errs, errs)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, h in SIZES: await run(b, w, h)
        await b.close()
    srv.kill(); print(f'{sum(res)}/{len(res)} passed'); raise SystemExit(0 if all(res) else 1)
asyncio.run(main())
