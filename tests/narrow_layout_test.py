# Names, workout cards, class tiles and small buttons stay whole at every size. SHOTS=dir saves pictures.
import asyncio, os
from playwright.async_api import async_playwright
SH=os.environ.get('SHOTS','/tmp/narrow'); os.makedirs(SH,exist_ok=True)
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZES=[(320,640),(360,740),(375,812),(390,844),(430,932),(568,320),(667,375),(844,390),(932,430),(820,1180),(1024,768),(1180,820),(1280,800),(1440,900),(1920,1080)]
NAMES=['Jordan M.','Christopher Montgomery','Bo Li']
NAME="""()=>{const h=document.querySelector('#app .detcard .hd'),t=h.firstChild,R=document.createRange(),c=h.closest('.card').getBoundingClientRect(),b=h.closest('.row').querySelector('[data-act=editacct]').getBoundingClientRect();
let i=0;for(const w of t.data.split(' ')){R.setStart(t,i);R.setEnd(t,i+w.length);if(new Set([...R.getClientRects()].map(r=>Math.round(r.top))).size>1)return 'split '+w;const q=R.getBoundingClientRect();if(q.right>c.right||q.right>b.left&&q.bottom>b.top&&q.top<b.bottom&&q.left<b.right)return 'overlap '+w;i+=w.length+1}return b.right<=c.right?'':'Edit outside'}"""
WORK="""()=>{for(const c of document.querySelectorAll('#app [data-vrow]')){const k=c.getBoundingClientRect();for(const b of c.querySelectorAll('.btn')){const r=b.getBoundingClientRect(),g=document.createRange();g.selectNodeContents(b);const t=g.getBoundingClientRect();if(r.right>k.right-4||r.bottom>k.bottom||t.left<r.left+3||t.right>r.right-3)return b.innerText+' does not fit'}}return document.querySelector('#app [data-vrow]')?'':'no cards'}"""
TILE="""()=>{const e=[...document.querySelectorAll('#app .wkm>.sm')];if(!e.length)return innerWidth>=1024?'no tiles':'';const x=e.find(q=>q.scrollWidth>q.clientWidth);return x?'cut off: '+x.innerText:''}"""
TAP="""s=>{for(const e of document.querySelectorAll(s)){e.scrollIntoView({block:'center'});const r=e.getBoundingClientRect(),x=r.left+r.width/2,m=r.top+r.height/2;for(const d of[-21,21]){const h=document.elementFromPoint(x,m+d);if(!h||!e.contains(h))return e.innerText+' tap area under 42px'}}return document.querySelector(s)?'':'none found'}"""
async def main():
  res=[]
  async with async_playwright() as p:
    b=await p.chromium.launch(executable_path='/opt/pw-browsers/chromium' if os.path.exists('/opt/pw-browsers/chromium') else None,args=['--no-sandbox'])
    src=open(ROOT+'/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    for w,h in SIZES:
      ctx=await b.new_context(viewport={'width':w,'height':h}); pg=await ctx.new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]')); await pg.route('**/*ytimg.com/**',lambda r:r.abort())
      await pg.route('**/join/index.html*',lambda r:r.fulfill(body=src,content_type='text/html'))
      await pg.goto('http://localhost:8773/join/index.html'); await pg.wait_for_timeout(500)
      await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')
      async def go(who,tab):
        await pg.evaluate("([w,t])=>{S.me=w;ui.tab=t;closeSheet();render();document.querySelector('#main').scrollTop=0;scrollTo(0,0)}",[who,tab]); await pg.wait_for_timeout(120)
        ck(tab+' width','' if await pg.evaluate("document.documentElement.scrollWidth<=innerWidth") else 'scrolls sideways')
        await pg.screenshot(path=f'{SH}/{who}_{tab}_{w}x{h}.png')
      def ck(n,bad):
        res.append(not bad)
        if bad: print('FAIL',w,h,n,bad)
      for i,nm in enumerate(NAMES):
        await pg.evaluate("n=>{S.users.find(u=>u.id==='u1').name=n}",nm); await go('u1','profile'); ck('name '+nm,await pg.evaluate(NAME))
        if i==1: await pg.screenshot(path=f'{SH}/longname_{w}x{h}.png')
      await go('coach','kvideos'); ck('workouts',await pg.evaluate(WORK))
      await pg.evaluate("S.classes.forEach(c=>{c.cap=40;while(c.booked.length<12)c.booked.push({u:'x'+c.booked.length})});ui.wk=1"); await go('coach','schedule'); ck('tiles',await pg.evaluate(TILE))
      await go('admin','site'); ck('Edit tap',await pg.evaluate(TAP,'#app .phcard [data-act=editacct]') if w<=440 else '')
      if w>=1024: await go('u1','home'); ck('legal tap',await pg.evaluate(TAP,'#app .legalfoot .lnk'))
      ck('errors',errs[:2]); await ctx.close()
    await b.close()
  print('RESULT','PASS' if all(res) else 'FAIL',sum(res),'/',len(res))
asyncio.run(main())
