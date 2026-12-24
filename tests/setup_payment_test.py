# Members with a hand-set membership (no recurring payment yet) are asked to "Setup payment for membership" from 5 days before it ends.
import asyncio, os
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SH = os.environ.get('SHOTS')
async def main():
  res = []
  def check(n, c, x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n, '' if c else str(x)[:300])
  async with async_playwright() as p:
    b = await p.chromium.launch(executable_path='/opt/pw-browsers/chromium', args=['--no-sandbox'])
    for w, hgt in [(320, 640), (360, 740), (375, 812), (390, 844), (430, 932), (568, 320), (844, 390), (820, 1180), (1024, 768), (1280, 800), (1440, 900), (1920, 1080)]:
      pg = await (await b.new_context(viewport={'width': w, 'height': hgt}, device_scale_factor=1)).new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
      src = open(ROOT + '/join/index.html', encoding='utf-8').read().replace('<script>\n{\n', '<script>\n', 1)
      k = src.rindex('\n}\n</script>'); src = src[:k] + '\n</script>' + src[k + len('\n}\n</script>'):]
      await pg.route('**/version.json*', lambda r: r.abort()); await pg.route('**/index.html', lambda r: r.fulfill(body=src, content_type='text/html'))
      await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.evaluate("document.getElementById('boot')?.remove(); document.head.insertAdjacentHTML('beforeend','<style>*{animation:none!important;transition:none!important}</style>')")
      pre = f'{w}x{hgt}'
      async def setp(end):
        await pg.evaluate(f"S.me='u1'; S.setup={{u1:{{home:true,push:true,done:true}}}}; S.plans.u1={{id:'founder', start:addDays(today(),-10), end:addDays(today(),{end}), man:true}}; ui.tab='home'; ui.dueAsked=true; closeSheet(); render()")
        await pg.wait_for_timeout(250)
        return await pg.evaluate("document.body.innerText")
      t = await setp(10); check(pre + ' 10 days out: no prompt', 'Setup payment for membership' not in t, t[:200])
      t = await setp(6); check(pre + ' 6 days out: no prompt', 'Setup payment for membership' not in t, t[:200])
      t = await setp(5); check(pre + ' 5 days out: prompt on Home', 'Setup payment for membership' in t and 'first charge' in t.lower(), t[:300])
      if SH: await pg.screenshot(path=f'{SH}/sp_home_{pre}.png')
      t = await setp(-1); check(pre + ' past the date: prompt', 'Setup payment for membership' in t and 'Set it up to keep booking' in t, t[:300])
      ok = await pg.evaluate("(() => { const c = S.classes.find(x => x.date >= today()); return c ? cover('u1', c) : null })()")
      check(pre + ' past the date: cover refuses booking', ok and ok.get('ok') is False and 'Setup payment' in ok.get('why', ''), ok)
      await pg.evaluate("S.plans.u1.end = addDays(today(), 20); S.plans.u1.pf = today(); ui.dueAsked = false; closeSheet(); render()"); await pg.wait_for_timeout(300)
      t = await pg.evaluate("document.body.innerText")
      check(pre + ' set up before first sign-in: prompt right away even 20 days out', 'Setup payment for membership' in t and 'first charge' in t.lower(), t[:300])
      ok = await pg.evaluate("(() => { const c = S.classes.find(x => x.date > today()); return c ? cover('u1', c).ok : true })()")
      check(pre + ' ... and they can still book before the date', ok is True, ok)
      await pg.evaluate("ui.dueAsked = true; closeSheet()")
      t = await setp(5)
      ok = await pg.evaluate("(() => { const c = S.classes.find(x => x.date === addDays(today(),3)) || S.classes.find(x => x.date > today() && x.date <= addDays(today(),5)); return c ? cover('u1', c).ok : 'noclass' })()")
      check(pre + ' before the date: can still book', ok in (True, 'noclass'), ok)
      await pg.evaluate("checkoutSheet('founder')"); await pg.wait_for_timeout(250)
      t = await pg.evaluate("document.body.innerText")
      check(pre + ' 5 days out: checkout has shows first charge date', 'Your first monthly charge is' in t, t[-400:])
      if SH: await pg.screenshot(path=f'{SH}/sp_checkout_{pre}.png')
      await pg.evaluate("closeSheet()")
      check(pre + ' no sideways scroll', not await pg.evaluate("document.documentElement.scrollWidth > innerWidth + 1"))
      check(pre + ' no page errors', not errs, errs)
    await b.close()
  print(f'{sum(res)}/{len(res)} passed'); raise SystemExit(0 if all(res) else 1)
asyncio.run(main())
