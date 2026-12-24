import asyncio, subprocess, time, os
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SH = os.environ.get('SHOTS')
srv = subprocess.Popen(['python3', '-m', 'http.server', '8795'], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
res = []
def check(n, c, e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('' if c else ' -> ' + str(e)[:200]))
SRC = open(ROOT + '/index.html').read().replace('<script>\n{\n', '<script>\n').replace('\n}\n</script>', '\n</script>')
async def mk(b, w, h):
    pg = await (await b.new_context(viewport={'width': w, 'height': h}, is_mobile=w < 700, has_touch=w < 700)).new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    await pg.route('**/version.json*', lambda r: r.abort())
    await pg.route('**/index.html*', lambda r: r.fulfill(status=200, content_type='text/html', body=SRC))
    await pg.route('**/*.supabase.co/**', lambda r: r.fulfill(status=200, content_type='application/json', body='[]'))
    await pg.goto('http://localhost:8795/index.html'); await pg.evaluate('localStorage.clear()'); await pg.reload(); await pg.wait_for_timeout(500)
    await pg.evaluate("document.getElementById('boot')&&document.getElementById('boot').remove()")
    return pg
async def run(b, w, h):
    t = f'{w}x{h}: '
    pg = await mk(b, w, h)
    # --- live checkout carries the promo code
    await pg.evaluate("""S.guideSeen={coach:true,admin:true,u1:true}; S.me='u1'; S.users.find(x=>x.id==='u1').live=true; window._c=[]; sb.authed=(p,o)=>{window._c.push(JSON.parse(o.body)); return Promise.resolve({url:'http://localhost:8795/stripe.html#go'})}; render(); checkoutSheet('pack8')"""); await pg.wait_for_timeout(250)
    check(t + 'checkout has a promo box', await pg.locator('#co-promo').count() == 1)
    ow = await pg.evaluate('document.documentElement.scrollWidth - innerWidth'); check(t + 'no sideways scroll (checkout)', ow <= 0, ow)
    if SH: os.makedirs(SH, exist_ok=True); await pg.screenshot(path=f'{SH}/promo_checkout_{w}x{h}.png')
    await pg.fill('#co-promo', 'spring10'); await pg.click('[data-act=pay]'); await pg.wait_for_timeout(500)
    check(t + 'promo sent with the plan', 'stripe.html' in pg.url, pg.url)
    pg2 = await mk(b, w, h)
    await pg2.evaluate("""S.guideSeen={coach:true,admin:true,u1:true}; S.me='u1'; S.users.find(x=>x.id==='u1').live=true; window._c=[]; sb.authed=(p,o)=>{window._c.push(JSON.parse(o.body)); return new Promise(()=>{})}; render(); checkoutSheet('dropin')"""); await pg2.wait_for_timeout(200)
    await pg2.fill('#co-promo', ' spring10 '); await pg2.click('[data-act=pay]'); await pg2.wait_for_timeout(300)
    c = await pg2.evaluate('window._c'); check(t + 'body = plan + trimmed promo', c and c[0].get('plan') == 'dropin' and c[0].get('promo') == 'spring10', c)
    # --- live challenge fee goes to Stripe
    pg3 = await mk(b, w, h)
    await pg3.evaluate("""S.guideSeen={coach:true,admin:true,u1:true}; S.me='u1'; S.users.find(x=>x.id==='u1').live=true; window._c=[]; sb.authed=(p,o)=>{window._c.push([p,JSON.parse(o.body)]); return Promise.resolve({url:'http://localhost:8795/stripe.html#go'})}; render(); S.challenges.forEach(c=>{c.fee=2500; delete c.entries[S.me]}); window._cid=S.challenges[0].id; chPaySheet(window._cid)""")
    await pg3.wait_for_timeout(250)
    txt = await pg3.inner_text('#sheet')
    check(t + 'challenge sheet: one secure checkout button', 'secure checkout' in txt.lower() and 'Beta' not in txt, txt[:200])
    if SH: await pg3.screenshot(path=f'{SH}/chal_checkout_{w}x{h}.png')
    await pg3.click('[data-act=chpay]'); await pg3.wait_for_timeout(500)
    check(t + 'challenge pay -> create-checkout chal:<id>, then Stripe', 'stripe.html' in pg3.url, pg3.url)
    # --- demo challenge sheet unchanged
    pg4 = await mk(b, w, h)
    await pg4.evaluate("S.guideSeen={coach:true,admin:true,u1:true}; S.me='u1'; S.challenges.forEach(c=>{c.fee=2500; delete c.entries[S.me]}); render(); chPaySheet(S.challenges[0].id)"); await pg4.wait_for_timeout(200)
    check(t + 'demo challenge sheet still simulated', 'Pay with Cash App Pay' in await pg4.inner_text('#sheet'))
    # --- coach promo form: months field
    pg5 = await mk(b, w, h)
    await pg5.evaluate("S.guideSeen={coach:true,admin:true,u1:true}; S.me='coach'; S.promos=[]; render(); promoSheet('')"); await pg5.wait_for_timeout(250)
    check(t + 'promo form shows monthly-payments field', await pg5.locator('#pm-months').is_visible())
    if SH: await pg5.screenshot(path=f'{SH}/promo_form_{w}x{h}.png')
    await pg5.select_option('#pm-kind', 'cr'); await pg5.wait_for_timeout(100)
    check(t + 'hidden for free-class codes', not await pg5.locator('#pm-months').is_visible())
    await pg5.select_option('#pm-kind', 'pct'); await pg5.wait_for_timeout(100)
    await pg5.fill('#pm-code', 'SPRING50'); await pg5.fill('#pm-val', '50'); await pg5.fill('#pm-months', '3')
    await pg5.click('#promoform button[type=submit]'); await pg5.wait_for_timeout(300)
    pr = await pg5.evaluate("(S.promos||[]).find(p=>p.code==='SPRING50')")
    check(t + 'months saved (demo)', pr and pr.get('months') == 3 and pr.get('pct') == 50, pr)
    await pg5.evaluate("render(); ui.tab='shop'; render()")
    pg5b = await mk(b, w, h)
    await pg5b.evaluate("S.guideSeen={coach:true,admin:true,u1:true}; S.me='coach'; S.promos=[{id:'a',code:'SPRING50',pct:50,amt:null,cr:null,exp:'',max:null,uses:0,on:true,months:3}]; ui.tab='shop'; render(); try{ ui.kview='money' }catch(e){} render()")
    body = await pg5b.evaluate("document.body.innerText")
    await pg5b.evaluate("promoSheet('a')"); await pg5b.wait_for_timeout(200)
    check(t + 'edit form keeps months', await pg5b.input_value('#pm-months') == '3')
    bad = await pg5.evaluate("document.documentElement.scrollWidth - innerWidth"); check(t + 'no sideways scroll (promo form)', bad <= 0, bad)
    check(t + 'no page errors', not (pg.errs + pg2.errs + pg3.errs + pg4.errs + pg5.errs + pg5b.errs), pg.errs + pg3.errs + pg5.errs)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/opt/pw-browsers/chromium',args=['--no-sandbox'],)
        for w, h in [(320, 640), (360, 740), (375, 812), (390, 844), (430, 932), (768, 1024), (1024, 768), (1280, 800), (1440, 900), (1920, 1080), (844, 390)]: await run(b, w, h)
        await b.close()
    srv.terminate(); print(sum(res), '/', len(res)); raise SystemExit(0 if all(res) else 1)
asyncio.run(main())
