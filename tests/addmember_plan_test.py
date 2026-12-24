import asyncio, os
from playwright.async_api import async_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS=os.environ.get('SHOTS','/tmp/am_shots'); os.makedirs(SHOTS,exist_ok=True)
res=[]
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)[:300]))
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch()
    src=open(ROOT+'/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1).replace('\n}\n</script>','\n</script>')
    for w,h in ((320,640),(360,740),(390,844),(430,932),(768,1024),(1024,768),(1280,800),(1920,1080),(844,390)):
      pg=await (await b.new_context(viewport={'width':w,'height':h})).new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html'))
      await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.evaluate("document.getElementById('boot')?.remove(); document.head.insertAdjacentHTML('beforeend','<style>*{animation:none!important;transition:none!important}</style>')")
      ov="document.documentElement.scrollWidth<=innerWidth+1"
      await pg.evaluate("S.me='coach'; ui.tab='members'; render(); addMemberSheet()"); await pg.wait_for_timeout(250)
      vis=lambda sel: pg.evaluate(f"(()=>{{const e=document.querySelector('{sel}'); return !!e && getComputedStyle(e).display!=='none'}})()")
      check(f'{w}: extras hidden with None', not await vis('.nmx'))
      await pg.select_option('#nm-mem','founder'); await pg.wait_for_timeout(100)
      check(f'{w}: date shown for founder', await vis('.nmdate'))
      await pg.screenshot(path=f'{SHOTS}/am_{w}.png')
      await pg.check('#nm-due'); await pg.wait_for_timeout(100)
      check(f'{w}: date hidden when due now', not await vis('.nmdate'))
      await pg.uncheck('#nm-due')
      await pg.fill('#am-name','Pat Paid'); await pg.fill('#am-email','pat@example.com'); await pg.fill('#am-phone','5551234567')
      await pg.evaluate("document.querySelector('#addmem button[type=submit]').click()"); await pg.wait_for_timeout(300)
      u=await pg.evaluate("S.users.find(x=>x.email==='pat@example.com')")
      check(f'{w}: member added', u is not None)
      pl=await pg.evaluate(f"S.plans['{u['id']}']") if u else None
      check(f'{w}: founder plan, not due', pl and pl['id']=='founder' and pl.get('man') and not await pg.evaluate(f"isDue('{u['id']}')"), pl)
      # due now
      await pg.evaluate("addMemberSheet()"); await pg.wait_for_timeout(200)
      await pg.select_option('#nm-mem','founder'); await pg.check('#nm-due')
      await pg.fill('#am-name','Dee Due'); await pg.fill('#am-email','dee@example.com'); await pg.fill('#am-phone','5551234568')
      await pg.evaluate("document.querySelector('#addmem button[type=submit]').click()"); await pg.wait_for_timeout(300)
      u2=await pg.evaluate("S.users.find(x=>x.email==='dee@example.com')")
      check(f'{w}: due member is due', u2 and await pg.evaluate(f"isDue('{u2['id']}')"))
      # none
      await pg.evaluate("addMemberSheet()"); await pg.wait_for_timeout(200)
      await pg.fill('#am-name','Nia None'); await pg.fill('#am-email','nia@example.com'); await pg.fill('#am-phone','5551234569')
      await pg.evaluate("document.querySelector('#addmem button[type=submit]').click()"); await pg.wait_for_timeout(300)
      u3=await pg.evaluate("S.users.find(x=>x.email==='nia@example.com')")
      check(f'{w}: no plan when None', u3 and not await pg.evaluate(f"!!S.plans['{u3['id']}']"))
      check(f'{w}: no overflow', await pg.evaluate(ov)); check(f'{w}: no page errors', not errs, errs)
  print('RESULT','PASS' if all(res) else 'FAIL',sum(res),'/',len(res))
asyncio.run(main())
