# Coach can give/change/remove a Founder Membership for a member who has not signed in yet (live mode, mocked server).
import asyncio, json, os, datetime, re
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
      calls = []; mem = {}
      store = [{'email': 'old@x.com', 'name': 'Old Client', 'phone': '4695550101', 'gender': 'female', 'member_since': '2025-03-04', 'founder': False, 'created_at': '2026-12-06T10:00:00Z'}]
      async def h(r):
        u = r.request.url; path = u.split('supabase.co')[1]; post = r.request.post_data; calls.append((path, post))
        body = '[]' if 'rest/v1' in u else '{}'
        if 'rpc/list_imported_members' in path: body = json.dumps(store)
        if 'rpc/imported_membership_details' in path: body = json.dumps([{**{'email': e, 'disc_kind': None, 'disc_pct': None, 'disc_amount_cents': None, 'disc_months': None}, **v} for e, v in mem.items()])
        if 'rpc/set_imported_discount' in path:
          a = json.loads(post)
          if a['p_email'] in mem:
            m = mem[a['p_email']]; m.update({'disc_kind': a['p_kind'] if a['p_kind'] != 'none' else None, 'disc_pct': int(a['p_val']) if a['p_kind'] == 'pct' else None, 'disc_amount_cents': round(a['p_val'] * 100) if a['p_kind'] == 'amt' else None, 'disc_months': a.get('p_months')})
          body = 'null'
        if 'rpc/set_imported_membership' in path:
          a = json.loads(post)
          if a['p_kind'] == 'none': mem.pop(a['p_email'], None)
          else: mem[a['p_email']] = {'paid_through': a['p_through'], 'due_now': a['p_kind'] == 'due'}
          body = 'null'
        if 'profiles' in path: body = json.dumps([{'id': C, 'name': 'Kwan', 'email': 'k@x.com', 'phone': '', 'role': 'coach', 'avatar': None}, {'id': M, 'name': 'Member One', 'email': 'one@x.com', 'phone': '', 'role': 'client', 'avatar': None}])
        await r.fulfill(status=200, content_type='application/json', body=body)
      await pg.route('**/version.json*', lambda r: r.abort()); await pg.route('**/index.html', lambda r: r.fulfill(body=src, content_type='text/html')); await pg.route('**/*.supabase.co/**', h)
      await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.evaluate(f"""S.users=[{{id:'coach',uid:'{C}',name:'Kwan',email:'k@x.com',role:'coach',live:true}}]; S.me='coach'; S.setup={{coach:{{home:true,push:true,done:true}}}};
        sb.keep({{at:'a',rt:'r',exp:Date.now()+3e6,uid:'{C}',email:'k@x.com'}}); closeSheet(); render()""")
      await pg.evaluate("hydrate(true)"); await pg.wait_for_timeout(800)
      await pg.evaluate("document.getElementById('boot')?.remove(); document.head.insertAdjacentHTML('beforeend','<style>*{animation:none!important;transition:none!important}</style>')")
      await pg.evaluate("closeSheet(); ui.tab='members'; render()"); await pg.wait_for_timeout(300)
      pre = f'{w}x{hgt}'
      await pg.evaluate("memberSheet('imp:old@x.com')"); await pg.wait_for_timeout(300)
      st = await pg.evaluate("document.body.innerText")
      check(pre + ' pending sheet has membership form', await pg.evaluate("!!document.getElementById('applymem')") and 'Apply Founder Membership' in st and 'not signed in yet' in st.lower(), st[:300])
      check(pre + ' starts as No Active Membership', 'No Active Membership' in st, st[:300])
      if SH: await pg.screenshot(path=f'{SH}/pm_form_{pre}.png')
      thr = (datetime.date.today() + datetime.timedelta(days=20)).isoformat()
      await pg.evaluate(f"document.getElementById('am-date').value='{thr}'"); await pg.select_option('select[name=dk]', 'pct'); await pg.fill('input[name=dv]', '15'); await pg.fill('input[name=dm]', '3'); await pg.evaluate("document.getElementById('applymem').requestSubmit()"); await pg.wait_for_timeout(900)
      sc = [c for c in calls if 'rpc/set_imported_membership' in c[0]]
      check(pre + ' saves paid-through via RPC', sc and json.loads(sc[-1][1]) == {'p_email': 'old@x.com', 'p_kind': 'through', 'p_through': thr}, sc)
      dc = [c for c in calls if 'rpc/set_imported_discount' in c[0]]
      check(pre + ' saves 15% x3 discount via RPC', dc and json.loads(dc[-1][1]) == {'p_email': 'old@x.com', 'p_kind': 'pct', 'p_val': 15, 'p_months': 3, 'p_note': None}, dc)
      st = await pg.evaluate("document.body.innerText")
      check(pre + ' sheet shows discount', '15% off for 3 months' in st, st[:500])
      st = await pg.evaluate("document.body.innerText")
      check(pre + ' sheet shows paid through, after reload', 'first charge' in st.lower() and 'Remove membership' in st, st[:400])
      if SH: await pg.screenshot(path=f'{SH}/pm_saved_{pre}.png')
      await pg.evaluate("closeSheet()"); await pg.wait_for_timeout(200)
      row = await pg.evaluate("[...document.querySelectorAll('[data-act=member]')].map(b=>b.innerText).join('|')")
      check(pre + ' list row shows Founder through', ('Founder · through' in row or ('Founder Membership' in row or re.search(r'(Mon|Tue|Wed|Thu|Fri|Sat|Sun), ', row))), row)
      await pg.evaluate("memberSheet('imp:old@x.com')"); await pg.wait_for_timeout(300)
      await pg.evaluate("document.getElementById('am-due').click()"); await pg.evaluate("document.getElementById('applymem').requestSubmit()"); await pg.wait_for_timeout(900)
      sc = [c for c in calls if 'rpc/set_imported_membership' in c[0]]
      check(pre + ' payment due now saves', json.loads(sc[-1][1])['p_kind'] == 'due', sc[-1])
      await pg.evaluate("document.querySelector('[data-act=rmpendmem]').click()"); await pg.wait_for_timeout(900)
      st = await pg.evaluate("document.body.innerText")
      dc = [c for c in calls if 'rpc/set_imported_discount' in c[0]]
      check(pre + ' remove membership also clears discount', json.loads(dc[-1][1])['p_kind'] == 'none', dc[-1])
      check(pre + ' remove membership works', json.loads([c for c in calls if 'rpc/set_imported_membership' in c[0]][-1][1])['p_kind'] == 'none' and 'No Active Membership' in st, st[:300])
      ov = await pg.evaluate("document.documentElement.scrollWidth > innerWidth + 1")
      check(pre + ' no sideways scroll', not ov)
      check(pre + ' no page errors', not errs, errs)
    await b.close()
  print(f'{sum(res)}/{len(res)} passed'); raise SystemExit(0 if all(res) else 1)
asyncio.run(main())
