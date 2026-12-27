# The welcome email's button is bettermefitness.app/?email=...: the homepage opens its sign-in pop-up with the email filled in.
import asyncio, subprocess, time, os, json
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SH = os.environ.get('SHOTS')
srv = subprocess.Popen(['python3', '-m', 'http.server', '8792'], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
res = []
def check(n, c, e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('' if c else ' -> ' + str(e)[:300]))
async def page(b, w, h, qs=''):
    pg = await (await b.new_context(viewport={'width': w, 'height': h}, is_mobile=w < 700, has_touch=w < 700, device_scale_factor=2)).new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    await pg.route('**/version.json*', lambda r: r.abort())
    pg.otp = []; pg.rpcs = []
    async def sb(r):
        u = r.request.url
        if '/auth/v1/otp' in u:
            body = json.loads(r.request.post_data or '{}'); pg.otp.append(body)
            if body.get('create_user') is False:
                return await r.fulfill(status=422, content_type='application/json', body='{"msg":"Signups not allowed for otp","error_code":"otp_disabled"}')
            return await r.fulfill(status=200, content_type='application/json', body='{}')
        if '/rpc/is_imported_member' in u:
            em = json.loads(r.request.post_data or '{}').get('p_email'); pg.rpcs.append(em)
            return await r.fulfill(status=200, content_type='application/json', body='true' if em == 'matt@x.test' else 'false')
        await r.fulfill(status=200, content_type='application/json', body='[]')
    await pg.route('**/*.supabase.co/**', sb)
    await pg.goto('http://localhost:8792/' + qs); await pg.wait_for_timeout(500)
    return pg
async def shot(pg, n):
    if SH: os.makedirs(SH, exist_ok=True); await pg.screenshot(path=f'{SH}/{n}.png')
async def run(b, w, h):
    t = f'{w}x{h}: '
    pg = await page(b, w, h, '?email=Matt%40X.test')
    check(t + 'welcome link opens sign-in with email filled', await pg.is_visible('#si-f1') and await pg.input_value('#si-em') == 'matt@x.test' and await pg.text_content('#si-h') == 'Welcome to BetterMe')
    check(t + 'button says Send me a code', await pg.text_content('#si-b1') == 'Send me a code')
    check(t + 'param stripped from address', 'email=' not in pg.url, pg.url)
    check(t + 'no code sent before tap', not pg.otp)
    box = await pg.locator('#simod .mbox').bounding_box(); check(t + 'pop-up fits', box and box['x'] >= 0 and box['x'] + box['width'] <= w + 1 and box['y'] >= 0 and box['y'] + box['height'] <= h + 1, box)
    await shot(pg, f'welcome_{w}x{h}')
    await pg.click('#si-b1'); await pg.wait_for_timeout(600)
    check(t + 'imported email: retry creates login and shows code step', [o.get('create_user') for o in pg.otp] == [False, True] and await pg.is_visible('#si-f2'), pg.otp)
    await shot(pg, f'welcome_code_{w}x{h}')
    await pg.click('#si-x'); await pg.click('#open-si')
    check(t + 'opening Sign in by hand shows the usual words again', await pg.text_content('#si-h') == 'Member sign in' and await pg.text_content('#si-b1') == 'Email me a code')
    # unknown email -> no account message
    pg2 = await page(b, w, h)
    await pg2.click('#open-si'); await pg2.fill('#si-em', ' Nobody@X.test '); await pg2.click('#si-b1'); await pg2.wait_for_timeout(500)
    check(t + 'unknown email still shows No account found', 'No account found' in await pg2.inner_text('#si-e1') and [o.get('create_user') for o in pg2.otp] == [False], pg2.otp)
    # typed with caps/space for imported
    await pg2.click('#si-x'); await pg2.click('#open-si'); await pg2.fill('#si-em', '  MATT@x.test '); await pg2.click('#si-b1'); await pg2.wait_for_timeout(600)
    check(t + 'case/space handled', pg2.rpcs[-1] == 'matt@x.test' and await pg2.is_visible('#si-f2'), pg2.rpcs)
    # bad param ignored
    pg3 = await page(b, w, h, '?email=junk')
    check(t + 'junk email param ignored', not await pg3.is_visible('#simod') and 'email=' not in pg3.url)
    check(t + 'no page errors', not pg.errs and not pg2.errs and not pg3.errs, pg.errs + pg2.errs)
    if w == 390:   # already signed in: the link just opens the app
        pg4 = await page(b, w, h); await pg4.evaluate("localStorage.setItem('betterme-auth-v1',JSON.stringify({at:'x',rt:'y',exp:Date.now()+9e6,uid:'u',email:'a@b.com'}))")
        await pg4.goto('http://localhost:8792/?email=matt%40x.test'); await pg4.wait_for_timeout(1500)
        check(t + 'signed in: the link opens the app, email gone from the address', pg4.url == 'http://localhost:8792/join/' and not pg4.otp and not pg4.errs, (pg4.url, pg4.errs))
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, h in [(320, 640), (360, 740), (375, 812), (390, 844), (430, 932), (568, 320), (812, 375), (768, 1024), (1024, 768), (1280, 800), (1440, 900), (1920, 1080)]:
            await run(b, w, h)
        await b.close()
try: asyncio.run(main())
finally: srv.terminate()
print(f'{sum(res)}/{len(res)} passed'); raise SystemExit(0 if all(res) else 1)
