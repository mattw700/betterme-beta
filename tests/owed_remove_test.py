# Kwan removes a membership with a payment due: he is asked what happened, and 'Still owed' stays on the member (signed in or not).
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
      st = {'mem': True, 'saved': False, 'pend': True, 'psaved': False}; calls = []; dstore = []; pstore = []; end = (datetime.date.today() - datetime.timedelta(days=1)).isoformat(); start = (datetime.date.today() - datetime.timedelta(days=31)).isoformat()
      async def h(r):
        u = r.request.url; path = u.split('supabase.co')[1]; post = r.request.post_data; calls.append((path, post))
        body = '[]' if 'rest/v1' in u else '{}'
        if 'rest/v1/plans' in path and r.request.method == 'GET': body = json.dumps(pstore + [{'user_id': M, 'plan_id': 'founder', 'starts_on': start, 'ends_on': end, 'credits': None, 'billing': 'manual' if st['mem'] else None}])
        if 'rest/v1/member_discounts' in path and r.request.method == 'POST': dstore[:] = [dict(json.loads(post), created_at='2026-12-15T00:00:00Z')]
        if 'rest/v1/member_discounts' in path and r.request.method == 'GET': body = json.dumps(dstore)
        if 'rpc/list_imported_members' in path: body = json.dumps([{'email': 'old@x.com', 'name': 'Old Client', 'phone': '', 'gender': '', 'member_since': None, 'founder': st['pend'], 'created_at': '2026-12-06T10:00:00Z'}])
        if 'rpc/imported_membership_details' in path: body = json.dumps([{'email': 'old@x.com', 'paid_through': None, 'due_now': True}] if st['pend'] else [])
        if 'rpc/coach_end_plan' in path: st['mem'] = False; st['saved'] = json.loads(post).get('p_owed') == 'owed'; body = '1'
        if 'rpc/coach_settle_owed' in path: st['saved'] = False; body = 'null'
        if 'rpc/set_imported_membership' in path: st['pend'] = False; st['psaved'] = json.loads(post).get('p_resolution') == 'owed'; body = 'null'
        if 'rpc/owed_members' in path:
          o = lambda u, e, s_: {'user_id': u, 'email': e, 'owed_date': end, 'saved': s_}
          body = json.dumps(([o(M, None, False)] if st['mem'] else []) + ([o(M, None, True)] if st['saved'] else []) + ([o(None, 'old@x.com', False)] if st['pend'] else []) + ([o(None, 'old@x.com', True)] if st['psaved'] else []))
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
      js = pg.evaluate; vis = lambda q: js(f"!!document.querySelector('{q}')?.offsetParent"); last = lambda f: next((json.loads(c[1]) for c in reversed(calls) if 'rpc/' + f in c[0]), None)
      async def tap(q): await js(f"document.querySelector('{q}').click()"); await pg.wait_for_timeout(700)
      async def shot(n):
        if SH: await pg.wait_for_timeout(200); await pg.screenshot(path=f'{SH}/{n}_{pre}.png')
      check(pre + ' payment due: Remove membership offered', await vis('#applymem [data-act=endplan]'))
      await tap('#applymem [data-act=endplan]'); await tap('[data-act=endplanok]')
      check(pre + ' nothing removed before an answer', last('coach_end_plan') is None)
      check(pre + ' asks what happened', 'Member One still owes for' in await js("document.body.innerText") and await js("document.querySelectorAll('[data-act=endplanok][data-owed]').length") == 3)
      check(pre + ' the three answers fit on screen', await js("[...document.querySelectorAll('[data-owed]')].every(x => { const r = x.getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth && (r.bottom <= innerHeight || innerHeight < 420); })"))
      await shot('ask'); await tap('[data-owed=owed]')
      check(pre + ' Still owed is sent', last('coach_end_plan') == {'p_user': M, 'p_cancel_future': False, 'p_owed': 'owed'}, last('coach_end_plan'))
      await js("document.querySelectorAll('.toast,#toast').forEach(x => x.style.visibility = 'hidden')")
      check(pre + ' Payment owed note on the profile', await vis('#owednote')); await js("document.getElementById('owednote').scrollIntoView({block:'center'})"); await shot('note')
      check(pre + ' new membership starts as payment due', await js("document.getElementById('am-due').checked"))
      await js("document.getElementById('am-due').click()")
      check(pre + ' a date asks why', await vis('#am-owed'))
      await tap('[data-act=settle]'); check(pre + ' settle sheet has two answers', await js("document.querySelectorAll('[data-owed]').length") == 2); await shot('settle')
      await tap('[data-owed=forgiven]')
      check(pre + ' settled and note gone', last('coach_settle_owed') == {'p_user': M, 'p_email': None, 'p_status': 'forgiven'} and not await vis('#owednote'), last('coach_settle_owed'))
      check(pre + ' then a new membership is normal', not await js("document.getElementById('am-due').checked") and not await vis('#am-owed'))
      await js("closeSheet(); memberSheet('imp:old@x.com')"); await pg.wait_for_timeout(300); await tap('[data-act=rmpendmem]')
      check(pre + ' not signed in: asks first', last('set_imported_membership') is None and 'Old Client still owes' in await js("document.body.innerText"))
      await tap('[data-owed=owed]')
      check(pre + ' not signed in: Still owed is sent and shown', (last('set_imported_membership') or {}).get('p_resolution') == 'owed' and await vis('#owednote'), last('set_imported_membership'))
      check(pre + ' no sideways scroll', not await pg.evaluate("document.documentElement.scrollWidth > innerWidth + 1"))
      check(pre + ' no page errors', not errs, errs)
    await b.close()
  print(f'{sum(res)}/{len(res)} passed'); raise SystemExit(0 if all(res) else 1)
asyncio.run(main())
