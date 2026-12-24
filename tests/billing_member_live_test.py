# A signed-in (live) member sees their own purchases in Profile > Billing history; the webmaster never asks for purchases.
import asyncio, json, subprocess, time, os
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SH = os.environ.get('SHOTS')
srv = subprocess.Popen(['python3', '-m', 'http.server', '8797'], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
UID = '33333333-3333-3333-3333-333333333333'; AID = '55555555-5555-5555-5555-555555555555'
res = []
def check(n, c, e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('' if c else ' -> ' + str(e)[:300]))
RAW = open(ROOT + '/join/index.html', encoding='utf-8').read()
SRC = RAW.replace('<script>\n{\n', '<script>\n', 1); k = SRC.rindex('\n}\n</script>'); SRC = SRC[:k] + '\n</script>' + SRC[k + len('\n}\n</script>'):]
def mk(role):
    me = {'client': UID, 'admin': AID, 'super': AID}[role]; calls = []
    async def h(r):
        u = r.request.url; path = u.split('supabase.co')[1]; calls.append(path)
        J = lambda b, s=200: r.fulfill(status=s, content_type='application/json', body=json.dumps(b))
        if '/rest/v1/profiles' in u:
            if role == 'super': return await J([{'id': AID, 'name': 'Super', 'email': 's@x.com', 'phone': '', 'role': 'client', 'super_user': True, 'avatar': None, 'created_at': '2026-12-01T00:00:00+00:00'}, {'id': UID, 'name': 'Kwan Test', 'email': 'k@x.com', 'phone': '', 'role': 'client', 'avatar': None, 'created_at': '2026-12-14T23:48:55+00:00'}])
            return await J([{'id': me, 'name': 'Kwan Test' if role == 'client' else 'Matt', 'email': 'k@x.com', 'phone': '', 'role': role, 'avatar': None, 'created_at': '2026-12-14T23:48:55+00:00'}])
        if '/rest/v1/purchases' in u: return await J([{'id': 'p1', 'user_id': UID, 'plan_id': 'dropin', 'amount_cents': 100, 'method': 'Card', 'created_at': '2026-12-14T23:54:53+00:00'}])
        if '/rest/v1/business_settings' in u: return await J([{'rules': {'cap': 10, 'ahead': 14, 'cutoff': 0, 'credit': 'vagaro', 'trialOnce': True, 'founderOff': 25, 'biz': 'BetterMe', 'email': '', 'phone': ''}, 'prices': {'dropin': 1000}}])
        if '/rest/v1/signatures' in u: return await J([{'doc': d, 'version': '1.0', 'signed_at': '2026-12-05T10:00:00+00:00', 'signed_name': 'x'} for d in ('waiver', 'terms', 'privacy')])
        return await J([])
    return calls, h
async def run(b, role, w, h):
    t = f'{role} {w}x{h}: '
    pg = await (await b.new_context(viewport={'width': w, 'height': h}, is_mobile=w < 700, has_touch=w < 700)).new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    calls, hd = mk(role); uid = UID if role == 'client' else AID
    await pg.route('**/version.json*', lambda r: r.abort()); await pg.route('**/index.html*', lambda r: r.fulfill(body=SRC, content_type='text/html')); await pg.route('**/*.supabase.co/**', hd)
    await pg.goto('http://localhost:8797/join/index.html'); await pg.evaluate('localStorage.clear()'); await pg.reload(); await pg.wait_for_timeout(300)
    await pg.evaluate("ui.pendingSignup=null; sb.keep({at:'a',rt:'r',exp:Date.now()+3e6,uid:'%s',email:'k@x.com'}); finishLogin('k@x.com')" % uid); await pg.wait_for_timeout(1200)
    await pg.evaluate("document.getElementById('boot')&&document.getElementById('boot').remove()")
    if role == 'super': await pg.evaluate('hydrate(true)'); await pg.wait_for_timeout(900)
    q = [c for c in calls if '/rest/v1/purchases' in c]
    if role == 'super': q = q[-1:]
    if role == 'client':
        check(t + 'asks only for own purchases', q and all('user_id=eq.' + UID in c for c in q), q)
        await pg.evaluate("S.guideSeen={coach:true,admin:true,u1:true,[S.me]:true}; closeSheet(); ui.tab='profile'; render(); closeSheet()"); await pg.wait_for_timeout(300)
        txt = await pg.inner_text('body')
        check(t + 'drop-in shows in Billing history', 'Drop-in Class' in txt and '$1' in txt and 'No purchases yet' not in txt, txt[-300:])
        ow = await pg.evaluate('document.documentElement.scrollWidth - innerWidth'); check(t + 'no sideways scroll', ow <= 0, ow)
        if SH: os.makedirs(SH, exist_ok=True); await pg.locator('.bill').first.scroll_into_view_if_needed(); await pg.screenshot(path=f'{SH}/billlive_{w}x{h}.png')
    elif role == 'super':
        check(t + 'super user loads all purchases (coach access)', q and all('user_id=eq.' not in c for c in q), q)
        await pg.evaluate("S.guideSeen={coach:true,admin:true,u1:true}; closeSheet(); const m=S.users.find(x=>x.uid==='%s'); S.me=m.id; ui.tab='profile'; render(); closeSheet()" % UID); await pg.wait_for_timeout(300)
        txt = await pg.inner_text('body')
        check(t + 'View as the member shows their purchase', 'Drop-in Class' in txt and 'No purchases yet' not in txt, txt[-300:])
        if SH: os.makedirs(SH, exist_ok=True); await pg.locator('.bill').first.scroll_into_view_if_needed(); await pg.screenshot(path=f'{SH}/billsuper_{w}x{h}.png')
    else:
        check(t + 'webmaster never asks for purchases', not q, q)
    check(t + 'no page errors', not errs, errs)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, h in [(320, 640), (375, 812), (430, 932), (768, 1024), (1280, 800), (1920, 1080), (844, 390)]: await run(b, 'client', w, h)
        await run(b, 'admin', 390, 844)
        for w, h in [(375, 812), (1280, 800), (2539, 1205)]: await run(b, 'super', w, h)
        await b.close()
    srv.terminate(); print(sum(res), '/', len(res)); raise SystemExit(0 if all(res) else 1)
asyncio.run(main())
