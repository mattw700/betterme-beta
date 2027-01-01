# The ? beside Kwan's initials: opens the how-to guide on its main screen, and closes again. SHOTS=dir saves pictures.
# This repo is public, so its guide/ holds only a "locked" note. The guide checks build a readable copy from the guide sources
# (GUIDE, default /mnt/project-files/kwan-guide) in a temp folder and serve that in its place.
# Serve the repo first: python3 -m http.server 8773
import asyncio, os, shutil, subprocess, sys, tempfile
from playwright.async_api import async_playwright
SH=os.environ.get('SHOTS','/tmp/guide'); os.makedirs(SH,exist_ok=True)
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZES=[(320,568),(360,740),(375,667),(390,844),(430,932),(667,375),(844,390),(932,430),(820,1180),(1024,768),(1280,800),(1440,900),(1920,1080)]
# wherever the ? is tapped, the guide opens on its main screen
SPOTS=[('coach',"ui.tab='today'",'today'),('coach',"ui.tab='alerts';ui.atab='alerts'",'alerts'),('coach',"ui.tab='alerts';ui.atab='reports'",'reports'),
 ('coach',"ui.tab='schedule'",'schedule'),('coach',"ui.tab='members'",'members'),('coach',"ui.tab='kvideos'",'workouts'),('coach',"ui.tab='kchal'",'challenges'),
 ('coach',"ui.tab='sales';ui.kview='profile'",'profile'),('coach',"ui.tab='sales';ui.kview='money'",'sales'),('admin',"ui.tab='site'",'site')]
GUIDE=os.environ.get('GUIDE','/mnt/project-files/kwan-guide/')
if not os.path.isdir(GUIDE): sys.exit('no guide sources at '+GUIDE)
T=tempfile.mkdtemp(); shutil.copytree(GUIDE,T+'/src',ignore=shutil.ignore_patterns('__pycache__','preview')); os.makedirs(T+'/app')
for cmd in (['build.py'],['tools/to_app.py',T+'/app','--plain']): subprocess.run([sys.executable,*cmd],cwd=T+'/src',check=True,stdout=subprocess.DEVNULL)
async def readable(r):
  f=T+'/app/guide/'+r.request.url.split('/guide/',1)[1].split('?')[0].split('#')[0]
  if not os.path.exists(f): return await r.fulfill(status=404,body='no')
  await r.fulfill(path=f,content_type='text/html' if f.endswith('.html') else 'image/webp')
