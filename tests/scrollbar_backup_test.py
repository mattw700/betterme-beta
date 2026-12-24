import asyncio, os
from playwright.async_api import async_playwright
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),'..'))
async def main():
  res=[]; errs=[]
  def check(n,c,x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n, '' if c else str(x)[:400])
  async with async_playwright() as p:
    b=await p.chromium.launch()
    src=open(ROOT+'/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    async def page(kind,w,h,who):
      kw=dict(viewport={'width':w,'height':h})
      if kind=='touch': kw.update(is_mobile=True,has_touch=True,device_scale_factor=2)
      ctx=await b.new_context(**kw); pg=await ctx.new_page(); pg.on('pageerror',lambda e:errs.append(str(e)))
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
      await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(250)
      await pg.add_style_tag(content='*{animation:none!important;transition:none!important}#boot{display:none!important}')
      await pg.evaluate(f"document.querySelector('[data-act=as][data-u=\"{who}\"]').click()"); await pg.wait_for_timeout(150); await pg.evaluate("closeSheet()")
      return ctx,pg
    SB="getComputedStyle(document.querySelector('#sheet .in'),'::-webkit-scrollbar').width"
    LONG="openSheet('<div class=hd>Long</div>'+Array.from({length:60},(_,i)=>'<p>Line '+i+'</p>').join(''))"
    # mouse computers: slim custom scroll bar in pop ups, at several sizes
    for (w,h) in ((1024,768),(1366,768),(1440,900),(1920,1080),(2560,1440)):
      ctx,pg=await page('mouse',w,h,'coach')
      await pg.evaluate(LONG); await pg.wait_for_timeout(100)
      sw=await pg.evaluate(SB)
      check(f'{w}x{h} mouse: pop up scroll bar is the slim custom one',sw=='14px',sw)
      sc=await pg.evaluate("(()=>{const e=document.querySelector('#sheet .in');return e.scrollHeight>e.clientHeight})()")
      check(f'{w}x{h} mouse: the long pop up really scrolls',sc)
      await ctx.close()
    # touch phones and tablets keep their own bars
    for (w,h) in ((360,740),(390,844),(430,932),(820,1180)):
      ctx,pg=await page('touch',w,h,'coach')
      await pg.evaluate(LONG); await pg.wait_for_timeout(100)
      sw=await pg.evaluate(SB)
      check(f'{w}x{h} touch: pop up scroll bar left alone',sw!='14px',sw)
      await ctx.close()
    # Kwan's Profile: no Backup & go-live button anywhere, Sign out stays
    for kind,w,h in (('mouse',1440,900),('mouse',1100,800),('touch',390,844),('touch',360,740),('touch',820,1180)):
      ctx,pg=await page(kind,w,h,'coach')
      for view in ('profile','money'):
        await pg.evaluate(f"ui.tab='sales'; ui.kview='{view}'; render()"); await pg.wait_for_timeout(80)
        txt=await pg.evaluate("document.getElementById('main').innerText")
        check(f'{kind} {w}x{h} coach {view}: no Backup or go-live box','Backup' not in txt and 'go-live' not in txt and not await pg.evaluate("!!document.querySelector('[data-act=backup]')"),txt[:120])
      await pg.evaluate("ui.tab='sales'; ui.kview='profile'; render()"); await pg.wait_for_timeout(80)
      check(f'{kind} {w}x{h} coach profile: Sign out still there',await pg.evaluate("!!document.querySelector('[data-act=signout]')"))
      await ctx.close()
    check('no page errors',not errs,errs)
    await b.close()
  print('RESULT','PASS' if all(res) else 'FAIL',sum(res),'/',len(res))
asyncio.run(main())
