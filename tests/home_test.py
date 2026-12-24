# The public homepage at the site root, the app at join/, and every older link that must still land in the right place. SHOTS=dir for screenshots.
import asyncio, json, os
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
        # phones: the trial box is at the very top and nothing of the Founder box shows, even when prices load late (scroll anchoring off, like iPhone)
        for w, h in SIZES:
            p = await page(b, (w, h), "addEventListener('DOMContentLoaded',()=>{document.documentElement.style.overflowAnchor='none'})")
            async def late(r): await asyncio.sleep(.9); await r.fulfill(status=200, content_type='application/json', body='{"prices":{"founder":9900,"trial":1999},"founderOff":25}')
            await p.route('**/rpc/public_prices', late); await p.goto(B + '#trial'); await p.wait_for_timeout(1500)
            q = "(()=>{const t=document.getElementById('trial').getBoundingClientRect(),f=document.querySelector('.plan.hot').getBoundingClientRect();return {stacked:f.left===t.left,top:t.top,founder:f.bottom,off:!document.getElementById('li-off').hidden}})()"
            r = await p.evaluate(q)
            check(r['off'] and (r['stacked'] == (w < 534)) and (abs(r['top'] - 12) <= 1 and r['founder'] <= -60 if r['stacked'] else abs(r['top'] - 60) <= 1), f'#trial {w}x{h}: starts at the trial box after prices load', r); await p.context.close()
        p = await page(b); await p.route('**/rpc/public_prices', late); await p.goto(B + '#trial'); await p.wait_for_timeout(200); await p.mouse.wheel(0, -600); await p.wait_for_timeout(1500)
        r = await p.evaluate("document.getElementById('trial').getBoundingClientRect().top"); check(r > 400, '#trial: scrolling away is never pulled back', r); await p.context.close()
        p = await page(b); await p.goto(B + 'join/'); await p.wait_for_timeout(1200); u, land, app = await at(p); check(app and u == '/join/' and await p.locator('#signup').is_visible() and await p.locator('[data-act=signin]').is_visible(), 'visitor at /join/ sees the sign in / create account page', u); await p.context.close()
        p = await page(b); await p.goto(B + '#trial'); await p.click('#trial button'); check(await p.locator('#bymod.open').count() == 1 and '5 Day' in await p.inner_text('#by-plan'), 'Start trial opens checkout for the trial'); await p.context.close()
        # buttons, logo link and Back
        for sel, want in [('nav >> text=Join','#signup'),('.cta >> text=Join','#signup'),('#join a.btn','#signup')]:
            p = await page(b); await p.goto(B); await p.click(sel); await p.wait_for_timeout(1200); u, land, app = await at(p)
            check(app and u == '/join/' and await p.locator(want).is_visible(), f'{sel} opens the sign in / create account page', u)
            await p.go_back(); await p.wait_for_timeout(400); u, land, app = await at(p); check(land and u.split('#')[0] == '/', f'{sel}: Back returns to the homepage', u)
            await p.context.close()
        # Sign in at the top: a pop-up on the homepage, email then code in the same pop-up, then straight into the app
        for w, h in SIZES:
            p = await page(b, (w, h)); tag = f'sign in pop-up {w}x{h}'; sent = []
            async def otp(r):
                d = json.loads(r.request.post_data); sent.append(d); no = d['email'] == 'nobody@x.test'
                await r.fulfill(status=422 if no else 200, content_type='application/json', body='{"msg":"Signups not allowed for otp"}' if no else '{}')
            async def ver(r):
                ok = json.loads(r.request.post_data)['token'] == '123456'
                await r.fulfill(status=200 if ok else 403, content_type='application/json', body='{"access_token":"x","refresh_token":"y","expires_in":3600,"user":{"id":"u","email":"a@b.com"}}' if ok else '{"msg":"Token has expired or is invalid"}')
            await p.route('**/auth/v1/otp', otp); await p.route('**/auth/v1/verify', ver); await p.route('**/rpc/is_imported_member', lambda r: r.fulfill(status=200, content_type='application/json', body='false'))
            fits = "(()=>{const m=document.querySelector('#simod .mbox').getBoundingClientRect();return m.left>=0&&m.right<=innerWidth&&m.top>=0&&m.bottom<=innerHeight&&document.documentElement.scrollWidth<=innerWidth})()"
            opened = "document.getElementById('simod').classList.contains('open')"
            await p.goto(B); same = await p.evaluate("(()=>{const f=e=>{const c=getComputedStyle(e);return [c.fontFamily,c.fontSize,c.fontWeight,c.lineHeight].join()},[a,b]=document.querySelectorAll('nav .btn');return f(a)===f(b)&&Math.abs(a.offsetHeight-b.offsetHeight)<=3&&Math.abs((a.getBoundingClientRect().top+a.getBoundingClientRect().bottom)-(b.getBoundingClientRect().top+b.getBoundingClientRect().bottom))<=1})()")
            check(same, f'{tag}: Sign in and Join look alike')
            await p.click('#open-si'); await p.wait_for_timeout(200); u, land, app = await at(p)
            check(land and u == '/' and await p.evaluate(opened) and await p.evaluate("document.activeElement.id") == 'si-em' and await p.evaluate(fits), f'{tag}: opens on the homepage, ready to type, fits', u)
            if SHOTS: await p.screenshot(path=f'{SHOTS}/pop1_{w}x{h}.png')
            await p.click('#si-x'); shut = not await p.evaluate(opened); await p.click('#open-si'); await p.keyboard.press('Escape'); shut = shut and not await p.evaluate(opened); await p.click('#open-si'); await p.mouse.click(3, 3); check(shut and not await p.evaluate(opened), f'{tag}: X, Escape and tapping outside close it')
            await p.click('#open-si'); await p.fill('#si-em', 'nobody@x.test'); await p.click('#si-b1'); await p.wait_for_timeout(500); check('No account found' in await p.inner_text('#si-e1') and await p.locator('#si-e1 a[href="join/?app=join"]').count() == 1 and await p.evaluate(fits), f'{tag}: unknown email offers Join', await p.inner_text('#si-e1'))
            await p.fill('#si-em', 'a@b.com'); await p.keyboard.press('Enter'); await p.wait_for_selector('#si-f2:not([hidden])'); await p.wait_for_timeout(150); u, land, app = await at(p)
            check(land and u == '/' and not await p.is_visible('#si-f1') and await p.evaluate("document.activeElement.id") == 'si-cd' and await p.evaluate(fits) and sent[-1] == {**sent[-1], 'email': 'a@b.com', 'create_user': False}, f'{tag}: code step is in the same pop-up', (u, sent))
            if SHOTS: await p.screenshot(path=f'{SHOTS}/pop2_{w}x{h}.png')
            await p.fill('#si-cd', '999999'); await p.click('#si-b2'); await p.wait_for_timeout(300); check('did not work' in await p.inner_text('#si-e2') and await p.is_enabled('#si-b2'), f'{tag}: wrong code can be retried')
            await p.fill('#si-cd', '123456'); await p.click('#si-b2'); await p.wait_for_url('**/join/**'); u, land, app = await at(p); check(app and u.startswith('/join/') and '"at":"x"' in (await p.evaluate("localStorage.getItem('betterme-auth-v1')||''")), f'{tag}: right code opens the app signed in', u)
            check(not p.errs, f'{tag}: no errors', p.errs); await p.context.close()
        p = await page(b); await p.goto(B + 'join/'); await p.wait_for_timeout(1200); await p.click('.login > a'); await p.wait_for_timeout(500); u, land, app = await at(p); check(land and u == '/', 'logo on the sign in page goes to the homepage', u); await p.context.close()
        # the sign in / create account page wears the homepage's background, edge to edge; every screen after sign-in, and the waiver and email opt-out pages, stay black
        BG = "(()=>{const h=document.documentElement,g=e=>getComputedStyle(e),q=s=>document.querySelector(s),land=!q('#app'),e=land?document.body:h;return {img:g(e).backgroundImage,base:g(h).backgroundColor,theme:q('meta[name=theme-color]').content,clear:land||['body','#app','#hdr','#main'].every(s=>g(q(s)).backgroundImage==='none'&&g(q(s)).backgroundColor==='rgba(0, 0, 0, 0)'),full:land||(h.offsetWidth>=innerWidth&&h.offsetHeight>=innerHeight)}})()"
        BLACK = {'img': 'none', 'base': 'rgb(11, 11, 12)', 'theme': '#0B0B0C'}
        for w, h in SIZES:
            p = await page(b, (w, h)); await p.goto(B); want = await p.evaluate(BG); await p.goto(B + 'join/'); await p.wait_for_timeout(1500); r = await p.evaluate(BG)
            check(r == want and 'gradient' in r['img'] and r['clear'] and r['full'], f'join page {w}x{h}: same background as the homepage', (r, want))
            for who in ['u1', 'coach', 'admin']:
                await p.evaluate(f"document.querySelector('[data-act=as][data-u={who}]').click()"); await p.wait_for_timeout(150); i = await p.evaluate(BG)
                check({k: i[k] for k in BLACK} == BLACK and await p.is_visible('#nav'), f'{who} {w}x{h}: signed-in screens stay black', i)
                await p.evaluate("(()=>{const b=document.createElement('button');b.dataset.act='signout';document.body.append(b);b.click();b.remove()})()"); await p.wait_for_timeout(100); check(await p.evaluate(BG) == want, f'{who} {w}x{h}: back to the homepage background when signed out')
            check(not p.errs, f'join page background {w}x{h}: no errors', p.errs); await p.context.close()
        for path in ['#/waiver/deadbeefdeadbeefdeadbeef', '#/optout/' + 'a'*32]:
            p = await page(b); await p.goto(B + 'join/' + path); await p.wait_for_timeout(700); r = await p.evaluate(BG); check({k: r[k] for k in BLACK} == BLACK, f'{path[:9]} page stays black', r); await p.context.close()
        # the loading screen: homepage background for a visitor in a browser (no black flash on the way from the homepage), black everywhere else
        SPLASH = "addEventListener('DOMContentLoaded',()=>{const b=document.getElementById('boot'),g=getComputedStyle(b),r=b.getBoundingClientRect();window.__b={img:g.backgroundImage,color:g.backgroundColor,theme:document.querySelector('meta[name=theme-color]').content,cover:r.left<=0&&r.top<=0&&r.right>=innerWidth&&r.bottom>=innerHeight}})"
        p = await page(b); await p.goto(B); want = await p.evaluate(BG); await p.context.close()
        for n, path, init, red in [('visitor', '', '', True), ('visitor from Join', '?app=join', '', True), ('payment return', '?paid=trial&email=a%40b.com', '', True), ('signed-in browser', '', AUTH, False), ('demo member', '', '', False), ('Home Screen app', '', STAND, False), ('waiver link', '#/waiver/deadbeefdeadbeefdeadbeef', '', False), ('opt-out link', '#/optout/' + 'a'*32, '', False)]:
            p = await page(b, init=SPLASH + ';' + init); await p.goto(B + 'join/' + path)
            if n == 'demo member': await p.evaluate("document.querySelector('[data-act=as][data-u=u1]').click()"); await p.reload()
            r = await p.evaluate("window.__b")
            check(r['cover'] and (r['img'] == want['img'] and r['color'] == want['base'] if red else r['img'] == 'none' and r['color'] == 'rgb(11, 11, 12)'), f'loading screen, {n}: ' + ('homepage background' if red else 'black'), r)
            check(not p.errs, f'loading screen, {n}: no errors', p.errs); await p.context.close()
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
