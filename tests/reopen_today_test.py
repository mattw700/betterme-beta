import asyncio, os
from playwright.async_api import async_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZES=[(320,640),(375,812),(430,932),(568,320),(844,390),(820,1180),(1024,768),(1440,900),(1920,1080)]
async def main():
  r=[]
  def chk(n,ok): r.append(ok); print('PASS' if ok else 'FAIL',n)
  async with async_playwright() as p:
    b=await p.chromium.launch()
    src=open(ROOT+'/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    src=src.replace('ahead:14, cap:30','ahead:30, cap:30',1); k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    for (w,h) in SIZES:
      ctx=await b.new_context(viewport={'width':w,'height':h}); pg=await ctx.new_page()
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
      await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.evaluate("document.querySelector('[data-act=as][data-u=\"u1\"]').click()"); await pg.wait_for_timeout(300); await pg.evaluate("closeSheet()")
      await pg.evaluate("ui.tab='classes';ui.day=addDays(today(),9);ui.wk=1;ui.wd=2;render();saveUi()")
      saved=await pg.evaluate("JSON.parse(localStorage.getItem('betterme-ui-v1')).tab")
      await pg.reload(); await pg.wait_for_timeout(400)
      await pg.evaluate("document.querySelector('[data-act=as][data-u=\"u1\"]')&&document.querySelector('[data-act=as][data-u=\"u1\"]').click()"); await pg.wait_for_timeout(300)
      st=await pg.evaluate("({d:ui.day===today(),wk:ui.wk||0,wd:ui.wd||0})")
      chk(f'{w}x{h} reopen -> today',st['d'] and st['wk']==0 and st['wd']==0)
      await ctx.close()
  print('ALL PASS' if all(r) else 'SOME FAIL',len(r))
asyncio.run(main())
