import asyncio, subprocess, time, os
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SH = os.environ.get('SHOTS')
srv = subprocess.Popen(['python3','-m','http.server','8793'],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
res=[]
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)))
SRC=open(ROOT+'/join/index.html').read().replace('<script>\n{\n','<script>\n').replace('\n}\n</script>','\n</script>')
async def run(b,w,h,want):
    mob = w<700 or h<561
    ctx=await b.new_context(viewport={'width':w,'height':h},is_mobile=mob,has_touch=mob,device_scale_factor=1)
    pg=await ctx.new_page(); pg.errs=[]; pg.on('pageerror',lambda e:pg.errs.append(str(e)))
    await pg.route('**/version.json*',lambda r:r.abort())
    await pg.route('**/index.html*',lambda r:r.fulfill(status=200,content_type='text/html',body=SRC))
    await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
    await pg.goto('http://localhost:8793/join/index.html'); await pg.evaluate('localStorage.clear()'); await pg.reload(); await pg.wait_for_timeout(400)
    await pg.evaluate("document.getElementById('boot')&&document.getElementById('boot').remove()")
    await pg.evaluate("S.guideSeen={coach:true,admin:true,u1:true}; S.setup={}; S.me='u1'; render()"); await pg.wait_for_timeout(500)
    shown = await pg.evaluate("sheet.classList.contains('on') && ui.sheetKind==='setup'")
    t=f'{w}x{h}: '
    check(t+('gate shows' if want else 'gate hidden'), shown==want, shown)
    check(t+'no errors', not pg.errs, pg.errs)
    if SH: os.makedirs(SH,exist_ok=True); await pg.screenshot(path=f'{SH}/setup_{w}x{h}.png')
    await ctx.close()
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--no-sandbox'])
        for w,h in [(1024,768),(1280,800),(1440,900),(1920,1080)]: await run(b,w,h,False)
        for w,h in [(820,1180),(320,640),(360,740),(375,812),(390,844),(430,932),(568,320),(844,390)]: await run(b,w,h,True)
        await b.close()
    print('RESULT','PASS' if all(res) else 'FAIL',f'{sum(res)}/{len(res)}')
asyncio.run(main()); srv.terminate()
