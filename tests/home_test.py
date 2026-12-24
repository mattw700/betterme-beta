# The public homepage at the site root with its create account and sign in pop-ups, the app at join/, and every older link that must still land in the right place.
# SHOTS=dir for screenshots. ONLY=name runs just the groups whose function name contains it (join, signin, link, trial, member...).
import asyncio, json, os
from playwright.async_api import async_playwright
SHOTS = os.environ.get('SHOTS'); ONLY = os.environ.get('ONLY', ''); B = 'http://localhost:8773/'
if SHOTS: os.makedirs(SHOTS, exist_ok=True)
SIZES = [(320,640),(360,740),(375,812),(390,844),(430,932),(568,320),(844,390),(820,1180),(1024,768),(1280,800),(1440,900),(1920,1080)]
bad = total = 0
def check(ok, n, x=''):
    global bad, total; total += 1; bad += not ok; print('PASS' if ok else 'FAIL', n, '' if ok else str(x)[:300], flush=True)
STAND = "Object.defineProperty(navigator,'standalone',{get:()=>true});"
AUTH = "localStorage.setItem('betterme-auth-v1',JSON.stringify({at:'x',rt:'y',exp:Date.now()+9e6,uid:'u',email:'a@b.com'}));"
OLD = AUTH.replace('Date.now()+9e6', '1')   # a saved sign-in whose hour is up, so it has to be refreshed
BOOT = "window.__boot=0;new MutationObserver(()=>{if(document.getElementById('boot'))window.__boot=1}).observe(document,{childList:true,subtree:true});"
VIEW = "(()=>{const m=document.getElementById('simod');return m&&m.classList.contains('open')?['jn-f','si-f1','si-f2'].filter(i=>!document.getElementById(i).hidden).join():''})()"   # which step of the pop-up is open, '' when closed
FITS = "(()=>{const e=document.querySelector('#simod .mbox'),m=e.getBoundingClientRect();return m.left>=0&&m.right<=innerWidth&&m.top>=0&&m.bottom<=innerHeight&&document.documentElement.scrollWidth<=innerWidth&&e.scrollWidth<=e.clientWidth&&(e.scrollHeight<=e.clientHeight||getComputedStyle(e).overflowY==='auto')})()"
SESS = "localStorage.getItem('betterme-auth-v1')||''"
ME = "(JSON.parse(localStorage.getItem('betterme-beta-v1')||'{}').me)||''"
OUT = "(()=>{const b=document.createElement('button');b.dataset.act='signout';document.body.append(b);b.click();b.remove()})()"
URL = "location.pathname+location.search+location.hash"
async def page(b, size=(390,844), init='', once='', sw=None):
    """init runs on every page load, once only sets up the storage before the first one"""
    c = await b.new_context(viewport={'width': size[0], 'height': size[1]}, **({'service_workers': sw} if sw else {})); p = await c.new_page()
    p.errs = []; p.missing = []; p.otp = []; p.ver = []; p.patch = []; p.nav = []; p.refresh = 200; p.name = 'Sam Lee'
    c.on('page', lambda q: q.on('pageerror', lambda e: p.errs.append(str(e))))
    p.on('pageerror', lambda e: p.errs.append(str(e)))
    p.on('framenavigated', lambda f: p.nav.append(f.url.replace(B, '/')) if f == p.main_frame else None)
    p.on('response', lambda r: p.missing.append(r.url) if 'localhost' in r.url and r.status >= 400 else None)
    async def sb(r):
        u, d, m = r.request.url, r.request.post_data, r.request.method
        async def J(x, s=200): await r.fulfill(status=s, content_type='application/json', body=json.dumps(x))
        if 'public_prices' in u: return await J({'prices': {'founder': 9900, 'trial': 1999, 'dropin': 2500, 'pack8': 9999, 'pack12': 16500}, 'founderOff': 25})
        if '/auth/v1/otp' in u:
            d = json.loads(d); p.otp.append(d)
            return await (J({'msg': 'Signups not allowed for otp'}, 422) if d['email'] in ('nobody@x.test', 'vagaro@x.test') and not d['create_user'] else J({}))
        if '/auth/v1/verify' in u:
            d = json.loads(d); p.ver.append(d['token'])
            return await (J({'access_token': 'x', 'refresh_token': 'y', 'expires_in': 3600, 'user': {'id': 'u', 'email': d['email']}}) if d['token'] == '123456' else J({'msg': 'Token has expired or is invalid'}, 403))
        if '/auth/v1/token' in u: return await (r.abort() if p.refresh == 0 else J({'msg': 'Invalid Refresh Token'}, 400) if p.refresh == 400 else J({'access_token': 'x2', 'refresh_token': 'y2', 'expires_in': 3600}))
        if '/auth/v1/user' in u: return await J({'id': 'u', 'email': 'a@b.com'})
        if '/profiles' in u and m == 'PATCH': p.patch.append(json.loads(d)); return await J({})
        if '/profiles' in u: return await J([{'id': 'u', 'name': p.name, 'email': 'a@b.com', 'phone': '', 'role': 'client', 'created_at': '2026-12-24T00:00:00Z'}])
        if 'is_imported_member' in u: return await J(json.loads(d)['p_email'] == 'vagaro@x.test')
        await J([])
    await c.route(lambda u: 'localhost' not in u, lambda r: r.abort()); await c.route('**/*.supabase.co/**', sb)
    if once: await p.goto(B + 'manifest.json'); await p.evaluate(once); p.nav.clear()
    if init: await p.add_init_script(init)
    return p
