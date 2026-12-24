# Turnstile token goes with every code request (app sign-in + landing popup). Mocks Turnstile and Supabase.
import asyncio, json
from playwright.async_api import async_playwright
STUB = "window.turnstile={n:0,render:function(el,o){this.n++;var t='tok'+this.n;setTimeout(function(){o.callback(t)},20);return 'w'+this.n},remove:function(){}};"
async def run(b, w, h, url, setup, label):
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
    print(label, w, 'otp calls:', len(bodies), 'tokens:', toks, 'unique:', len(set(toks)) == len(toks) and None not in toks, 'errs:', errs)
    await pg.screenshot(path=f'/tmp/cap_{label}_{w}.png'); await ctx.close()
async def landing(pg):
    await pg.evaluate("localStorage.clear()"); await pg.evaluate('BM_SIGNIN()'); await pg.fill('#si-em', 'a@b.com'); await pg.click('#si-b1')
async def app(pg):
    await pg.evaluate("localStorage.clear()")
    await pg.evaluate("go && 0") if False else None
    await pg.wait_for_timeout(2300)
    await pg.evaluate("document.querySelector('[data-act=\"signin\"],[data-act=signin]') && document.querySelector('[data-act=\"signin\"],[data-act=signin]').click()")
    await pg.wait_for_selector('form#signin input[name=email]', timeout=5000)
    await pg.fill('form#signin input[name=email]', 'a@b.com'); await pg.keyboard.press('Enter')
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/opt/pw-browsers/chromium')
        for w, h in [(320, 640), (390, 844), (1280, 800)]:
            await run(b, w, h, 'http://localhost:8773/index.html', landing, 'landing')
        for w, h in [(390, 844), (1280, 800)]:
            try: await run(b, w, h, 'http://localhost:8773/join/index.html?email=a@b.com', app, 'app')
            except Exception as e: print('app', w, 'ERR', str(e)[:150])
        await b.close()
asyncio.run(main())
