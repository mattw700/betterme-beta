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
      pg = await (await b.new_context(viewport={'width': w, 'height': hgt}, device_scale_factor=1)).new_page()
      src = open(ROOT + '/join/index.html', encoding='utf-8').read().replace('<script>\n{\n', '<script>\n', 1)
      k = src.rindex('\n}\n</script>'); src = src[:k] + '\n</script>' + src[k + len('\n}\n</script>'):]
      await pg.route('**/version.json*', lambda r: r.abort()); await pg.route('**/index.html', lambda r: r.fulfill(body=src, content_type='text/html'))
      await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.evaluate("document.getElementById('boot')?.remove(); document.head.insertAdjacentHTML('beforeend','<style>*{animation:none!important;transition:none!important}</style>')")
      pre = f'{w}x{hgt}'
      txt = lambda: pg.evaluate("document.body.innerText")
      await pg.evaluate("S.me='u1'; S.setup={u1:{home:true,push:true,done:true}}; S.plans.u1={id:'founder', start:addDays(today(),-10), end:addDays(today(),4), man:true}; ui.tab='home'; ui.dueAsked=false; closeSheet(); render()"); await pg.wait_for_timeout(300)
      t = await txt(); check(pre + ' near: popup shows', 'Your first monthly charge' in t, t[:200])
      await pg.evaluate("closeSheet()"); await pg.wait_for_timeout(150); await pg.evaluate("render()"); await pg.wait_for_timeout(200)
      t = await txt(); check(pre + ' near, dismissed: not asked again', 'Your first monthly charge' not in t, t[:200])
      await pg.evaluate("S.plans.u1={id:'founder', start:addDays(today(),-10), end:addDays(today(),-1), man:true}; render()"); await pg.wait_for_timeout(300)
      t = await txt(); check(pre + ' switched to due today: popup shows again', 'payment was due' in t and 'Setup payment for membership' in t, t[:300])
      if SH: await pg.screenshot(path=f'{SH}/dr_popup_{pre}.png')
      await pg.evaluate("closeSheet()"); await pg.wait_for_timeout(150); await pg.evaluate("render()"); await pg.wait_for_timeout(200)
      t = await txt(); check(pre + ' due, dismissed: not nagged on every render', 'payment was due' not in t and 'Set it up to keep booking' in t, t[:300])
      if SH: await pg.screenshot(path=f'{SH}/dr_card_{pre}.png')
    await b.close()
  print(f'{sum(res)}/{len(res)} passed'); raise SystemExit(0 if all(res) else 1)
asyncio.run(main())