async def at(p): return (await p.evaluate(URL)), await p.locator('#bymod').count() == 1, await p.locator('#sheet').count() == 1
async def go(p, path, wait=700):
    try: await p.goto(B + path)
    except Exception as e:
        if 'interrupted' not in str(e) and 'ERR_ABORTED' not in str(e): raise
    await p.wait_for_timeout(wait); return await at(p)
async def done(p, n): check(not p.errs, f'{n}: no page errors', p.errs); await p.context.close()
async def code(p, c='123456'): await p.fill('#si-cd', c); await p.click('#si-b2')
async def in_app(p): await p.wait_for_url('**/join/**'); await p.wait_for_function("document.querySelector('#nav')&&!document.querySelector('#nav').hidden", timeout=9000)
async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(); lim = asyncio.Semaphore(4); jobs = []
        def job(f, *a):
            if ONLY not in f.__name__: return
            async def run():
                async with lim:
                    try: await f(*a)
                    except Exception as e: check(False, f'{f.__name__} {a}: finished', repr(e))
            jobs.append(run())
        # ---- who sees what at the root
        async def visitor(path):
            p = await page(b); u, land, app = await go(p, path, 500)
            check(land and not app and not u.startswith('/join') and 'home' not in u and ('#plans' in path) == ('#plans' in u) and ('utm_source' in path) == ('utm_source' in u) and await p.evaluate(VIEW) == '', f'visitor at /{path} sees the homepage, no pop-up', u); await done(p, f'visitor /{path}')
        for x in ['', '?utm_source=ig&fbclid=abc', '#plans', '?home', '#join']: job(visitor, x)
        async def member(n, init, path, want, view):
            p = await page(b, init=init); u, land, app = await go(p, path, 1200)
            check((app if want == 'app' else land) and u.startswith('/join/') == (want == 'app') and '?' not in u and (want == 'app' or await p.evaluate(VIEW) == view), f'{n} at /{path}: ' + ('the app' if want == 'app' else 'homepage' + (', pop-up open' if view else ', no pop-up')), (u, land, app)); await done(p, f'{n} /{path}')
        for x in [('signed-in browser', AUTH, '', 'app', ''), ('signed-in browser', AUTH, 'join/', 'app', ''), ('signed-in browser', AUTH, 'join', 'app', ''), ('signed-in browser', AUTH, '?home', 'home', ''), ('Home Screen app, signed in', STAND + AUTH, '', 'app', ''), ('Home Screen app, signed in', STAND + AUTH, 'join/', 'app', ''),
                  ('Home Screen app, signed out', STAND, '', 'home', 'si-f1'), ('Home Screen app, signed out', STAND, 'join/', 'home', 'si-f1'), ('Home Screen app, signed out', STAND, '?home', 'home', ''), ('visitor', '', 'join', 'home', 'jn-f'), ('visitor', '', 'join/', 'home', 'jn-f')]: job(member, *x)
        async def joinlink():
            p = await page(b); u, land, app = await go(p, 'join/?utm_source=ig&utm_medium=bio')
            check(land and u == '/?utm_source=ig&utm_medium=bio' and await p.evaluate(VIEW) == 'jn-f', '/join/ with tracking: homepage with Create your account, tracking kept', u)
            h = await p.evaluate('history.length'); u, land, app = await go(p, ''); check(land and u == '/' and await p.evaluate(VIEW) == '', 'then the homepage alone has no pop-up', (u, h)); await done(p, '/join/ with tracking')
        job(joinlink)
        # ---- shareable trial link: lands on the 5 Day Intro Trial for everyone, signed in or not
        async def trial(w, h, n, init):
            p = await page(b, (w, h), init); u, land, app = await go(p, '#trial')
            o = await p.evaluate("(()=>{const r=document.getElementById('trial').getBoundingClientRect();return [r.top,Math.min(r.bottom,innerHeight)-Math.max(r.top,0),r.height]})()") if land else [-1, 0, 1]
            check(land and u == '/#trial' and 0 <= o[0] < h * .6 and o[1] > min(o[2], h) * .55 and await p.evaluate(VIEW) == '' and not p.errs, f'#trial {w}x{h} {n}', (u, o, p.errs))
            if SHOTS and n == 'visitor': await p.screenshot(path=f'{SHOTS}/trial_{w}x{h}.png')
            await p.context.close()
        # phones: the trial box is at the very top and nothing of the Founder box shows, even when prices load late (scroll anchoring off, like iPhone)
        async def late(r): await asyncio.sleep(.9); await r.fulfill(status=200, content_type='application/json', body='{"prices":{"founder":9900,"trial":1999},"founderOff":25}')
        async def trial_late(w, h):
            p = await page(b, (w, h), "addEventListener('DOMContentLoaded',()=>{document.documentElement.style.overflowAnchor='none'})")
            await p.route('**/rpc/public_prices', late); await go(p, '#trial', 1700)
            r = await p.evaluate("(()=>{const t=document.getElementById('trial').getBoundingClientRect(),f=document.querySelector('.plan.hot').getBoundingClientRect();return {stacked:f.left===t.left,top:t.top,founder:f.bottom,off:!document.getElementById('li-off').hidden}})()")
            check(r['off'] and (r['stacked'] == (w < 534)) and (abs(r['top'] - 12) <= 1 and r['founder'] <= -60 if r['stacked'] else abs(r['top'] - 60) <= 1), f'#trial {w}x{h}: starts at the trial box after prices load', r); await p.context.close()
        for w, h in SIZES:
            for x in [('visitor', ''), ('signed in', AUTH), ('Home Screen app', STAND)]: job(trial, w, h, *x)
            job(trial_late, w, h)
        async def trial_scroll():
            p = await page(b); await p.route('**/rpc/public_prices', late); await go(p, '#trial', 200); await p.mouse.wheel(0, -600); await p.wait_for_timeout(1500)
            r = await p.evaluate("document.getElementById('trial').getBoundingClientRect().top"); check(r > 400, '#trial: scrolling away is never pulled back', r); await p.context.close()
            p = await page(b); await go(p, '#trial'); await p.click('#trial button'); check(await p.locator('#bymod.open').count() == 1 and '5 Day' in await p.inner_text('#by-plan'), 'Start trial opens checkout for the trial'); await p.context.close()
        job(trial_scroll)
        # ---- Join buttons: a pop-up on the homepage, name, email and phone, then the code in the same pop-up, then straight into the app
        async def join(w, h):
            tag = f'join pop-up {w}x{h}'; p = await page(b, (w, h)); await go(p, '', 300); start = len(p.nav)
            for sel in ['nav a[data-join]', '.cta a[data-join]', '#join a[data-join]']:
                await p.click(sel); await p.wait_for_timeout(200)
                check(await p.evaluate(VIEW) == 'jn-f' and len(p.nav) == start and await p.evaluate(URL) == '/' and await p.evaluate('document.activeElement.id') == 'jn-nm' and await p.evaluate(FITS) and not await p.is_visible('#testbox'), f'{tag}: {sel} opens it, ready to type, fits', (await p.evaluate(VIEW), p.nav, await p.evaluate(FITS)))
                if SHOTS and sel[:3] == 'nav': await p.screenshot(path=f'{SHOTS}/join1_{w}x{h}.png')
                if sel[0] == 'n': await p.click('#si-x')
                elif sel[0] == '.': await p.keyboard.press('Escape')
                else: await p.mouse.click(3, 3)
                check(await p.evaluate(VIEW) == '', f'{tag}: ' + {'n': 'X', '.': 'Escape', '#': 'tapping outside'}[sel[0]] + ' closes it')
            await p.evaluate("document.querySelector('nav a[data-join]').click();document.getElementById('jn-em').focus()"); await p.wait_for_timeout(200); check(await p.evaluate('document.activeElement.id') == 'jn-em', f'{tag}: a field tapped right away keeps the cursor'); await p.keyboard.press('Escape')
            await p.evaluate('scrollTo(0,0)'); await p.click('nav a[data-join]'); err = lambda: p.inner_text('#jn-e')
            await p.click('#jn-b'); a = await err(); await p.fill('#jn-nm', 'Sam Lee'); await p.fill('#jn-em', 'sam@'); await p.click('#jn-b'); c = await err(); await p.fill('#jn-em', ' Sam@X.test '); await p.fill('#jn-ph', '972-555'); await p.click('#jn-b'); d = await err()
            check('name and a valid email' in a and 'name and a valid email' in c and '10 digit phone' in d and not p.otp and await p.evaluate(FITS), f'{tag}: missing name, bad email and short phone are caught', (a, c, d, p.otp))
            await p.fill('#jn-ph', '1 972 555 0142'); await p.click('#jn-b'); await p.wait_for_selector('#si-f2:not([hidden])'); await p.wait_for_timeout(150)
            t = await p.inner_text('#si-f2'); want = {'email': 'sam@x.test', 'create_user': True, 'data': {'name': 'Sam Lee'}}
            check(p.otp == [want] and 'Welcome, Sam!' in t and 'sam@x.test' in t and await p.evaluate('document.activeElement.id') == 'si-cd' and await p.evaluate(FITS) and len(p.nav) == start, f'{tag}: code step is in the same pop-up', (p.otp, t))
            if SHOTS: await p.screenshot(path=f'{SHOTS}/join2_{w}x{h}.png')
            await p.click('#si-re'); await p.wait_for_timeout(300); check(p.otp == [want, want] and 'New code sent' in await p.inner_text('#si-e2') and await p.is_enabled('#si-re') and 'new code' in (await p.inner_text('#si-re')).lower(), f'{tag}: a new code can be sent', p.otp)
            await code(p, '999999'); await p.wait_for_timeout(300); check('did not work' in await p.inner_text('#si-e2') and await p.is_enabled('#si-b2'), f'{tag}: wrong code can be retried')
            await p.fill('#si-cd', '123456'); await p.evaluate("(()=>{const f=document.getElementById('si-f2');f.requestSubmit();f.requestSubmit();setTimeout(()=>f.requestSubmit(),30)})()"); await in_app(p); u, land, app = await at(p)
            check(p.ver == ['999999', '123456'], f'{tag}: submitting twice uses the code once', p.ver)
            check(app and u == '/join/' and '/join/?app=resume' in p.nav and '"uid":"u"' in await p.evaluate(SESS) and p.patch == [{'phone': '(972) 555-0142'}] and await p.evaluate("sessionStorage.getItem('betterme-signup')") is None and await p.evaluate(ME) == 'u', f'{tag}: right code opens the app signed in, phone saved', (u, p.nav, p.patch, await p.evaluate(ME)))
            check(await p.evaluate("document.documentElement.scrollWidth<=innerWidth") and 'phone number' not in (await p.inner_text('#sheetIn')).lower(), f'{tag}: not asked for the phone again', await p.inner_text('#sheetIn')); await done(p, tag)
        for s in SIZES: job(join, *s)
        # ---- Sign in at the top: same pop-up, email then code
        async def signin(w, h):
            tag = f'sign in pop-up {w}x{h}'; p = await page(b, (w, h)); await go(p, '', 300); start = len(p.nav)
            same = await p.evaluate("(()=>{const f=e=>{const c=getComputedStyle(e);return [c.fontFamily,c.fontSize,c.fontWeight,c.lineHeight].join()},[a,b]=document.querySelectorAll('nav .btn'),r=a.getBoundingClientRect(),q=b.getBoundingClientRect();return f(a)===f(b)&&Math.abs(a.offsetHeight-b.offsetHeight)<=3&&Math.abs(r.top+r.bottom-q.top-q.bottom)<=1})()"); check(same, f'{tag}: Sign in and Join look alike')
            await p.click('#open-si'); await p.wait_for_timeout(200)
            check(await p.evaluate(VIEW) == 'si-f1' and len(p.nav) == start and await p.evaluate('document.activeElement.id') == 'si-em' and await p.evaluate(FITS) and await p.is_visible('#testbox'), f'{tag}: opens on the homepage, ready to type, fits', p.nav)
            if SHOTS: await p.screenshot(path=f'{SHOTS}/signin1_{w}x{h}.png')
            await p.click('#si-x'); shut = await p.evaluate(VIEW) == ''; await p.click('#open-si'); await p.keyboard.press('Escape'); shut = shut and await p.evaluate(VIEW) == ''; await p.click('#open-si'); await p.mouse.click(3, 3); check(shut and await p.evaluate(VIEW) == '', f'{tag}: X, Escape and tapping outside close it')
            await p.click('#open-si'); await p.fill('#si-em', 'pat@x.test'); await p.click('#si-jn'); await p.wait_for_timeout(120); a = [await p.evaluate(VIEW), await p.input_value('#jn-em'), await p.evaluate('document.activeElement.id')]; await p.fill('#jn-em', 'kim@x.test'); await p.click('#jn-si'); await p.wait_for_timeout(120)
            check(a == ['jn-f', 'pat@x.test', 'jn-nm'] and [await p.evaluate(VIEW), await p.input_value('#si-em')] == ['si-f1', 'kim@x.test'] and len(p.nav) == start, f'{tag}: Join and Sign in switch in place and keep the email', a)
            await p.fill('#si-em', 'nobody@x.test'); await p.click('#si-b1'); await p.wait_for_selector('#si-e1 a'); t = await p.inner_text('#si-e1'); f = await p.evaluate(FITS); await p.click('#si-e1 a'); await p.wait_for_timeout(120)
            check('No account found' in t and f and await p.evaluate(VIEW) == 'jn-f' and await p.input_value('#jn-em') == 'nobody@x.test' and len(p.nav) == start, f'{tag}: unknown email offers Join with the email filled in', t)
            await p.click('#jn-si'); await p.fill('#si-em', 'vagaro@x.test'); await p.click('#si-b1'); await p.wait_for_selector('#si-f2:not([hidden])'); check([x['create_user'] for x in p.otp] == [False, False, True], f'{tag}: a member Kwan imported gets a code', p.otp)
            await p.keyboard.press('Escape'); await p.click('#open-si'); await p.fill('#si-em', 'A@b.com'); await p.keyboard.press('Enter'); await p.wait_for_selector('#si-f2:not([hidden])'); await p.wait_for_timeout(120)
            check(p.otp[-1] == {'email': 'a@b.com', 'create_user': False, 'data': {}} and 'Welcome' not in await p.inner_text('#si-f2') and await p.evaluate(FITS) and not await p.is_visible('#testbox'), f'{tag}: code step is in the same pop-up', p.otp[-1])
            if SHOTS: await p.screenshot(path=f'{SHOTS}/signin2_{w}x{h}.png')
            await code(p, '999999'); await p.wait_for_timeout(300); check('did not work' in await p.inner_text('#si-e2') and await p.is_enabled('#si-b2'), f'{tag}: wrong code can be retried')
            await code(p); await in_app(p); u, land, app = await at(p); check(app and u == '/join/' and '"uid":"u"' in await p.evaluate(SESS), f'{tag}: right code opens the app signed in', u); await done(p, tag)
        for s in SIZES: job(signin, *s)
        async def buy():
            for via, view in [('#by-si', 'si-f1'), ('join', 'jn-f')]:
                p = await page(b); await go(p, '', 300); await p.click('[data-buy=trial]'); await p.click('#by-si'); await p.wait_for_timeout(120)
                if via == 'join': await p.click('#si-jn'); await p.fill('#jn-nm', 'Sam Lee'); await p.fill('#jn-em', 'sam@x.test'); await p.fill('#jn-ph', '9725550142'); await p.click('#jn-b')
                else: await p.fill('#si-em', 'a@b.com'); await p.click('#si-b1')
                await p.wait_for_selector('#si-f2:not([hidden])'); await code(p); await in_app(p); check('/join/?app=resume&buy=trial' in p.nav and await p.evaluate(URL) == '/join/', f'from Buy, {view}: the plan is waiting in the app', p.nav); await done(p, f'from Buy, {view}')
        job(buy)
        # ---- links that open a pop-up on arrival, and the same links for someone signed in
        LINKS = [('?app=join', 'jn-f', 'Create your account', ''), ('?app=signin', 'si-f1', 'Member sign in', ''), ('?app=resume', 'si-f1', 'Member sign in', ''), ('?email=Matt%40X.test', 'si-f1', 'Welcome to BetterMe', 'matt@x.test'), ('?email=junk', '', '', ''), ('?paid=trial&email=new%40person.com', 'si-f1', 'Payment received', 'new@person.com'),
                 ('?paid=founder', 'si-f1', 'Payment received', ''), ('?checkout=cancelled', '', '', ''), ('?checkin=1', 'si-f1', 'Member sign in', ''), ('?v=20200101000000', '', '', '')]
        async def link(path, view, title, em, size, base):
            p = await page(b, size); u, land, app = await go(p, base + path, 500); v = await p.evaluate(VIEW); n = f'visitor at /{base}{path} {size[0]}x{size[1]}'
            check(land and u == '/' and v == view and (not v or title in await p.inner_text('#' + v) and await p.evaluate(FITS)) and (view != 'si-f1' or await p.input_value('#si-em') == em) and not p.otp, n + ': ' + (title or 'homepage, no pop-up'), (u, v, p.nav))
            if v == 'si-f1': check(await p.is_visible('#si-jn') == (title == 'Member sign in'), n + ': "New here? Join" only where the person may not have an account yet')
            if 'checkout' in path: r = await p.evaluate("document.getElementById('plans').getBoundingClientRect().top"); check(abs(r) < 90, n + ': back at the plans', r)
            if SHOTS and 'paid' in path: await p.screenshot(path=f'{SHOTS}/paid{len(em)}_{size[0]}x{size[1]}.png')
            if title == 'Payment received':   # the account is made by the payment and can take a moment
                await p.fill('#si-em', 'nobody@x.test'); await p.click('#si-b1'); await p.wait_for_timeout(300); check('No account found' in await p.inner_text('#si-e1'), n + ': another unknown email still gets the usual message', await p.inner_text('#si-e1'))
            await done(p, n)
        for x in LINKS:
            for s in [(320,640),(390,844),(844,390),(1280,800)]: job(link, *x, s, '')
            if x[1] and 'app' not in x[0]: job(link, *x, (390,844), 'join/')
        async def link_in(path):
            p = await page(b, init=AUTH); u, land, app = await go(p, path, 1500); check(app and u == '/join/' and '/join/' + path in p.nav, f'signed in at /{path}: goes to the app with the link intact, then tidy', (u, p.nav)); await done(p, f'signed in /{path}')
        for x in LINKS: job(link_in, x[0])
        async def paidwait():
            p = await page(b); await go(p, '?paid=trial&email=nobody%40x.test', 400); await p.click('#si-b1'); await p.wait_for_timeout(300); check('still being set up' in await p.inner_text('#si-e1') and await p.is_enabled('#si-b1'), 'just paid, account not ready yet: asked to wait, not told there is no account', await p.inner_text('#si-e1')); await done(p, 'just paid')
            p = await page(b); await go(p, '?checkin=1', 400); await p.fill('#si-em', 'a@b.com'); await p.click('#si-b1'); await p.wait_for_selector('#si-f2:not([hidden])'); await code(p); await in_app(p); check('/join/?app=resume&checkin=1' in p.nav and await p.evaluate(URL) == '/join/', 'check-in notification: still checking in after signing in', p.nav); await done(p, 'check-in')
        job(paidwait)
        # ---- links only the app can show, for people who are not signed in
        async def applink(path, text, close):
            for base in ['', 'join/']:
                p = await page(b); u, land, app = await go(p, base + path, 900); t = await p.inner_text('#app') + await p.inner_text('#sheetIn') if app else ''
                check(app and u.startswith('/join/') and text in t and (close or path in u), f'/{base}{path[:26]} opens in the app signed out', (u, t))
                if close: await p.click('#sheet .xbtn'); await p.wait_for_url(B); await p.wait_for_timeout(300); u, land, app = await at(p); check(land and u == '/' and await p.evaluate(VIEW) == '', f'/{base}{path[:26]}: closing it leads to the homepage', u)
                await done(p, f'/{base}{path[:26]}')
        for x in [('#super', 'Super login', 1), ('#error=access_denied&error_description=x', 'That link did not work', 1), ('#message=Confirm+link+accepted', 'One more step', 1), ('#/waiver/deadbeefdeadbeefdeadbeef', 'Sign your waiver', 0), ('#/optout/' + 'a'*32, 'unsubscribed', 0)]: job(applink, *x)
        async def hashes():
            p = await page(b); await go(p, '', 300); await p.evaluate("location.hash='#super'"); await p.wait_for_url('**/join/**'); await p.wait_for_selector('#superlogin'); check(True, '#super typed on the open homepage opens the super login')
            await p.fill('#sp-pw', 'wrong'); await done(p, '#super on the homepage')
            p = await page(b); await go(p, '', 300); await p.click('.cta a[href="#plans"]'); await p.wait_for_timeout(200); u, land, app = await at(p); check(land and u == '/#plans', 'See memberships stays on the homepage', u); await done(p, 'See memberships')
        job(hashes)
        # ---- the legal pages, linked from the create account pop-up: own tab, what was typed is still there after closing it
        async def legal(k, title, size):
            p = await page(b, size); await go(p, '', 300); await p.click('nav a[data-join]'); await p.fill('#jn-nm', 'Sam Lee')
            async with p.expect_popup() as pi: await p.click(f'.mlegal a[href*="{k}"]')
            q = await pi.value; await q.wait_for_selector('#app [data-act=legalclose]'); t = await q.inner_text('#main'); o = await q.evaluate("document.documentElement.scrollWidth<=innerWidth")
            check(title in t and len(t) > 1500 and o, f'{k} {size[0]}x{size[1]}: opens signed out', t[:200])
            if SHOTS: await q.screenshot(path=f'{SHOTS}/legal_{k}_{size[0]}x{size[1]}.png')
            try: await q.click('[data-act=legalclose]'); await q.wait_for_event('close', timeout=2500) if not q.is_closed() else None
            except Exception: pass
            check(q.is_closed() and await p.evaluate(VIEW) == 'jn-f' and await p.input_value('#jn-nm') == 'Sam Lee', f'{k} {size[0]}x{size[1]}: Close goes back to the pop-up as it was', (q.is_closed(), None if q.is_closed() else q.url)); await done(p, k)
        for s in [(320,640),(390,844),(844,390),(1280,800)]:
            for x in [('terms', 'Terms of Service'), ('privacy', 'Privacy Policy'), ('waiver', 'Liability Waiver')]: job(legal, *x, s)
        async def legalback():
            p = await page(b); await go(p, '#plans', 300); await go(p, 'join/?legal=terms', 700); await p.click('[data-act=legalclose]'); await p.wait_for_timeout(600); u, land, app = await at(p); check(land and u == '/#plans', 'legal page in the same tab: Close goes back', u); await done(p, 'legal back')
        job(legalback)
        # ---- the logo screen: never in a browser, only at launch in the Home Screen app
        async def boot(n, init, path, want):
            p = await page(b, init=BOOT + init); await go(p, path, 900); seen = await p.evaluate('window.__boot'); await p.wait_for_timeout(2400)
            check(bool(seen) == want and await p.locator('#boot').count() == 0, f'logo screen, {n}: ' + ('at launch, gone within 3 seconds' if want else 'never'), seen); await done(p, f'logo screen, {n}')
        DEMO = 'join/index.html?as=u1'
        for x in [('visitor', '', '', False), ('visitor at /join', '', 'join', False), ('signed-in browser', AUTH, '', False), ('sample login', '', DEMO, False), ('waiver link', '', 'join/#/waiver/deadbeefdeadbeefdeadbeef', False), ('#super', '', '#super', False), ('Home Screen app', STAND + AUTH, 'join/', True), ('Home Screen app, just signed in', STAND + AUTH, 'join/?app=resume', False), ('Home Screen app, signed out', STAND, 'join/', False)]: job(boot, *x)
        # ---- sample logins on beta, and signing out
        async def sample(who, label):
            p = await page(b); await go(p, '', 300); await p.click('#open-si'); await p.click(f'#testbox >> text={label}'); await in_app(p); u, land, app = await at(p); check(app and u == '/join/' and await p.evaluate(ME) == who, f'sample login {label} opens the app', (u, await p.evaluate(ME)))
            u, land, app = await go(p, 'join/'); check(app and u == '/join/' and await p.evaluate(ME) == who, f'sample login {label}: still in after a reload', u)
            await p.evaluate(OUT); await p.wait_for_url(B); await p.wait_for_timeout(300); check(await p.evaluate(VIEW) == '' and await p.evaluate(ME) == '', f'sample login {label}: signing out leads to the homepage')
            u, land, app = await go(p, 'join/'); check(land and await p.evaluate(VIEW) == 'jn-f', f'sample login {label}: signed out, /join/ is the homepage again', u); await done(p, f'sample login {label}')
        for x in [('coach', 'Coach Kwan'), ('admin', 'Webmaster'), ('u1', 'Test client')]: job(sample, *x)
        async def signout():
            for n, init in [('browser', ''), ('Home Screen app', STAND)]:
                p = await page(b, init=init, once=AUTH); await go(p, '', 300); await in_app(p); ok = await p.evaluate(ME) == 'u'; await p.evaluate(OUT); await p.wait_for_url(B, timeout=6000); await p.wait_for_timeout(300); u, land, app = await at(p)
                check(ok and land and u == '/' and await p.evaluate(SESS) == '' and await p.evaluate(ME) == '' and await p.evaluate(VIEW) == '', f'{n}: signing out leads to the homepage', (ok, u, await p.evaluate(SESS))); await done(p, f'{n} sign out')
            p = await page(b, once=OLD); p.refresh = 400; u, land, app = await go(p, '', 1500); check(land and u == '/' and await p.evaluate(VIEW) == 'si-f1' and await p.evaluate(SESS) == '', 'a saved sign-in that no longer works: homepage with Sign in open', (u, p.nav)); await done(p, 'dead sign-in')
            p = await page(b, once=OLD); p.refresh = 0; u, land, app = await go(p, '', 1500); check(app and u == '/join/' and await p.is_visible('[data-act=reopen]') and await p.evaluate(SESS) != '', 'no connection: asked to try again, still signed in', u)
            p.refresh = 200; await p.click('[data-act=reopen]'); await in_app(p); check(await p.evaluate(ME) == 'u' and '"at":"x2"' in await p.evaluate(SESS), 'Try again opens the account'); await done(p, 'no connection')
        job(signout)
        # ---- other pages, service worker, manifest
        async def pages():
            for f, sel, view in [('pay/', 'a[href*="?app="]', 'si-f1'), ('news/', 'nav a[href*="?app="]', 'si-f1'), ('news/', '#joinbox a.btn', 'jn-f')]:
                p = await page(b); await go(p, f, 600); await p.locator(sel).first.click(); await p.wait_for_timeout(700); u, land, app = await at(p); check(land and u == '/' and await p.evaluate(VIEW) == view, f'{f} {sel} opens the pop-up on the homepage', (u, await p.evaluate(VIEW))); await done(p, f'{f} {sel}')
                p = await page(b, init=AUTH); await go(p, f, 600); await p.locator(sel).first.click(); await p.wait_for_timeout(1200); u, land, app = await at(p); check(app and u == '/join/', f'{f} {sel} opens the app for a member', u); await done(p, f'{f} {sel} member')
            # service worker keeps the root scope, so phones already getting notifications stay subscribed
            p = await page(b, sw='allow'); await go(p, '', 200); s = await p.evaluate("navigator.serviceWorker.register('sw.js').then(r=>r.scope+' '+(r.active||r.waiting||r.installing).scriptURL)"); check(s == B + ' ' + B + 'sw.js', 'service worker is still /sw.js for the whole site', s)
            m = await p.evaluate("fetch('manifest.json').then(r=>r.json())"); check(m['start_url'] == 'join/' and m['scope'] == './' and m['id'] == '/', 'manifest', m); await p.context.close()
        job(pages)
        async def sweep(w, h, n, path):
            p = await page(b, (w, h)); await go(p, path, 1100)
            o = await p.evaluate("document.documentElement.scrollWidth-innerWidth"); img = await p.evaluate("[...document.images].every(i=>i.complete&&i.naturalWidth>0)")
            check(o <= 0 and img and not p.errs and not p.missing, f'{n} {w}x{h}: fits, images load, no errors', (o, img, p.errs, p.missing))
            if SHOTS: await p.screenshot(path=f'{SHOTS}/{n}_{w}x{h}.png')
            await p.context.close()
        for w, h in SIZES:
            for x in [('home', ''), ('app', DEMO), ('join-link', 'join/')]: job(sweep, w, h, *x)
        await asyncio.gather(*jobs); await b.close()
    print('RESULT', 'FAIL' if bad else 'PASS', f'{total - bad}/{total}')
asyncio.run(main()); raise SystemExit(1 if bad else 0)
