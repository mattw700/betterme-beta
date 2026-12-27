# Member search and filters at every size (coach and webmaster), creed under the challenges, "No contract" on the homepage. SHOTS=dir saves pictures.
import asyncio, os
from playwright.async_api import async_playwright
SH=os.environ.get('SHOTS','/tmp/msearch'); os.makedirs(SH,exist_ok=True)
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZES=[(320,640),(360,740),(375,812),(390,844),(430,932),(568,320),(844,390),(820,1180),(1024,768),(1280,800),(1440,900),(1920,1080)]
NAMES="[...document.querySelectorAll('#main [data-act=member][data-q]')].filter(e=>e.offsetParent).map(e=>e.dataset.u)"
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
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]')); await pg.route('**/challenges.cloudflare.com/**',lambda r:r.abort())
      await pg.route('**/join/index.html*',lambda r:r.fulfill(body=src,content_type='text/html'))
      await pg.goto('http://localhost:8773/join/index.html'); await pg.wait_for_timeout(500)
      await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')
      desk=w>=1024
      for who in ('coach','admin'):
        t=f'{w} {who}'
        await pg.evaluate("w=>{S.me=w;ui.tab='members';ui.mf='all';ui.mqq='';closeSheet();render();mainEl.scrollTop=0}",who); await pg.wait_for_timeout(120)
        allm=await pg.evaluate(NAMES); ck(t+' everyone listed',len(allm)==await pg.evaluate("S.users.filter(u=>u.role==='client').length"),len(allm))
        ck(t+' no sideways scroll',await pg.evaluate("document.documentElement.scrollWidth<=innerWidth"))
        ck(t+' 16px input on touch (no iPhone zoom)',desk or await pg.evaluate("parseFloat(getComputedStyle(document.getElementById('mq')).fontSize)>=16"))
        await pg.screenshot(path=f'{SH}/{who}_all_{w}x{h}.png')
        await pg.fill('#mq','JOR'); got=await pg.evaluate(NAMES); ck(t+' finds by name, any case',got==['u1'],got)
        await pg.screenshot(path=f'{SH}/{who}_found_{w}x{h}.png')
        await pg.evaluate("render()"); got=await pg.evaluate(NAMES); ck(t+' search survives a refresh',got==['u1'] and await pg.input_value('#mq')=='JOR',got)
        ck(t+' still typing after a refresh',await pg.evaluate("document.activeElement.id==='mq'&&document.activeElement.selectionStart===3"))
        await pg.keyboard.type('zz'); ck(t+' says nobody matches',not await pg.evaluate(NAMES) and 'Nobody matches "JORzz"' in await pg.inner_text('#mnone'))
        await pg.fill('#mq','12 class'); ck(t+' finds by plan',len(await pg.evaluate(NAMES))>1)
        await pg.fill('#mq',''); ck(t+' clearing shows everyone',await pg.evaluate(NAMES)==allm and await pg.evaluate("document.getElementById('mnone').hidden"))
        for f in ('low','due','nw'):
          await pg.evaluate("f=>document.querySelector('[data-act=mfilter][data-k='+f+']').click()",f)
          n=await pg.evaluate(NAMES); want=int((await pg.inner_text(f'[data-act=mfilter][data-k={f}]')).split()[-1]); ck(f'{t} filter {f}',len(n)==want and (await pg.evaluate("document.getElementById('mnone').hidden"))==(want>0),(n,want))
        await pg.evaluate("document.querySelector('[data-act=mfilter][data-k=all]').click()")
        if not desk:
          await pg.fill('#mq','JOR'); await pg.evaluate("document.querySelector('#main [data-u=u1]').click()"); await pg.wait_for_timeout(80); ck(t+' tapping opens the member',await pg.evaluate("sheet.classList.contains('on')")); await pg.evaluate("closeSheet()")
        await pg.evaluate("document.querySelector('nav [data-t=members]').click()"); ck(t+' tapping the tab clears it',await pg.input_value('#mq')=='')
      for who,tab in (('u1','chal'),('coach','kchal')):
        await pg.evaluate("([w,t])=>{S.me=w;ui.tab=t;closeSheet();render();mainEl.scrollTop=0}",[who,tab]); await pg.wait_for_timeout(100)
        o=await pg.evaluate("(()=>{const c=document.querySelectorAll('.creed'),y=c[0].getBoundingClientRect().top,q=[...document.querySelectorAll('#main .chcard')].map(e=>e.getBoundingClientRect().bottom);return {n:c.length,below:q.every(b=>b<y),above:q.every(b=>b>y)}})()")
        ck(f'{w} {who} creed '+('on top on desktop' if desk else 'under the challenges'),o['n']==1 and (o['above'] if desk else o['below']),o)
        await pg.screenshot(path=f'{SH}/{who}_chal_{w}x{h}.png')
        await pg.evaluate("mainEl.scrollTop=1e5;scrollTo(0,1e5)"); await pg.screenshot(path=f'{SH}/{who}_chalend_{w}x{h}.png')
      await pg.goto('http://localhost:8773/index.html?home'); await pg.wait_for_timeout(400); tx=await pg.inner_text('.trust'); ck(f'{w} homepage No contract','No contract' in tx and 'anytime' not in tx,tx); li=await pg.eval_on_selector_all('.plan.hot li','e=>e.map(x=>x.textContent)'); ck(f'{w} No contract on the Founder card only',li.count('No contract')==1 and await pg.locator('.plan li',has_text='No contract').count()==1,li); await pg.screenshot(path=f'{SH}/home_{w}x{h}.png'); await pg.evaluate("document.getElementById('li-off').hidden=false;document.querySelector('[data-off]').textContent='25';document.querySelectorAll('[data-price=founder]').forEach(e=>e.textContent='$149.99')"); ck(f'{w} homepage no sideways scroll',await pg.evaluate('document.documentElement.scrollWidth<=innerWidth')); await pg.locator('.plan.hot').scroll_into_view_if_needed(); await pg.screenshot(path=f'{SH}/plan_{w}x{h}.png')
      ck(f'{w} no errors',not errs,errs); await ctx.close()
    await asyncio.gather(*(one(*s) for s in SIZES[:6])); await asyncio.gather(*(one(*s) for s in SIZES[6:]))
    await b.close()
  print('RESULT','PASS' if all(res) else 'FAIL',sum(res),'/',len(res))
asyncio.run(main())
