# Turnstile token goes with every code request (the homepage's Sign in and Join pop-ups). Mocks Turnstile and Supabase.
import asyncio, json
from playwright.async_api import async_playwright
STUB = "window.turnstile={n:0,render:function(el,o){this.n++;var t='tok'+this.n;setTimeout(function(){o.callback(t)},20);return 'w'+this.n},remove:function(){}};"
bad = 0
async def run(b, w, h, url, setup, label):
    global bad
    ctx = await b.new_context(viewport={'width': w, 'height': h}); pg = await ctx.new_page(); errs = []; bodies = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.route('**/challenges.cloudflare.com/**', lambda r: r.fulfill(status=200, content_type='application/javascript', body=STUB))
    await pg.route('**/version.json*', lambda r: r.abort())
    async def sb(r):
        u = r.request.url
        if '/auth/v1/otp' in u:
            bodies.append(json.loads(r.request.post_data))
            d = json.loads(r.request.post_data)
            if d.get('create_user') is False:
                return await r.fulfill(status=422, content_type='application/json', body='{"msg":"Signups not allowed for otp"}')
            return await r.fulfill(status=200, content_type='application/json', body='{}')
        if 'is_imported_member' in u: return await r.fulfill(status=200, content_type='application/json', body='true')
        await r.fulfill(status=200, content_type='application/json', body='[]')
    await pg.route('**/*.supabase.co/**', sb)
    await pg.goto(url); await setup(pg); await pg.wait_for_timeout(1500)
    toks = [x.get('gotrue_meta_security', {}).get('captcha_token') for x in bodies]
    ok = len(bodies) == 2 and len(set(toks)) == 2 and None not in toks and not errs; bad += not ok; print('PASS' if ok else 'FAIL', label, w, 'otp calls:', len(bodies), 'tokens:', toks, 'unique:', len(set(toks)) == len(toks) and None not in toks, 'errs:', errs)
    await pg.screenshot(path=f'/tmp/cap_{label}_{w}.png'); await ctx.close()
async def landing(pg):
    await pg.evaluate("localStorage.clear()"); await pg.click('#open-si'); await pg.fill('#si-em', 'a@b.com'); await pg.click('#si-b1')
async def join(pg):
    await pg.evaluate("localStorage.clear()"); await pg.click('nav >> text=Join'); await pg.fill('#jn-nm', 'Sam Lee'); await pg.fill('#jn-em', 'a@b.com'); await pg.fill('#jn-ph', '9725550142'); await pg.click('#jn-b')
    await pg.wait_for_selector('#si-f2:not([hidden])'); await pg.click('#si-re')   # and once more for a new code
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/opt/pw-browsers/chromium')
        for w, h in [(320, 640), (390, 844), (1280, 800)]:
            await run(b, w, h, 'http://localhost:8773/index.html', landing, 'landing')
        for w, h in [(320, 640), (390, 844), (1280, 800)]:
            await run(b, w, h, 'http://localhost:8773/', join, 'join')
        await b.close()
asyncio.run(main())
print('RESULT', 'FAIL' if bad else 'PASS'); raise SystemExit(1 if bad else 0)
