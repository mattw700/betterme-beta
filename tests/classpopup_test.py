import asyncio, os
from playwright.async_api import async_playwright
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),'..'))
SHOTS=os.environ.get('SHOTS')
if SHOTS: os.makedirs(SHOTS,exist_ok=True)
async def main():
  res=[]
  def check(n,c,x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n,'' if c else str(x)[:300])
  async with async_playwright() as p:
    b=await p.chromium.launch(); errs=[]
    src=open(ROOT+'/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    async def setup(w,h,who):
      ctx=await b.new_context(viewport={'width':w,'height':h}); pg=await ctx.new_page(); pg.on('pageerror',lambda e:errs.append(str(e)))
      async def h_(r): return await r.fulfill(status=200,content_type='application/json',body='[]')
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',h_)
      await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.add_style_tag(content='*{animation:none!important;transition:none!important}#boot{display:none!important}')
      await pg.evaluate(f"document.querySelector('[data-act=as][data-u=\"{who}\"]').click()"); await pg.wait_for_timeout(250)
      await pg.evaluate("closeSheet()"); return pg
    for who in ('coach','admin'):
      for w,h in [(320,640),(360,740),(375,812),(390,844),(430,932),(812,375),(768,1024),(1280,800),(1440,900)]:
        pg=await setup(w,h,who); t=f'{who} {w}x{h}'
        await pg.evaluate("ui.tab='schedule'; render()"); await pg.wait_for_timeout(150)
        sel='.wkc [data-act=toggle],.wkm[data-act=selcls]' if w>=1024 and h>=561 else '[data-act=toggle]'
        await pg.evaluate("S.classes.forEach(c=>{if(c.date===today()&&!c.booked.length)c.booked.push({u:'u1',via:'plan'})})") if False else None
        btn=pg.locator(sel).first
        if not await btn.count(): check(t+' has a class button',False); continue
        bb=await btn.bounding_box(); check(t+' tap>=36',bb['height']>=36 or w>=1024,bb)
        await btn.scroll_into_view_if_needed(); await btn.click(); await pg.wait_for_timeout(200)
        on=await pg.evaluate("document.getElementById('sheet').classList.contains('on')"); check(t+' popup opens',on)
        check(t+' no inline expansion',await pg.evaluate("!document.querySelector('#main .li')"))
        ov=await pg.evaluate("document.documentElement.scrollWidth>innerWidth+1 || document.getElementById('sheetIn').scrollWidth>document.getElementById('sheetIn').clientWidth+1"); check(t+' no sideways scroll',not ov)
        if SHOTS: await pg.screenshot(path=f'{SHOTS}/{who}_{w}x{h}.png')
        await pg.keyboard.press('Escape'); check(t+' Escape closes',not await pg.evaluate("document.getElementById('sheet').classList.contains('on')"))
        await btn.click(); await pg.wait_for_timeout(100)
        await pg.click('#sheetIn .xbtn'); check(t+' X closes',not await pg.evaluate("document.getElementById('sheet').classList.contains('on')"))
        await btn.click(); await pg.wait_for_timeout(100)
        await pg.mouse.click(w//2,12); await pg.wait_for_timeout(100); check(t+' backdrop closes',not await pg.evaluate("document.getElementById('sheet').classList.contains('on')"))
        await pg.context.close()
    # coach Today
    pg=await setup(375,812,'coach'); await pg.evaluate("ui.tab='today'; render()"); 
    if await pg.locator('[data-act=toggle]').count():
      await pg.locator('[data-act=toggle]').first.click(); check('today opens popup',await pg.evaluate("document.getElementById('sheet').classList.contains('on')"))
    check('no page errors',not errs,errs)
    await b.close()
  print(sum(res),'/',len(res)); raise SystemExit(0 if all(res) else 1)
asyncio.run(main())
