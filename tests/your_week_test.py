# "Your week" on Home: booked count and one circle a day, past days, weekends, weeks with no class, tapping a day, and real data loaded back to Monday. SHOTS=dir saves pictures. Needs the server on 8773.
import asyncio, json, os, sys
from playwright.async_api import async_playwright
SH=os.environ.get('SHOTS','/tmp/your_week'); os.makedirs(SH,exist_ok=True)
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZES=[(320,640),(360,740),(375,812),(390,844),(430,932),(568,320),(844,390),(820,1180),(1024,768),(1280,800),(1440,900),(1920,1080)]
SET="""([D,mine])=>{S.guideSeen={coach:true,admin:true};S.me='u1';ui.tab='home';S.weekDone=[];const o=S.classes[0]||window.O;window.O=o;
S.classes=D.map((d,i)=>({...o,id:'m'+i,key:null,name:'Power & Performance',date:d,time:'05:00',cap:10,extra:0,note:'',booked:mine.includes(d)?[{u:'u1'}]:[]}));closeSheet();render()}"""
GET="({t:document.querySelector('.ywn').innerText.replace(/\\s+/g,' ').trim(),d:[...document.querySelectorAll('.ywx')].map(e=>e.innerText.trim()+(e.classList.contains('on')?'+':'')+(e.classList.contains('off')?'-':'')+(e.classList.contains('now')?'*':'')+(e.tagName==='BUTTON'?'':'.'))})"
FIT="""(()=>{const c=document.querySelector('.yw').getBoundingClientRect(),x=[...document.querySelectorAll('.ywx')].map(e=>e.getBoundingClientRect());
return {page:document.documentElement.scrollWidth<=innerWidth,inside:x.every(r=>r.left>=c.left&&r.right<=c.right&&r.bottom<=c.bottom),row:new Set(x.map(r=>Math.round(r.top))).size===1,tap:x.every(r=>r.height>=44&&r.width>=(x.length>5?22:36)),apart:x.every((r,i)=>!i||r.left>=x[i-1].right-1)}})()"""
W=['2026-12-28','2026-12-29','2026-12-30','2026-12-31']; N=['2027-01-04','2027-01-05','2027-01-06','2027-01-07','2027-01-08']
async def main():
  res=[]
  def ck(n,ok,x=''):
    res.append(bool(ok))
    if not ok: print('FAIL',n,str(x)[:400])
  async with async_playwright() as p:
    b=await p.chromium.launch(executable_path='/opt/pw-browsers/chromium' if os.path.exists('/opt/pw-browsers/chromium') else None,args=['--no-sandbox'])
    src=open(ROOT+'/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    async def page(w,h,now,api=None,init=None):
      ctx=await b.new_context(viewport={'width':w,'height':h},timezone_id='America/Chicago',device_scale_factor=2 if w<500 else 1); pg=await ctx.new_page(); pg.errs=[]; pg.on('pageerror',lambda e:pg.errs.append(str(e)))
      await pg.clock.install(time=now)
      if init: await pg.add_init_script(init)
      async def sb(r): await r.fulfill(status=200,content_type='application/json',body=json.dumps(api(r.request.url) if api else []))
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/*.supabase.co/**',sb)
      await pg.route('**/join/index.html*',lambda r:r.fulfill(body=src,content_type='text/html'))
      await pg.goto('http://localhost:8773/join/index.html'); await pg.wait_for_timeout(700); return ctx,pg
    async def size(w,h):
      ctx,pg=await page(w,h,'2026-12-30T15:40:00-06:00'); t=f'{w}x{h}'
      await pg.add_style_tag(content='#boot{display:none!important}')
      await pg.evaluate(SET,[W+N,['2026-12-28','2026-12-31']]); g=await pg.evaluate(GET)
      ck(t+' Wednesday',g=={'t':'2 classes booked this week','d':['Mon+.','Tue.','Wed*','Thu+','Fri-']},g)
      f=await pg.evaluate(FIT); ck(t+' fits',all(f.values()),f)
      if h<400: await pg.evaluate("document.querySelector('.yw').scrollIntoView({block:'center'})")
      await pg.screenshot(path=f'{SH}/home_{t}.png')
      await pg.evaluate(SET,[W+['2027-01-01','2027-01-02','2027-01-03'],W]); g=await pg.evaluate(GET); f=await pg.evaluate(FIT)
      ck(t+' weekend classes add their days',len(g['d'])==7 and all(f.values()),(g,f))
      await pg.evaluate(SET,[W,[]]); g=await pg.evaluate(GET); ck(t+' none booked',g['t']=='No classes booked this week',g); await pg.screenshot(path=f'{SH}/none_{t}.png')
      await pg.click('.ywx:nth-child(4)'); ck(t+' a day opens in Classes',await pg.evaluate("ui.tab+ui.day")=='classes2026-12-31')
      ck(t+' no errors',not pg.errs,pg.errs); await ctx.close()
    for i in range(0,len(SIZES),4): await asyncio.gather(*(size(*s) for s in SIZES[i:i+4]))
    for now,D,m,want in [
      ('2026-12-28T04:00:00-06:00',W,W[:1],{'t':'1 class booked this week','d':['Mon+*','Tue','Wed','Thu','Fri-']}),
      ('2027-01-02T10:00:00-06:00',W+N,N[:2],{'t':'2 classes booked next week','d':['Mon+','Tue+','Wed','Thu','Fri']}),
      ('2027-01-03T10:00:00-06:00',N,[],{'t':'No classes booked next week','d':['Mon','Tue','Wed','Thu','Fri']}),
      ('2027-01-02T10:00:00-06:00',W+['2027-01-02']+N,W,{'t':'4 classes booked this week','d':['Mon+.','Tue+.','Wed+.','Thu+.','Fri.','Sat*']})]:
      ctx,pg=await page(390,844,now); await pg.evaluate(SET,[D,m]); g=await pg.evaluate(GET); ck(now,g==want and not pg.errs,(g,pg.errs)); await ctx.close()
    # a real signed-in member on Thursday: Monday's class still counts, and older classes stay out of everything else
    seen=[]
    def api(u):
      if '/auth/v1/user' in u: return {'id':'u','email':'a@b.com'}
      if '/profiles' in u: return [{'id':'u','name':'Sam Lee','email':'a@b.com','phone':'9725550142','role':'client','created_at':'2026-12-01T00:00:00Z'}]
      if '/classes?' in u: seen.append(u); return [{'id':'c%d'%i,'starts_at':d+'T11:00:00+00:00','name':'Class %d'%i,'cap':10,'location_id':'l1','note':'','description':''} for i,d in enumerate(W)]
      if '/locations?' in u: return [{'id':'l1','name':'BetterMe Fitness','address':'','lat':None,'lng':None,'is_main':True}]
      if '/bookings?' in u: return [{'class_id':c,'user_id':'u','via':'founder','guest_name':None,'no_show_at':None,'checked_in_at':None} for c in ('c0','c1','c3')]
      return []
    AUTH="localStorage.setItem('betterme-auth-v1',JSON.stringify({at:'x',rt:'y',exp:Date.now()+9e6,uid:'u',email:'a@b.com'}));"
    ctx,pg=await page(390,844,'2026-12-31T04:00:00-06:00',api,AUTH); await pg.wait_for_timeout(1500)
    ck('signed in for real',await pg.evaluate("me()&&me().name")=='Sam Lee')
    await pg.evaluate("closeSheet();document.querySelectorAll('#tour').forEach(e=>e.remove());ui.tab='home';render()"); g=await pg.evaluate(GET)
    ck('live: Monday and Tuesday still count on Thursday',g=={'t':'3 classes booked this week','d':['Mon+.','Tue+.','Wed.','Thu+*','Fri-']},g)
    ck('live: asks for classes since Monday',seen and 'starts_at=gte.2026-12-28T06:00:00.000Z' in seen[0],seen[:1])
    ck('live: older classes kept apart',await pg.evaluate("S.classes.map(c=>c.id).join()+'|'+S.weekDone.map(c=>c.id).join()")=='c2,c3|c0,c1',await pg.evaluate("S.classes.map(c=>c.id).join()+'|'+S.weekDone.map(c=>c.id).join()"))
    ck('live: no errors',not pg.errs,pg.errs); await pg.screenshot(path=f'{SH}/live_390.png'); await ctx.close(); await b.close()
  print(f'{sum(res)}/{len(res)} passed'); sys.exit(0 if all(res) else 1)
asyncio.run(main())
