import asyncio, sys, os
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else '/tmp/ns'
os.makedirs(OUT, exist_ok=True)
SIZES = [(320,640),(360,740),(375,812),(390,844),(430,932),(568,320),(844,390),(768,1024),(1024,768),(1280,800),(1440,900),(1920,1080)]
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
      await pg.evaluate("document.querySelector('[data-act=as][data-u=\"coach\"]').click()"); await pg.wait_for_timeout(300); await pg.evaluate("closeSheet()")
      # past class booked by u1, limit 2
      await pg.evaluate("""() => { const d = ymd(new Date(Date.now() - 864e5));
        ['pc1','pc2'].forEach((id,i) => S.classes.push({id, name:'Past Class '+(i+1), date:d, time:'0'+(6+i)+':00', cap:10, loc:'main', note:'', booked:[{u:'u1', via:'member'}], extra:0}));
        render(); }""")
      await pg.evaluate("classSheet('pc1')"); await pg.wait_for_timeout(200)
      t = await pg.inner_text('#sheetIn'); r.append('No-show' in t)
      await pg.wait_for_timeout(700)
      if (w, h) in [(320,640),(390,844),(1440,900),(844,390)]: await pg.screenshot(path=f'{OUT}/roster_{w}.png')
      await pg.click('button[data-act=noshow]'); await pg.wait_for_timeout(200)
      t = await pg.inner_text('#sheetIn'); r.append('Undo' in t and 'No-show' in t)
      await pg.evaluate("classSheet('pc2')"); await pg.click('button[data-act=noshow]'); await pg.wait_for_timeout(200)
      await pg.evaluate("closeSheet(); memberSheet('u1')"); await pg.wait_for_timeout(300)
      t = await pg.inner_text('#sheetIn') if await pg.locator('#sheetIn').count() and await pg.locator('#sheetIn').is_visible() else await pg.inner_text('body')
      r.append('No-shows, last 30 days: 2' in t)
      if (w, h) in [(320,640),(390,844),(1440,900),(844,390)]: await pg.screenshot(path=f'{OUT}/member_{w}.png')
      # member inside window: no cancel button
      gone = await pg.evaluate("""() => { S.me = 'u1'; S.rules.cutoff = 24; const c = S.classes.find(c => !isPast(c) && c.booked.some(b => b.u === 'u1')); c.date = ymd(new Date()); c.time = '23:59'; bookSheet(c.id); const t = document.getElementById('sheetIn').innerText; const has = !!document.querySelector('#sheetIn [data-act=askcancel]'); S.me = 'coach'; return {has, t}; }""")
      r.append(not gone['has'] and 'closes' in gone['t'])
      # settings sheet
      await pg.evaluate("closeSheet(); rulesSheet()"); await pg.wait_for_timeout(200)
      r.append(await pg.locator('#ru-cutoff').count() == 1)
      if (w, h) in [(320,640),(1440,900)]: await pg.screenshot(path=f'{OUT}/rules_{w}.png')
      r.append(not errs); 
      if errs: print(w, errs[:2])
      await ctx.close()
    print('RESULT', 'PASS' if all(r) else 'FAIL', r.count(True), '/', len(r))
    await b.close()
asyncio.run(main())
