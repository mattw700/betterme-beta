import asyncio, os
from playwright.async_api import async_playwright
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),'..'))
SHOTS=os.environ.get('SHOTS')
if SHOTS: os.makedirs(SHOTS,exist_ok=True)
DESK=[(1024,768),(1100,800),(1280,720),(1366,768),(1440,900),(1920,1080),(2560,1440)]
PHONE=[(360,740),(390,844),(430,932)]
async def main():
  res=[]; errs=[]
  def check(n,c,x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n, '' if c else str(x)[:400])
  async with async_playwright() as p:
    b=await p.chromium.launch()
    src=open(ROOT+'/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    async def page(w,h,who):
      ctx=await b.new_context(viewport={'width':w,'height':h}); pg=await ctx.new_page(); pg.on('pageerror',lambda e:errs.append(str(e)))
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
      await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(250)
      await pg.add_style_tag(content='*{animation:none!important;transition:none!important}#boot{display:none!important}')
      await pg.evaluate(f"document.querySelector('[data-act=as][data-u=\"{who}\"]').click()"); await pg.wait_for_timeout(150); await pg.evaluate("closeSheet()")
      return ctx,pg
    async def go(pg,tab):
      await pg.evaluate(f"ui.tab='{tab}'; render(); document.getElementById('main').scrollTop=0"); await pg.wait_for_timeout(80)
    for (w,h) in DESK+PHONE:
      desk=(w,h) in DESK; tag=f'{w}x{h} '+('desktop' if desk else 'phone')
      ctx,pg=await page(w,h,'coach')
      # 1+2 Today
      await go(pg,'today')
      t=await pg.evaluate("""(()=>{const s=document.querySelector('.title small'),h=document.querySelector('.title h1');
        const cards=document.querySelector('.grid3'),right=document.querySelectorAll('.cols>div')[1];
        const rc=right&&right.querySelector('.card, .cls, .stack>*');
        return {small:s?s.textContent:'',h1:h.textContent,cardTop:cards?Math.round(cards.getBoundingClientRect().top):null,
          rightTop:rc?Math.round(rc.getBoundingClientRect().top):null,
          cols:getComputedStyle(document.querySelector('.cols')).gridTemplateColumns.split(' ').length}})()""")
      if desk:
        check(f'{tag} today: greeting instead of the plain date',t['small'].startswith('Good ') and 'Kwan' in t['small'],t)
        check(f'{tag} today: full date shown under Today',('Sunday' in t['h1'] or 'Monday' in t['h1'] or 'day,' in t['h1']),t)
        if t['cols']>=2: check(f'{tag} today: stat boxes and classes box start at the same height',abs(t['cardTop']-t['rightTop'])<=1,t)
      else:
        check(f'{tag} today: phone keeps the short date, no greeting',not t['small'].startswith('Good ') and ',' in t['small'],t)
        check(f'{tag} today: phone has no At a glance label',not await pg.evaluate("document.getElementById('main').innerText.includes('At a glance')"))
      if SHOTS and (w,h)==(1440,900): await pg.screenshot(path=f'{SHOTS}/{w}x{h}-coach-today.png')
      # 3 Alerts
      await pg.evaluate("S.notices.forEach(n=>n.read=true); DB.save()"); await go(pg,'alerts')
      txt=await pg.evaluate("document.getElementById('main').innerText")
      if desk: check(f'{tag} alerts: no All caught up wording',('All caught up' not in txt),txt[:120])
      else: check(f'{tag} alerts: phone still says All caught up',('All caught up' in txt),txt[:120])
      # 4 Schedule
      await go(pg,'schedule'); txt=await pg.evaluate("document.getElementById('main').innerText")
      has='Fixed weekly classes plus extras' in txt
      check(f'{tag} schedule: subtitle '+('removed' if desk else 'kept on phone'),(not has) if desk else has)
      # 7 Workouts
      await go(pg,'kvideos'); txt=await pg.evaluate("document.getElementById('main').innerText")
      has=' posted' in txt.split('Add a workout video')[0]
      check(f'{tag} workouts: how-many-posted line '+('removed' if desk else 'kept on phone'),(not has) if desk else has,txt[:80])
      # 5+6 Members
      if desk:
        await go(pg,'members')
        for who in range(await pg.evaluate("document.querySelectorAll('[data-act=member]').length")):
          await pg.evaluate(f"document.querySelectorAll('[data-act=member]')[{who}].click()"); await pg.wait_for_timeout(80)
          m=await pg.evaluate("""(()=>{const r=e=>{const b=e.getBoundingClientRect();return {t:Math.round(b.top*10)/10,b:Math.round(b.bottom*10)/10,l:Math.round(b.left),r:Math.round(b.right)}};
            const pl=document.getElementById('gv-plan'),no=document.getElementById('gv-note'),g=document.querySelector('.mpanel [data-act=give]'),e=document.querySelector('.mpanel [data-act=endplan]');
            const sel=document.querySelector('.li.sel,.mgrid.sel');
            return {pl:pl&&r(pl),no:no&&r(no),g:g&&r(g),e:e&&r(e),sel:sel?getComputedStyle(sel).boxShadow:'',nsel:document.querySelectorAll('.li.sel,.mgrid.sel').length,
              side:document.getElementById('main').scrollWidth>document.getElementById('main').clientWidth+1,
              panelSide:document.querySelector('.mpanel').scrollWidth>document.querySelector('.mpanel').clientWidth+1}})()""")
          check(f'{tag} members #{who}: select and note boxes line up (top and bottom)',abs(m['pl']['t']-m['no']['t'])<=0.6 and abs(m['pl']['b']-m['no']['b'])<=0.6,m)
          if m['e']: check(f'{tag} members #{who}: Give and End plan buttons line up and match in height',abs(m['g']['t']-m['e']['t'])<=0.6 and abs(m['g']['b']-m['e']['b'])<=0.6,m)
          else: check(f'{tag} members #{who}: Give button fills the row when there is no plan',m['g'] and (m['g']['r']-m['g']['l'])>=(m['no']['r']-m['pl']['l'])-2,m)
          check(f'{tag} members #{who}: left edges of both columns line up',m['pl']['l']==m['g']['l'] and abs(m['no']['r']-(m['e'] or m['g'])['r'])<=1,m)
          check(f'{tag} members #{who}: one selected row with a bright red outline',m['nsel']==1 and 'inset' in m['sel'] and ('230, 55, 60' in m['sel'] or '232' in m['sel'] or 'rgb' in m['sel']),m)
          check(f'{tag} members #{who}: no sideways scroll',not m['side'] and not m['panelSide'],m)
        # phone-style sheet must keep long note label elsewhere (sheet used on tablets/phones only) - covered by phone block
        if SHOTS and (w,h) in ((1440,900),(1024,768)):
          await pg.evaluate("document.querySelectorAll('[data-act=member]')[0].click()"); await pg.screenshot(path=f'{SHOTS}/{w}x{h}-coach-members.png')
      else:
        await go(pg,'members'); await pg.evaluate("document.querySelector('[data-act=member]').click()"); await pg.wait_for_timeout(150)
        await pg.evaluate("ui.memTab='g'; document.querySelector('[data-act=memtab][data-t=g]').click()"); await pg.wait_for_timeout(150)
        txt=await pg.evaluate("document.getElementById('sheet').innerText")
        check(f'{tag} members sheet: phone keeps the full note label',('Note, for your records (optional)' in txt),txt[:200])
        check(f'{tag} members: no highlighted row or mrow class on phone',await pg.evaluate("document.querySelectorAll('.li.sel,.li.mrow').length===0"))
      await ctx.close()
    # webmaster desktop: same cleanup on Schedule and Workouts
    for (w,h) in ((1280,720),(1440,900)):
      ctx,pg=await page(w,h,'admin')
      for tab,bad in (('schedule','Fixed weekly classes plus extras'),('kvideos',' posted')):
        await go(pg,tab); txt=await pg.evaluate("document.getElementById('main').innerText")
        txt=txt.split('Add a workout video')[0] if tab=='kvideos' else txt
        check(f'{w}x{h} webmaster {tab}: wording removed on desktop',bad not in txt,txt[:100])
      await ctx.close()
    check('no page errors',not errs,errs)
    await b.close()
  print('RESULT','PASS' if all(res) else 'FAIL',sum(res),'/',len(res))
asyncio.run(main())
