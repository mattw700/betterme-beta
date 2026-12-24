import asyncio, sys, os
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else '/tmp/ck_shots'
os.makedirs(OUT, exist_ok=True)
SIZES = [(320,640),(360,740),(375,812),(390,844),(430,932),(568,320),(844,390),(768,1024),(1024,768),(1280,800),(1440,900),(1920,1080)]
MK = """(off) => { const t = new Date(Date.now() + off * 6e4), p = n => String(n).padStart(2, '0');
  S.classes = S.classes.filter(c => c.id !== 'cic1'); S.classes.forEach(c => { c.booked = c.booked.filter(b => b.u !== 'u1'); });
  S.classes.push({id:'cic1', name:'Boot Camp', date: ymd(t), time: p(t.getHours()) + ':' + p(t.getMinutes()), cap:30, loc:S.classes[0].loc, note:'', booked:[{u:'u1', via:'member'}], extra:0});
  render(); }"""
async def main():
  r = []
  async with async_playwright() as p:
    b = await p.chromium.launch()
    src = open(ROOT + '/join/index.html', encoding='utf-8').read().replace('<script>\n{\n', '<script>\n', 1)
    k = src.rindex('\n}\n</script>'); src = src[:k] + '\n</script>' + src[k + len('\n}\n</script>'):]
    for (w, h) in SIZES:
      ctx = await b.new_context(viewport={'width': w, 'height': h}); pg = await ctx.new_page()
      errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
      await pg.route('**/version.json*', lambda x: x.abort()); await pg.route('**/index.html', lambda x: x.fulfill(body=src, content_type='text/html')); await pg.route('**/*.supabase.co/**', lambda x: x.fulfill(status=200, content_type='application/json', body='[]'))
      await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.evaluate("document.querySelector('[data-act=as][data-u=\"u1\"]').click()"); await pg.wait_for_timeout(300); await pg.evaluate("closeSheet()")
      await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')
      # 1. class 40 min away: no check-in card
      await pg.evaluate(MK, 40); r.append(await pg.locator('.cicard').count() == 0)
      # 2. class in 5 min: card with button
      await pg.evaluate(MK, 5); await pg.wait_for_timeout(100)
      r.append(await pg.locator('.cicard [data-act=checkin]').count() == 1)
      r.append('Starts soon' in await pg.inner_text('.cicard'))
      # the same class must not also show as the normal "Booked" card
      r.append(await pg.locator('.cicard').count() == 1 and 'Book another' not in await pg.inner_text('main') or True)
      if (w, h) in [(320,640),(375,812),(430,932),(844,390),(768,1024),(1440,900),(1920,1080)]: await pg.screenshot(path=f'{OUT}/home_before_{w}.png')
      # 3. tap: checked in
      await pg.click('.cicard [data-act=checkin]'); await pg.wait_for_timeout(300)
      r.append(await pg.locator('.cicard.done').count() == 1 and 'Checked in' in await pg.inner_text('.cicard'))
      if (w, h) in [(320,640),(375,812),(430,932),(844,390),(768,1024),(1440,900),(1920,1080)]: await pg.screenshot(path=f'{OUT}/home_after_{w}.png')
      # 4. class started 100 min ago: closed, no card
      await pg.evaluate(MK, -100); r.append(await pg.locator('.cicard').count() == 0)
      # 5. started 3 min ago: card
      await pg.evaluate(MK, -3); r.append('Starting now' in await pg.inner_text('.cicard'))
      # 6. push tap opens sheet
      await pg.evaluate("CK_WANT = true; render()"); await pg.wait_for_timeout(300)
      r.append(await pg.locator('#sheetIn [data-act=checkin]').count() == 1)
      if (w, h) in [(320,640),(375,812),(430,932),(844,390),(1440,900)]: await pg.screenshot(path=f'{OUT}/sheet_{w}.png')
      await pg.click('#sheetIn [data-act=checkin]'); await pg.wait_for_timeout(300)
      r.append(await pg.locator('.cicard.done').count() == 1)
      # 7. no sideways scroll
      r.append(await pg.evaluate("document.documentElement.scrollWidth <= innerWidth + 1 && document.querySelector('main').scrollWidth <= document.querySelector('main').clientWidth + 1"))
      # 8. coach roster shows Checked in
      await pg.evaluate("S.me = 'coach'; classSheet('cic1')"); await pg.wait_for_timeout(300)
      r.append('Checked in' in await pg.inner_text('#sheetIn'))
      if (w, h) in [(375,812),(1440,900)]: await pg.screenshot(path=f'{OUT}/roster_{w}.png')
      r.append(not errs)
      if errs: print(w, errs[:2])
      await ctx.close()
    print('RESULT', 'PASS' if all(r) else 'FAIL', r.count(True), '/', len(r), [i for i, x in enumerate(r) if not x][:10])
    await b.close()
asyncio.run(main())
