# The public homepage at the site root, the app at join/, and every older link that must still land in the right place. SHOTS=dir for screenshots.
import asyncio, os
from playwright.async_api import async_playwright
SHOTS = os.environ.get('SHOTS'); B = 'http://localhost:8773/'
if SHOTS: os.makedirs(SHOTS, exist_ok=True)
SIZES = [(320,640),(360,740),(375,812),(390,844),(430,932),(568,320),(844,390),(820,1180),(1024,768),(1280,800),(1440,900),(1920,1080)]
bad = 0
def check(ok, n, x=''):
    global bad; bad += not ok; print('PASS' if ok else 'FAIL', n, '' if ok else str(x)[:300])
async def page(b, size=(390,844), init=None, sw=None):
    c = await b.new_context(viewport={'width': size[0], 'height': size[1]}, **({'service_workers': sw} if sw else {})); p = await c.new_page(); p.errs = []; p.missing = []
    p.on('pageerror', lambda e: p.errs.append(str(e)))
    p.on('response', lambda r: p.missing.append(r.url) if 'localhost' in r.url and r.status >= 400 else None)
    if init: await p.add_init_script(init)
    async def sb(r):
        body = '{"prices":{"founder":9900,"trial":1999,"dropin":2500,"pack8":9999,"pack12":16500},"founderOff":25}' if 'public_prices' in r.request.url else '[]'
        await r.fulfill(status=200, content_type='application/json', body=body)
    await p.route(lambda u: 'localhost' not in u, lambda r: r.abort()); await p.route('**/*.supabase.co/**', sb)
    return p
