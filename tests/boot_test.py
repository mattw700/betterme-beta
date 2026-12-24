import asyncio
from playwright.async_api import async_playwright
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(); ctx=await b.new_context(viewport={'width':440,'height':956},device_scale_factor=1); pg=await ctx.new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]')); await pg.route('**/version.json*',lambda r:r.abort())
    await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("sessionStorage.clear();localStorage.clear()"); await pg.reload(wait_until='commit')
    await pg.wait_for_timeout(250); await pg.screenshot(path='/tmp/boot_a.png')
    r1=await pg.evaluate("(()=>{const i=document.querySelector('#boot img');if(!i)return null;const r=i.getBoundingClientRect();return [r.x,r.y,r.width,r.height]})()")
    await pg.wait_for_timeout(1700); gone=await pg.evaluate("!document.getElementById('boot')"); await pg.screenshot(path='/tmp/boot_b.png')
    await pg.reload(); await pg.wait_for_timeout(200); again=await pg.evaluate("!!document.getElementById('boot')")
    print('logo rect during boot',r1,'| overlay removed after ~2s:',gone,'| shown again on in-session reload:',again,'| errors:',errs)
    await b.close()
asyncio.run(main())
