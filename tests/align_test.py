import asyncio, os
from playwright.async_api import async_playwright
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),'..'))
SHOTS=os.environ.get('SHOTS')
if SHOTS: os.makedirs(SHOTS,exist_ok=True)
TABS={'u1':['home','classes','shop','videos','chal','profile'],'coach':['today','alerts','schedule','members','kvideos','kchal','sales'],'admin':['schedule','members','shop','kvideos','chal','site']}
SIZES=[(1024,768),(1100,800),(1280,720),(1366,768),(1440,900),(1920,1080),(2260,944),(2560,1440),(3440,1440)]
async def main():
  res=[]
  def check(n,c,x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n, '' if c else str(x)[:400])
  async with async_playwright() as p:
    b=await p.chromium.launch(); errs=[]
    src=open(ROOT+'/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    for (w,h) in SIZES:
      ctx=await b.new_context(viewport={'width':w,'height':h}); pg=await ctx.new_page(); pg.on('pageerror',lambda e:errs.append(str(e)))
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
      await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      for who,tabs in TABS.items():
        await pg.evaluate("S.me=null; DB.save()"); await pg.reload(); await pg.wait_for_timeout(300)
        await pg.add_style_tag(content='*{animation:none!important;transition:none!important}#boot{display:none!important}')
        await pg.evaluate(f"document.querySelector('[data-act=as][data-u=\"{who}\"]').click()"); await pg.wait_for_timeout(200); await pg.evaluate("closeSheet()")
        for tab in tabs:
          await pg.evaluate(f"ui.tab='{tab}'; render(); document.getElementById('main').scrollTop=0"); await pg.wait_for_timeout(100)
          if SHOTS and (w,h) in ((1440,900),(2260,944)): await pg.screenshot(path=f'{SHOTS}/{w}x{h}-{who}-{tab}.png')
          m=await pg.evaluate("""(()=>{const m=document.getElementById('main'),mr=m.getBoundingClientRect(),out=[];
            for(const e of m.children){const cs=getComputedStyle(e);if(cs.display==='none'||cs.position==='fixed'||cs.position==='absolute'||e.classList.contains('homefoot'))continue;const r=e.getBoundingClientRect();if(r.width<2||r.height<2)continue;out.push({t:(e.className||e.tagName).toString().slice(0,24),l:Math.round(r.left),r:Math.round(r.right)})}
            const L=out.map(o=>o.l),Rr=out.map(o=>o.r);return {out, spreadL:Math.max(...L)-Math.min(...L), over:out.some(o=>o.r>mr.right+1||o.l<mr.left-1), side:m.scrollWidth>m.clientWidth+1}})()""")
          if (who,tab) in (('admin','site'),('coach','sales')):
            pa=await pg.evaluate("document.getElementById('main').innerText.includes('Phone alerts')"); dk=await pg.evaluate('isDesk()')
            check(f'{w}x{h} {who}/{tab}: Phone alerts box hidden on desktop',not pa if dk else True,pa)
          check(f'{w}x{h} {who}/{tab}: everything lines up on the left, nothing sticks out',m['spreadL']<=2 and not m['over'] and not m['side'],m)
      await ctx.close()
    check('no page errors',not errs,errs)
    await b.close()
  print('RESULT','PASS' if all(res) else 'FAIL',sum(res),'/',len(res))
asyncio.run(main())
