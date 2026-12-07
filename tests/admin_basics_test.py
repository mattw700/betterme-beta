import asyncio, os
from playwright.async_api import async_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS=os.environ.get('SHOTS','/tmp/adm_shots'); os.makedirs(SHOTS,exist_ok=True)
res=[]
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)[:300]))
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch()
    src=open(ROOT+'/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1).replace('\n}\n</script>','\n</script>')
    for w,h in ((320,640),(360,740),(375,812),(390,844),(430,932),(820,1180),(1280,800),(844,390)):
      pg=await (await b.new_context(viewport={'width':w,'height':h})).new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html'))
      await pg.goto('http://localhost:8773/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.evaluate("document.getElementById('boot')?.remove(); document.head.insertAdjacentHTML('beforeend','<style>*{animation:none!important;transition:none!important}</style>'); S.guideSeen={coach:true,admin:true}; S.me=null; render()"); await pg.wait_for_timeout(200)
      check(f'{w}: login has TikTok link', await pg.evaluate("!!document.querySelector('a[href*=tiktok]')"))
      check(f'{w}: signup phone required', await pg.evaluate("document.getElementById('su-phone').required"))
      await pg.screenshot(path=f'{SHOTS}/login_{w}.png')
      await pg.evaluate("noAccount('a@b.com')"); await pg.wait_for_timeout(200)
      check(f'{w}: no-account sheet', 'No account found' in await pg.evaluate("document.body.innerText"))
      await pg.screenshot(path=f'{SHOTS}/noacct_{w}.png'); await pg.evaluate("closeSheet()")
      await pg.evaluate("S.me='coach'; ui.tab='sales'; ui.kview='money'; render()"); await pg.wait_for_timeout(200)
      await pg.evaluate("document.querySelector('[data-act=tab][data-t=shopprev]').click()"); await pg.wait_for_timeout(200)
      t=await pg.evaluate("document.getElementById('main').innerText")
      check(f'{w}: coach shop preview', 'what members see' in t and 'Founder' in t)
      check(f'{w}: preview no overflow', await pg.evaluate("document.documentElement.scrollWidth<=innerWidth+1"))
      await pg.screenshot(path=f'{SHOTS}/preview_{w}.png')
      check(f'{w}: no errors', not errs, errs); await pg.close()
    await b.close()
  print('RESULT','PASS' if all(res) else 'FAIL',sum(res),'/',len(res))
asyncio.run(main())
