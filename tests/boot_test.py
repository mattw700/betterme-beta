# The logo screen belongs to the Home Screen app only (it continues the iPhone's launch picture). A browser never shows it.
import asyncio
from playwright.async_api import async_playwright
bad = 0
def check(ok, n, x=''):
    global bad; bad += not ok; print('PASS' if ok else 'FAIL', n, '' if ok else str(x)[:300])
SEEN = "window.__boot=0;new MutationObserver(()=>{if(document.getElementById('boot'))window.__boot=1}).observe(document,{childList:true,subtree:true});"
STAND = "Object.defineProperty(navigator,'standalone',{get:()=>true});"
B = 'http://localhost:8773/join/'
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        async def page(init):
            ctx = await b.new_context(viewport={'width': 440, 'height': 956}, device_scale_factor=1); pg = await ctx.new_page(); pg.errs = []; pg.on('pageerror', lambda e: pg.errs.append(str(e))); await pg.add_init_script(init)
            await pg.route('**/*.supabase.co/**', lambda r: r.fulfill(status=200, content_type='application/json', body='[]')); await pg.route('**/version.json*', lambda r: r.abort())
            await pg.goto(B + 'index.html'); await pg.evaluate("document.querySelector('[data-act=as][data-u=u1]').click()"); return pg
        # Home Screen app, someone signed in
        pg = await page(SEEN + STAND); await pg.goto(B, wait_until='commit'); await pg.wait_for_timeout(300); await pg.screenshot(path='/tmp/boot_a.png')
        r = await pg.evaluate("(()=>{const b=document.getElementById('boot'),i=b&&b.querySelector('img');if(!i)return null;const r=i.getBoundingClientRect(),c=b.getBoundingClientRect();return [r.width,c.left,c.top,c.width-innerWidth,c.height-innerHeight,getComputedStyle(b).backgroundColor]})()")
        check(r and r[0] > 300 and r[1] == r[2] == 0 and r[3] >= 0 and r[4] >= 0 and r[5] == 'rgb(11, 11, 12)', 'Home Screen app: logo on black covers the screen while it opens', r)
        await pg.wait_for_timeout(1900); await pg.screenshot(path='/tmp/boot_b.png')
        check(await pg.evaluate("!document.getElementById('boot')") and await pg.is_visible('#nav'), 'Home Screen app: gone after about 2 seconds, app is there')
        await pg.reload(wait_until='commit'); await pg.wait_for_timeout(300); check(await pg.evaluate("!!document.getElementById('boot')"), 'Home Screen app: back on the next opening')
        await pg.goto(B + '?v=20200101000000'); check(not await pg.evaluate("window.__boot"), 'Home Screen app: not after an update reload')
        await pg.goto(B + '?app=resume'); check(not await pg.evaluate("window.__boot"), 'Home Screen app: not right after signing in')
        check(not pg.errs, 'Home Screen app: no errors', pg.errs); await pg.context.close()
        # a browser: never
        pg = await page(SEEN); check(not await pg.evaluate("window.__boot"), 'browser, signed out: no logo screen')
        for n, u in [('signed in', ''), ('right after signing in', '?app=resume'), ('after an update reload', '?v=20200101000000'), ('waiver link', '#/waiver/deadbeefdeadbeefdeadbeef')]:
            await pg.goto('about:blank'); await pg.goto(B + u); await pg.wait_for_timeout(200); check(not await pg.evaluate("window.__boot"), f'browser, {n}: no logo screen')
        check(not pg.errs, 'browser: no errors', pg.errs)
        await b.close()
    print('RESULT', 'FAIL' if bad else 'PASS'); raise SystemExit(1 if bad else 0)
asyncio.run(main())
