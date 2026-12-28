# Phone-browser members with no recorded Home Screen open get an "add the app" pop up; others never do.
import asyncio, os
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SH = os.environ.get('SHOTS')
IOS = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'
AND = 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36'
async def main():
  res = []
  def check(n, c, x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n, '' if c else str(x)[:300])
  async with async_playwright() as p:
    b = await p.chromium.launch(executable_path='/opt/pw-browsers/chromium', args=['--no-sandbox'])
    cases = [(w, h, IOS) for w, h in [(320, 640), (360, 740), (375, 812), (390, 844), (430, 932), (568, 320), (844, 390), (820, 1180)]] + [(412, 915, AND)]
    for w, hgt, ua in cases:
      pre = f'{w}x{hgt}{" android" if ua == AND else ""}'
      ctx = await b.new_context(viewport={'width': w, 'height': hgt}, user_agent=ua, device_scale_factor=1)
      pg = await ctx.new_page(); ans = {'v': 'false', 'calls': 0}
      async def h(r): ans['calls'] += 1; await r.fulfill(status=200, content_type='application/json', body=ans['v'])
      await pg.route('**/rpc/my_home_screen', h)
      src = open(ROOT + '/join/index.html', encoding='utf-8').read().replace('<script>\n{\n', '<script>\n', 1)
      k = src.rindex('\n}\n</script>'); src = src[:k] + '\n</script>' + src[k + len('\n}\n</script>'):]
      await pg.route('**/version.json*', lambda r: r.abort()); await pg.route('**/index.html', lambda r: r.fulfill(body=src, content_type='text/html'))
      await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.evaluate("document.getElementById('boot')?.remove(); document.head.insertAdjacentHTML('beforeend','<style>*{animation:none!important;transition:none!important}</style>')")
      prep = "S.me='u1'; S.users.find(x=>x.id==='u1').live=true; sb.sess=()=>({uid:'u1',at:'t',exp:Date.now()+1e9}); S.setup={u1:{home:true,push:true,done:true}}; ui.tab='home'; ui.nudgeAsked=false; closeSheet(); render()"
      await pg.evaluate(prep)
      txt = lambda: pg.evaluate("document.body.innerText")
      await pg.evaluate("installNudge()"); await pg.wait_for_timeout(400)
      t = await txt(); check(pre + ' never opened Home Screen app: pop up shows', 'Get the BetterMe app' in t and 'Add to Home Screen' in t or 'Install app' in t, t[:200])
      ov = await pg.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"); check(pre + ' no sideways scroll', ov)
      fits = await pg.evaluate("(()=>{const s=document.querySelector('#sheet .sheetin, #sheet > *'); return true})()")
      if SH: await pg.screenshot(path=f'{SH}/nudge_{pre}.png')
      await pg.evaluate("closeSheet()"); await pg.wait_for_timeout(150)
      await pg.evaluate("ui.nudgeAsked=false; installNudge()"); await pg.wait_for_timeout(300)
      t = await txt(); check(pre + ' dismissed: snoozed, not shown again', 'Get the BetterMe app' not in t, t[:200])
      check(pre + ' only the red X, no extra buttons', await pg.evaluate("(nudgeSheet(), !document.querySelector('[data-act=nudgenever]') && !/Got it|Don.t show again/.test(document.body.innerText))"))
      check(pre + ' says how to turn on notifications', 'Turn on notifications' in await pg.inner_text('#sheetIn'))
      # tour finished T days ago, n shown, last shown L days ago -> due?
      for T, n, L, want, name in [(2.9,0,0,0,'day 2: not yet'),(3.1,0,0,1,'day 3: first'),(9.9,1,6.9,0,'day 9: not yet'),(10.1,1,7.1,1,'day 10: second'),(16,2,6,0,'6 days after the second: not yet'),(17.1,2,7.1,1,'a week after the second: again'),(99,12,6.9,0,'later on, under a week: not yet'),(99,12,7.1,1,'keeps coming weekly'),(12,1,1,0,'first one seen late: second waits 3 days')]:
        await pg.evaluate("([T,n,L])=>{closeSheet();const d=864e5;S.setup.u1={done:true,tour:1,at:Date.now()-T*d};n?localStorage.setItem('betterme-nudge',JSON.stringify({n,at:Date.now()-L*d})):localStorage.removeItem('betterme-nudge');ui.nudgeAsked=false;installNudge()}", [T, n, L]); await pg.wait_for_timeout(120)
        got = 'Get the BetterMe app' in await txt(); check(f'{pre} {name}', got == bool(want), got)
      await pg.evaluate("localStorage.clear(); S.setup.u1={done:true}; ui.nudgeAsked=false; closeSheet()")
      ans['v'] = 'true'; await pg.evaluate("installNudge()"); await pg.wait_for_timeout(300)
      t = await txt(); check(pre + ' server says they used the app: no pop up', 'Get the BetterMe app' not in t, t[:200])
      await pg.evaluate("localStorage.clear(); ui.nudgeAsked=false; closeSheet()")
      await pg.evaluate("S.setup={}; ui.nudgeAsked=false"); ans['v'] = 'false'
      check(pre + ' before first-time setup is done: not due', await pg.evaluate("!nudgeDue()"))
      await ctx.close()
    # desktop + Home Screen mode never see it
    for w, hgt in [(1024, 768), (1440, 900), (1920, 1080)]:
      pg = await (await b.new_context(viewport={'width': w, 'height': hgt})).new_page()
      src = open(ROOT + '/join/index.html', encoding='utf-8').read().replace('<script>\n{\n', '<script>\n', 1)
      k = src.rindex('\n}\n</script>'); src = src[:k] + '\n</script>' + src[k + len('\n}\n</script>'):]
      await pg.route('**/version.json*', lambda r: r.abort()); await pg.route('**/index.html', lambda r: r.fulfill(body=src, content_type='text/html'))
      await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.evaluate("S.me='u1'; S.users.find(x=>x.id==='u1').live=true; sb.sess=()=>({uid:'u1',at:'t',exp:Date.now()+1e9}); S.setup={u1:{done:true}}")
      check(f'{w}x{hgt} desktop browser: not due', await pg.evaluate("!nudgeDue()"))
    await b.close()
  print(f'{sum(res)}/{len(res)} passed'); raise SystemExit(0 if all(res) else 1)
asyncio.run(main())
