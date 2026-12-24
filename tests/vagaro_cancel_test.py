import asyncio, subprocess, time, os
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SH = os.environ.get('SHOTS')
srv = subprocess.Popen(['python3', '-m', 'http.server', '8792'], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
res = []
def check(n, c, e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('' if c else ' -> ' + str(e)[:300]))
SRC = open(ROOT + '/join/index.html').read().replace('<script>\n{\n', '<script>\n').replace('\n}\n</script>', '\n</script>')
async def run(b, w, h):
    t = f'{w}x{h}: '
    pg = await (await b.new_context(viewport={'width': w, 'height': h}, is_mobile=w < 700, has_touch=w < 700, device_scale_factor=1)).new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.route('**/version.json*', lambda r: r.abort())
    await pg.route('**/index.html', lambda r: r.fulfill(status=200, content_type='text/html', body=SRC))
    await pg.route('**/*.supabase.co/**', lambda r: r.fulfill(status=200, content_type='application/json', body='[]'))
    await pg.goto('http://localhost:8792/join/index.html'); await pg.evaluate('localStorage.clear()'); await pg.reload(); await pg.wait_for_timeout(500)
    await pg.evaluate("document.getElementById('boot')&&document.getElementById('boot').remove()")
    # imported Vagaro member buys recurring Founder, a non-Vagaro member buys it too, a Vagaro member buys a drop-in, coach gives a plan
    await pg.evaluate("""S.guideSeen={coach:true,admin:true,u1:true}; S.notices=S.notices.filter(n=>n.kind!=='vagaro');
      S.users.find(x=>x.id==='u1').imported='vagaro'; S.users.find(x=>x.id==='u1').name='Jordan Vega';
      grant('u1','dropin','Card',2000); window._a=S.notices.filter(n=>n.kind==='vagaro').length;
      grant('u1','founder','Coach',0); window._b=S.notices.filter(n=>n.kind==='vagaro').length;
      grant('u1','founder','Card',9900); window._c=S.notices.filter(n=>n.kind==='vagaro').length;
      grant('u1','founder','Card',9900); window._d=S.notices.filter(n=>n.kind==='vagaro').length;
      window._txt=(S.notices.find(n=>n.kind==='vagaro')||{}).text||''""")
    a, bb, c, d, txt = [await pg.evaluate(x) for x in ('_a', '_b', '_c', '_d', '_txt')]
    check(t + 'drop-in does not alert', a == 0, a); check(t + 'Kwan giving a plan does not alert', bb == 0, bb)
    check(t + 'paid Founder alerts once', c == 1 and d == 1, (c, d)); check(t + 'alert names member, says cancel Vagaro, no money', 'Jordan Vega' in txt and 'Cancel their Vagaro billing' in txt and '$' not in txt, txt)
    await pg.evaluate("S.me='coach'; ui.tab='today'; render()"); await pg.wait_for_timeout(300)
    body = await pg.inner_text('body')
    check(t + 'Today shows the alert', 'cancel vagaro' in body.lower() and 'Jordan Vega' in body, body[:200])
    ow = await pg.evaluate('document.documentElement.scrollWidth - innerWidth'); check(t + 'no sideways scroll on Today', ow <= 0, ow)
    if SH: os.makedirs(SH, exist_ok=True); await pg.screenshot(path=f'{SH}/today_{w}x{h}.png')
    await pg.evaluate("ui.tab='alerts'; render()"); await pg.wait_for_timeout(300)
    check(t + 'Alerts lists it under All and Other', 'cancel vagaro' in (await pg.inner_text('body')).lower())
    await pg.evaluate("ui.afilter='other'; render()"); check(t + 'Other filter', 'cancel vagaro' in (await pg.inner_text('body')).lower())
    ow = await pg.evaluate('document.documentElement.scrollWidth - innerWidth'); check(t + 'no sideways scroll on Alerts', ow <= 0, ow)
    if SH: await pg.screenshot(path=f'{SH}/alerts_{w}x{h}.png')
    await pg.evaluate("S.me='admin'; ui.tab='schedule'; render()")
    check(t + 'webmaster never sees the alert', 'cancel vagaro' not in (await pg.inner_text('body')).lower())
    check(t + 'no page errors', not errs, errs)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, h in [(320, 640), (360, 740), (375, 812), (390, 844), (430, 932), (768, 1024), (1024, 768), (1280, 800), (1440, 900), (1920, 1080), (844, 390), (667, 375)]:
            await run(b, w, h)
        await b.close()
    srv.terminate(); print(sum(res), '/', len(res)); raise SystemExit(0 if all(res) else 1)
asyncio.run(main())
