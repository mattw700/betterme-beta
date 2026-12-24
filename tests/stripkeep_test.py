import asyncio, os
from playwright.async_api import async_playwright
SH=os.environ.get('SHOTS','/tmp/stripkeep'); os.makedirs(SH,exist_ok=True)
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZES=[(320,640),(360,740),(375,812),(390,844),(430,932),(568,320),(844,390),(820,1180)]
async def main():
  r=[]
  def chk(n,ok): r.append(ok); print('PASS' if ok else 'FAIL',n)
  async with async_playwright() as p:
    b=await p.chromium.launch(executable_path='/opt/pw-browsers/chromium',args=['--no-sandbox'])
    src=open(ROOT+'/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    src=src.replace('ahead:14, cap:30','ahead:30, cap:30',1); k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    for (w,h) in SIZES:
      ctx=await b.new_context(viewport={'width':w,'height':h}); pg=await ctx.new_page()
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
      await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')
      await pg.evaluate("document.querySelector('[data-act=as][data-u=\"u1\"]').click()"); await pg.wait_for_timeout(300); await pg.evaluate("closeSheet()")
      tag=f'{w}x{h}'
      await pg.evaluate("S.rules.ahead=30;ui.tab='classes';ui.calOpen=false;ui.day=today();render()")
      if await pg.evaluate("isDesk()"): continue
      await pg.evaluate("document.querySelector('.days').scrollLeft=9999")
      before=await pg.evaluate("document.querySelector('.days').scrollLeft")
      await pg.evaluate("(()=>{const bs=[...document.querySelectorAll('.days .day')];const bb=bs.filter(x=>{const r=x.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth}).pop();bb.click()})()")
      await pg.wait_for_timeout(200)
      after=await pg.evaluate("document.querySelector('.days').scrollLeft")
      vis=await pg.evaluate("(()=>{const b=document.querySelector('.days .day[aria-pressed=true]');const r=b.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth})()")
      chk(f'{tag} strip keeps scroll ({before}->{after})',before>0 and abs(before-after)<2)
      chk(f'{tag} picked day visible',vis)
      await pg.screenshot(path=f'{SH}/{tag}.png')
      await ctx.close()
  print('ALL PASS' if all(r) else 'SOME FAIL', len(r))
asyncio.run(main())
