import asyncio, os
from playwright.async_api import async_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS=os.environ.get('SHOTS','/tmp/contact_shots'); os.makedirs(SHOTS,exist_ok=True)
res=[]
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)[:300]))
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch()
    src=open(ROOT+'/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1).replace('\n}\n</script>','\n</script>')
    for w,h in ((320,640),(360,740),(375,812),(390,844),(430,932),(820,1180),(1280,800),(844,390)):
      pg=await (await b.new_context(viewport={'width':w,'height':h})).new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html'))
      await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.evaluate("document.getElementById('boot')?.remove(); S.guideSeen={coach:true,admin:true}; S.me='u1'; S.rules=Object.assign({},S.rules,{email:'kwan@bettermefitness.app',phone:''}); ui.tab='profile'; render()"); await pg.wait_for_timeout(300)
      t=await pg.evaluate("document.getElementById('main').innerText")
      check(f'{w}: profile shows info@ contact, not kwan@', 'info@bettermefitness.app' in t and 'kwan@' not in t and 'Questions?' in t)
      check(f'{w}: no overflow', await pg.evaluate("document.documentElement.scrollWidth<=innerWidth+1"))
      await pg.screenshot(path=f'{SHOTS}/profile_{w}.png')
      for k in ('terms','privacy','waiver'):
        lt=await pg.evaluate(f"legalText('{k}')")
        check(f'{w}: {k} no kwan@/phone', 'kwan@' not in lt and 'by phone' not in lt and 'tel:' not in lt)
        if k!='waiver': check(f'{w}: {k} shows info@', 'info@bettermefitness.app' in lt)
      await pg.evaluate("S.rules.email=''; render()")
      check(f'{w}: fallback to info@', 'info@bettermefitness.app' in await pg.evaluate("document.getElementById('main').innerText"))
      check(f'{w}: no errors', not errs, errs); await pg.close()
    await b.close()
  print('RESULT','PASS' if all(res) else 'FAIL',sum(res),'/',len(res))
asyncio.run(main())
