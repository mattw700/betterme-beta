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
    async def setup(w,h):
      ctx=await b.new_context(viewport={'width':w,'height':h}); pg=await ctx.new_page(); pg.on('pageerror',lambda e:errs.append(str(e)))
      async def h_(r): return await r.fulfill(status=200,content_type='application/json',body='[]')
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',h_)
      await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.add_style_tag(content='*{animation:none!important;transition:none!important}#boot{display:none!important}')
      await pg.evaluate("document.querySelector('[data-act=as][data-u=coach]').click()"); await pg.wait_for_timeout(250)
      await pg.evaluate("closeSheet()"); return pg
    pg=await setup(390,844)
    check('no whole-day option left',await pg.evaluate("!document.body.innerHTML.includes('whole day')"))
    d2=await pg.evaluate("addDays(today(),2)")
    await pg.evaluate("S.classes.filter(c=>c.date==='%s').forEach(c=>c.booked=[{u:'u1',via:'credit'}]); S.plans.u1=S.plans.u1||{}; S.plans.u1.credits=1"%d2)
    cid=await pg.evaluate("S.classes.find(c=>c.date==='%s').id"%d2)
    await pg.evaluate("cancelSheet(findCls('%s'))"%cid); await pg.wait_for_timeout(100)
    await pg.fill('#cc-why','Studio closed'); await pg.click('#cancelcls [type=submit]'); await pg.wait_for_timeout(200)
    m=await pg.evaluate("S.notices.filter(x=>x.to==='u1'&&x.kind==='coachcancel').map(x=>x.text)")
    check('alert has reason',len(m)==1 and 'Studio closed' in m[0],m)
    check('credit returned',await pg.evaluate("S.plans.u1.credits")>=2)
    check('class gone',await pg.evaluate("!findCls('%s')"%cid))
    await pg.evaluate("S.classes.filter(c=>c.date==='%s').forEach(c=>c.booked=[])"%d2)
    cid=await pg.evaluate("S.classes.find(c=>c.date==='%s')?.id"%d2)
    if cid:
      await pg.evaluate("cancelSheet(findCls('%s'))"%cid); await pg.click('#cancelcls [type=submit]'); await pg.wait_for_timeout(200); check('cancel without reason works',await pg.evaluate("!findCls('%s')"%cid))
    for w,h in [(320,640),(360,740),(375,812),(390,844),(430,932),(568,320),(812,375),(768,1024),(1024,768),(1280,800),(1440,900),(1920,1080)]:
      pg=await setup(w,h); t=f'{w}x{h}'
      cid=await pg.evaluate("S.classes.find(c=>!isPast(c)).id")
      await pg.evaluate("cancelSheet(findCls('%s'))"%cid); await pg.wait_for_timeout(100)
      r=await pg.evaluate("(()=>{const s=document.querySelector('#cancelcls').getBoundingClientRect();return {l:s.left,r:s.right,w:innerWidth,sx:document.documentElement.scrollWidth<=innerWidth+1,fs:[...document.querySelectorAll('#cancelcls input,#cancelcls button,#cancelcls p')].every(e=>parseFloat(getComputedStyle(e).fontSize)>=14)}})()")
      check(t+' fits',r['l']>=-1 and r['r']<=r['w']+1 and r['sx'] and r['fs'],r)
      if SHOTS: await pg.screenshot(path=f'{SHOTS}/cancel_{t}.png')
    check('no page errors',not errs,errs)
  print(f'{sum(res)}/{len(res)} passed'); raise SystemExit(0 if all(res) else 1)
asyncio.run(main())
