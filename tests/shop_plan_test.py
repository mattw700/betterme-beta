# The Founder card in the Shop for a paying Founder, one whose card isn't set up, one past due, and everyone else. SHOTS=dir saves pictures.
import asyncio, os
from playwright.async_api import async_playwright
SH=os.environ.get('SHOTS','/tmp/shopplan'); os.makedirs(SH,exist_ok=True)
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZES=[(320,640),(360,740),(375,812),(390,844),(430,932),(568,320),(844,390),(820,1180),(1024,768),(1280,800),(1440,900),(1920,1080)]
F="id:'founder',start:addDays(today(),-10)"
CASES={ # name: (plan, button, must show, must not show)
 'mine':("{%s,end:addDays(today(),19)}"%F,None,['Your plan','Renews','contact Coach Kwan','1 free guest pass'],['Best value','/month','Up to']),
 'setup':("{%s,end:addDays(today(),19),man:true}"%F,'Set up payment',['Your plan','/month','Your first charge is'],['Best value','Up to','Renews']),
 'due':("{%s,end:addDays(today(),-1),man:true}"%F,'Set up payment',['Your plan','keep booking'],['Best value','first charge']),
 'soon':("{%s,end:addDays(today(),1),man:true}"%F,'Set up payment',['Your plan','keep booking'],['Best value','first charge']),
 'ended':("{%s,end:addDays(today(),-1)}"%F,'Join',['Best value','/month'],['Your plan','Renews']),
 'pack':("{id:'pack8',start:today(),end:addDays(today(),20),credits:4}",'Join',['Best value','/month'],['Your plan','Renews']),
 'none':("undefined",'Join',['Best value','/month'],['Your plan','Renews'])}
async def main():
  res=[]
  def ck(n,ok,x=''):
    res.append(bool(ok))
    if not ok: print('FAIL',n,str(x)[:300])
  async with async_playwright() as p:
    b=await p.chromium.launch(executable_path='/opt/pw-browsers/chromium' if os.path.exists('/opt/pw-browsers/chromium') else None,args=['--no-sandbox'])
    src=open(ROOT+'/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    async def one(w,h):
      ctx=await b.new_context(viewport={'width':w,'height':h}); pg=await ctx.new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
      await pg.route('**/join/index.html*',lambda r:r.fulfill(body=src,content_type='text/html'))
      await pg.goto('http://localhost:8773/join/index.html'); await pg.wait_for_timeout(500)
      await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')
      for n,(plan,btn,yes,no) in CASES.items():
        await pg.evaluate("S.me='u1';S.prices=Object.assign({},S.prices,{founder:149.99});S.plans.u1=%s;if(!S.plans.u1)delete S.plans.u1;ui.tab='shop';closeSheet();render();scrollTo(0,0)"%plan); await pg.wait_for_timeout(120)
        t=await pg.inner_text('#app .memcard'); bt=await pg.eval_on_selector_all('#app .memcard button','e=>e.map(x=>x.innerText.trim())')
        ck(f'{w} {n} button',bt==([btn] if btn else []),bt)
        for y in yes: ck(f'{w} {n} shows {y}',y.lower() in t.lower(),t)
        for y in no: ck(f'{w} {n} hides {y}',y.lower() not in t.lower(),t)
        ck(f'{w} {n} fits',await pg.evaluate("document.documentElement.scrollWidth<=innerWidth&&!(window.__bad=[...document.querySelectorAll('#app .memcard *')].filter(e=>e.scrollWidth>e.clientWidth+1&&getComputedStyle(e).display!=='inline').map(e=>e.outerHTML.slice(0,90)+e.scrollWidth+'/'+e.clientWidth)).length"),await pg.evaluate("window.__bad"))
        ck(f'{w} {n} packages stay',await pg.locator('#app .pk').count()==4)
        await pg.screenshot(path=f'{SH}/{n}_{w}x{h}.png')
        if btn:
          await pg.evaluate("document.querySelector('#app .memcard button').click()"); await pg.wait_for_timeout(120); ck(f'{w} {n} opens checkout',await pg.evaluate("sheet.classList.contains('on')")); 
      await pg.evaluate("S.discounts={u1:{kind:'pct',val:20,n:0,until:NEVER,note:'',at:0}};S.plans.u1={id:'founder',start:today(),end:addDays(today(),9),man:true};closeSheet();render()"); t=await pg.inner_text('#app .memcard'); ck(f'{w} discount kept on setup','119.99' in t and 'Coach discount' in t,t)
      await pg.evaluate("S.me='coach';ui.tab='shopprev';render()"); t=await pg.inner_text('#app .memcard'); ck(f'{w} coach preview unchanged','Join' in t and 'Best value' in t,t)
      ck(f'{w} no errors',not errs,errs); await ctx.close()
    await asyncio.gather(*(one(*s) for s in SIZES[:6])); await asyncio.gather(*(one(*s) for s in SIZES[6:]))
    await b.close()
  print('RESULT','PASS' if all(res) else 'FAIL',sum(res),'/',len(res))
asyncio.run(main())
