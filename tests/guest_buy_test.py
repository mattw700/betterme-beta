# Buy without an account: landing popup -> create-checkout (mocked), "already a member" path, and the signed-out return from Stripe (the homepage's Payment received pop-up).
# Usage: python3 tests/guest_buy_test.py   (SHOTS=dir for screenshots at every size)
import asyncio, subprocess, time, os, json
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SH = os.environ.get('SHOTS')
srv = subprocess.Popen(['python3', '-m', 'http.server', '8795'], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
res = []
def check(n, c, e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('' if c else ' -> ' + str(e)[:300]))
SIZES = [(320, 640), (360, 740), (375, 812), (390, 844), (430, 932), (568, 320), (844, 390), (820, 1180), (1024, 768), (1280, 800), (1440, 900), (1920, 1080)]
SRC = open(ROOT + '/join/index.html').read().replace('<script>\n{\n', '<script>\n').replace('\n}\n</script>', '\n</script>')
async def landing(b, w, h):
    ctx = await b.new_context(viewport={'width': w, 'height': h}, is_mobile=w < 700, has_touch=w < 700, device_scale_factor=1); pg = await ctx.new_page()
    pg.errs = []; pg.cc = []; pg.otp = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    async def sb(r):
        u = r.request.url; body = json.loads(r.request.post_data or '{}')
        if '/rpc/public_prices' in u: return await r.fulfill(status=200, content_type='application/json', body='{"prices":{"founder":9900,"trial":1999,"dropin":2500,"pack8":9999,"pack12":16500},"founderOff":25}')
        if '/functions/v1/create-checkout' in u:
            pg.cc.append(body); em = body['guest']['email']
            if body.get('promo') == 'NOPE': return await r.fulfill(status=400, content_type='application/json', body='{"error":"That code isn\'t valid."}')
            if em == 'member@x.test': return await r.fulfill(status=409, content_type='application/json', body='{"error":"You already have a BetterMe account. Sign in to buy.","signin":true}')
            return await r.fulfill(status=200, content_type='application/json', body='{"url":"http://localhost:8795/stripe_stub.html"}')
        if '/auth/v1/otp' in u: pg.otp.append(body); return await r.fulfill(status=200, content_type='application/json', body='{}')
        await r.fulfill(status=200, content_type='application/json', body='[]')
    await pg.route('**/*.supabase.co/**', sb)
    await pg.route('**/challenges.cloudflare.com/**', lambda r: r.abort())
    await pg.route('**/fonts.googleapis.com/**', lambda r: r.abort())
    await pg.route('**/stripe_stub.html', lambda r: r.fulfill(status=200, content_type='text/html', body='<h1>stripe</h1>'))
    await pg.goto(f'http://localhost:8795/index.html'); await pg.wait_for_timeout(500)
    return pg
async def type2(pg, v):
    await pg.click('#by-em2'); await pg.keyboard.press('Control+A'); await pg.keyboard.press('Delete')
    await pg.keyboard.type(v, delay=15)
V2 = "document.getElementById('by-em2').textContent"
SET = "document.getElementById('by-em2').textContent='new@person.com'"
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/opt/pw-browsers/chromium', args=['--no-sandbox'])
        for w, h in SIZES:
            pg = await landing(b, w, h); tag = f'{w}x{h}'
            check(tag + ' 5 buy buttons', await pg.locator('[data-buy]').count() == 5)
            check(tag + ' no sideways scroll', await pg.evaluate('document.documentElement.scrollWidth<=innerWidth'))
            await pg.locator('[data-buy="trial"]').scroll_into_view_if_needed(); await pg.locator('[data-buy="trial"]').click(); await pg.wait_for_timeout(250)
            check(tag + ' popup shows plan+price', await pg.evaluate("document.getElementById('by-plan').textContent=='5 Day Intro Trial' && document.getElementById('by-price').textContent=='$19.99'"))
            r = await pg.evaluate("""()=>{const m=document.querySelector('#bymod .mbox').getBoundingClientRect();return {l:m.left>=0,r:m.right<=innerWidth,t:m.top>=0,b:m.bottom<=innerHeight+1,btn:document.getElementById('by-b').getBoundingClientRect().height}}""")
            check(tag + ' popup fits', r['l'] and r['r'] and r['t'], r)
            check(tag + ' button >=44px', r['btn'] >= 44, r)
            if SH: await pg.screenshot(path=f'{SH}/buy_{tag}.png')
            if (w, h) == (375, 812):
                await pg.fill('#by-em', 'new@person.com')
                await pg.fill('#by-em2', 'new@person.com')   # what autofill does: the whole value at once
                check('autofilled confirm is cleared', await pg.evaluate(V2) == '' and 'by hand' in await pg.inner_text('#by-e'))
                ok = await pg.evaluate("(()=>{const e=new ClipboardEvent('paste',{cancelable:true,bubbles:true});return !document.getElementById('by-em2').dispatchEvent(e)})()")
                check('paste into confirm is blocked', ok)
                check('first email can autofill, second is not an input AutoFill can see', await pg.evaluate("document.getElementById('by-em').autocomplete==='email' && document.getElementById('by-em2').tagName==='DIV' && document.getElementById('by-em2').isContentEditable && document.querySelectorAll('#by-f input[type=email],#by-f input[inputmode=email]').length===1"))
                await pg.click('#by-em2'); await pg.keyboard.type('new@person.com'); await pg.wait_for_timeout(300)
                check('fill disguised as very fast typing: dropped', await pg.evaluate(V2) == '' and 'by hand' in await pg.inner_text('#by-e'), await pg.evaluate(V2))
                if SH: await pg.screenshot(path=f'{SH}/buy_byhand.png')
                # iPhone autofill, as seen on Matt's phone: the value lands with no event, or comes back after it was cleared
                await pg.evaluate("document.getElementById('by-em').focus(); document.getElementById('by-em').value='new@person.com'; document.getElementById('by-em2').textContent='new@person.com'")
                await pg.click('#by-b'); await pg.wait_for_timeout(100)
                check('silent fill + instant submit never reaches checkout', not pg.cc and await pg.evaluate(V2) == '' and 'by hand' in await pg.inner_text('#by-e'), pg.cc)
                await pg.evaluate("document.getElementById('by-em').focus(); document.getElementById('by-em2').textContent='new@person.com'"); await pg.wait_for_timeout(400)
                check('silent fill is cleared by itself', await pg.evaluate(V2) == '')
                await pg.evaluate("(()=>{const e=document.getElementById('by-em2');let n=0;const t=setInterval(()=>{e.textContent='new@person.com';e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}));if(++n>8)clearInterval(t)},50)})()"); await pg.wait_for_timeout(1000)
                check('refilled again and again: still cleared', await pg.evaluate(V2) == '')
                await type2(pg, 'new@per'); await pg.evaluate("(()=>{const e=document.getElementById('by-em2');e.textContent='new@person.com';e.dispatchEvent(new Event('input',{bubbles:true}))})()"); await pg.wait_for_timeout(300)
                check('half typed then filled: back to what was typed', await pg.evaluate(V2) == 'new@per')
                await type2(pg, 'new@person.con'); await pg.evaluate("(()=>{const e=document.getElementById('by-em2');e.textContent='new@person.com';e.dispatchEvent(new Event('input',{bubbles:true}))})()"); await pg.click('#by-b'); await pg.wait_for_timeout(300)
                check('typo then autofill: not accepted', await pg.evaluate(V2) == 'new@person.con' and not pg.cc, pg.cc)
                await type2(pg, 'nex'); await pg.keyboard.press('Backspace'); await pg.keyboard.type('w@person.com', delay=15); await pg.wait_for_timeout(300)
                check('typing with a correction is kept', await pg.evaluate(V2) == 'new@person.com')
                await pg.fill('#by-em', 'bad'); await type2(pg, 'bad'); await pg.click('#by-b'); await pg.wait_for_timeout(150)
                check('bad email message', 'valid email' in await pg.inner_text('#by-e'))
                await pg.fill('#by-em', 'new@person.com'); await type2(pg, 'new@persn.com'); await pg.click('#by-b'); await pg.wait_for_timeout(150)
                check('mismatch message', 'do not match' in await pg.inner_text('#by-e') and not pg.cc)
                await type2(pg, ' New@Person.com '); await pg.fill('#by-pc', 'nope'); await pg.click('#by-b'); await pg.wait_for_timeout(400)
                check('bad promo code: message in the popup, button back', "isn't valid" in await pg.inner_text('#by-e') and await pg.is_enabled('#by-b') and pg.cc[-1]['promo'] == 'NOPE', pg.cc)
                if SH: await pg.screenshot(path=f'{SH}/buy_badpromo.png')
                await pg.fill('#by-pc', ' ten '); pg.cc.clear(); await pg.click('#by-b'); await pg.wait_for_timeout(600)
                check('create-checkout called with plan + email + code', pg.cc == [{'plan': 'trial', 'promo': 'TEN', 'guest': {'email': 'new@person.com'}}], pg.cc)
                check('redirected to Stripe', 'stripe_stub' in pg.url, pg.url)
                await pg.go_back(); await pg.wait_for_timeout(500)
                # drop-in from the small cards
                await pg.locator('[data-buy="dropin"]').scroll_into_view_if_needed(); await pg.locator('[data-buy="dropin"]').click()
                check('drop-in price', await pg.evaluate("document.getElementById('by-price').textContent=='$25'"))
                await pg.click('#by-x'); await pg.wait_for_timeout(150)
                check('close', not await pg.evaluate("document.getElementById('bymod').classList.contains('open')"))
                # existing member
                await pg.locator('[data-buy="founder"]').scroll_into_view_if_needed(); await pg.locator('[data-buy="founder"]').click()
                check('founder price per month', await pg.evaluate("document.getElementById('by-price').textContent=='$99 /mo'"))
                await pg.fill('#by-em', 'member@x.test'); await type2(pg, 'member@x.test'); await pg.click('#by-b'); await pg.wait_for_timeout(500)
                check('already a member panel', await pg.evaluate("!document.getElementById('by-have').hidden && document.getElementById('by-f').hidden && document.getElementById('by-hem').textContent=='member@x.test'"))
                if SH: await pg.screenshot(path=f'{SH}/buy_member_{tag}.png')
                await pg.click('#by-go'); await pg.wait_for_timeout(300)
                check('sign-in popup opens prefilled', await pg.evaluate("document.getElementById('simod').classList.contains('open') && document.getElementById('si-em').value=='member@x.test'"))
                await pg.click('#si-b1'); await pg.wait_for_timeout(500)
                check('code requested', len(pg.otp) == 1 and pg.otp[0]['email'] == 'member@x.test' and pg.otp[0]['create_user'] is False, pg.otp)
            check(tag + ' no page errors', not pg.errs, pg.errs)
            await pg.context.close()
        # signed-out return from Stripe: the homepage opens a Payment received pop-up, ready to send a code
        for w, h in SIZES:
            ctx = await b.new_context(viewport={'width': w, 'height': h}, is_mobile=w < 700, has_touch=w < 700); pg = await ctx.new_page(); pg.errs = []; pg.otp = []; tag = f'{w}x{h} paid'
            pg.on('pageerror', lambda e: pg.errs.append(str(e)))
            async def sb(r):
                if '/auth/v1/otp' in r.request.url:   # the account is still being made at first, then it is there
                    pg.otp.append(json.loads(r.request.post_data)); first = len(pg.otp) == 1
                    return await r.fulfill(status=422 if first else 200, content_type='application/json', body='{"msg":"Signups not allowed for otp"}' if first else '{}')
                await r.fulfill(status=200, content_type='application/json', body='[]')
            await pg.route('**/*.supabase.co/**', sb); await pg.route('**/challenges.cloudflare.com/**', lambda r: r.abort()); await pg.route('**/fonts.googleapis.com/**', lambda r: r.abort())
            await pg.goto('http://localhost:8795/?paid=trial&email=New%40Person.com'); await pg.wait_for_timeout(500)
            t = await pg.inner_text('#simod .mbox')
            check(f'{tag}: pop-up says so, email filled in', await pg.is_visible('#si-f1') and 'Payment received' in t and 'We made your BetterMe account' in t and await pg.input_value('#si-em') == 'new@person.com', t)
            check(f'{tag}: url cleaned', await pg.evaluate("location.pathname+location.search") == '/', pg.url)
            r = await pg.evaluate("(()=>{const m=document.querySelector('#simod .mbox').getBoundingClientRect();return [m.left,m.top,m.right-innerWidth,m.bottom-innerHeight,document.documentElement.scrollWidth-innerWidth]})()")
            check(f'{tag}: pop-up fits, no sideways scroll', r[0] >= 0 and r[1] >= 0 and r[2] <= 0 and r[3] <= 1 and r[4] <= 0, r)
            if SH: await pg.screenshot(path=f'{SH}/paid_{w}x{h}.png')
            await pg.click('#si-b1'); await pg.wait_for_timeout(400)
            check(f'{tag}: account not ready yet, clear message', 'still being set up' in await pg.inner_text('#si-e1') and await pg.is_enabled('#si-b1') and pg.otp[0]['create_user'] is False, await pg.inner_text('#si-e1'))
            await pg.click('#si-b1'); await pg.wait_for_timeout(400)
            check(f'{tag}: then the code step', await pg.is_visible('#si-f2') and 'new@person.com' in await pg.inner_text('#si-f2') and pg.otp[-1]['create_user'] is False, pg.otp)
            check(f'{tag}: no page errors', not pg.errs, pg.errs)
            await ctx.close()
        pg = await (await b.new_context(viewport={'width': 375, 'height': 812})).new_page(); await pg.route('**/*.supabase.co/**', lambda r: r.fulfill(status=200, content_type='application/json', body='[]')); await pg.route('**/fonts.googleapis.com/**', lambda r: r.abort())
        await pg.goto('http://localhost:8795/?paid=founder'); await pg.wait_for_timeout(400); t = await pg.inner_text('#simod .mbox')
        check('paid in another browser: Payment received, sign in to see the plan', 'Payment received' in t and 'Sign in to see your plan' in t and await pg.input_value('#si-em') == '' and pg.url == 'http://localhost:8795/', t)
        await pg.goto('http://localhost:8795/?checkout=cancelled'); await pg.wait_for_timeout(500)
        check('checkout cancelled: back at the plans, no pop-up', not await pg.is_visible('#simod') and pg.url == 'http://localhost:8795/' and abs(await pg.evaluate("document.getElementById('plans').getBoundingClientRect().top")) < 200, pg.url)
        await pg.context.close()
        # app: member signs in on the landing page, then lands on that plan's checkout (waiver first when unsigned)
        for sg in (True, False):
            pg = await (await b.new_context(viewport={'width': 375, 'height': 812}, is_mobile=True, has_touch=True)).new_page()
            await pg.route('**/version.json*', lambda r: r.abort()); await pg.route('**/index.html*', lambda r: r.fulfill(status=200, content_type='text/html', body=SRC))
            async def sb(r):
                u = r.request.url; j = []
                if '/profiles?id=eq.' in u: j = [{'id': 'uid1', 'name': 'Pat Lee', 'email': 'm@x.test', 'phone': '5125550123', 'role': 'client', 'avatar': '', 'created_at': '2026-12-01T00:00:00Z'}]
                elif '/auth/v1/user' in u: j = {'id': 'uid1', 'email': 'm@x.test'}
                elif '/signatures' in u and sg: j = [{'user_id': 'uid1', 'doc': d, 'version': v, 'signed_name': 'Pat Lee', 'signed_at': '2026-12-01T00:00:00Z', 'created_at': '2026-12-01T00:00:00Z'} for d, v in pg.legal.items()]
                await r.fulfill(status=200, content_type='application/json', body=json.dumps(j))
            await pg.route('**/*.supabase.co/**', sb); pg.legal = {}
            await pg.goto('http://localhost:8795/join/index.html'); pg.legal = await pg.evaluate("({waiver:LEGAL.waiver.v,terms:LEGAL.terms.v,privacy:LEGAL.privacy.v})")
            await pg.evaluate("localStorage.clear(); localStorage.setItem('betterme-auth-v1', JSON.stringify({at:'a',rt:'r',exp:Date.now()+36e5,uid:'uid1',email:'m@x.test'}))")
            await pg.goto('http://localhost:8795/join/index.html?app=resume&buy=pack8&promo=TEN'); await pg.wait_for_timeout(3000)
            t = await pg.evaluate("document.getElementById('sheetIn').innerText")
            if sg: check('signed member lands on 8-class checkout, code filled in', 'Checkout' in t and '8 Class Package' in t and await pg.input_value('#co-promo') == 'TEN' and 'promo' not in pg.url, t)
            else:
                check('unsigned member sees the waiver first', await pg.evaluate("ui.sheetKind==='sign' && typeof ui.afterSign==='function'"), t)
                await pg.evaluate("{const n=ui.afterSign; ui.afterSign=null; closeSheet(); n()}"); await pg.wait_for_timeout(500)
                check('then the 8-class checkout, code filled in', '8 Class Package' in await pg.evaluate("document.getElementById('sheetIn').innerText") and await pg.input_value('#co-promo') == 'TEN')
            await pg.context.close()
        await b.close()
asyncio.run(main()); srv.kill()
print(f'{sum(res)}/{len(res)} passed'); raise SystemExit(0 if all(res) else 1)
