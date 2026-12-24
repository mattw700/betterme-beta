# Live mode: Profile toggles for class reminder / booking confirmation save to the server, load from it, and the bell shows the new alerts.
import asyncio, json, os, re
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SH = os.environ.get('SHOTS')
async def main():
  res = []
  def check(n, c, x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n, '' if c else str(x)[:300])
  async with async_playwright() as p:
    b = await p.chromium.launch()
    for w, hgt in [(390, 844), (320, 640), (360, 740), (375, 812), (430, 932)]:
      pg = await (await b.new_context(viewport={'width': w, 'height': hgt}, device_scale_factor=1)).new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
      src = open(ROOT + '/join/index.html', encoding='utf-8').read().replace('<script>\n{\n', '<script>\n', 1)
      k = src.rindex('\n}\n</script>'); src = src[:k] + '\n</script>' + src[k + len('\n}\n</script>'):]
      calls = []
      U = '55555555-5555-5555-5555-555555555555'
      async def h(r):
        u = r.request.url; path = u.split('supabase.co')[1]; calls.append((r.request.method, path[:60], r.request.post_data))
        body = '[]' if 'rest/v1' in u else '{}'
        if 'notice_prefs' in path: body = json.dumps([{'remind': False, 'confirm': True, 'checkin': True, 'low': False, 'renew': True}])
        if 'notices?' in path: body = json.dumps([{'id': 'n1', 'kind': 'remind', 'body': 'HIIT starts at 9:00 AM at Main Studio. See you there!', 'created_at': '2026-12-06T14:00:00Z', 'read': False}, {'id': 'n2', 'kind': 'bookconf', 'body': "You're booked: HIIT, Mon, Dec 7 9:00 AM.", 'created_at': '2026-12-06T13:00:00Z', 'read': False}])
        if 'signatures' in path: body = json.dumps([{'doc': d, 'version': '1.0', 'signed_at': '2026-12-01T00:00:00Z', 'signed_name': 'Pat'} for d in ('waiver', 'terms', 'privacy')])
        if 'profiles' in path: body = json.dumps([{'id': U, 'name': 'Pat', 'email': 'p@x.com', 'phone': '', 'role': 'client', 'avatar': None}])
        await r.fulfill(status=200, content_type='application/json', body=body)
      await pg.route('**/version.json*', lambda r: r.abort()); await pg.route('**/index.html', lambda r: r.fulfill(body=src, content_type='text/html')); await pg.route('**/*.supabase.co/**', h)
      await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      live = f"""S.users=[{{id:'{U}',uid:'{U}',name:'Pat',email:'p@x.com',role:'client',live:true}}]; S.me='{U}'; S.setup={{'{U}':{{home:true,push:true,done:true}}}}; S.signs={{'{U}':{{waiver:{{at:1}},terms:{{at:1}},privacy:{{at:1}}}}}};
        sb.keep({{at:'a',rt:'r',exp:Date.now()+3e6,uid:'{U}',email:'p@x.com'}}); closeSheet(); render()"""
      await pg.evaluate(live); await pg.evaluate("hydrate(true)"); await pg.wait_for_timeout(800)
      await pg.evaluate("document.getElementById('boot')?.remove(); document.head.insertAdjacentHTML('beforeend','<style>*{animation:none!important;transition:none!important}</style>')")
      await pg.evaluate("closeSheet(); ui.tab='profile'; render()"); await pg.wait_for_timeout(300)
      sw = lambda k: pg.get_attribute(f'[data-act=pref][data-k={k}]', 'aria-checked')
      if w == 390:
        check('reminder toggle loaded OFF from server', await sw('remind') == 'false', await sw('remind'))
        check('confirmation toggle loaded ON from server', await sw('confirm') == 'true')
        txt = await pg.inner_text('#app') if await pg.query_selector('#app') else await pg.inner_text('body')
        check('wording: 12 hours, no "still to be decided"', '12 hours before your class' in txt and 'still to be decided' not in txt)
        calls.clear(); await pg.click('[data-act=pref][data-k=remind]'); await pg.wait_for_timeout(300)
        rp = [c for c in calls if 'set_notice_pref' in c[1]]
        check('tapping reminder sends set_notice_pref remind=true', rp and json.loads(rp[0][2]) == {'p_key': 'remind', 'p_on': True}, rp)
        check('toggle now on', await sw('remind') == 'true')
        check('all five switches shown, no "Coming soon"', all([await pg.query_selector(f'[data-act=pref][data-k={k}]') for k in ('remind', 'checkin', 'confirm', 'low', 'renew')]) and 'Coming soon' not in txt)
        check('low loaded OFF, checkin/renew ON from server', await sw('low') == 'false' and await sw('checkin') == 'true' and await sw('renew') == 'true')
        for k in ('checkin', 'low', 'renew'):
          want = await sw(k) != 'true'
          calls.clear(); await pg.click(f'[data-act=pref][data-k={k}]'); await pg.wait_for_timeout(250)
          rp = [c for c in calls if 'set_notice_pref' in c[1]]
          check(f'tapping {k} sends set_notice_pref', rp and json.loads(rp[0][2]) == {'p_key': k, 'p_on': want}, rp)
        await pg.evaluate("bellSheet()"); await pg.wait_for_timeout(700)
        t = await pg.evaluate("document.getElementById('sheet').textContent")
        check('bell shows reminder and booking alerts', 'Class reminder' in t and 'HIIT starts at 9:00 AM' in t and "You're booked" in t and 'Booking' in t, t[:200])
        await pg.evaluate("closeSheet()")
      if SH:
        await pg.evaluate("ui.tab='profile'; render()"); await pg.wait_for_timeout(200)
        await pg.evaluate("document.querySelector('[data-act=pref][data-k=remind]').scrollIntoView({block:'center'})"); await pg.screenshot(path=f'{SH}/remind_profile_{w}.png')
        await pg.evaluate("bellSheet()"); await pg.wait_for_timeout(300); await pg.screenshot(path=f'{SH}/remind_bell_{w}.png'); await pg.evaluate("closeSheet()")
      ov = await pg.evaluate("document.documentElement.scrollWidth > innerWidth + 1")
      check(f'no sideways scroll at {w}', not ov); check(f'no page errors at {w}', not errs, errs)
    await b.close()
  print('RESULT', 'PASS' if all(res) else 'FAIL', sum(res), '/', len(res))
asyncio.run(main())
