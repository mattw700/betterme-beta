import asyncio, os, sys
from playwright.async_api import async_playwright
SH=os.environ.get('SHOTS','/tmp/calshots'); os.makedirs(SH,exist_ok=True)
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
async def main():
  r=[]
  async with async_playwright() as p:
    b=await p.chromium.launch()
    src=open(ROOT+'/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    for (w,h) in [(320,640),(360,740),(375,812),(390,844),(430,932),(568,320),(820,1180),(1024,768),(1280,800),(1920,1080)]:
      ctx=await b.new_context(viewport={'width':w,'height':h},accept_downloads=True); pg=await ctx.new_page()
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
      await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')
      await pg.evaluate("document.querySelector('[data-act=as][data-u=\"u1\"]').click()"); await pg.wait_for_timeout(300); await pg.evaluate("closeSheet()")
      btn=pg.locator('button[data-act=caladd]').first
      ok=await btn.count()>0; r.append(ok)
      if not ok: print(w,'no button on home'); await pg.screenshot(path=f'{SH}/nobtn_{w}.png'); continue
      await pg.screenshot(path=f'{SH}/home_{w}.png')
      await btn.click(); await pg.wait_for_timeout(250)
      await pg.screenshot(path=f'{SH}/sheet_{w}.png')
      r.append(await pg.evaluate("document.documentElement.scrollWidth<=innerWidth"))
      if w==390:
        ics=await pg.evaluate("(()=>{const c=S.classes.find(c=>c.booked.some(b=>b.u===S.me)&&!isPast(c));return calIcs(c)})()")
        print(ics); r.append('BEGIN:VEVENT' in ics and 'DTSTART:' in ics and '\r\n' in ics)
        g=await pg.get_attribute('a[href*="calendar.google.com"]','href'); print(g); r.append('dates=' in g)
        async with pg.expect_download() as d: await pg.click('[data-act=calics]')
        dl=await d.value; r.append(dl.suggested_filename.endswith('.ics')); print(dl.suggested_filename)
        await pg.evaluate("closeSheet()"); await pg.evaluate("bookingsSheet()"); await pg.wait_for_timeout(200)
        r.append(await pg.locator('#sheetIn [data-act=caladd]').count()>0); await pg.screenshot(path=f'{SH}/bookings_{w}.png')
      await ctx.close()
    print('RESULT','PASS' if all(r) else 'FAIL',r); await b.close()
asyncio.run(main())
