# Opening the Home Screen app at the site address: the app loads inside that page, with no move to join/ (a move makes the iPhone drop its launch picture too early, seen as a flicker)
import asyncio, os
from playwright.async_api import async_playwright
U = 'http://localhost:8773/'; bad = 0
EXE = '/opt/pw-browsers/chromium' if os.path.exists('/opt/pw-browsers/chromium') else None
SIZES = [(320, 568), (360, 740), (375, 812), (390, 844), (430, 932), (820, 1180), (844, 390), (1024, 768), (1280, 800), (1920, 1080)]
def check(ok, n, x=''):
    global bad; bad += not ok; print('PASS' if ok else 'FAIL', n, '' if ok else str(x)[:300])
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=EXE, args=['--no-sandbox'])
        async def page(w, h, stand=True, auth=True):
            ctx = await b.new_context(viewport={'width': w, 'height': h}, screen={'width': w, 'height': h}); pg = await ctx.new_page(); pg.errs = []; pg.navs = []
            pg.on('pageerror', lambda e: pg.errs.append(str(e)))
            if stand: await pg.add_init_script("Object.defineProperty(navigator,'standalone',{get:()=>true})")
            await pg.route('**/*.supabase.co/**', lambda r: r.fulfill(status=200, content_type='application/json', body='[]')); await pg.route('**/version.json*', lambda r: r.abort())
            await pg.goto(U + 'join/index.html'); await pg.evaluate("document.querySelector('[data-act=as][data-u=u1]').click()")
            if auth: await pg.evaluate("localStorage.setItem('betterme-auth-v1',JSON.stringify({at:'x',rt:'y',exp:9999999999999}))")
            pg.on('request', lambda r: pg.navs.append(r.url.replace(U, '/')) if r.is_navigation_request() and r.frame == pg.main_frame else None)
            return pg
        async def size(w, h):
            n = f'{w}x{h}: '; pg = await page(w, h); await pg.goto(U, wait_until='commit'); await pg.wait_for_selector('#boot img', state='attached')
            r = await pg.evaluate("(()=>{const i=document.querySelector('#boot img'),r=i.getBoundingClientRect();return [i.complete,i.naturalWidth,r.width,getComputedStyle(document.getElementById('app')).visibility]})()")
            check(r[1] == 1251 and r[2] > 200 and r[3] == 'hidden', n + 'logo up, app hidden under it', r)
            await pg.wait_for_timeout(2300)
            r = await pg.evaluate("[location.pathname,document.baseURI,!!document.getElementById('boot'),document.querySelectorAll('plaintext').length,!!document.getElementById('simod'),document.querySelectorAll('#app').length,document.compatMode,document.documentElement.className,document.title,[...document.images].filter(i=>i.complete&&!i.naturalWidth).length]")
            check(r == ['/', U, False, 0, False, 1, 'CSS1Compat', '', 'BetterMe Fitness', 0], n + 'only the app is on the page', r)
            check(await pg.is_visible('#nav') and pg.navs == ['/'], n + 'app shown with one page load', pg.navs)
            if os.environ.get('SHOTS'): await pg.screenshot(path=f"{os.environ['SHOTS']}/launch_{w}x{h}.png")
            a = await pg.evaluate("document.getElementById('app').outerHTML.length+'|'+document.styleSheets.length+'|'+document.scripts.length")
            await pg.evaluate("document.querySelector('nav [data-t=classes]').click()"); check(await pg.locator('nav [aria-current=page]').inner_text() == 'Classes', n + 'tabs work')
            await pg.evaluate("document.querySelector('nav [data-t=home]').click();location.hash='x=1'"); await pg.wait_for_timeout(150); check(pg.navs == ['/'], n + 'homepage link rules are off inside the app', pg.navs)
            check(not pg.errs, n + 'no errors', pg.errs); await pg.context.close()
        await asyncio.gather(*[size(w, h) for w, h in SIZES[:5]]); await asyncio.gather(*[size(w, h) for w, h in SIZES[5:]])
        async def other():
            pg = await page(390, 844); await pg.route('**/join/', lambda r: r.abort() if r.request.resource_type == 'xhr' else r.continue_()); await pg.goto(U); await pg.wait_for_timeout(2300)
            check('/join/' in pg.navs and await pg.is_visible('#nav'), 'in-page load fails: moves to join/ as before', pg.navs); await pg.context.close()
            pg = await page(390, 844, stand=False); await pg.goto(U); await pg.wait_for_timeout(1200); check('/join/' in pg.navs and await pg.is_visible('#nav'), 'browser, signed in: moves to join/ as before', pg.navs); await pg.context.close()
            pg = await page(390, 844, auth=False); await pg.goto(U); await pg.wait_for_timeout(600); check(pg.navs == ['/'] and await pg.is_visible('#simod'), 'Home Screen app, signed out: homepage with Sign in', pg.navs); await pg.context.close()
        async def fade():
            pg = await page(440, 956, auth=False); await pg.evaluate("localStorage.clear()"); await pg.goto(U); check(await pg.evaluate("localStorage.getItem('betterme-launch')") == 'dark', 'fresh install: marked for the logo fade')
            await pg.goto(U + 'join/index.html'); await pg.evaluate("document.querySelector('[data-act=as][data-u=u1]').click();localStorage.setItem('betterme-auth-v1',JSON.stringify({at:'x',rt:'y',exp:9999999999999}))")
            await pg.add_init_script("window.__o=[];(function f(){const i=document.querySelector('#boot img');if(i)__o.push(+getComputedStyle(i).opacity);requestAnimationFrame(f)})()")
            await pg.goto(U); await pg.wait_for_timeout(2700); o = await pg.evaluate("__o"); k = o.index(max(o))
            check(o[0] == 0 and max(o) == 1 and all(x <= y for x, y in zip(o[:k], o[1:k + 1])) and all(x >= y for x, y in zip(o[k:], o[k + 1:])), 'fresh install: logo fades in once and out once', o)
            check(await pg.is_visible('#nav') and not await pg.evaluate("!!document.getElementById('boot')") and not pg.errs, 'fresh install: app shown', pg.errs); await pg.context.close()
        await asyncio.gather(other(), fade()); await b.close()
    print('RESULT', 'FAIL' if bad else 'PASS'); raise SystemExit(1 if bad else 0)
asyncio.run(main())
