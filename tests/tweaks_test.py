# Right class days on Home, "Cancel class" on Kwan's class pop-up, no Vagaro wording in settings, pricing buttons match the other homepage buttons, "No contract" on the Shop's Founder card. SHOTS=dir saves pictures.
import asyncio, json, os
from playwright.async_api import async_playwright
SH=os.environ.get('SHOTS','/tmp/tweaks'); os.makedirs(SH,exist_ok=True)
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZES=[(320,640),(360,740),(375,812),(390,844),(430,932),(568,320),(844,390),(820,1180),(1024,768),(1280,800),(1440,900),(1920,1080)]
PRICES=json.dumps({"prices":{"pack8":9999,"trial":1999,"dropin":2500,"pack12":16500,"founder":14999},"founderOff":25})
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
      await pg.route('**/rpc/public_prices',lambda r:r.fulfill(status=200,content_type='application/json',body=PRICES))
      await pg.route('**/join/index.html*',lambda r:r.fulfill(body=src,content_type='text/html'))
      wide="document.documentElement.scrollWidth<=innerWidth"
      await pg.goto('http://localhost:8773/index.html?home'); await pg.wait_for_timeout(600)
      f=await pg.evaluate("[...document.querySelectorAll('#plans .btn,.cta .btn')].map(e=>{const c=getComputedStyle(e),r=e.getBoundingClientRect(),p=e.closest('.card,.cta').getBoundingClientRect();return [c.fontFamily,c.fontWeight,r.right<=p.right&&r.left>=p.left,e.scrollWidth<=e.clientWidth+1]})")
      ck(f'{w} pricing buttons use the same lettering',len(f)==7 and len({(a,c) for a,c,_,_ in f})==1 and 'Russo' in f[0][0],f)
      ck(f'{w} pricing buttons fit',all(a and c for _,_,a,c in f) and await pg.evaluate(wide),f)
      await pg.evaluate("document.getElementById('plans').scrollIntoView()"); await pg.screenshot(path=f'{SH}/plans_{w}x{h}.png')
      await pg.goto('http://localhost:8773/join/index.html'); await pg.wait_for_timeout(500)
      await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')
      await pg.evaluate("S.me='coach';ui.tab='schedule';closeSheet();render();window.CID=S.classes.filter(c=>!isPast(c)).sort(byWhen)[0].id")
      for where in ['sheet']+(['panel'] if await pg.evaluate('wide()') else []):
        await pg.evaluate("w=>{if(w==='panel'){closeSheet();ui.selCls=CID;render()}else classSheet(CID)}",where); await pg.wait_for_timeout(150)
        a=await pg.evaluate("[...[...document.querySelectorAll('.clsacts')].filter(e=>e.offsetParent).pop().children].map(e=>{const r=e.getBoundingClientRect(),q=e.parentElement.getBoundingClientRect();return [e.textContent,e.scrollWidth<=e.clientWidth,r.right<=q.right+.5&&r.left>=q.left-.5,r.height,r.top]})")
        ck(f'{w} {where} buttons',[x[0] for x in a]==['Message','Edit','Cancel class'] and all(x[1] and x[2] and x[3]>=36 for x in a) and len({x[4] for x in a})==1,a)
        await pg.evaluate("[...document.querySelectorAll('.clsacts')].filter(e=>e.offsetParent).pop().scrollIntoView({block:'end'})"); await pg.screenshot(path=f'{SH}/class_{where}_{w}x{h}.png')
        ck(f'{w} {where} no sideways scroll',await pg.evaluate(wide))
      await pg.evaluate("[...document.querySelectorAll('[data-act=askremove]')].pop().click()"); await pg.wait_for_timeout(150)
      ck(f'{w} still asks before cancelling',await pg.locator('#cancelcls').count()==1 and 'Keep it' in await pg.inner_text('#cancelcls') and await pg.evaluate("!!findCls(CID)"))
      await pg.evaluate("closeSheet();ui.tab='sales';ui.kview='profile';render()"); t=await pg.inner_text('#main')
      ck(f'{w} settings wording','1 month after purchase' in t and 'Vagaro' not in t)
      await pg.evaluate("S.me='admin';closeSheet();classSheet(CID)"); ck(f'{w} webmaster has no Cancel class',await pg.locator('.clsacts').count()==0)
      await pg.evaluate("closeSheet();S.me='u1';S.classes.forEach(c=>c.booked=c.booked.filter(b=>b.u!=='u1'));ui.tab='home';render();mainEl.scrollTop=0"); t=await pg.inner_text('#main')
      ck(f'{w} class days','Classes run Monday to Friday.' in t and 'Saturday' not in t); await pg.screenshot(path=f'{SH}/home_{w}x{h}.png')
      for who,plans in (('new','{}'),('founder','S.plans')):
        await pg.evaluate("S.prices={founder:149.99,trial:19.99,dropin:25,pack8:99.99,pack12:165};S.plans="+plans+";ui.tab='shop';render()") if who=='new' else await pg.evaluate("S.plans={u1:{id:'founder',start:today(),end:addDays(today(),20)}};render()")
        c=await pg.evaluate("[...document.querySelectorAll('#main .mut.sm')].filter(e=>e.textContent.trim()==='No contract'&&e.querySelector('svg')).map(e=>e.closest('.card').innerText)")
        ck(f'{w} shop {who}: No contract on the Founder card only',len(c)==1 and 'Founder Membership' in c[0] and await pg.evaluate(wide),c); await pg.evaluate("mainEl.scrollTop=0"); await pg.screenshot(path=f'{SH}/shop_{who}_{w}x{h}.png')
      ck(f'{w} no errors',not errs,errs); await ctx.close()
    for i in range(0,12,4): await asyncio.gather(*(one(*s) for s in SIZES[i:i+4]))
    await b.close()
  print(sum(res),'/',len(res)); raise SystemExit(0 if all(res) else 1)
asyncio.run(main())
