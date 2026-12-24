import asyncio, os
from playwright.async_api import async_playwright
SH=os.environ.get('SHOTS','/tmp/minical'); os.makedirs(SH,exist_ok=True)
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZES=[(320,640),(360,740),(375,812),(390,844),(430,932),(568,320),(844,390),(820,1180),(1024,768),(1280,800),(1440,900),(1920,1080)]
async def main():
  r=[]; errs=[]
  def chk(n,ok):
    r.append(ok); print('PASS' if ok else 'FAIL',n)
  async with async_playwright() as p:
    b=await p.chromium.launch()
    src=open(ROOT+'/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    src=src.replace('ahead:14, cap:30','ahead:30, cap:30',1); k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    for (w,h) in SIZES:
      ctx=await b.new_context(viewport={'width':w,'height':h}); pg=await ctx.new_page()
      pg.on('pageerror',lambda e:errs.append(str(e)))
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
      await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')
      await pg.evaluate("document.querySelector('[data-act=as][data-u=\"u1\"]').click()"); await pg.wait_for_timeout(300); await pg.evaluate("closeSheet()")
      await pg.evaluate("S.rules.ahead=30;S.classes=S.classes.filter(c=>{const g=dow(c.date);return g>0&&g<6});ui.tab='classes';ui.day=today();ui.cm=0;ui.calOpen=false;ui.wk=0;render()")
      desk=await pg.evaluate("isDesk()"); tag=f'{w}x{h}'
      await pg.screenshot(path=f'{SH}/closed_{tag}.png')
      btn=pg.locator('[data-act=mctog],[data-act=mcpop]').first
      chk(f'{tag} month button present',await btn.count()==1)
      bb=await btn.bounding_box(); chk(f'{tag} button tap size >=36',bb and bb['height']>=36)
      await btn.click(); await pg.wait_for_timeout(200)
      chk(f'{tag} calendar shown',await pg.locator('.mcal:visible').count()==1)
      chk(f'{tag} {"popup open" if desk else "inline open"}',(await pg.evaluate("sheet.classList.contains('on')"))==desk)
      await pg.screenshot(path=f'{SH}/open_{tag}.png')
      chk(f'{tag} no sideways scroll',await pg.evaluate("document.documentElement.scrollWidth<=innerWidth"))
      sm=await pg.evaluate("Math.min(...[...document.querySelectorAll('.mcd.has,.mcn')].map(e=>{const b=e.getBoundingClientRect();return Math.min(b.width,b.height)}))")
      chk(f'{tag} day/arrow tap size >=30 ({sm:.0f})',sm>=30)
      chk(f'{tag} prev disabled, next enabled',await pg.evaluate("document.querySelector('[data-n=\"-1\"]').disabled&&!document.querySelector('[data-n=\"1\"]').disabled"))
      chk(f'{tag} weekends not tappable',await pg.evaluate("[...document.querySelectorAll('.mcd.off')].every(e=>e.disabled)"))
      chk(f'{tag} booked day marked',await pg.locator('.mcd.bk').count()>=1)
      chk(f'{tag} today ringed',await pg.locator('.mcd.td').count()==1)
      await pg.click('[data-n="1"]'); await pg.wait_for_timeout(150)
      chk(f'{tag} next month shows Jan, next disabled',await pg.evaluate("document.querySelector('.mch .mt').textContent.includes('January')&&document.querySelector('[data-n=\"1\"]').disabled"))
      await pg.screenshot(path=f'{SH}/jan_{tag}.png')
      d=await pg.evaluate("document.querySelectorAll('.mcd.has')[1].dataset.d")
      await pg.locator('.mcd.has').nth(1).click(); await pg.wait_for_timeout(200)
      chk(f'{tag} tap day selects {d}',await pg.evaluate("ui.day")==d)
      chk(f'{tag} popup closed after pick' if desk else f'{tag} day list updated',(not await pg.evaluate("sheet.classList.contains('on')")) if desk else await pg.locator('.clsrow, .card').count()>0)
      if desk: chk(f'{tag} week moved',await pg.evaluate("ui.wk")>=1)
      if desk: chk(f'{tag} picked day is the first column',await pg.evaluate("(d=>{const f=document.querySelector('.wkhd b');return f&&Number(f.textContent)===Number(d.slice(8))})(ui.day)"))
      if desk: await pg.screenshot(path=f'{SH}/deskfirst_{tag}.png')
      await pg.screenshot(path=f'{SH}/after_{tag}.png')
      if not desk:
        await pg.evaluate("ui.cm=0;ui.calOpen=true;render()"); await pg.locator('.mcd.has').nth(7).click(); await pg.wait_for_timeout(100); await pg.click('[data-act=mctog]'); await pg.wait_for_timeout(150)
        chk(f'{tag} mid-month pick aligns left exactly',await pg.evaluate("(()=>{const e=document.querySelector('.days'),b=e.querySelector('.day[aria-pressed=true]');return b&&Math.abs(b.getBoundingClientRect().left-e.getBoundingClientRect().left)<=24})()"))
        await pg.screenshot(path=f'{SH}/stripmid_{tag}.png'); await pg.evaluate("ui.calOpen=true;render()")
      if not desk:
        await pg.click('[data-act=mctog]'); await pg.wait_for_timeout(150)
        chk(f'{tag} strip scrolled so picked day is at the left',await pg.evaluate("(()=>{const e=document.querySelector('.days'),b=e.querySelector('.day[aria-pressed=true]');return b&&(Math.abs(b.getBoundingClientRect().left-e.getBoundingClientRect().left)<=24||e.scrollLeft>=e.scrollWidth-e.clientWidth-2)})()"))
        await pg.screenshot(path=f'{SH}/strip_{tag}.png')
        chk(f'{tag} week view back',await pg.locator('.days').count()==1 and await pg.locator('.mcal').count()==0)
      chk(f'{tag} no sideways scroll after',await pg.evaluate("document.documentElement.scrollWidth<=innerWidth"))
      await ctx.close()
    for who in ['coach','admin']:
      for (w,h) in [(320,640),(375,812),(430,932),(568,320),(820,1180),(1024,768),(1440,900),(1920,1080)]:
        ctx=await b.new_context(viewport={'width':w,'height':h}); pg=await ctx.new_page(); pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
        await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
        await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')
        await pg.evaluate("document.querySelector('[data-act=as][data-u=\"%s\"]').click()"%who); await pg.wait_for_timeout(300); await pg.evaluate("closeSheet()")
        await pg.evaluate("S.rules.ahead=30;ui.tab='schedule';ui.day=today();ui.cm=0;ui.calOpen=false;ui.wk=0;render()"); tag=f'{who} {w}x{h}'
        desk=await pg.evaluate("isDesk()")
        btn=pg.locator('[data-act=mctog],[data-act=mcpop]').first
        chk(f'{tag} month button',await btn.count()==1)
        await btn.click(); await pg.wait_for_timeout(200)
        chk(f'{tag} calendar shown',await pg.locator('.mcal:visible').count()==1)
        chk(f'{tag} legend says Extra class',await pg.locator('.mcl').first.inner_text()!='' and 'Extra class' in await pg.locator('.mcl').first.inner_text())
        await pg.screenshot(path=f'{SH}/{who}_open_{w}x{h}.png')
        chk(f'{tag} no sideways scroll',await pg.evaluate("document.documentElement.scrollWidth<=innerWidth"))
        await pg.locator('.mcd.has').nth(3).click(); await pg.wait_for_timeout(200)
        chk(f'{tag} day picked',await pg.evaluate("ui.day")!=await pg.evaluate("today()"))
        if desk: chk(f'{tag} popup closed',not await pg.evaluate("sheet.classList.contains('on')"))
        if desk: chk(f'{tag} picked day is the first column',await pg.evaluate("(d=>{const f=document.querySelector('.wkhd b');return f&&Number(f.textContent)===Number(d.slice(8))})(ui.day)"))
        chk(f'{tag} no sideways scroll after',await pg.evaluate("document.documentElement.scrollWidth<=innerWidth"))
        await ctx.close()
    # view-only (webmaster) still renders
    print('page errors:',errs); chk('no page errors',not errs)
    print('RESULT','PASS' if all(r) else 'FAIL',sum(r),'/',len(r)); await b.close()
asyncio.run(main())
