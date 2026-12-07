# Live mode: Vagaro import is saved through import_members, imported clients come back from list_imported_members and show in Members (coach + webmaster).
import asyncio, json, os
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SH = os.environ.get('SHOTS')
C = '11111111-1111-1111-1111-111111111111'; A = '22222222-2222-2222-2222-222222222222'; M = '33333333-3333-3333-3333-333333333333'
async def main():
  res = []
  def check(n, c, x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n, '' if c else str(x)[:300])
  async with async_playwright() as p:
    b = await p.chromium.launch()
    for role, uid in [('coach', C), ('admin', A)]:
     for w, hgt in [(390, 844), (320, 640), (360, 740), (375, 812), (430, 932), (820, 1180), (1280, 800), (844, 390)]:
      pg = await (await b.new_context(viewport={'width': w, 'height': hgt}, device_scale_factor=1)).new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
      src = open(ROOT + '/index.html', encoding='utf-8').read().replace('<script>\n{\n', '<script>\n', 1)
      k = src.rindex('\n}\n</script>'); src = src[:k] + '\n</script>' + src[k + len('\n}\n</script>'):]
      calls = []; store = [{'email': 'old@x.com', 'name': 'Old Client', 'phone': '4695550101', 'gender': 'female', 'member_since': '2025-03-04', 'founder': True, 'created_at': '2026-12-06T10:00:00Z'}, {'email': 'added@x.com', 'name': 'Added Person', 'phone': '4695550102', 'gender': 'male', 'member_since': None, 'founder': False, 'created_at': '2026-12-06T10:30:00Z'}]
      async def h(r):
        u = r.request.url; path = u.split('supabase.co')[1]; post = r.request.post_data; calls.append((path[:60], post))
        body = '[]' if 'rest/v1' in u else '{}'
        if 'rpc/list_imported_members' in path: body = json.dumps(store)
        if 'rpc/imported_member_sources' in path: body = json.dumps([{'email': 'old@x.com', 'source': 'vagaro'}, {'email': 'added@x.com', 'source': 'added'}])
        if 'rpc/import_members' in path:
          rows = json.loads(post)['p_rows']; [store.append({'email': x['email'], 'name': x['name'], 'phone': x['phone'], 'gender': x.get('gender',''), 'member_since': x.get('since') or None, 'founder': x.get('founder', False), 'created_at': '2026-12-06T11:00:00Z'}) for x in rows]; body = str(len(rows))
        if 'rpc/welcome_status' in path: body = json.dumps([{'email': 'sent@x.com', 'sent_at': '2026-12-06T12:00:00Z'}])
        if 'functions/v1/send-welcome' in path: body = json.dumps({'ok': True, 'sent_at': '2026-12-07T01:00:00Z'})
        if 'rpc/clear_imported_members' in path: n = len(store); store[:] = []; body = str(n)
        if 'rpc/remove_imported_member' in path: e = json.loads(post)['p_email']; store[:] = [s for s in store if s['email'] != e]; body = 'null'
        if 'profiles' in path: body = json.dumps([{'id': C, 'name': 'Kwan', 'email': 'k@x.com', 'phone': '', 'role': 'coach', 'avatar': None}, {'id': A, 'name': 'Matt', 'email': 'm@x.com', 'phone': '', 'role': 'admin', 'avatar': None}, {'id': M, 'name': 'Member One', 'email': 'one@x.com', 'phone': '', 'role': 'client', 'avatar': None}])
        await r.fulfill(status=200, content_type='application/json', body=body)
      await pg.route('**/version.json*', lambda r: r.abort()); await pg.route('**/index.html', lambda r: r.fulfill(body=src, content_type='text/html')); await pg.route('**/*.supabase.co/**', h)
      await pg.goto('http://localhost:8773/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      eid = role
      live = f"""S.users=[{{id:'{eid}',uid:'{uid}',name:'Staff',email:'s@x.com',role:'{role}',live:true}}]; S.me='{eid}'; S.setup={{'{eid}':{{home:true,push:true,done:true}}}};
        sb.keep({{at:'a',rt:'r',exp:Date.now()+3e6,uid:'{uid}',email:'s@x.com'}}); closeSheet(); render()"""
      await pg.evaluate(live); await pg.evaluate("hydrate(true)"); await pg.wait_for_timeout(800)
      await pg.evaluate("document.getElementById('boot')?.remove(); document.head.insertAdjacentHTML('beforeend','<style>*{animation:none!important;transition:none!important}</style>')")
      await pg.evaluate("closeSheet(); ui.tab='members'; render()"); await pg.wait_for_timeout(300)
      has = lambda: pg.evaluate("S.users.some(u=>u.email==='old@x.com' && u.pending)")
      check(f'{role} {w}: saved import comes back after hydrate', await has())
      txt = await pg.evaluate("document.body.innerText")
      check(f'{role} {w}: founder renewal line in list', 'Founder · renews' in txt, txt[:200])
      check(f'{role} {w}: Members shows imported client', 'Old Client' in txt and 'not signed in' in txt.lower(), txt[:200])
      row = lambda n: pg.evaluate("(n)=>[...document.querySelectorAll('[data-act=member]')].find(b=>b.innerText.includes(n))?.innerText||''", n)
      ra, ro = await row('Added Person'), await row('Old Client')
      check(f'{role} {w}: manually added row says Added, not Imported', 'Added · not signed in yet' in ra and 'Imported' not in ra, ra)
      check(f'{role} {w}: Vagaro row still says Imported', 'Imported · not signed in yet' in ro, ro)
      if SH: await pg.screenshot(path=f'{SH}/src_{role}_{w}.png')
      if w == 390:
        await pg.evaluate("memberSheet('imp:added@x.com')"); await pg.wait_for_timeout(300)
        st = await pg.evaluate("document.getElementById('sheet').innerText")
        check(f'{role}: added detail sheet has no Vagaro wording', 'Imported from Vagaro' not in st and 'Added to Members' in st, st[:300]); await pg.evaluate("closeSheet()")
        # a second hydrate does not drop them (this was the bug)
        await pg.evaluate("hydrate(true)"); await pg.wait_for_timeout(500); check(f'{role}: survives another hydrate', await has())
        calls.clear()
        await pg.evaluate("ui.imp={file:'v.csv',bad:0,list:[{name:'New One',email:'new@x.com',phone:'5551112222',gender:'male',since:'2024-01-15',founder:true,memb:'Founder Membership'},{name:'Dup',email:'old@x.com',phone:''},{name:'Has',email:'one@x.com',phone:''}]}; importSheet()"); await pg.wait_for_timeout(300)
        st = await pg.evaluate("document.getElementById('sheet').innerText")
        check(f'{role}: preview counts only 1 new, no email promise', 'Add 1 client' in st and 'not emailed' in st and 'they get an email' not in st, st[:300])
        await pg.click('[data-act=doimport]'); await pg.wait_for_timeout(900)
        im = [c for c in calls if 'rpc/import_members' in c[0]]
        check(f'{role}: calls import_members with 1 trimmed row, no money fields', im and [x['email'] for x in json.loads(im[0][1])['p_rows']] == ['new@x.com'] and set(json.loads(im[0][1])['p_rows'][0]) == {'name','email','phone','gender','since','founder'} and json.loads(im[0][1])['p_rows'][0]['founder'] is True, im)
        check(f'{role}: no auth/signup/email call', not [c for c in calls if '/auth/v1/' in c[0] and 'user' not in c[0]], calls)
        await pg.evaluate("ui.tab='members'; render()")
        check(f'{role}: new client now listed', await pg.evaluate("S.users.some(u=>u.email==='new@x.com' && u.pending)"))
        await pg.evaluate("memberSheet('imp:old@x.com')"); await pg.wait_for_timeout(300)
        st = await pg.evaluate("document.getElementById('sheet').innerText")
        check(f'{role}: imported sheet shows gender, member since, founder', 'Female' in st and 'Member since Mar 4, 2025' in st and 'Founder Member' in st, st[:300])
        check(f'{role}: imported detail sheet has no plan/gift controls', 'Imported from Vagaro' in st and 'Give at no charge' not in st and 'Remove from list' in st, st[:300])
        check(f'{role}: founder renewal shown and welcome button present', 'Founder Member · renews' in st and 'Send again' in st or 'Send welcome email' in st, st[:300])
        if SH: await pg.screenshot(path=f'{SH}/imp_sheet_{role}_{w}.png')
        calls.clear(); await pg.evaluate("document.querySelector('[data-act=welcome]').click()"); await pg.wait_for_timeout(600)
        wc = [c for c in calls if 'functions/v1/send-welcome' in c[0]]
        check(f'{role}: welcome button calls send-welcome with the email', wc and json.loads(wc[0][1]) == {'email': 'old@x.com'}, calls)
        check(f'{role}: sheet then shows Sent + Send again', 'Sent ' in await pg.evaluate("document.getElementById('sheet').innerText") and 'Send again' in await pg.evaluate("document.getElementById('sheet').innerText"))
        if SH: await pg.screenshot(path=f'{SH}/imp_sheet2_{role}_{w}.png')
        await pg.evaluate("memberSheet('imp:old@x.com')")
        calls.clear(); await pg.click('[data-act=rmimp]'); await pg.wait_for_timeout(500)
        check(f'{role}: remove calls remove_imported_member and drops row', [c for c in calls if 'remove_imported_member' in c[0]] and not await has())
        await pg.evaluate("hydrate(true)"); await pg.wait_for_timeout(500); check(f'{role}: stays removed', not await has())
        await pg.evaluate("ui.tab='members'; render()")
        await pg.evaluate("ui.imp={file:'v.csv',bad:0,list:[{name:'Z One',email:'z1@x.com',phone:''}]}; importSheet()"); await pg.click('[data-act=doimport]'); await pg.wait_for_timeout(700)
        check(f'{role}: delete-all button shows count', 'Delete all imported clients (' in await pg.evaluate("document.body.innerText"))
        await pg.click('[data-act=clrimp]'); await pg.wait_for_timeout(300)
        check(f'{role}: confirm button disabled until DELETE typed', await pg.evaluate("document.getElementById('clr-go').disabled"))
        await pg.fill('#clr-txt', 'nope'); check(f'{role}: wrong text keeps it disabled', await pg.evaluate("document.getElementById('clr-go').disabled"))
        await pg.fill('#clr-txt', 'delete'); check(f'{role}: typing delete enables it', not await pg.evaluate("document.getElementById('clr-go').disabled"))
        if SH: await pg.screenshot(path=f'{SH}/imp_clear_{role}_{w}.png')
        calls.clear(); await pg.click('#clr-go'); await pg.wait_for_timeout(600)
        check(f'{role}: calls clear_imported_members and list is empty', [c for c in calls if 'rpc/clear_imported_members' in c[0]] and not await pg.evaluate("S.users.some(u=>u.pending)") and 'Delete all imported' not in await pg.evaluate("document.body.innerText"))
        check(f'{role}: real members untouched', await pg.evaluate("S.users.some(u=>u.email==='one@x.com')"))
        await pg.evaluate("compose()") if await pg.evaluate("typeof compose==='function'") else None
      if SH:
        await pg.evaluate("closeSheet(); ui.tab='members'; render()"); await pg.wait_for_timeout(300); await pg.screenshot(path=f'{SH}/imp_members_{role}_{w}.png')
      ov = await pg.evaluate("document.documentElement.scrollWidth > innerWidth + 1")
      check(f'{role} {w}: no sideways scroll', not ov); check(f'{role} {w}: no page errors', not errs, errs)
    await b.close()
  print('RESULT', 'PASS' if all(res) else 'FAIL', sum(res), '/', len(res))
asyncio.run(main())

