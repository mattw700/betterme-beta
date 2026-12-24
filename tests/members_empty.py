import asyncio
from playwright.async_api import async_playwright
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(); pg=await b.new_page(viewport={'width':390,'height':844}); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
    src=open('/home/claude/betterme-beta/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html'))
    await pg.goto('http://localhost:8772/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
    await pg.evaluate("S.users=[{id:'admin',name:'Matt',email:'m@x.com',role:'admin',live:true}]; S.me='admin'; ui.tab='members'; closeSheet(); render()"); await pg.wait_for_timeout(300)
    await pg.evaluate("document.querySelector('#sheet.on [data-act=close]')?.click()")
    print(await pg.evaluate("document.querySelector('main').innerText.replace(/\\n+/g,' | ')"))
    await pg.screenshot(path='/tmp/members_empty.png')
    await pg.evaluate("S.users.push({id:'c1',name:'Pat Client',email:'p@x.com',role:'client'}); render()")
    print(await pg.evaluate("document.querySelector('main').innerText.replace(/\\n+/g,' | ')"), errs)
    await b.close()
asyncio.run(main())
