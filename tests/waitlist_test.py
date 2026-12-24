# Waitlist (demo mode): full class shows Waitlist, join/leave, auto-promote on cancel, coach sees list. SHOTS=dir for screenshots.
import asyncio, os
from playwright.async_api import async_playwright
SH = os.environ.get('SHOTS')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZES = [(320,640),(360,740),(375,812),(390,844),(430,932),(768,1024),(1024,768),(1280,800),(1440,900),(1920,1080),(667,375),(812,375)]
async def main():
  res = []
  async with async_playwright() as p:
    b = await p.chromium.launch()
    src = open(ROOT + '/join/index.html', encoding='utf-8').read().replace('<script>\n{\n', '<script>\n', 1)
    k = src.rindex('\n}\n</script>'); src = src[:k] + '\n</script>' + src[k + len('\n}\n</script>'):]
    for (w, h) in SIZES:
      pg = await (await b.new_context(viewport={'width': w, 'height': h})).new_page()
      errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
      await pg.route('**/version.json*', lambda r: r.abort()); await pg.route('**/index.html', lambda r: r.fulfill(body=src, content_type='text/html')); await pg.route('**/*.supabase.co/**', lambda r: r.fulfill(status=200, content_type='application/json', body='[]'))
      await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.evaluate("document.querySelector('[data-act=as][data-u=\"u1\"]').click()"); await pg.wait_for_timeout(300); await pg.evaluate("closeSheet()")
      await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')
      # make the first open class full with other people (not me) and give u1 a package
      ok = await pg.evaluate("""() => { const me = S.me; const c = S.classes.filter(c => !isPast(c) && !c.booked.some(b => b.u === me))[0]; if (!c) return 'noclass';
        const others = S.users.filter(u => u.role === 'client' && u.id !== me); c.cap = 2; c.booked = [{u: others[0].id, via:'member'}, {u: others[1].id, via:'member'}]; c.wait = []; window.__c = c.id; DB.save(); ui.tab = 'classes'; render(); return 'ok'; }""")
      r = {'size': (w, h), 'setup': ok}
      await pg.wait_for_timeout(200)
      r['btn'] = await pg.locator('[data-act=joinwl]').count() > 0
      await pg.locator('[data-act=joinwl]').first.click(); await pg.wait_for_timeout(300)
      r['joined'] = await pg.evaluate("onWait(findCls(window.__c))") == 1
      r['label'] = await pg.locator('[data-act=askleavewl]').count() > 0
      r['sub'] = "on waitlist" in (await pg.inner_text('body'))
      if SH: await pg.screenshot(path=f'{SH}/wl_{w}x{h}_joined.png')
      r['noscroll'] = await pg.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
      # leave flow
      await pg.locator('[data-act=askleavewl]').first.click(); await pg.wait_for_timeout(300)
      if SH: await pg.screenshot(path=f'{SH}/wl_{w}x{h}_leave.png')
      await pg.locator('[data-act=doleavewl]').first.click(); await pg.wait_for_timeout(300)
      r['left'] = await pg.evaluate("onWait(findCls(window.__c))") == 0
      # rejoin, then someone cancels: u1 is promoted and charged
      await pg.locator('[data-act=joinwl]').first.click(); await pg.wait_for_timeout(200)
      r['promoted'] = await pg.evaluate("""() => { const c = findCls(window.__c); const me = S.me; S.plans[me] = {id:'pack8', start: today(), end: addDays(today(), 30), credits: 4}; c.booked.shift(); promoteWait(c); render(); return c.booked.some(b => b.u === me) && !onWait(c) && S.plans[me].credits === 3 && S.notices.some(n => n.to === me && n.kind === 'waitlist'); }""")
      await pg.wait_for_timeout(200)
      if SH: await pg.screenshot(path=f'{SH}/wl_{w}x{h}_booked.png')
      # coach sees the waitlist
      await pg.evaluate("""() => { const c = findCls(window.__c); c.wait = [{u: S.users.find(u => u.role === 'client' && u.id !== S.me).id}]; c.booked.pop(); c.booked.pop(); c.booked.push({u:'x1',via:'member'},{u:'x2',via:'member'}); }""")
      await pg.evaluate("document.querySelector('[data-act=as][data-u=\"coach\"]')?.click()")
      await pg.evaluate("S.me='coach'; DB.save(); ui.tab='today'; render(); classSheet(window.__c)"); await pg.wait_for_timeout(300)
      r['coach'] = 'Waitlist' in (await pg.inner_text('#sheetIn')) and '#1 in line' in (await pg.inner_text('#sheetIn'))
      if SH: await pg.screenshot(path=f'{SH}/wl_{w}x{h}_coach.png')
      r['errs'] = errs
      res.append(r); await pg.context.close()
    await b.close()
  bad = 0
  for r in res:
    f = [k for k, v in r.items() if k not in ('size', 'setup', 'errs') and not v] + (['errors'] if r['errs'] else []) + ([] if r['setup'] == 'ok' else ['setup'])
    print(r['size'], 'FAIL ' + str(f) + str(r['errs']) if f else 'ok'); bad += bool(f)
  print('RESULT', 'FAIL' if bad else 'PASS')
asyncio.run(main())
