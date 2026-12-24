import asyncio, os, sys
from playwright.async_api import async_playwright
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),'..'))
SHOTS=os.environ.get('SHOTS')  # dir for screenshots, optional
if SHOTS: os.makedirs(SHOTS,exist_ok=True)
async def main():
  res=[]
  def check(n,c,x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n, '' if c else str(x)[:300])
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
      return pg
    async def as_(pg,who,tab=None):
      await pg.evaluate("S.me=null; DB.save()"); await pg.reload(); await pg.wait_for_timeout(350)
      await pg.add_style_tag(content='*{animation:none!important;transition:none!important}#boot{display:none!important}')
      await pg.evaluate("closeSheet()")
      await pg.evaluate(f"document.querySelector('[data-act=as][data-u=\"{who}\"]').click()"); await pg.wait_for_timeout(250)
      await pg.evaluate("closeSheet()")
      if tab: await pg.evaluate(f"ui.tab='{tab}'; render()"); await pg.wait_for_timeout(150)
    async def shot(pg,n):
      if SHOTS: await pg.screenshot(path=f'{SHOTS}/{n}.png')
    async def noscroll(pg,n):
      ov=await pg.evaluate("document.documentElement.scrollWidth>innerWidth+1 || document.getElementById('main').scrollWidth>document.getElementById('main').clientWidth+1")
      check(n+': no sideways scroll',not ov)
    # desktop sizes
    for (w,h) in ((1100,800),(1440,900),(1920,1080),(2560,1440)):
      pg=await setup(w,h); t=f'{w}x{h}'
      await as_(pg,'u1','home'); await shot(pg,f'{t}-client-home')
      st=await pg.evaluate("({nav:getComputedStyle(document.getElementById('nav')).flexDirection, nx:document.getElementById('nav').getBoundingClientRect().width, labels:[...document.querySelectorAll('#nav button')].map(b=>b.textContent.trim())})")
      check(t+': sidebar nav, same order',st['nav']=='column' and 200<st['nx']<=270 and st['labels']==['Home','Classes','Shop','Workouts','Challenges','Profile'],st)
      await noscroll(pg,t+' home')
      await as_(pg,'u1','classes'); await shot(pg,f'{t}-client-classes')
      n=await pg.evaluate("document.querySelectorAll('.wkcol').length"); check(t+': week grid has 7 columns',n==7,n)
      bk=await pg.evaluate("document.querySelector('.wkc [data-act=book]')?1:0")
      if bk:
        await pg.evaluate("document.querySelector('.wkc [data-act=book]').click()"); await pg.wait_for_timeout(250)
        check(t+': Book from grid works',await pg.evaluate("S.classes.some(c=>c.booked.some(b=>b.u==='u1'))"))
      await pg.evaluate("closeSheet()"); await noscroll(pg,t+' classes')
      await pg.evaluate("document.querySelector('[data-act=wk][data-d=\"1\"]')?.click()"); await pg.wait_for_timeout(150)
      check(t+': next week works',await pg.evaluate("ui.wk")>=0)
      for tab in ('shop','chal','profile','videos'):
        await as_(pg,'u1',tab); await shot(pg,f'{t}-client-{tab}'); await noscroll(pg,f'{t} client {tab}')
      await as_(pg,'coach','today'); await shot(pg,f'{t}-coach-today'); await noscroll(pg,t+' coach today')
      await as_(pg,'coach','schedule'); await shot(pg,f'{t}-coach-schedule')
      check(t+': coach grid',await pg.evaluate("document.querySelectorAll('.wkcol').length")==7)
      await pg.evaluate("document.querySelector('.wkc [data-act=toggle]').click()"); await pg.wait_for_timeout(150)
      check(t+": open class opens a pop up",await pg.evaluate("document.getElementById(\"sheet\").classList.contains(\"on\")"))
      await as_(pg,'coach','members'); await shot(pg,f'{t}-coach-members')
      check(t+': members detail panel',await pg.evaluate("!!document.querySelector('.mpanel')"))
      await pg.evaluate("document.querySelectorAll('[data-act=member]')[1].click()"); await pg.wait_for_timeout(150)
      check(t+': picking a member updates panel without a pop up',await pg.evaluate("!document.getElementById('sheet').classList.contains('on') && !!document.querySelector('.mpanel')"))
      await noscroll(pg,t+' members')
      for tab in ('alerts','kvideos','kchal'):
        await as_(pg,'coach',tab); await shot(pg,f'{t}-coach-{tab}')
      await as_(pg,'admin','schedule'); await shot(pg,f'{t}-admin-schedule')
      for tab in ('members','shop','site','chal','kvideos'):
        await as_(pg,'admin',tab); await shot(pg,f'{t}-admin-{tab}'); await noscroll(pg,f'{t} admin {tab}')
      await pg.evaluate("openSheet('<div class=hd>Test</div><p>hello</p>')"); await shot(pg,f'{t}-sheet')
      check(t+': sheet centred',await pg.evaluate("(r=>Math.abs((r.left+r.right)/2-innerWidth/2)<2)(document.querySelector('#sheet .in').getBoundingClientRect())"))
      await pg.context.close()
    # Home page matrix: many resolutions, with and without a booked class
    for (w,h) in ((1024,768),(1024,1366),(1100,800),(1280,720),(1366,768),(1440,900),(1536,864),(1680,1050),(1920,1080),(2560,1440),(3440,1440)):
      pg=await setup(w,h); t=f'{w}x{h}'
      for state in ('booked','empty'):
        await as_(pg,'u1','home')
        if state=='empty':
          await pg.evaluate("S.classes.forEach(c=>{c.booked=c.booked.filter(b=>b.u!=='u1')}); render()"); await pg.wait_for_timeout(150)
        await shot(pg,f'home-{t}-{state}')
        m=await pg.evaluate("""(()=>{const q=s=>document.querySelector(s),r=e=>e&&e.getBoundingClientRect();
          const card=q('.hcols>div:first-child>.card'),sech=q('.hcols .sechd'),foot=q('.homefoot'),cols=q('.hcols'),small=q('.title small'),fl=q('.homefoot .follow'),lf=q('.homefoot .legalfoot'),days=q('.hcols .days');
          const date=q('.hcols>div:first-child .card>.row:first-child .mut');
          return {gap:r(sech).top-r(card).bottom, small:parseFloat(getComputedStyle(small).fontSize), footBelow:r(foot).top>=r(cols).bottom-1, follow:!!fl, legal:!!lf&&lf.children.length>=3,
            footInView:r(foot).right<=innerWidth+1, dateSize:date?parseFloat(getComputedStyle(date).fontSize):99, dateLeft:date?(r(date).left-r(card).left)<260:true,
            daysFit:r(days).right<=innerWidth+1&&r(days).height>60, sideways:document.getElementById('main').scrollWidth>document.getElementById('main').clientWidth+1, challengeBelowDays:true}})()""")
        check(f'home {t} {state}: spacing between hero and week header >=24px',m['gap']>=24,m)
        check(f'home {t} {state}: greeting text >=18px',m['small']>=18,m)
        check(f'home {t} {state}: socials+legal links at bottom',m['follow'] and m['legal'] and m['footBelow'],m)
        check(f'home {t} {state}: week row fits, no sideways scroll',m['daysFit'] and not m['sideways'] and m['footInView'],m)
        if state=='booked': check(f'home {t}: date/time readable and beside the Booked tag',m['dateSize']>=17 and m['dateLeft'],m)
      await pg.context.close()
    # Challenges creed: readable at many sizes
    for (w,h) in ((1024,768),(1100,800),(1280,720),(1366,768),(1440,900),(1920,1080),(2560,1440),(3440,1440)):
      pg=await setup(w,h); t=f'{w}x{h}'
      for who in ('u1','coach'):
        await as_(pg,who,'chal' if who=='u1' else 'kchal'); await shot(pg,f'creed-{t}-{who}')
        m=await pg.evaluate("""(()=>{const c=document.querySelector('.creed'),p=c.querySelector('p'),r=c.getBoundingClientRect(),pr=p.getBoundingClientRect();return {ch:r.height,pf:parseFloat(getComputedStyle(p).fontSize),hf:parseFloat(getComputedStyle(c.querySelector('h2')).fontSize),w:r.width,over:c.scrollWidth>c.clientWidth+1,fit:pr.left>=r.left&&pr.right<=r.right,side:document.getElementById('main').scrollWidth>document.getElementById('main').clientWidth+1}})()""")
        check(f'creed {t} {who}: text 15-22px, heading >=18px',m['pf']>=15 and m['pf']<=22 and m['hf']>=18 and m['ch']<=(300 if w<1300 else 260 if w<1700 else 330),m)
        check(f'creed {t} {who}: fits box, no sideways scroll',m['fit'] and not m['over'] and not m['side'],m)
      await pg.context.close()
    # Sign-in screen: intro text must stay on desktop, and on tall-enough phones without the testing box
    for (w,h) in ((1024,600),(1280,650),(1366,700),(1440,900),(1920,1080),(2560,1440)):
      pg=await setup(w,h); t=f'{w}x{h}'
      await pg.evaluate("S.me=null; DB.save()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.add_style_tag(content='#boot{display:none!important}'); await shot(pg,f'login-{t}')
      m=await pg.evaluate("(()=>{const v=s=>{const e=document.querySelector(s);return !!e&&getComputedStyle(e).display!=='none'&&e.getBoundingClientRect().height>0};return {tag:v('.login.lg .tag'),fh:v('.login.lg .followhd'),hd:v('.login.lg .card.stack .hd'),side:document.getElementById('main').scrollWidth>document.getElementById('main').clientWidth+1}})()")
      check(f'login {t}: "Book classes" line, "Follow Coach Kwan" heading and card heading shown',m['tag'] and m['fh'] and m['hd'] and not m['side'],m)
      await pg.context.close()
    for (w,h) in ((375,736),(390,740),(430,760),(440,744)):
      pg=await setup(w,h); t=f'{w}x{h}'
      await pg.evaluate("S.me=null; DB.save()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.add_style_tag(content='#boot{display:none!important}'); await pg.evaluate("document.querySelector('.testbox')?.remove()")
      m=await pg.evaluate("(()=>{const v=s=>{const e=document.querySelector(s);return !!e&&getComputedStyle(e).display!=='none'};const m=document.getElementById('main');return {tag:v('.login.lg .tag'),fh:v('.login.lg .followhd'),scroll:m.scrollHeight>m.clientHeight+1}})()")
      check(f'live phone {t}: intro text shown and no scrolling',m['tag'] and m['fh'] and not m['scroll'],m)
      await pg.context.close()
    # phones + landscape must NOT get desktop layout
    for (w,h) in ((320,640),(360,740),(375,812),(390,844),(430,932),(932,430),(844,390)):
      pg=await setup(w,h); t=f'{w}x{h}'
      await as_(pg,'u1','classes'); await shot(pg,f'{t}-phone-classes')
      st=await pg.evaluate("({desk:isDesk(), grid:document.querySelectorAll('.wkgrid').length, strip:document.querySelectorAll('.days').length})")
      check(t+': phone has no desktop layout',not st['desk'] and st['grid']==0 and st['strip']==1,st)
      await noscroll(pg,t+' classes')
      await pg.context.close()
    for (w,h) in ((768,1024),(820,1180)):
      pg=await setup(w,h); t=f'{w}x{h}'
      await as_(pg,'u1','home'); await shot(pg,f'{t}-tablet-home'); await noscroll(pg,t+' tablet home')
      await as_(pg,'u1','shop'); await shot(pg,f'{t}-tablet-shop')
      await pg.context.close()
    check('no page errors',not errs,errs)
    await b.close()
  print('RESULT','PASS' if all(res) else 'FAIL',sum(res),'/',len(res))
asyncio.run(main())
