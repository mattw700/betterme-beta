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
    src=open(ROOT+'/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    async def setup(w,h,who='coach'):
      ctx=await b.new_context(viewport={'width':w,'height':h}); pg=await ctx.new_page(); pg.on('pageerror',lambda e:errs.append(str(e)))
      async def h_(r): return await r.fulfill(status=200,content_type='application/json',body='[]')
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',h_)
      await pg.goto('http://localhost:8773/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.add_style_tag(content='*{animation:none!important;transition:none!important}#boot{display:none!important}')
      await pg.evaluate(f"document.querySelector('[data-act=as][data-u=\"{who}\"]').click()"); await pg.wait_for_timeout(250)
      await pg.evaluate("closeSheet()"); return pg
    # logic: day cancel in demo mode
    pg=await setup(390,844)
    r=await pg.evaluate("""()=>{ const d=addDays(today(),1); let L=S.classes.filter(c=>c.date===d); if(L.length<2){return {err:'need 2 classes '+L.length}}
      L.forEach(c=>{c.booked=[{u:'u1',via:'credit'}]}); S.plans.u1=S.plans.u1||{}; S.plans.u1.credits=2; const before=S.notices.filter(n=>n.to==='u1').length;
      return {d, n:L.length, before}}""")
    check('tomorrow has classes',not r.get('err'),r)
    d=r['d']; n=r['n']
    await pg.evaluate(f"ui.tab='schedule'; ui.day='{d}'; render()"); await pg.wait_for_timeout(150)
    check('mobile has Cancel all button',await pg.locator('[data-act=askday]').count()==1)
    await pg.locator('[data-act=askday]').click(); await pg.wait_for_timeout(200)
    check('day sheet open',await pg.locator('#cancelday').count()==1)
    txt=await pg.inner_text('#cd-sum'); check('summary counts classes',f'{n} classes' in txt and '1 client gets' in txt,txt)
    if SHOTS: await pg.screenshot(path=SHOTS+'/day_390.png')
    await pg.fill('#cd-why','Kwan is sick, back Thursday'); await pg.click('#cd-go'); await pg.wait_for_timeout(250)
    r2=await pg.evaluate(f"""()=>({{left:S.classes.filter(c=>c.date==='{d}').length, credits:S.plans.u1.credits, msgs:S.notices.filter(x=>x.to==='u1'&&x.kind==='coachcancel').map(x=>x.text)}})""")
    check('classes removed',r2['left']==0,r2); check('credits returned (2->2+n)',r2['credits']==2+n,r2)
    check('one alert with reason',len(r2['msgs'])==1 and 'Kwan is sick' in r2['msgs'][0],r2)
    # empty day
    await pg.evaluate(f"ui.day='{d}'; render()"); check('no button on empty day',await pg.locator('[data-act=askday]').count()==0)
    await pg.evaluate(f"cancelDaySheet('{d}')"); await pg.wait_for_timeout(100)
    check('empty day disables go',await pg.locator('#cd-go').is_disabled())
    await pg.evaluate("closeSheet()")
    # single class with reason
    d2=await pg.evaluate("addDays(today(),2)")
    await pg.evaluate(f"ui.day='{d2}'; ui.tab='schedule'; S.classes.filter(c=>c.date==='{d2}').forEach(c=>c.booked=[{{u:'u1',via:'plan'}}]); render()")
    cid=await pg.evaluate(f"S.classes.find(c=>c.date==='{d2}').id")
    await pg.evaluate(f"document.dispatchEvent(new Event('x'))")
    await pg.evaluate(f"cancelSheet(findCls('{cid}'))"); await pg.wait_for_timeout(100)
    await pg.fill('#cc-why','Studio closed'); await pg.click('#cancelcls [type=submit]'); await pg.wait_for_timeout(200)
    m=await pg.evaluate("S.notices.filter(x=>x.to==='u1'&&x.kind==='coachcancel').map(x=>x.text)")
    check('single cancel has reason',any('Studio closed' in t for t in m),m)
    # admin cannot
    pa=await setup(390,844,'admin'); await pa.evaluate("ui.tab='schedule'; render()")
    check('admin has no cancel-day button',await pa.locator('[data-act=askday]').count()==0)
    # layouts
    for w,h in [(320,640),(360,740),(375,812),(390,844),(430,932),(568,320),(812,375),(768,1024),(1024,768),(1280,800),(1440,900),(1920,1080)]:
      pg=await setup(w,h); t=f'{w}x{h}'
      await pg.evaluate("ui.tab='schedule'; ui.day=addDays(today(),1); render()"); await pg.wait_for_timeout(150)
      btn=pg.locator('[data-act=askday]').first; check(t+' button exists',await btn.count()>=1)
      await btn.scroll_into_view_if_needed(); bb=await btn.bounding_box(); check(t+' button tap>=36',bb['height']>=36,bb)
      if SHOTS: await pg.screenshot(path=f'{SHOTS}/sched_{t}.png')
      await btn.click(); await pg.wait_for_timeout(200)
      sx=await pg.evaluate("document.documentElement.scrollWidth<=innerWidth+1"); check(t+' no sideways scroll',sx)
      sh=await pg.evaluate("(()=>{const s=document.querySelector('#cancelday');const r=s.getBoundingClientRect();return {l:r.left,r:r.right,w:innerWidth}})()")
      check(t+' sheet inside screen',sh['l']>=-1 and sh['r']<=sh['w']+1,sh)
      fs=await pg.evaluate("[...document.querySelectorAll('#cancelday input,#cancelday button,#cancelday p')].every(e=>parseFloat(getComputedStyle(e).fontSize)>=14)"); check(t+' text>=14',fs)
      if SHOTS: await pg.screenshot(path=f'{SHOTS}/daysheet_{t}.png')
      await pg.evaluate("closeSheet()")
      cid=await pg.evaluate("(()=>{const c=S.classes.find(c=>!isPast(c));return c.id})()")
      await pg.evaluate(f"cancelSheet(findCls('{cid}'))"); await pg.wait_for_timeout(100)
      if SHOTS: await pg.screenshot(path=f'{SHOTS}/clssheet_{t}.png')
      sx=await pg.evaluate("document.documentElement.scrollWidth<=innerWidth+1"); check(t+' class sheet no sideways',sx)
    check('no page errors',not errs,errs)
  print(f'{sum(res)}/{len(res)} passed'); raise SystemExit(0 if all(res) else 1)
asyncio.run(main())
