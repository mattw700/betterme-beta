# The live copy: join/index.html and index.html without the testing buttons (made here the same way as when publishing). Nothing of them may be left, and both pages must still work.
import asyncio, os, re
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); bad = 0
def check(ok, n, x=''):
    global bad; bad += not ok; print('PASS' if ok else 'FAIL', n, '' if ok else str(x)[:300])
APP, a = re.subn(r'<div class="testbox">.*?</button></div></div>', '', open(ROOT + '/join/index.html', encoding='utf-8').read(), flags=re.S)
HOME, h = re.subn(r'<!-- testing -->.*?<!-- /testing -->\n?', '', open(ROOT + '/index.html', encoding='utf-8').read(), flags=re.S)
check(a == 1 and h == 1 and 'TESTING ONLY' not in APP + HOME and 'as=coach' not in HOME and 'data-act="as"' not in APP, 'testing buttons cut from both pages', (a, h))
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, hh in [(390, 844), (844, 390), (1280, 800)]:
            pg = await b.new_page(viewport={'width': w, 'height': hh}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.route('**/*.supabase.co/**', lambda r: r.fulfill(status=200, content_type='application/json', body='[]')); await pg.route('**/version.json*', lambda r: r.abort())
            await pg.route(lambda u: u.split('?')[0].split('#')[0].endswith('8774/'), lambda r: r.fulfill(status=200, content_type='text/html', body=HOME)); await pg.route('**/join/**', lambda r: r.fulfill(status=200, content_type='text/html', body=APP) if r.request.resource_type == 'document' else r.continue_())
            await pg.goto('http://localhost:8774/join/'); await pg.wait_for_timeout(700)
            check(pg.url == 'http://localhost:8774/' and await pg.is_visible('#jn-f'), f'{w}: /join/ opens the homepage with the Join pop-up', pg.url)
            await pg.click('#jn-si'); await pg.wait_for_timeout(150); check(await pg.is_visible('#si-f1') and await pg.locator('#testbox').count() == 0, f'{w}: Sign in pop-up has no testing buttons')
            await pg.goto('http://localhost:8774/join/index.html'); await pg.wait_for_timeout(500)
            check(await pg.locator('[data-act=as]').count() == 0 and await pg.locator('.outv a').count() == 1, f'{w}: the app signed out has no testing buttons')
            check(not errs, f'{w}: no errors', errs); await pg.close()
        await b.close()
    print('RESULT', 'FAIL' if bad else 'PASS'); raise SystemExit(1 if bad else 0)
asyncio.run(main())
