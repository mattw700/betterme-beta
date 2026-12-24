import asyncio, subprocess, time, os, json
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SH = os.environ.get('SHOTS')
srv = subprocess.Popen(['python3', '-m', 'http.server', '8792'], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
res = []
def check(n, c, e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('' if c else ' -> ' + str(e)[:300]))
SRC = open(ROOT + '/index.html').read().replace('<script>\n{\n', '<script>\n').replace('\n}\n</script>', '\n</script>')
async def page(b, w, h, qs=''):
    pg = await (await b.new_context(viewport={'width': w, 'height': h}, is_mobile=w < 700, has_touch=w < 700, device_scale_factor=2)).new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    await pg.route('**/version.json*', lambda r: r.abort())
    await pg.route('**/index.html', lambda r: r.fulfill(status=200, content_type='text/html', body=SRC))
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
    await pg.goto('http://localhost:8792/index.html'); await pg.evaluate('localStorage.clear()')
    await pg.goto('http://localhost:8792/index.html' + qs); await pg.wait_for_timeout(500)
    await pg.evaluate("document.getElementById('boot')&&document.getElementById('boot').remove()")
    return pg
async def shot(pg, n):
    if SH: os.makedirs(SH, exist_ok=True); await pg.screenshot(path=f'{SH}/{n}.png')
async def run(b, w, h):
    t = f'{w}x{h}: '
    pg = await page(b, w, h, '?email=Matt%40X.test')
    check(t + 'welcome link opens sign-in with email filled', await pg.locator('#signin').count() == 1 and await pg.input_value('#si-email') == 'matt@x.test')
    check(t + 'button says Send me a code', 'Send me a code' in await pg.inner_text('#signin button[type=submit]'))
    check(t + 'param stripped from address', 'email=' not in pg.url, pg.url)
    check(t + 'no code sent before tap', not pg.otp)
    box = await pg.locator('#sheetIn').bounding_box(); check(t + 'sheet fits width', box and box['x'] >= 0 and box['x'] + box['width'] <= w + 1, box)
    await shot(pg, f'welcome_{w}x{h}')
    await pg.click('#signin button[type=submit]'); await pg.wait_for_timeout(500)
    check(t + 'imported email: retry creates login and shows code step', [o.get('create_user') for o in pg.otp] == [False, True] and await pg.locator('#sicode').count() == 1, pg.otp)
    await shot(pg, f'welcome_code_{w}x{h}')
    # unknown email -> no account sheet
    pg2 = await page(b, w, h)
    await pg2.click('button[data-act=signin]'); await pg2.fill('#si-email', ' Nobody@X.test '); await pg2.click('#signin button[type=submit]'); await pg2.wait_for_timeout(500)
    check(t + 'unknown email still shows No account found', 'No account found' in await pg2.inner_text('#sheetIn') and [o.get('create_user') for o in pg2.otp] == [False], pg2.otp)
    # typed with caps/space for imported
    await pg2.evaluate('closeSheet()'); await pg2.click('button[data-act=signin]'); await pg2.fill('#si-email', '  MATT@x.test '); await pg2.click('#signin button[type=submit]'); await pg2.wait_for_timeout(500)
    check(t + 'case/space handled', pg2.rpcs[-1] == 'matt@x.test' and await pg2.locator('#sicode').count() == 1, pg2.rpcs)
    # bad param ignored
    pg3 = await page(b, w, h, '?email=junk')
    check(t + 'junk email param ignored', await pg3.locator('#signin').count() == 0 and 'email=' not in pg3.url)
    check(t + 'no page errors', not pg.errs and not pg2.errs and not pg3.errs, pg.errs + pg2.errs)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/opt/pw-browsers/chromium',args=['--no-sandbox'],)
        for w, h in [(320, 640), (360, 740), (375, 812), (390, 844), (430, 932), (568, 320), (812, 375), (768, 1024), (1024, 768), (1280, 800), (1440, 900), (1920, 1080)]:
            await run(b, w, h)
        await b.close()
try: asyncio.run(main())
finally: srv.terminate()
print(f'{sum(res)}/{len(res)} passed'); raise SystemExit(0 if all(res) else 1)
