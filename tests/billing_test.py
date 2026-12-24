import asyncio, os
from playwright.async_api import async_playwright
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),'..'))
SHOTS=os.environ.get('SHOTS')
if SHOTS: os.makedirs(SHOTS,exist_ok=True)
SIZES=[(320,568),(360,740),(375,667),(375,812),(390,844),(430,932),(844,390),(768,1024),(1024,768),(1100,800),(1280,720),(1366,768),(1440,900),(1920,1080),(2560,1440)]
async def main():
  res=[]
  def check(n,c,x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n, '' if c else str(x)[:300])
  async with async_playwright() as p:
    b=await p.chromium.launch(); errs=[]
    src=open(ROOT+'/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    for (w,h) in SIZES:
      ctx=await b.new_context(viewport={'width':w,'height':h}); pg=await ctx.new_page(); pg.on('pageerror',lambda e:errs.append(str(e)))
      async def h_(r): return await r.fulfill(status=200,content_type='application/json',body='[]')
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',h_)
      await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.add_style_tag(content='*{animation:none!important;transition:none!important}#boot{display:none!important}')
      await pg.evaluate("document.querySelector('[data-act=as][data-u=u1]').click()"); await pg.wait_for_timeout(250); await pg.evaluate("closeSheet()")
      t=f'{w}x{h}'
      await pg.evaluate("ui.tab='profile'; render()"); await pg.wait_for_timeout(120)
      lay=await pg.evaluate("""(()=>{const d=document.querySelector('.detcard'),rem=[...document.querySelectorAll('.cols>div>.lbl')].find(e=>e.textContent==='Reminders'),dl=document.querySelector('.dlbl');
        return {desk:isDesk(), dl:dl&&getComputedStyle(dl).display!=='none', cardTop:d.getBoundingClientRect().top, remTop:rem.getBoundingClientRect().top, lblTop:dl?dl.getBoundingClientRect().top:0,
          push:!!document.querySelector('[data-act=pref][data-k=push]'), cols:getComputedStyle(document.querySelector('.cols')).display}})()""")
      if lay['desk']:
        check(f'{w}x{h} profile: no phone-notification toggle on desktop, details label shown',not lay['push'] and lay['dl'],lay)
        if lay['cols']=='grid': check(f'{w}x{h} profile: two top boxes line up',abs(lay['lblTop']-lay['remTop'])<=1,lay)
      else:
        check(f'{w}x{h} profile: phone/tablet keeps phone-notification toggle, Your details heading shown',lay['push'] and lay['dl'],lay)
      async def probe():
        return await pg.evaluate("""(()=>{const m=document.getElementById('main'),c=document.querySelector('.bill'); if(!c) return {none:true};
          const cr=c.getBoundingClientRect(); let rowsOk=true; c.querySelectorAll('.bill-row').forEach(r=>{const a=r.querySelector('.bamt,.pill'),n=r.querySelector('.bn').getBoundingClientRect(),rr=r.getBoundingClientRect(); if(a){const ar=a.getBoundingClientRect(); if(ar.right>cr.right+1||ar.left<n.right-1&&ar.top<n.bottom) rowsOk=false; if(ar.height>40) rowsOk=false}});
          return {side:m.scrollWidth>m.clientWidth+1||document.documentElement.scrollWidth>innerWidth+1, inView:cr.left>=0&&cr.right<=innerWidth+1, rowsOk, rows:c.querySelectorAll('.bill-row').length, text:c.innerText.slice(0,80), btn:!!c.querySelector('[data-act=billall]')}})()""")
      for state in ('one','many','empty'):
        if state=='one': js="ui.tab='profile'; ui.billAll=false; render()"
        elif state=='many': js="""ui.tab='profile'; ui.billAll=false; const n=Date.now(); for(let i=0;i<9;i++) S.sales.push({u:'u1',plan:i%2?'pack12':'founder',amount:i%2?165:149.99,method:['Card','Apple Pay','Cash App Pay'][i%3],at:n-(i+12)*864e5}); S.gifts=(S.gifts||[]).concat([{id:'g1',u:'u1',plan:'dropin',by:'Coach Kwan',at:n-3*864e5,note:'private note'}]); render()"""
        else: js="S.sales=S.sales.filter(x=>x.u!=='u1'); S.gifts=(S.gifts||[]).filter(g=>g.u!=='u1'); ui.billAll=false; render()"
        await pg.evaluate(js); await pg.wait_for_timeout(150)
        if SHOTS and state in ('one','many') : await pg.screenshot(path=f'{SHOTS}/bill-{t}-{state}.png',full_page=False)
        m=await probe()
        if state=='empty': check(f'{t} empty: friendly empty state',('No purchases yet' in m.get('text','')) and not m.get('side'),m)
        else:
          check(f'{t} {state}: fits screen, rows aligned, no sideways scroll',not m['side'] and m['inView'] and m['rowsOk'],m)
          if state=='one': check(f'{t} one: shows the purchase, no Show-all button',m['rows']>=1 and not m['btn'],m)
          if state=='many':
            check(f'{t} many: shows 6 then a Show all button',m['rows']==6 and m['btn'],m)
            check(f'{t} many: private gift note never shown', 'private note' not in await pg.evaluate("document.getElementById('main').innerText"))
            await pg.evaluate("document.querySelector('[data-act=billall]').click()"); await pg.wait_for_timeout(150)
            m2=await probe(); check(f'{t} many: Show all lists everything ({m2["rows"]})',m2['rows']==11 and not m2['side'],m2)
            if SHOTS:
              await pg.evaluate("document.getElementById('main').scrollTop=99999"); await pg.screenshot(path=f'{SHOTS}/bill-{t}-end.png')
            gifts=await pg.evaluate("[...document.querySelectorAll('.bill .pill')].filter(e=>e.textContent==='Free').length"); check(f'{t} many: gift shown as Free',gifts==1,gifts)
      # coach and webmaster must not get this card; webmaster has no money
      if (w,h) in ((390,844),(1440,900)):
        for who,tab in (('admin','site'),('coach','schedule')):
          await pg.evaluate("S.me=null; DB.save()"); await pg.reload(); await pg.wait_for_timeout(300)
          await pg.add_style_tag(content='#boot{display:none!important}')
          await pg.evaluate(f"document.querySelector('[data-act=as][data-u={who}]').click()"); await pg.wait_for_timeout(200); await pg.evaluate(f"closeSheet(); ui.tab='{tab}'; render()")
          check(f'{t} {who}: no member billing card',await pg.evaluate("!document.querySelector('.bill')"))
      await ctx.close()
    check('no page errors',not errs,errs)
    await b.close()
  print('RESULT','PASS' if all(res) else 'FAIL',sum(res),'/',len(res))
asyncio.run(main())
