# Welcome tour with the Home Screen and notification pages: who gets which pages, swiping, Next, Skip, where it ends, fits every size. SHOTS=dir saves pictures. Needs the server on 8773.
import asyncio, os
from playwright.async_api import async_playwright
SH=os.environ.get('SHOTS','/tmp/tour'); os.makedirs(SH,exist_ok=True)
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZES=[(320,640),(360,740),(375,667),(375,812),(390,844),(430,932),(568,320),(844,390),(820,1180),(1180,820),(1024,768),(1280,800),(1440,900),(1920,1080)]
IPH='Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1'
AND='Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36'
FIT="""()=>{const t=document.getElementById('tour'),b=t.querySelector('.box').getBoundingClientRect(),i=ui.tourI||0,p=t.querySelectorAll('.pg')[i],pr=p.getBoundingClientRect(),n=t.querySelector('.ft .btn').getBoundingClientRect(),k=t.querySelector('.skip').getBoundingClientRect(),h=p.querySelector('.big').getBoundingClientRect();
const inside=[...p.querySelectorAll('*')].every(e=>{const r=e.getBoundingClientRect();return !r.width||r.left>=pr.left-1&&r.right<=pr.right+1});
return {box:b.top>=-1&&b.bottom<=innerHeight+1&&b.left>=-1&&b.right<=innerWidth+1,snap:Math.abs(pr.left-t.querySelector('.track').getBoundingClientRect().left)<2,inside,noscroll:p.scrollHeight<=p.clientHeight+1,btn:n.height>=44&&n.bottom<=innerHeight,skip:k.height>=44&&[...p.querySelectorAll('.big,h2,.rw,.ex')].every(e=>{const r=e.getBoundingClientRect();return r.right<=k.left||r.left>=k.right||r.top>=k.bottom-8||r.bottom<=k.top}),wide:document.documentElement.scrollWidth<=innerWidth}}"""
async def main():
  res=[]
  def ck(n,ok,x=''):
    res.append(bool(ok))
    if not ok: print('FAIL',n,str(x)[:300])
  async with async_playwright() as p:
    b=await p.chromium.launch(executable_path='/opt/pw-browsers/chromium' if os.path.exists('/opt/pw-browsers/chromium') else None,args=['--no-sandbox'])
    src=open(ROOT+'/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    async def page(w,h,ua=None,q=''):
      ctx=await b.new_context(viewport={'width':w,'height':h},user_agent=ua,has_touch=w<1024); pg=await ctx.new_page(); pg.errs=[]; pg.on('pageerror',lambda e:pg.errs.append(str(e)))
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
      await pg.route('**/join/index.html*',lambda r:r.fulfill(body=src,content_type='text/html'))
      await pg.goto('http://localhost:8773/join/index.html'+q); await pg.wait_for_timeout(500); return ctx,pg
    KEYS="[...document.querySelectorAll('.tour .pg')].map(e=>e.dataset.k)"
    up="!!document.getElementById('tour')"
    NEW="S.me='u1';S.setup={};S.signs={};S.pushOk={};ui.tab='home';render()"
    SIGN="document.getElementById('sg-w').checked=true;document.getElementById('sg-t').checked=true;document.getElementById('sg-name').value='Sam Test';document.querySelector('#sign [type=submit]').click()"
    async def look(w,h):
      ctx,pg=await page(w,h,q='?as=u1&tour=1'); t=f'{w}x{h}'
      ck(t+' beta link opens the tour',await pg.evaluate(up)); ck(t+' address tidied','tour' not in pg.url,pg.url)
      tops=[]
      keys=await pg.evaluate(KEYS); n=len(keys); ck(t+' pages',keys==['home','push','book','bring','set'],keys)
      for i in range(n):
        f=await pg.evaluate(FIT); ck(f'{t} page {i+1} fits',all(f.values()),f); tops.append(await pg.evaluate("i=>document.querySelectorAll('.tour .big')[i].getBoundingClientRect().top",i))
        await pg.screenshot(path=f'{SH}/p{i+1}_{t}.png')
        ck(f'{t} page {i+1} button',await pg.inner_text('.tour .ft .btn')==['Next','Not now','Next','Next','Book a class'][i])
        if i==1:
          await pg.click('[data-act=tourpush]'); await pg.wait_for_timeout(100); ck(t+' notifications turn on',await pg.locator('.tour .rw.ok').is_visible() and await pg.inner_text('.tour .ft .btn')=='Next' and await pg.evaluate('pushOn(S.me)')); await pg.screenshot(path=f'{SH}/p2on_{t}.png')
        if i<n-1: await pg.click('.tour .ft .btn'); await pg.wait_for_timeout(700)
      b4=await pg.evaluate("[...document.querySelectorAll('.pg[data-k=bring] .rw')].map(e=>e.textContent)"); ck(t+' Good attitude is last',len(b4)==4 and b4[-1]=='Good attitude!',b4)
      ck(t+' icon stays put',h<561 or max(tops)-min(tops)<1.5,tops)
      end=await pg.evaluate("document.querySelector('.tour .ft .btn').dataset.end"); await pg.click('.tour .ft .btn'); await pg.wait_for_timeout(150)
      ck(t+' ends on the right tab',not await pg.evaluate(up) and await pg.evaluate('ui.tab')==end and not await pg.evaluate("document.getElementById('app').inert"))
      await pg.evaluate("render()"); ck(t+' does not come back',not await pg.evaluate(up)); ck(t+' no errors',not pg.errs,pg.errs); await ctx.close()
    for i in range(0,len(SIZES),4): await asyncio.gather(*(look(*s) for s in SIZES[i:i+4]))
    APP="Object.defineProperty(navigator,'standalone',{get:()=>true,configurable:true})"
    # a new member in iPhone Safari: waiver, then straight into the tour, no setup pop up
    ctx,pg=await page(390,844,IPH); await pg.evaluate(NEW); ck('waiver first',await pg.evaluate("ui.sheetKind")=='sign' and not await pg.evaluate(up))
    await pg.evaluate(SIGN); await pg.wait_for_timeout(200); k=await pg.evaluate(KEYS); ck('then the tour with both setup pages',k==['home','push','book','bring','set'] and not await pg.evaluate("sheet.classList.contains('on')"),k)
    txt=await pg.evaluate("document.querySelector('.tour').textContent"); ck('Safari: real steps, no dead button','Share' in txt and 'Add to Home Screen' in txt and await pg.locator('[data-act=tourpush]').count()==0)
    for i in (0,1): await pg.evaluate("i=>{const t=document.querySelector('.tour .track');t.scrollTo({left:i*t.clientWidth,behavior:'instant'})}",i); await pg.wait_for_timeout(400); f=await pg.evaluate(FIT); ck(f'iPhone page {i+1} fits',all(f.values()),f); await pg.screenshot(path=f'{SH}/iphone_p{i+1}.png')
    await pg.evaluate("document.querySelector('.tour .track').scrollLeft=9999"); await pg.wait_for_timeout(500); ck('swiping moves dots and button',await pg.evaluate("ui.tourI")==4 and await pg.inner_text('.tour .skip')=='Close')
    await pg.set_viewport_size({'width':844,'height':390}); await pg.wait_for_timeout(400); f=await pg.evaluate(FIT); ck('turning the phone keeps the page',f['snap'] and await pg.evaluate("ui.tourI")==4,f)
    await pg.click('.tour .skip'); ck('close stays on Home',not await pg.evaluate(up) and await pg.evaluate("ui.tab")=='home' and await pg.evaluate("!!S.setup.u1.tour&&S.setup.u1.done&&Date.now()-S.setup.u1.at<9000"))
    await pg.reload(); await pg.wait_for_timeout(500); ck('not again after reopening',not await pg.evaluate(up)); ck('no errors',not pg.errs,pg.errs); await ctx.close()
    # iPhone pages on every phone size
    async def ios(w,h):
      ctx,pg=await page(w,h,IPH,'?as=u1&tour=1')
      for i in (0,1): await pg.evaluate("i=>{const t=document.querySelector('.tour .track');t.scrollTo({left:i*t.clientWidth,behavior:'instant'})}",i); await pg.wait_for_timeout(400); f=await pg.evaluate(FIT); ck(f'iPhone {w}x{h} page {i+1} fits',all(f.values()),f); await pg.screenshot(path=f'{SH}/ios{i+1}_{w}x{h}.png')
      await ctx.close()
    for i in range(0,9,3): await asyncio.gather(*(ios(*s) for s in SIZES[i:i+3]))
    # the Home Screen app's first opening (its own storage, waiver already signed): only notifications
    ctx,pg=await page(390,844,IPH); await pg.evaluate(APP); await pg.evaluate("S.me='u1';S.setup={};S.pushOk={};render()"); k=await pg.evaluate(KEYS); ck('Home Screen app: only the notifications page',k==['push'],k)
    await pg.screenshot(path=f'{SH}/app_push.png'); f=await pg.evaluate(FIT); ck('one page fits',all(f.values()),f)
    await pg.click('[data-act=tourpush]'); await pg.wait_for_timeout(100); ck('then Done',await pg.inner_text('.tour .ft .btn')=='Done'); await pg.click('.tour .ft .btn'); await pg.evaluate('render()'); ck('and it is finished',not await pg.evaluate(up) and await pg.evaluate("ui.tab")=='home'); await ctx.close()
    # a new member who went straight from page 1 to the Home Screen app still gets the rest
    ctx,pg=await page(390,844,IPH); await pg.evaluate(APP); await pg.evaluate("S.me='u1';S.setup={};S.pushOk={};S.signs.u1.waiver.at=Date.now()-6e5;render()"); k=await pg.evaluate(KEYS); ck('new member in the Home Screen app: notifications, then the rest',k==['push','book','bring','set'],k)
    await pg.click('.tour .skip'); await pg.evaluate('render()'); ck('and only once',not await pg.evaluate(up)); await ctx.close()
    # computer: no setup pages; Escape closes
    ctx,pg=await page(1280,800); await pg.evaluate(NEW); await pg.evaluate(SIGN); await pg.wait_for_timeout(200); k=await pg.evaluate(KEYS); ck('computer: no phone setup pages',k==['book','bring','set'],k); await pg.keyboard.press('Escape'); ck('Escape closes',not await pg.evaluate(up)); await ctx.close()
    # everyone else
    ctx,pg=await page(390,844,IPH); await pg.evaluate("S.me='u1';render()"); ck('existing member, already set up: nothing',not await pg.evaluate(up))
    await pg.evaluate("S.setup={};S.pushOk={};render()"); k=await pg.evaluate(KEYS); ck('existing member on a new phone: only setup pages',k==['home','push'],k); await pg.click('.tour .skip'); await pg.evaluate('render()'); ck('once',not await pg.evaluate(up))
    for r in ('coach','admin'): await pg.evaluate("r=>{closeSheet();S.me=r;ui.tab=r==='coach'?'today':'schedule';render()}",r); ck(r+': no tour',not await pg.evaluate(up))
    await pg.evaluate("S.me='u1';S.setup={};render()"); ck('open again',await pg.evaluate(up)); await pg.evaluate("S.me=null;render()"); ck('signing out takes it down',not await pg.evaluate(up)); await ctx.close()
    # Android shares storage: tour in the browser, the app asks once about notifications
    ctx,pg=await page(412,915,AND); await pg.evaluate("S.me='u1';S.setup={u1:{done:true,tour:1,at:1}};S.pushOk={};render()"); ck('Android browser: tour stays away',not await pg.evaluate(up))
    await pg.evaluate(APP); await pg.evaluate("render()"); k=await pg.evaluate(KEYS); ck('Android app: asks about notifications',k==['push'],k); await pg.click('.tour .ft .btn'); await pg.evaluate('render()'); ck('Android app: asks once',not await pg.evaluate(up)); await ctx.close()
    # no plan: says Shop first and ends there
    ctx,pg=await page(390,844); await pg.evaluate("S.me='u1';S.plans={};S.setup={u1:{fresh:true}};S.pushOk={};render()"); t=await pg.inner_text('.tour .pg[data-k=book]'); ck('no plan: Shop first','Shop' in t,t); await pg.screenshot(path=f'{SH}/noplan_390x844.png')
    for _ in range(4): await pg.click('.tour .ft .btn'); await pg.wait_for_timeout(700)
    ck('no plan: See plans',await pg.inner_text('.tour .ft .btn')=='See plans'); await pg.click('.tour .ft .btn'); ck('no plan: opens the Shop',await pg.evaluate("ui.tab")=='shop'); await ctx.close()
    # the button on the homepage
    ctx,pg=await page(320,640); await pg.goto('http://localhost:8773/index.html?app=signin'); await pg.wait_for_timeout(500); await pg.screenshot(path=f'{SH}/signin_320.png'); await pg.click('#testbox a[href*="tour=1"]'); await pg.wait_for_timeout(700); ck('test button opens the tour',await pg.locator('#tour').count()==1); await ctx.close()
    # a phone that still holds an older copy: the update check must bring the same test link back, not the homepage
    for q,sel in (('?as=u1&tour=1','#tour'),('?as=u1&tour=reminder','#sheet.on .remsteps')):
      ctx=await b.new_context(viewport={'width':390,'height':844},user_agent=IPH); pg=await ctx.new_page(); hits=[]
      async def old(r):
        hits.append(r.request.url); raw=open(ROOT+'/join/index.html',encoding='utf-8').read()
        await r.fulfill(body=raw if 'v=' in r.request.url else __import__('re').sub(r"const APP_VERSION = '\d+'","const APP_VERSION = '20260101000000'",raw),content_type='text/html')
      await pg.route('**/join/index.html*',old); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
      await pg.goto('http://localhost:8773/join/index.html'+q); await pg.wait_for_timeout(2500); ck('older copy on the phone '+q,await pg.locator(sel).count()==1 and len(hits)==2,hits); await ctx.close()
    for w,h in SIZES[:9]:
      ctx,pg=await page(w,h,IPH,'?as=u1&tour=reminder'); t=await pg.inner_text('#sheetIn'); ck(f'{w} reminder: both instructions','Add to Home Screen' in t and 'Turn on notifications' in t and not await pg.evaluate(up),t)
      ck(f'{w} reminder fits',await pg.evaluate("sheetIn.scrollHeight<=sheetIn.clientHeight+1&&document.documentElement.scrollWidth<=innerWidth"),await pg.evaluate("[sheetIn.scrollHeight,sheetIn.clientHeight]")); await pg.screenshot(path=f'{SH}/rem_{w}x{h}.png'); await ctx.close()
    await b.close()
  print(sum(res),'/',len(res)); raise SystemExit(0 if all(res) else 1)
asyncio.run(main())
