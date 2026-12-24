import asyncio, subprocess, time, os
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SH = os.environ.get('SHOTS')
srv = subprocess.Popen(['python3', '-m', 'http.server', '8792'], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
res = []
def check(n, c, e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('' if c else ' -> ' + str(e)[:300]))
SRC = open(ROOT + '/join/index.html').read().replace('<script>\n{\n', '<script>\n').replace('\n}\n</script>', '\n</script>')
SIZES = [(320,640),(360,740),(375,812),(390,844),(430,932),(568,320),(844,390),(820,1180),(1024,768),(1280,800),(1440,900),(1920,1080)]
async def run(b, w, h):
    t = f'{w}x{h}: '
    pg = await (await b.new_context(viewport={'width': w, 'height': h}, is_mobile=w < 700, has_touch=w < 700, device_scale_factor=1)).new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.route('**/version.json*', lambda r: r.abort())
    await pg.route('**/index.html*', lambda r: r.fulfill(status=200, content_type='text/html', body=SRC))
    await pg.route('**/*.supabase.co/**', lambda r: r.fulfill(status=200, content_type='application/json', body='[]'))
    await pg.goto('http://localhost:8792/join/index.html'); await pg.evaluate('localStorage.clear()'); await pg.reload(); await pg.wait_for_timeout(500)
    await pg.evaluate("document.getElementById('boot')&&document.getElementById('boot').remove()")
    await pg.add_style_tag(content='*{animation:none!important;transition:none!important}')
    await pg.evaluate("S.guideSeen={coach:true,admin:true}; S.me='coach'; ui.tab='shop'; render(); priceSheet('mo')" if False else "S.guideSeen={coach:true,admin:true}; S.me='coach'; render(); priceSheet(PLANS[0].id)")
    await pg.wait_for_timeout(400)
    inp = pg.locator('#ep-price'); await inp.hover(); await inp.focus()
    st = await inp.evaluate("e=>{const s=getComputedStyle(e,'::-webkit-inner-spin-button');return [getComputedStyle(e).appearance, s.display, s.webkitAppearance]}")
    check(t + 'price field has no spinner', st[0] in ('textfield','none') and st[0] != 'auto', st)
    # all number inputs in app
    n = await pg.evaluate("[...document.querySelectorAll('input[type=number]')].every(e=>getComputedStyle(e).appearance!=='auto')")
    check(t + 'every number input textfield', n)
    check(t + 'no sideways scroll', await pg.evaluate("document.documentElement.scrollWidth<=innerWidth"))
    await inp.fill('45.5'); await pg.mouse.wheel(0, 100); await pg.wait_for_timeout(100)
    check(t + 'wheel does not change value', await inp.input_value() == '45.5', await inp.input_value())
    check(t + 'no page errors', not errs, errs)
    if SH: os.makedirs(SH, exist_ok=True); await pg.screenshot(path=f'{SH}/price_{w}x{h}.png')
    await pg.close()
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, h in SIZES: await run(b, w, h)
        await b.close()
asyncio.run(main()); srv.kill()
print(f'{sum(res)}/{len(res)} passed'); raise SystemExit(0 if all(res) else 1)
