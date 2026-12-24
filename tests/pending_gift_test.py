# Coach can give a trial / drop-in / package to a member who has not signed in yet, and remove it (live mode, mocked server).
import asyncio, json, os
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SH = os.environ.get('SHOTS'); CH = os.environ.get('CHROMIUM')
C = '11111111-1111-1111-1111-111111111111'; M = '33333333-3333-3333-3333-333333333333'
async def main():
  res = []
  def check(n, c, x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n, '' if c else str(x)[:300])
  async with async_playwright() as p:
    b = await p.chromium.launch(**({'executable_path': CH} if CH else {}), args=['--no-sandbox'])
    for w, hgt in [(320, 640), (360, 740), (375, 812), (390, 844), (430, 932), (568, 320), (844, 390), (820, 1180), (1024, 768), (1280, 800), (1440, 900), (1920, 1080)]:
      pg = await (await b.new_context(viewport={'width': w, 'height': hgt}, device_scale_factor=1)).new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
      src = open(ROOT + '/join/index.html', encoding='utf-8').read().replace('<script>\n{\n', '<script>\n', 1)
      k = src.rindex('\n}\n</script>'); src = src[:k] + '\n</script>' + src[k + len('\n}\n</script>'):]
      calls = []; gifts = []; n = [0]
      store = [{'email': 'old@x.com', 'name': 'Old Client', 'phone': '4695550101', 'gender': 'female', 'member_since': '2025-03-04', 'founder': False, 'created_at': '2026-12-06T10:00:00Z'}]
      async def h(r):
        u = r.request.url; path = u.split('supabase.co')[1]; post = r.request.post_data; calls.append((path, post))
        body = '[]' if 'rest/v1' in u else '{}'
        if 'rpc/list_imported_members' in path: body = json.dumps(store)
        if 'rpc/imported_gift_list' in path: body = json.dumps(gifts)
        if 'rpc/add_imported_gift' in path:
          a = json.loads(post); n[0] += 1; gifts.append({'id': f'00000000-0000-0000-0000-00000000000{n[0]}', 'email': a['p_email'], 'plan_id': a['p_plan'], 'note': a.get('p_note') or None, 'created_at': '2026-12-15T10:00:00Z'}); body = 'null'
        if 'rpc/remove_imported_gift' in path:
          a = json.loads(post); gifts[:] = [g for g in gifts if g['id'] != a['p_id']]; body = 'null'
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
      check(pre + ' pending sheet has give form', await pg.evaluate("!!document.getElementById('pg-plan')") and 'Give at no charge' in st, st[:300])
      opts = await pg.evaluate("[...document.querySelectorAll('#pg-plan option')].map(o=>o.value)")
      check(pre + ' offers trial, drop-in, packages (no membership)', opts == ['trial', 'dropin', 'pack8', 'pack12'], opts)
      if SH: await pg.screenshot(path=f'{SH}/pg_form_{pre}.png')
      await pg.select_option('#pg-plan', 'trial'); await pg.fill('#pg-note', 'Met at the gym'); await pg.evaluate("document.querySelector('[data-act=givepend]').click()"); await pg.wait_for_timeout(900)
      ac = [c for c in calls if 'rpc/add_imported_gift' in c[0]]
      check(pre + ' saves trial via RPC', ac and json.loads(ac[-1][1]) == {'p_email': 'old@x.com', 'p_plan': 'trial', 'p_note': 'Met at the gym'}, ac)
      await pg.select_option('#pg-plan', 'pack8'); await pg.evaluate("document.querySelector('[data-act=givepend]').click()"); await pg.wait_for_timeout(900)
      st = await pg.evaluate("document.body.innerText")
      check(pre + ' sheet lists both waiting gifts', 'Waiting for them' in st and '5 Day Intro Trial' in st and '8 Class Package' in st and 'Met at the gym' in st, st[:600])
      if SH: await pg.screenshot(path=f'{SH}/pg_saved_{pre}.png')
      await pg.evaluate("closeSheet()"); await pg.wait_for_timeout(200)
      row = await pg.evaluate("[...document.querySelectorAll('[data-act=member]')].map(b=>b.innerText).join('|')")
      check(pre + ' list row has no gift label', 'Gift waiting' not in row, row)
      await pg.evaluate("memberSheet('imp:old@x.com')"); await pg.wait_for_timeout(300)
      await pg.evaluate("document.querySelector('[data-act=rmpendgift]').click()"); await pg.wait_for_timeout(900)
      rc = [c for c in calls if 'rpc/remove_imported_gift' in c[0]]
      st = await pg.evaluate("document.body.innerText")
      check(pre + ' remove works', rc and len(gifts) == 1 and '5 Day Intro Trial' not in st.split('Give at no charge')[1].split('Choose what')[0], st[:500])
      ov = await pg.evaluate("document.documentElement.scrollWidth > innerWidth + 1")
      check(pre + ' no sideways scroll', not ov)
      check(pre + ' no page errors', not errs, errs)
    await b.close()
  print(f'{sum(res)}/{len(res)} passed'); raise SystemExit(0 if all(res) else 1)
asyncio.run(main())
