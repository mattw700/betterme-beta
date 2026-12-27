import asyncio, subprocess, time, os
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SH = os.environ.get('SHOTS')
srv = subprocess.Popen(['python3', '-m', 'http.server', '8796'], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
res = []
def check(n, c, e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('' if c else ' -> ' + str(e)[:200]))
SRC = open(ROOT + '/join/index.html').read().replace('<script>\n{\n', '<script>\n').replace('\n}\n</script>', '\n</script>')
async def mk(b, w, h):
    pg = await (await b.new_context(viewport={'width': w, 'height': h}, is_mobile=w < 700, has_touch=w < 700)).new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    await pg.route('**/version.json*', lambda r: r.abort())
    await pg.route('**/index.html*', lambda r: r.fulfill(status=200, content_type='text/html', body=SRC))
    await pg.route('**/*.supabase.co/**', lambda r: r.fulfill(status=200, content_type='application/json', body='[]'))
    await pg.goto('http://localhost:8796/join/index.html'); await pg.evaluate('localStorage.clear()'); await pg.reload(); await pg.wait_for_timeout(500)
    await pg.evaluate("document.getElementById('boot')&&document.getElementById('boot').remove()")
    return pg
SETUP = "S.guideSeen={coach:true,admin:true,u1:true}; S.me='u1'; S.users.find(x=>x.id==='u1').live=true; sb.authed=()=>Promise.resolve({url:location.href.split('#')[0]+'#stripe'}); render(); ui.tab='shop'; render(); "
async def run(b, w, h):
    t = f'{w}x{h}: '
    for how in ('visible', 'timer'):
        pg = await mk(b, w, h)
        await pg.evaluate(SETUP + "checkoutSheet('founder')"); await pg.wait_for_timeout(300)
        btn = pg.locator('[data-act=pay]')
        if await btn.count() == 0: check(t + 'checkout sheet opens', False); continue
        await btn.click(); await pg.wait_for_timeout(400)
        check(t + how + ': shows Opening checkout', 'Opening' in await btn.inner_text())
        if SH and how == 'visible': await pg.screenshot(path=f'{SH}/stuck_{w}x{h}.png')
        if how == 'visible':
            await pg.evaluate("Object.defineProperty(document,'visibilityState',{value:'visible',configurable:true});document.dispatchEvent(new Event('visibilitychange'))")
        else: await pg.wait_for_timeout(6300)
        await pg.wait_for_timeout(100)
        check(t + how + ': button usable again', await btn.is_enabled() and 'secure checkout' in await btn.inner_text(), await btn.inner_text())
        if SH and how == 'visible': await pg.screenshot(path=f'{SH}/recovered_{w}x{h}.png')
        check(t + how + ': no page errors', not pg.errs, pg.errs)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/opt/pw-browsers/chromium', args=['--no-sandbox'])
        for w, h in [(320, 640), (375, 812), (430, 932), (820, 1180), (1280, 800), (1920, 1080), (844, 390)]: await run(b, w, h)
        await b.close()
asyncio.run(main()); srv.terminate(); print(sum(res), '/', len(res)); raise SystemExit(0 if all(res) else 1)
