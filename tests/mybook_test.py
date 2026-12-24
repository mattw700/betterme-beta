import asyncio
from playwright.async_api import async_playwright
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(); pg=await (await b.new_context(viewport={'width':390,'height':844})).new_page()
    src=open('/home/claude/betterme-beta/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
    await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
    await pg.evaluate("document.querySelector('[data-act=as][data-u=\"u1\"]').click()"); await pg.wait_for_timeout(300); await pg.evaluate("closeSheet()")
    r=[]
    btn=pg.locator('button[data-act=mybook]:not([data-id])').first
    r.append(await btn.count()>0); await btn.click(); await pg.wait_for_timeout(300)
    t=await pg.inner_text('#sheetIn'); r.append('My bookings' in t); print('sheet:',t[:80].replace('\n',' '))
    await pg.evaluate("closeSheet()"); nb=pg.locator('button[data-act=mybook][data-id]').first
    if await nb.count(): await nb.click(); await pg.wait_for_timeout(300); r.append(len(await pg.inner_text('#sheetIn'))>0); print('manage sheet ok')
    print('RESULT','PASS' if all(r) else 'FAIL',r); await b.close()
asyncio.run(main())
