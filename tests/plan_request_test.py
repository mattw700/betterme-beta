# A member who already dismissed the payment prompt is prompted again when Kwan changes their membership to payment due.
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
      await pg.evaluate("S.me='u1'; S.setup={u1:{home:true,push:true,done:true}}; delete S.plans.u1; S.reqs=[{id:'r1',u:'u1',plan:'pack8',note:''}]; ui.tab='home'; ui.reqAsked=false; closeSheet(); render()")
      await pg.wait_for_timeout(300)
      t = await pg.evaluate("document.body.innerText")
      check(pre + ' popup asks to pay', 'Pay for your 8 Class Package' in t and 'Pay now' in t, t[:300])
      if SH: await pg.screenshot(path=f'{SH}/req_popup_{pre}.png')
      await pg.evaluate("closeSheet(); render()"); await pg.wait_for_timeout(200)
      t = await pg.evaluate("document.body.innerText")
      check(pre + ' banner on Home', 'Pay for your 8 Class Package' in t and 'Pay to start booking' in t, t[:300])
      if SH: await pg.screenshot(path=f'{SH}/req_home_{pre}.png')
      ok = await pg.evaluate("(() => { const c = S.classes.find(x => x.date >= today()); return c ? cover('u1', c) : null })()")
      check(pre + ' cannot book until paid', ok and ok.get('ok') is False and 'Pay for your 8 Class Package' in ok.get('why', ''), ok)
      await pg.evaluate("S.reqs=[]; render()"); await pg.wait_for_timeout(200)
      t = await pg.evaluate("document.body.innerText")
      check(pre + ' paid: banner gone', 'Pay for your' not in t, t[:200])
      ok = await pg.evaluate("(() => { const c = S.classes.find(x => x.date >= today()); return c ? cover('u1', c) : null })()")
      check(pre + ' paid: back to the normal message', ok and 'Get a membership' in ok.get('why', ''), ok)
      check(pre + ' no sideways scroll', not await pg.evaluate("document.documentElement.scrollWidth > innerWidth + 1"))
      check(pre + ' no page errors', not errs, errs)
    await b.close()
  print(f'{sum(res)}/{len(res)} passed'); raise SystemExit(0 if all(res) else 1)
asyncio.run(main())