async def main():
  res=[]
  held=sorted(os.path.relpath(os.path.join(d,f),ROOT+'/guide') for d,_,fs in os.walk(ROOT+'/guide') for f in fs)
  note=open(ROOT+'/guide/index.html',encoding='utf-8').read()
  res.append(held==['index.html'] and 'class="view' not in note and '<img' not in note); res[-1] or print('FAIL the public repo holds a readable guide',held[:4])
  async with async_playwright() as p:
    b=await p.chromium.launch(executable_path='/opt/pw-browsers/chromium' if os.path.exists('/opt/pw-browsers/chromium') else None,args=['--no-sandbox'])
    src=open(ROOT+'/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    for n,(w,h) in enumerate(SIZES):
      ctx=await b.new_context(viewport={'width':w,'height':h},is_mobile=w<900,has_touch=w<900); pg=await ctx.new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]')); await pg.route('**/*ytimg.com/**',lambda r:r.abort())
      await pg.route('**/join/index.html*',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('http://localhost:8773/guide/**',readable)
      await pg.goto('http://localhost:8773/join/index.html'); await pg.wait_for_timeout(600)
      await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')
      def ck(name,ok,why=''):
        res.append(bool(ok))
        if not ok: print('FAIL',w,h,name,why)
      async def app(who,js):
        await pg.evaluate("([w,js])=>{S.me=w;closeSheet();eval(js);render();document.querySelector('#main').scrollTop=0}",[who,js]); await pg.wait_for_timeout(150)
      for who,js,want in (SPOTS if n in (3,9) else [SPOTS[0],SPOTS[6]]):
        await app(who,js)
        # header: the ? and the initials sit together on the right, nothing overlaps, no sideways scroll
        q=await pg.evaluate("""()=>{const B=s=>{const e=document.querySelector(s);return e&&e.getBoundingClientRect()},h=B('#hdr .helpq'),a=B('#hdr .av'),l=B('#hdr .logo'),v=B('#hdr .vasbtn');
          return {h:!!h,ok:!!h&&h.right<=a.left-6&&a.right<=innerWidth&&h.left>l.right&&Math.abs((h.top+h.bottom)-(a.top+a.bottom))<3&&h.width>=36&&document.documentElement.scrollWidth<=innerWidth,x:h&&[h.left,h.right,a.left,a.right,l.right]}}""")
        ck(want+' header',q['ok'],q)
        if want=='today': await pg.screenshot(path=f'{SH}/header_{w}x{h}.png')
        await pg.click('#hdr .helpq'); await pg.wait_for_function("document.querySelector('#guide.ready')",timeout=8000); await pg.wait_for_timeout(400)
        fr=await (await pg.query_selector('#guide iframe')).content_frame(); await fr.wait_for_selector('.view.on',timeout=8000)
        st=await fr.evaluate("""()=>({view:document.querySelector('.view.on').id,dark:document.documentElement.dataset.theme,x:[...document.querySelectorAll('.appx')].filter(b=>b.getBoundingClientRect().width>0).map(b=>{const r=b.getBoundingClientRect();return [r.left,r.top,r.right,innerWidth,document.elementFromPoint(r.left+r.width/2,r.top+r.height/2)?.closest('.appx')===b]}),side:document.documentElement.scrollWidth-innerWidth})""")
        ck(want+' opens the main screen',st['view']=='home',st)
        ck(want+' dark, one close button, on screen',st['dark']=='dark' and len(st['x'])==1 and st['x'][0][0]>=0 and st['x'][0][2]<=st['x'][0][3] and st['x'][0][1]>=0 and st['x'][0][4],st)
        ck(want+' no sideways scroll',st['side']<=1,st['side'])
        ck(want+' app behind is switched off',await pg.evaluate("document.getElementById('app').inert"))
        await pg.screenshot(path=f'{SH}/{want}_{w}x{h}.png')
        await fr.click('.appx:visible'); await pg.wait_for_timeout(150)
        ck(want+' closes',await pg.evaluate("!document.getElementById('guide')&&!document.getElementById('app').inert"))
      if n==3:
        # inside the guide: tap into a task, search, and the page hook hears each page
        await pg.evaluate("window.seen=[];const f=guidePage;guidePage=id=>seen.push(id);0")
        await app('coach',"ui.tab='kchal'"); await pg.click('#hdr .helpq'); await pg.wait_for_function("document.querySelector('#guide.ready')"); await pg.wait_for_timeout(300)
        fr=await (await pg.query_selector('#guide iframe')).content_frame()
        await fr.click('.view.on a.feat[href="#challenges"]'); await pg.wait_for_timeout(300)
        await fr.click('.view.on a[href="#post-challenge"]'); await pg.wait_for_timeout(300)
        ck('tap into a task',await fr.evaluate("document.querySelector('.view.on').id")=='post-challenge')
        await fr.click('#up'); await pg.wait_for_timeout(200); await fr.click('#up'); await pg.wait_for_timeout(200)
        ck('back to all topics',await fr.evaluate("document.querySelector('.view.on').id")=='home')
        x=await fr.evaluate("[...document.querySelectorAll('.appx')].filter(b=>b.getBoundingClientRect().width>0).length"); ck('close button on the front page',x==1,x)
        await fr.fill('#q','refund'); await pg.wait_for_timeout(300); ck('search works',await fr.evaluate("document.querySelector('.view.on').id")=='results')
        ck('page hook',await pg.evaluate("seen.join()")=='home,challenges,post-challenge,challenges,home',await pg.evaluate("seen.join()"))
        await pg.screenshot(path=f'{SH}/search_{w}x{h}.png')
        await fr.evaluate("document.activeElement.blur()"); await fr.press('body','Escape'); await pg.wait_for_timeout(150); ck('Escape inside the guide closes',await pg.evaluate("!document.getElementById('guide')"))
        # Escape from the app closes it too
        await pg.click('#hdr .helpq'); await pg.wait_for_function("document.querySelector('#guide.ready')"); await pg.keyboard.press('Escape'); await pg.wait_for_timeout(150)
        ck('Escape closes',await pg.evaluate("!document.getElementById('guide')"))
        # members never see the button
        await app('u1',"ui.tab='home'"); ck('no ? for a member',await pg.evaluate("!document.querySelector('.helpq')"))
        await app('u1',"ui.tab='profile'"); ck('no ? on a member profile',await pg.evaluate("!document.querySelector('.helpq')"))
        # the super user's View as button keeps its place beside the ?
        await pg.evaluate("S.users.push({id:'super',name:'Super',email:'s@sample.test',role:'admin',super:true,live:true,uid:'sx'});sb.sess=()=>({uid:'sx'})"); await app('coach',"ui.tab='today'")
        q=await pg.evaluate("(()=>{const B=s=>document.querySelector(s).getBoundingClientRect(),v=B('#hdr .vasbtn'),h=B('#hdr .helpq'),l=B('#hdr .logo'),a=B('#hdr .av');return v.left>=l.right-1&&v.right<=h.left&&h.right<=a.left&&a.right<=innerWidth})()")
        ck('View as, ? and initials fit',q); await pg.screenshot(path=f'{SH}/viewas_{w}x{h}.png')
      ck('no errors',not errs,errs[:3]); await ctx.close()
    # the page as it ships (script still wrapped), through the sample coach sign-in: the close button only appears if the guide can reach the app
    ctx=await b.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True); pg=await ctx.new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]')); await pg.route('**/*ytimg.com/**',lambda r:r.abort())
    await pg.route('http://localhost:8773/guide/**',readable)
    await pg.goto('http://localhost:8773/join/index.html?as=coach'); await pg.wait_for_selector('#hdr .helpq',timeout=15000); await pg.wait_for_timeout(2500)
    await pg.click('#hdr .helpq'); await pg.wait_for_function("document.querySelector('#guide.ready')",timeout=8000)
    fr=await (await pg.query_selector('#guide iframe')).content_frame(); n=await fr.locator('.appx').count()
    res.append(n==1); n==1 or print('FAIL shipped page: close button',n)
    await fr.click('.appx'); await pg.wait_for_timeout(200); ok=await pg.evaluate("!document.getElementById('guide')"); res.append(ok); ok or print('FAIL shipped page: closes')
    res.append(not errs); errs and print('FAIL shipped page errors',errs[:3]); await ctx.close()
    # what the test site itself shows behind the ?: only the locked note, and it closes
    ctx=await b.new_context(viewport={'width':375,'height':667},is_mobile=True,has_touch=True); pg=await ctx.new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]')); await pg.route('**/*ytimg.com/**',lambda r:r.abort())
    await pg.goto('http://localhost:8773/join/index.html?as=coach'); await pg.wait_for_selector('#hdr .helpq',timeout=15000); await pg.wait_for_timeout(2500)
    for how in ('button','Escape'):
      await pg.click('#hdr .helpq'); await pg.wait_for_function("document.querySelector('#guide.ready')",timeout=8000)
      fr=await (await pg.query_selector('#guide iframe')).content_frame(); await fr.wait_for_selector('.appx',timeout=8000)
      said=await fr.inner_text('body'); res.append('The guide is locked' in said and len(said)<120); res[-1] or print('FAIL locked note',said[:200])
      await pg.screenshot(path=f'{SH}/locked_note.png')
      if how=='button': await fr.click('.appx')
      else: await fr.press('body','Escape')
      await pg.wait_for_timeout(200); res.append(await pg.evaluate("!document.getElementById('guide')&&!document.getElementById('app').inert")); res[-1] or print('FAIL locked note closes by',how)
    res.append(not errs); errs and print('FAIL locked note errors',errs[:3]); await ctx.close()
    await b.close()
  print(f'{sum(res)} of {len(res)} checks passed'); raise SystemExit(0 if all(res) else 1)
asyncio.run(main())
