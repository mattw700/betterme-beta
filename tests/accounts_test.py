import asyncio, subprocess, time, os, json
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SH = os.environ.get('SHOTS')
srv = subprocess.Popen(['python3', '-m', 'http.server', '8791'], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
res = []
def check(n, c, e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('' if c else ' -> ' + str(e)[:300]))
SRC = open(ROOT + '/join/index.html').read().replace('<script>\n{\n', '<script>\n').replace('\n}\n</script>', '\n</script>')
async def page(b, w, h):
    pg = await (await b.new_context(viewport={'width': w, 'height': h}, is_mobile=w < 700, has_touch=w < 700, device_scale_factor=2)).new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    await pg.route('**/version.json*', lambda r: r.abort())
    await pg.route('**/index.html*', lambda r: r.fulfill(status=200, content_type='text/html', body=SRC))
    pg.otp = []
    async def sb(r):
        u = r.request.url
        if '/auth/v1/otp' in u:
            body = json.loads(r.request.post_data or '{}'); pg.otp.append(body)
            if body.get('create_user') is False and body.get('email') != 'known@x.test':
                return await r.fulfill(status=422, content_type='application/json', body='{"msg":"Signups not allowed for otp","error_code":"otp_disabled"}')
            return await r.fulfill(status=200, content_type='application/json', body='{}')
        await r.fulfill(status=200, content_type='application/json', body='[]')
    await pg.route('**/*.supabase.co/**', sb)
    await pg.goto('http://localhost:8791/join/index.html'); await pg.evaluate('localStorage.clear()'); await pg.reload(); await pg.wait_for_timeout(500)
    await pg.evaluate("document.getElementById('boot')&&document.getElementById('boot').remove()")
    return pg
async def shot(pg, n):
    if SH: os.makedirs(SH, exist_ok=True); await pg.screenshot(path=f'{SH}/{n}.png')
async def run(b, w, h):
    t = f'{w}x{h}: '; pg = await page(b, w, h)
    # creating an account and signing in are pop-ups on the homepage
    await pg.goto('http://localhost:8791/'); await pg.wait_for_timeout(300); await pg.click('nav >> text=Join'); await pg.wait_for_timeout(200)
    check(t + 'Join pop-up asks for name, email and phone, all required', await pg.is_visible('#jn-f') and await pg.locator('#jn-nm[required],#jn-em[required],#jn-ph[required]').count() == 3 and 'optional' not in (await pg.inner_text('#jn-f')).lower())
    await shot(pg, f'join_{w}')
    await pg.fill('#jn-nm', 'Sam Lee'); await pg.fill('#jn-em', 'sam@x.test'); await pg.click('#jn-b'); await pg.wait_for_timeout(250)
    check(t + 'sign-up without phone is refused', 'phone number' in (await pg.inner_text('#jn-e')).lower() and not pg.otp)
    await pg.fill('#jn-ph', '972-555-0142'); await pg.click('#jn-b'); await pg.wait_for_timeout(500)
    check(t + 'sign-up with phone sends a code that may create the user', pg.otp and pg.otp[-1].get('create_user') is True and pg.otp[-1].get('data') == {'name': 'Sam Lee'} and await pg.is_visible('#si-f2') and 'Welcome, Sam!' in await pg.inner_text('#si-f2'), pg.otp)
    await pg.click('#si-x')
    # unknown email sign-in
    await pg.click('#open-si'); await pg.fill('#si-em', 'nobody@x.test'); await pg.click('#si-b1'); await pg.wait_for_timeout(500)
    check(t + 'sign-in never creates a user', pg.otp[-1].get('create_user') is False, pg.otp)
    check(t + 'unknown email gets a clear message', 'No account found' in await pg.inner_text('#si-e1') and await pg.is_visible('#si-f1'), await pg.inner_text('#si-e1'))
    await shot(pg, f'noaccount_{w}')
    await pg.click('#si-e1 a'); await pg.wait_for_timeout(200)
    check(t + 'join BetterMe opens the Join pop-up with the email filled in', await pg.is_visible('#jn-f') and not await pg.is_visible('#si-f1') and await pg.input_value('#jn-em') == 'nobody@x.test')
    await pg.click('#jn-si'); await pg.wait_for_timeout(200); await pg.fill('#si-em', 'known@x.test'); await pg.click('#si-b1'); await pg.wait_for_timeout(500)
    check(t + 'known email goes to the code step', await pg.is_visible('#si-f2') and 'known@x.test' in await pg.inner_text('#si-f2') and 'Welcome' not in await pg.inner_text('#si-f2'))
    check(t + 'homepage: no sideways scroll', await pg.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
    await pg.goto('http://localhost:8791/join/index.html'); await pg.wait_for_timeout(500)
    # profile: gender + member since + phone edit
    await pg.evaluate("S.guideSeen={coach:true,admin:true}; S.me='u1'; var u=S.users.find(x=>x.id==='u1'); delete u.phone; delete u.gender; u.since='2026-12-03'; ui.tab='profile'; render()"); await pg.wait_for_timeout(300)
    tx = await pg.inner_text('#main')
    check(t + 'profile shows Gender prompt and Member since', 'Gender' in tx and 'Member since' in tx and 'Dec 3, 2026' in tx and 'Needed' in tx.title() or 'NEEDED' in tx.upper(), tx[:400])
    await shot(pg, f'profile_{w}')
    await pg.evaluate("editSheet('u1')"); await pg.wait_for_timeout(250)
    check(t + 'edit has gender picker, phone required', await pg.locator('.gopt').count() == 2 and await pg.locator('#ea-phone[required]').count() == 1)
    await shot(pg, f'edit_{w}')
    await pg.click('#editacct button[type=submit]'); await pg.wait_for_timeout(200)
    check(t + 'saving without phone is refused', 'phone' in (await pg.inner_text('#toast')).lower() and await pg.evaluate("!S.users.find(u=>u.id==='u1').phone"))
    await pg.fill('#ea-phone', '9725550142'); await pg.check("input[name=gender][value=male]"); await pg.click('#editacct button[type=submit]'); await pg.wait_for_timeout(300)
    check(t + 'saved gender and phone', await pg.evaluate("S.users.find(u=>u.id==='u1').gender")=='male' and 'Male' in await pg.inner_text('#main'))
    check(t + 'no sideways scroll', await pg.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
    # home socials
    await pg.evaluate("ui.tab='home'; render()"); await pg.wait_for_timeout(250)
    await shot(pg, f'home_{w}')
    # phone prompt after login for a client without phone
    await pg.evaluate("S.me='u1'; var u=S.users.find(x=>x.id==='u1'); u.phone=''; ui.phoneAsked=false; needPhone()"); await pg.wait_for_timeout(250)
    check(t + 'client without phone is asked for it', 'Add your phone number' in await pg.inner_text('#sheetIn'))
    await shot(pg, f'needphone_{w}'); await pg.evaluate('closeSheet()')
    await pg.evaluate("var u=S.users.find(x=>x.id==='u1'); u.phone=''; ui.phoneAsked=false; ui.tab='profile'; render(); (window.needPhone||function(){editSheet('u1')})()"); await pg.wait_for_timeout(250)
    await shot(pg, f'needphone_{w}'); await pg.evaluate('closeSheet()')
    # coach add member
    await pg.evaluate("S.me='coach'; ui.tab='members'; render()"); await pg.wait_for_timeout(250)
    await pg.click('[data-act=addmember]'); await pg.wait_for_timeout(250)
    await shot(pg, f'addmember_{w}')
    await pg.fill('#am-name', 'Pat Doe'); await pg.fill('#am-email', 'pat@x.test'); await pg.click('#addmem button[type=submit]'); await pg.wait_for_timeout(200)
    check(t + 'add member needs a phone', 'phone' in (await pg.inner_text('#toast')).lower())
    await pg.fill('#am-phone', '2145550000'); await pg.check("input[name=gender][value=female]"); await pg.click('#addmem button[type=submit]'); await pg.wait_for_timeout(300)
    check(t + 'member added with gender and phone', await pg.evaluate("(S.users.find(u=>u.email==='pat@x.test')||{}).gender")=='female' and 'Pat Doe' in await pg.inner_text('#main'))
    check(t + 'webmaster has no Add member button', (await pg.evaluate("S.me='admin'; render(); document.querySelectorAll('[data-act=addmember]').length")) == 0)
    await pg.evaluate("ui.tab='site'; render()"); await pg.wait_for_timeout(200)
    check(t + 'no page errors', not pg.errs, pg.errs); await pg.close()
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        for w, h in [(320, 640), (360, 740), (375, 812), (390, 844), (430, 932), (768, 1024), (1024, 768), (1280, 800), (1440, 900), (1920, 1080), (844, 390)]: await run(b, w, h)
        await b.close()
try: asyncio.run(main())
finally: srv.terminate()
print(f'{sum(res)}/{len(res)} passed')
