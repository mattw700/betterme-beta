# Profile Legal card matches the Questions card: tiles with icons, rows open their text, no stray divider, no sideways scroll.
import asyncio, os
from playwright.async_api import async_playwright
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
      ctx=await b.new_context(viewport={'width':w,'height':h}); pg=await ctx.new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
      await pg.route('**/join/index.html*',lambda r:r.fulfill(body=src,content_type='text/html'))
      await pg.goto('http://localhost:8773/join/index.html'); await pg.wait_for_timeout(600)
      await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')
      await pg.evaluate("()=>{S.me='u1';ui.tab='profile';closeSheet();render()}"); await pg.wait_for_timeout(150)
      o=await pg.evaluate("""()=>{const cards=[...document.querySelectorAll('.card.ccard')],L=cards[0],Q=cards[1],rows=[...L.querySelectorAll('.crow')],q=[...Q.querySelectorAll('.crow')];
       const R=e=>e.getBoundingClientRect(),last=rows[rows.length-1];
       return {n:cards.length,rows:rows.length,tiles:rows.every(r=>r.querySelector('.cico svg')),
        sameLeft:Math.abs(R(L).left-R(Q).left)<1&&Math.abs(R(L).right-R(Q).right)<1,
        tileX:Math.abs(R(rows[0].querySelector('.cico')).left-R(q[0].querySelector('.cico')).left)<1,
        arrowX:Math.abs(R(rows[0].querySelector('svg:last-child')).right-R(q[0].querySelector('svg:last-child')).right)<1,
        noStray:R(last).bottom<=R(L).bottom-3&&getComputedStyle(last).borderBottomWidth==='0px',
        wide:document.documentElement.scrollWidth<=innerWidth,
        text:rows.map(r=>r.textContent)}}""")
      chk(o['n']==2 and o['rows']==3,w,'cards',o); chk(o['tiles'],w,'tiles'); chk(o['sameLeft'],w,'card edges'); chk(o['tileX'],w,'tile column'); chk(o['arrowX'],w,'arrows'); chk(o['noStray'],w,'stray divider'); chk(o['wide'],w,h,'sideways')
      for kk in ('waiver','terms','privacy'):
        await pg.evaluate(f"document.querySelector('[data-act=legal][data-k={kk}]').click()"); await pg.wait_for_timeout(120)
        chk(await pg.evaluate("sheet.classList.contains('on')"),w,kk,'sheet'); await pg.evaluate("closeSheet()")
      chk(not errs,w,errs[:2]); await ctx.close()
    await asyncio.gather(*(one(*s) for s in SIZES[:6])); await asyncio.gather(*(one(*s) for s in SIZES[6:]))
    await b.close()
  print('RESULT','PASS' if all(res) else 'FAIL',sum(res),'/',len(res))
asyncio.run(main())
