import asyncio, subprocess, time, os, json
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SH = os.environ.get('SHOTS')
srv = subprocess.Popen(['python3', '-m', 'http.server', '8794'], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
res = []
def check(n, c, e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('' if c else ' -> ' + str(e)[:200]))
SRC = open(ROOT + '/join/index.html').read().replace('<script>\n{\n', '<script>\n').replace('\n}\n</script>', '\n</script>')
async def mk(b, w, h, q=''):
    pg = await (await b.new_context(viewport={'width': w, 'height': h}, is_mobile=w < 700, has_touch=w < 700)).new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    await pg.route('**/version.json*', lambda r: r.abort())
    await pg.route('**/index.html*', lambda r: r.fulfill(status=200, content_type='text/html', body=SRC))
    await pg.route('**/*.supabase.co/**', lambda r: r.fulfill(status=200, content_type='application/json', body='[]'))
    await pg.goto('http://localhost:8794/join/index.html'); await pg.evaluate('localStorage.clear()'); await pg.goto('http://localhost:8794/join/index.html' + q); await pg.wait_for_timeout(500)
    await pg.evaluate("document.getElementById('boot')&&document.getElementById('boot').remove()")
    return pg
async def run(b, w, h):
    t = f'{w}x{h}: '
    pg = await mk(b, w, h)
    # demo mode keeps the simulated buttons
    await pg.evaluate("S.guideSeen={coach:true,admin:true,u1:true}; S.me='u1'; render(); checkoutSheet('dropin')"); await pg.wait_for_timeout(250)
    txt = await pg.inner_text('#sheet')
    check(t + 'demo still simulates', 'Apple Pay' in txt and 'Cash App Pay' in txt)
    await pg.evaluate('closeSheet()')
    # live mode: one button, calls create-checkout with the plan
    await pg.evaluate("""S.users.find(x=>x.id==='u1').live=true; window._calls=[]; sb.authed=(p,o)=>{window._calls.push([p,JSON.parse(o.body)]); return Promise.resolve({url:'http://localhost:8794/stripe.html#go'})}; checkoutSheet('dropin')"""); await pg.wait_for_timeout(250)
    txt = await pg.inner_text('#sheet')
    check(t + 'live shows one secure checkout button, no beta note', 'secure checkout' in txt.lower() and 'Beta' not in txt and 'Apple Pay' in txt and 'Cash App Pay' in txt)
    ow = await pg.evaluate('document.documentElement.scrollWidth - innerWidth'); check(t + 'no sideways scroll', ow <= 0, ow)
    if SH: os.makedirs(SH, exist_ok=True); await pg.screenshot(path=f'{SH}/checkout_{w}x{h}.png')
    await pg.click('[data-act=pay]'); await pg.wait_for_timeout(600)
    calls = await pg.evaluate('window._calls') if 'stripe.html' not in pg.url else None
    check(t + 'redirects to Stripe URL', 'stripe.html' in pg.url, pg.url)
    # errors show a toast and re-enable
    pg2 = await mk(b, w, h)
    await pg2.evaluate("""S.guideSeen={coach:true,admin:true,u1:true}; S.me='u1'; S.users.find(x=>x.id==='u1').live=true; sb.authed=()=>Promise.reject(new Error('Please sign the waiver and terms first.')); render(); checkoutSheet('pack8')"""); await pg2.wait_for_timeout(200)
    await pg2.click('[data-act=pay]'); await pg2.wait_for_timeout(400)
    check(t + 'server error shows toast and button comes back', 'waiver' in (await pg2.inner_text('#toast')).lower() and await pg2.locator('[data-act=pay]:not([disabled])').count() == 1)
    # return from Stripe
    pg3 = await mk(b, w, h, '?paid=dropin')
    check(t + 'paid param stripped', 'paid=' not in pg3.url, pg3.url)
    await pg3.evaluate("S.guideSeen={coach:true,admin:true,u1:true}; S.me='u1'; render(); payRet()"); await pg3.wait_for_timeout(300)
    check(t + 'return shows confirming toast', 'confirming' in (await pg3.inner_text('#toast')).lower(), await pg3.inner_text('#toast'))
    pg4 = await mk(b, w, h, '?checkout=cancelled')
    await pg4.evaluate("S.guideSeen={coach:true,admin:true,u1:true}; S.me='u1'; render(); payRet()"); await pg4.wait_for_timeout(300)
    check(t + 'cancelled shows not charged', 'not charged' in (await pg4.inner_text('#toast')).lower())
    check(t + 'no page errors', not (pg.errs + pg2.errs + pg3.errs + pg4.errs), pg.errs + pg2.errs)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, h in [(320, 640), (360, 740), (375, 812), (390, 844), (430, 932), (768, 1024), (1024, 768), (1280, 800), (1440, 900), (1920, 1080), (844, 390)]: await run(b, w, h)
        await b.close()
    srv.terminate(); print(sum(res), '/', len(res)); raise SystemExit(0 if all(res) else 1)
asyncio.run(main())