async def at(p): return (await p.evaluate("location.pathname+location.search+location.hash")), await p.locator('#bymod').count() == 1, await p.locator('#sheet').count() == 1
STAND = "Object.defineProperty(navigator,'standalone',{get:()=>true})"
AUTH = "localStorage.setItem('betterme-auth-v1',JSON.stringify({at:'x',rt:'y',exp:Date.now()+9e6,uid:'u',email:'a@b.com'}))"
async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        # visitors get the public page at the root, no redirect
        for path in ['', '?utm_source=ig&fbclid=abc', '#plans', '?home']:
            p = await page(b); await p.goto(B + path); await p.wait_for_timeout(500); u, land, app = await at(p)
            check(land and not app and u.startswith('/') and not u.startswith('/join') and 'home' not in u and ('#plans' in path) == ('#plans' in u), f'visitor at /{path} sees the homepage', u); await p.context.close()
        # older links to the root go to the app with everything intact
        for path, want in [('?app=join','#signup'),('?app=signin','form#signin'),('?email=a%40b.com','form#signin'),('?paid=trial&email=new%40person.com','#sheet.on'),('?checkout=cancel','#signup'),('?checkin=1','#signup'),('?v=20200101000000','#signup'),('#super','form#superlogin'),('#error=access_denied&error_description=x','#sheet.on'),('#/waiver/deadbeefdeadbeefdeadbeef',None),('#/optout/' + 'a'*32,None)]:
            p = await page(b); await p.goto(B + path); await p.wait_for_timeout(900); u, land, app = await at(p)
            check(app and u.startswith('/join/') and (not want or await p.locator(want).count() > 0) and (want is not None or path in u), f'old link /{path} opens the app', u)
            check(not p.errs, f'old link /{path}: no errors', p.errs); await p.context.close()
        for n, init in [('Home Screen app', STAND), ('signed-in browser', AUTH)]:
            p = await page(b, init=init); await p.goto(B); await p.wait_for_timeout(700); u, land, app = await at(p); check(app and u == '/join/', f'{n} at / opens the app', u)
            await p.goto(B + '?home'); await p.wait_for_timeout(500); u, land, app = await at(p); check(land and u == '/', f'{n} can still open the public page with ?home', u); await p.context.close()
        # shareable trial link: lands on the 5 Day Intro Trial for everyone, signed in or not
        for w, h in SIZES:
            for n, init in [('visitor', None), ('signed in', AUTH), ('Home Screen app', STAND)]:
                p = await page(b, (w, h), init); await p.goto(B + '#trial'); await p.wait_for_timeout(700); u, land, app = await at(p)
                o = await p.evaluate("(()=>{const r=document.getElementById('trial').getBoundingClientRect();return [r.top,Math.min(r.bottom,innerHeight)-Math.max(r.top,0),r.height]})()") if land else [-1, 0, 1]
                check(land and u == '/#trial' and 0 <= o[0] < h * .6 and o[1] > min(o[2], h) * .55 and not p.errs, f'#trial {w}x{h} {n}', (u, o, p.errs))
                if SHOTS and n == 'visitor': await p.screenshot(path=f'{SHOTS}/trial_{w}x{h}.png')
                await p.context.close()
        p = await page(b); await p.goto(B + 'join/'); await p.wait_for_timeout(1200); u, land, app = await at(p); check(app and u == '/join/' and await p.locator('#signup').is_visible() and await p.locator('[data-act=signin]').is_visible(), 'visitor at /join/ sees the sign in / create account page', u); await p.context.close()
        p = await page(b); await p.goto(B + '#trial'); await p.click('#trial button'); check(await p.locator('#bymod.open').count() == 1 and '5 Day' in await p.inner_text('#by-plan'), 'Start trial opens checkout for the trial'); await p.context.close()
        # buttons, logo link and Back
        for sel, want in [('nav >> text=Join','#signup'),('nav >> text=Sign in','form#signin'),('.cta >> text=Join','#signup'),('#join a.btn','#signup')]:
            p = await page(b); await p.goto(B); await p.click(sel); await p.wait_for_timeout(1200); u, land, app = await at(p)
            check(app and u == '/join/' and await p.locator(want).is_visible(), f'{sel} opens the sign in / create account page', u)
            await p.go_back(); await p.wait_for_timeout(400); u, land, app = await at(p); check(land and u.split('#')[0] == '/', f'{sel}: Back returns to the homepage', u)
            await p.context.close()
        p = await page(b); await p.goto(B + 'join/'); await p.wait_for_timeout(1200); await p.click('.login > a'); await p.wait_for_timeout(500); u, land, app = await at(p); check(land and u == '/', 'logo on the sign in page goes to the homepage', u); await p.context.close()
        for f in ['pay/', 'news/']:
            p = await page(b); await p.goto(B + f); await p.wait_for_timeout(600); await p.locator('a[href*="?app="]').first.click(); await p.wait_for_timeout(900); u, land, app = await at(p); check(app and u == '/join/', f'{f} button opens the app', u); await p.context.close()
        # service worker keeps the root scope, so phones already getting notifications stay subscribed
        p = await page(b, sw='allow'); await p.goto(B + 'join/'); s = await p.evaluate("navigator.serviceWorker.register('sw.js').then(r=>r.scope+' '+(r.active||r.waiting||r.installing).scriptURL)"); check(s == B + ' ' + B + 'sw.js', 'service worker is still /sw.js for the whole site', s)
        m = await p.evaluate("fetch('manifest.json').then(r=>r.json())"); check(m['start_url'] == 'join/' and m['scope'] == './' and m['id'] == '/', 'manifest', m); await p.context.close()
        for w, h in SIZES:
            for n, path in [('home', ''), ('app', 'join/'), ('signin', 'join/?app=signin')]:
                p = await page(b, (w, h)); await p.goto(B + path); await p.wait_for_timeout(1300)
                o = await p.evaluate("document.documentElement.scrollWidth-innerWidth"); img = await p.evaluate("[...document.images].every(i=>i.complete&&i.naturalWidth>0)")
                check(o <= 0 and img and not p.errs and not p.missing, f'{n} {w}x{h}: fits, images load, no errors', (o, img, p.errs, p.missing))
                if SHOTS: await p.screenshot(path=f'{SHOTS}/{n}_{w}x{h}.png')
                await p.context.close()
        await b.close()
    print('RESULT', 'FAIL' if bad else 'PASS', bad)
asyncio.run(main())
