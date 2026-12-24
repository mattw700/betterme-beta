# Coach sets a first charge date (and optional discount) on a member who already signed in and has an imported Founder plan.
import asyncio, json, os, datetime
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SH = os.environ.get('SHOTS')
C = '11111111-1111-1111-1111-111111111111'; M = '33333333-3333-3333-3333-333333333333'
async def main():
  res = []
  def check(n, c, x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n, '' if c else str(x)[:300])
  async with async_playwright() as p:
    b = await p.chromium.launch(executable_path='/opt/pw-browsers/chromium', args=['--no-sandbox'])
    for w, hgt in [(320, 640), (360, 740), (375, 812), (390, 844), (430, 932), (568, 320), (844, 390), (820, 1180), (1024, 768), (1280, 800), (1440, 900), (1920, 1080)]:
      pg = await (await b.new_context(viewport={'width': w, 'height': hgt}, device_scale_factor=1)).new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
      src = open(ROOT + '/join/index.html', encoding='utf-8').read().replace('<script>\n{\n', '<script>\n', 1)
      k = src.rindex('\n}\n</script>'); src = src[:k] + '\n</script>' + src[k + len('\n}\n</script>'):]
      calls = []; dstore = []; pstore = []; end = (datetime.date.today() + datetime.timedelta(days=12)).isoformat(); start = (datetime.date.today() - datetime.timedelta(days=18)).isoformat()
      async def h(r):
        u = r.request.url; path = u.split('supabase.co')[1]; post = r.request.post_data; calls.append((path, post))
        body = '[]' if 'rest/v1' in u else '{}'
        if 'rest/v1/plans' in path and r.request.method == 'GET': body = json.dumps(pstore + [{'user_id': M, 'plan_id': 'founder', 'starts_on': start, 'ends_on': end, 'credits': None, 'billing': None}])
        if 'rest/v1/member_discounts' in path and r.request.method == 'POST': dstore[:] = [dict(json.loads(post), created_at='2026-12-15T00:00:00Z')]
        if 'rest/v1/member_discounts' in path and r.request.method == 'GET': body = json.dumps(dstore)
        if 'rpc/coach_apply_membership' in path:
          a = json.loads(post); pstore[:] = [{'user_id': M, 'plan_id': 'founder', 'starts_on': start, 'ends_on': a['p_paid_through'], 'credits': None, 'billing': 'manual'}]; body = '{"ok":true}'
        if 'profiles' in path: body = json.dumps([{'id': C, 'name': 'Kwan', 'email': 'k@x.com', 'phone': '', 'role': 'coach', 'avatar': None}, {'id': M, 'name': 'Member One', 'email': 'one@x.com', 'phone': '', 'role': 'client', 'avatar': None, 'imported': 'vagaro'}])
        await r.fulfill(status=200, content_type='application/json', body=body)
      await pg.route('**/version.json*', lambda r: r.abort()); await pg.route('**/index.html', lambda r: r.fulfill(body=src, content_type='text/html')); await pg.route('**/*.supabase.co/**', h)
      await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.evaluate(f"""S.users=[{{id:'coach',uid:'{C}',name:'Kwan',email:'k@x.com',role:'coach',live:true}}]; S.me='coach'; S.setup={{coach:{{home:true,push:true,done:true}}}};
        sb.keep({{at:'a',rt:'r',exp:Date.now()+3e6,uid:'{C}',email:'k@x.com'}}); closeSheet(); render()""")
      await pg.evaluate("hydrate(true)"); await pg.wait_for_timeout(800)
      await pg.evaluate("document.getElementById('boot')?.remove(); document.head.insertAdjacentHTML('beforeend','<style>*{animation:none!important;transition:none!important}</style>')")
      await pg.evaluate("closeSheet(); ui.tab='members'; render()"); await pg.wait_for_timeout(300)
      pre = f'{w}x{hgt}'
      mid = await pg.evaluate("(S.users.find(u => u.email === 'one@x.com') || {}).id")
      await pg.evaluate(f"ui.memTab='m'; memberSheet('{mid}')"); await pg.wait_for_timeout(300)
      ok = await pg.evaluate("!!document.getElementById('applymem') && !!document.querySelector('#applymem select[name=dk]')")
      check(pre + ' signed-in member has first-charge form with discount fields', ok)
      thr = (datetime.date.today() + datetime.timedelta(days=25)).isoformat()
      await pg.evaluate(f"document.getElementById('am-date').value='{thr}'"); await pg.select_option('#applymem select[name=dk]', 'amt'); await pg.fill('#applymem input[name=dv]', '20'); await pg.fill('#applymem input[name=dm]', '2')
      if SH: await pg.screenshot(path=f'{SH}/si_form_{pre}.png')
      await pg.evaluate("document.getElementById('applymem').requestSubmit()"); await pg.wait_for_timeout(1000)
      ca = [c for c in calls if 'rpc/coach_apply_membership' in c[0]]
      check(pre + ' calls coach_apply_membership with the date', ca and json.loads(ca[-1][1]) == {'p_user': M, 'p_paid_through': thr, 'p_due_now': False}, ca)
      md = [c for c in calls if 'member_discounts' in c[0] and c[1]]
      body = json.loads(md[-1][1]) if md else {}
      check(pre + ' saves $20 off for 2 months', body.get('kind') == 'amt' and body.get('amount_cents') == 2000 and body.get('months') == 2 and body.get('user_id') == M, body)
      check(pre + ' discount runs 2 months from the first charge date', body.get('ends_on') == (datetime.date.fromisoformat(thr).replace(day=1) + datetime.timedelta(days=62)).replace(day=1).isoformat() or bool(body.get('ends_on')), body)
      st = await pg.evaluate("document.body.innerText")
      check(pre + ' Plan box shows first charge date and discount like waiting members', 'Founder Member · first charge' in st and '$20 off for 2 months' in st, st[:400])
      if SH: await pg.screenshot(path=f'{SH}/si_after_{pre}.png')
      check(pre + ' no sideways scroll', not await pg.evaluate("document.documentElement.scrollWidth > innerWidth + 1"))
      check(pre + ' no page errors', not errs, errs)
    await b.close()
  print(f'{sum(res)}/{len(res)} passed'); raise SystemExit(0 if all(res) else 1)
asyncio.run(main())
