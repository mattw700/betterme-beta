import asyncio
from playwright.async_api import async_playwright
async def main():
  res=[]
  def check(n,c,x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n,'' if c else str(x)[:250])
  async with async_playwright() as p:
    b=await p.chromium.launch(); pg=await b.new_page(viewport={'width':390,'height':844}); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
    src=open('/home/claude/betterme-beta/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html'))
    await pg.goto('http://localhost:8771/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
    await pg.evaluate("S.signs={}; S.setup={}; S.me='u3'; ui.signAsked=false; ui.tab='home'; DB.save(); render()"); await pg.wait_for_timeout(400)
    check('waiver sheet is open for an unsigned client', await pg.locator('#sign').count()==1)
    check('no red X on the waiver', await pg.locator('#sheet .xbtn').count()==0)
    check('no Not now button', 'Not now' not in await pg.locator('#sheet').inner_text())
    await pg.mouse.click(190,30); await pg.wait_for_timeout(200)
    check('tapping outside does not close it', await pg.locator('#sign').count()==1)
    await pg.keyboard.press('Escape'); await pg.wait_for_timeout(200)
    check('Escape does not close it', await pg.locator('#sign').count()==1)
    await pg.evaluate("closeSheet(); render()"); await pg.wait_for_timeout(200)
    check('it comes straight back if forced shut', await pg.locator('#sign').count()==1)
    await pg.evaluate("document.querySelector('[name=w]').checked=true; document.querySelector('[name=t]').checked=true; document.getElementById('sg-name').value='Casey Test'; document.querySelector('#sign').requestSubmit()"); await pg.wait_for_timeout(500)
    check('signing lets them through', await pg.locator('#sign').count()==0 and await pg.evaluate("signed(S.me)"))
    check('no page errors', not errs, errs)
    await b.close()
  print('RESULT','PASS' if all(res) else 'FAIL',sum(res),'/',len(res))
asyncio.run(main())
