import asyncio, subprocess, time, os, re
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SH = os.environ.get('SHOTS')
srv = subprocess.Popen(['python3', '-m', 'http.server', '8796'], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
res = []
def check(n, c, e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('' if c else ' -> ' + str(e)[:200]))
RAW = open(ROOT + '/join/index.html').read()
SRC = RAW.replace('<script>\n{\n', '<script>\n').replace('\n}\n</script>', '\n</script>')
check('members load their own purchases (client query filtered by user)', "self.role === 'client' ? q('/purchases?select=*&user_id=eq.' + self.uid" in RAW)
check('webmaster never asks for purchases', re.search(r"\(self\.role === 'coach' \|\| self\.super\) \? q\('/purchases[^;]*: self\.role === 'client' \? q\([^;]*\) : null", RAW) is not None)
async def run(b, w, h):
    t = f'{w}x{h}: '
    pg = await (await b.new_context(viewport={'width': w, 'height': h}, is_mobile=w < 700, has_touch=w < 700)).new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.route('**/version.json*', lambda r: r.abort())
    await pg.route('**/index.html*', lambda r: r.fulfill(status=200, content_type='text/html', body=SRC))
    await pg.route('**/*.supabase.co/**', lambda r: r.fulfill(status=200, content_type='application/json', body='[]'))
    await pg.goto('http://localhost:8796/join/index.html'); await pg.evaluate('localStorage.clear()'); await pg.reload(); await pg.wait_for_timeout(500)
    await pg.evaluate("document.getElementById('boot')&&document.getElementById('boot').remove()")
    await pg.evaluate("S.guideSeen={coach:true,admin:true,u1:true}; S.me='u1'; S.sales=[{u:'u1',plan:'dropin',amount:1,method:'Card',at:Date.now()-1e6,ref:1},{u:'u1',plan:'pack8',amount:70,method:'Card',at:Date.now()-2e6,ref:0},{u:'u1',plan:'pack12',amount:95,method:'Card',at:Date.now()-3e6,ref:20}]; ui.tab='profile'; render()")
    await pg.wait_for_timeout(300)
    txt = await pg.inner_text('body')
    check(t + 'refunded purchase says Refunded', 'Refunded' in txt, txt[-400:])
    check(t + 'partial refund shows amount', 'Refunded $20' in txt.replace('\n', ' '), txt[-400:])
    check(t + 'total paid nets refunds ($1-$1 + $70 + $95-$20 = $145)', '$145.00' in txt, txt[-500:])
    ow = await pg.evaluate('document.documentElement.scrollWidth - innerWidth'); check(t + 'no sideways scroll', ow <= 0, ow)
    if SH: os.makedirs(SH, exist_ok=True); await pg.locator('.bill').first.scroll_into_view_if_needed(); await pg.screenshot(path=f'{SH}/bill_{w}x{h}.png')
    check(t + 'no page errors', not errs, errs)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, h in [(320, 640), (375, 812), (430, 932), (768, 1024), (1280, 800), (1920, 1080), (844, 390)]: await run(b, w, h)
        await b.close()
    srv.terminate(); print(sum(res), '/', len(res)); raise SystemExit(0 if all(res) else 1)
asyncio.run(main())
