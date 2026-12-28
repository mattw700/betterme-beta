# Help & FAQ page: opens from Profile, search, accordion, back, email link, no sideways scroll at every size. SHOTS=dir saves pictures.
import asyncio, os
from playwright.async_api import async_playwright
SH=os.environ.get('SHOTS','/tmp/help'); os.makedirs(SH,exist_ok=True)
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZES=[(320,640),(360,740),(375,812),(390,844),(430,932),(568,320),(844,390),(820,1180),(1024,768),(1280,800),(1440,900),(1920,1080)]
async def main():
  res=[]
  def chk(ok,*m):
    res.append(bool(ok))
    if not ok: print('FAIL',*m)
  async with async_playwright() as p:
    b=await p.chromium.launch(executable_path='/opt/pw-browsers/chromium' if os.path.exists('/opt/pw-browsers/chromium') else None,args=['--no-sandbox'])
    src=open(ROOT+'/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    async def one(w,h):
      ctx=await b.new_context(viewport={'width':w,'height':h},device_scale_factor=2 if w<500 else 1); pg=await ctx.new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]')); await pg.route('**/*ytimg.com/**',lambda r:r.abort())
      await pg.route('**/join/index.html*',lambda r:r.fulfill(body=src,content_type='text/html'))
      await pg.goto('http://localhost:8773/join/index.html'); await pg.wait_for_timeout(600)
      await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')
      await pg.evaluate("()=>{S.me='u1';ui.tab='profile';closeSheet();render();scrollTo(0,0)}"); await pg.wait_for_timeout(150)
      chk(await pg.evaluate("!!document.querySelector('#app [data-act=help]')"),w,'row missing')
      await pg.screenshot(path=f'{SH}/profile_{w}x{h}.png')
      await pg.evaluate("document.querySelector('#app [data-act=help]').click()"); await pg.wait_for_timeout(150)
      chk(await pg.evaluate("ui.tab==='help' && !!document.querySelector('#hq')"),w,'page did not open')
      chk(await pg.evaluate("document.querySelector('#nav [aria-current=page]')?.dataset.t==='profile' || document.querySelector('nav [aria-current=page]')?.dataset.t==='profile'"),w,'nav not on profile')
      chk(await pg.evaluate("document.documentElement.scrollWidth<=innerWidth"),w,h,'sideways scroll')
      chk(await pg.evaluate("[...document.querySelectorAll('.faq summary')].every(s=>s.getBoundingClientRect().height>=44)"),w,'tap target small')
      await pg.screenshot(path=f'{SH}/help_{w}x{h}.png')
      await pg.evaluate("document.querySelectorAll('.faq')[0].open=true;document.querySelector('#hlist').scrollIntoView()")
      chk(await pg.evaluate("document.documentElement.scrollWidth<=innerWidth"),w,'sideways scroll open')
      await pg.evaluate("document.querySelectorAll('.faq').forEach(f=>f.open=false)")
      await pg.fill('#hq','safari'); await pg.wait_for_timeout(100)
      chk(await pg.evaluate("[...document.querySelectorAll('.faq')].filter(f=>!f.hidden).length===1 && [...document.querySelectorAll('.faq')].filter(f=>!f.hidden)[0].open"),w,'search home screen')
      await pg.fill('#hq','zzzz'); chk(await pg.evaluate("!document.getElementById('hnone').hidden"),w,'no-match text')
      await pg.fill('#hq',''); chk(await pg.evaluate("[...document.querySelectorAll('.faq')].every(f=>!f.hidden)"),w,'clear search')
      t=await pg.evaluate("document.querySelector('#hlist').textContent")
      chk('Cancel booking' in t and 'Waitlist' in t,w,'text')
      chk(await pg.evaluate("document.querySelector('.hhelp a').getAttribute('href').startsWith('mailto:info@bettermefitness.app')"),w,'mail link')
      chk(not any(x in t.lower() for x in ('@gmail','kwan@','phone number','(903)','cancel anytime','frisco','fm 423')),w,'bad words')
      await pg.evaluate("document.querySelectorAll('.faq')[1].open=true;document.querySelectorAll('.faq')[8].open=true;document.querySelector('.hhelp').scrollIntoView({block:'end'})"); await pg.wait_for_timeout(100)
      await pg.screenshot(path=f'{SH}/helpend_{w}x{h}.png')
      await pg.evaluate("document.querySelector('[data-act=helpback]').click()"); await pg.wait_for_timeout(100)
      chk(await pg.evaluate("ui.tab==='profile'"),w,'back')
      chk(not errs,w,errs[:2]); await ctx.close()
    await asyncio.gather(*(one(*s) for s in SIZES[:6])); await asyncio.gather(*(one(*s) for s in SIZES[6:]))
    await b.close()
  print('RESULT','PASS' if all(res) else 'FAIL',sum(res),'/',len(res))
asyncio.run(main())
