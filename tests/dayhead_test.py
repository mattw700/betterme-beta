import asyncio, os
from playwright.async_api import async_playwright
SH=os.environ.get('SHOTS','/tmp/dayhead'); os.makedirs(SH,exist_ok=True)
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZES=[(320,640),(360,740),(375,812),(390,844),(430,932),(568,320),(844,390),(820,1180),(1024,768),(1280,800),(1440,900),(1920,1080)]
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
      await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')
      await pg.evaluate("document.querySelector('[data-act=as][data-u=\"u1\"]').click()"); await pg.wait_for_timeout(300); await pg.evaluate("closeSheet()")
      tag=f'{w}x{h}'
      await pg.evaluate("S.rules.ahead=30;ui.tab='classes';ui.calOpen=false;ui.wk=0;ui.wd=0;ui.day=today();render()")
      desk=await pg.evaluate("isDesk()")
      if desk:
        # desktop shows a week grid; its bar must follow the picked day
        hd=lambda: pg.evaluate("document.querySelector('.wkbar .hd').textContent")
        chk(f'{tag} desk today -> This week',await hd()=='This week')
        await pg.evaluate("ui.day=addDays(today(),14);ui.wk=2;ui.wd=0;render()")
        chk(f'{tag} desk +14d shows a date range',' to ' in await hd())
        await pg.screenshot(path=f'{SH}/far_{tag}.png')
      else:
        lab=lambda: pg.evaluate("document.querySelector('.sechd .lbl.sec').textContent")
        chk(f'{tag} today -> This week',await lab()=='This week')
        for off,exp in [(0,'This week'),(7,'Next week'),(14,None),(25,None)]:
          await pg.evaluate(f"ui.day=addDays(today(),{off});render()")
          l=await lab()
          if exp is None: exp=await pg.evaluate("['January','February','March','April','May','June','July','August','September','October','November','December'][parse(ui.day).getMonth()]")
          chk(f'{tag} +{off}d -> {exp}',l==exp)
          ov=await pg.evaluate("(()=>{const e=document.querySelector('.sechd');const l=e.querySelector('.lbl'),b=e.querySelector('button');return l.getBoundingClientRect().right<=b.getBoundingClientRect().left+1&&document.documentElement.scrollWidth<=innerWidth})()")
          chk(f'{tag} +{off}d fits, no overlap',ov)
        await pg.screenshot(path=f'{SH}/far_{tag}.png')
        chk(f'{tag} week boundary logic',await pg.evaluate("(()=>{const t=today();let ok=true;for(let i=0;i<21;i++){ui.day=addDays(t,i);const l=dayHead();const dw=(parse(t).getDay()+6)%7;const exp=i<=6-dw?'This week':i<=13-dw?'Next week':['January','February','March','April','May','June','July','August','September','October','November','December'][parse(ui.day).getMonth()];if(l!==exp)ok=false}return ok})()"))
      await ctx.close()
    await b.close()
  print(sum(r),'/',len(r)); raise SystemExit(0 if all(r) else 1)
asyncio.run(main())
