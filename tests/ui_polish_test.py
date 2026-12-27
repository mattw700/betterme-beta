# Home date line, Home links, coach Schedule header and Alerts search spacing at every size. SHOTS=dir saves pictures.
import asyncio, os
from playwright.async_api import async_playwright
SH=os.environ.get('SHOTS','/tmp/polish'); os.makedirs(SH,exist_ok=True)
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZES=[(320,640),(360,740),(375,812),(390,844),(430,932),(568,320),(844,390),(820,1180),(1024,768),(1280,800),(1440,900),(1920,1080)]
JS="""()=>{const R=e=>e&&e.getBoundingClientRect(),lines=e=>{const g=document.createRange();g.selectNodeContents(e);return g.getBoundingClientRect().height<30?1:2};
const q=s=>document.querySelector('#app '+s),o={wide:document.documentElement.scrollWidth<=innerWidth};
const ld=q('.lockdate');if(ld){o.dateOneLine=R(ld).height<parseFloat(getComputedStyle(ld).fontSize)*1.9;o.dateOnce=(q('main')||q('')||document.querySelector('#app')).innerText.split(ld.innerText.trim()).length===2}
const a=q('.loclinks [data-act=loc]'),b=q('.loclinks [data-act=caladd]');if(a){const x=R(a),y=R(b);o.linksApart=y.left-x.right>=12||y.top>=x.bottom}
const ad=q('[data-act=addform]');if(ad){o.addOneLine=lines(ad)===1;const l=ad.closest('.sechd').querySelector('.lbl');o.dayOneLine=R(l).height<34;o.locs=document.querySelectorAll('#app [data-act=locs]').length===1;const k=q('[data-act=locs]');const sm=q('.titlerow small');o.subOneLine=!sm||!sm.innerText||lines(sm)===1;o.locInside=R(k).right<=innerWidth&&lines(k)===1}
const s=q('.search'),g=q('.seg');if(s&&g)o.searchGap=R(s).top-R(g).bottom>=8;return o}"""
async def main():
  res=[]
  async with async_playwright() as p:
    b=await p.chromium.launch(executable_path='/opt/pw-browsers/chromium' if os.path.exists('/opt/pw-browsers/chromium') else None,args=['--no-sandbox'])
    src=open(ROOT+'/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    async def one(w,h):
      ctx=await b.new_context(viewport={'width':w,'height':h}); pg=await ctx.new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]')); await pg.route('**/*ytimg.com/**',lambda r:r.abort())
      await pg.route('**/join/index.html*',lambda r:r.fulfill(body=src,content_type='text/html'))
      await pg.goto('http://localhost:8773/join/index.html'); await pg.wait_for_timeout(600)
      await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')
      for who,tab,need in (('u1','home',('dateOneLine','dateOnce','linksApart')),('coach','schedule',('addOneLine','dayOneLine','locs','locInside','subOneLine')),('admin','schedule',()),('coach','alerts',('searchGap',))):
        await pg.evaluate("([w,t])=>{S.me=w;ui.tab=t;closeSheet();if(t==='schedule'){const c=S.classes.filter(c=>!isPast(c)&&dow(c.date)===3)[0];if(c)ui.day=c.date}render();scrollTo(0,0)}",[who,tab]); await pg.wait_for_timeout(200)
        o=await pg.evaluate(JS); desk=w>=1024
        for n in ('wide',)+need:
          if desk and n in('dayOneLine',): continue
          ok=bool(o.get(n)); res.append(ok)
          if not ok: print('FAIL',w,h,who,tab,n,o)
        await pg.screenshot(path=f'{SH}/{who}_{tab}_{w}x{h}.png')
        if who=='coach' and tab=='schedule':
          await pg.evaluate("document.querySelector('#app [data-act=locs]').click()"); await pg.wait_for_timeout(100)
          ok=await pg.evaluate("sheet.classList.contains('on')"); res.append(ok); print('' if ok else f'FAIL {w} locations sheet',end='')
      res.append(not errs); print(*(errs[:2]),end=''); await ctx.close()
    await asyncio.gather(*(one(*s) for s in SIZES[:6])); await asyncio.gather(*(one(*s) for s in SIZES[6:]))
    await b.close()
  print('RESULT','PASS' if all(res) else 'FAIL',sum(res),'/',len(res))
asyncio.run(main())
