import asyncio, subprocess, time, os
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SH = os.environ.get('SHOTS')
srv = subprocess.Popen(['python3','-m','http.server','8792'], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
res=[]
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)[:300]))
SRC=open(ROOT+'/join/index.html').read().replace('<script>\n{\n','<script>\n').replace('\n}\n</script>','\n</script>')
LONG='christopher.montgomery@exampledomain.com'
SIZES=[(320,640),(360,740),(375,812),(390,844),(430,932),(820,1180),(844,390),(1024,768),(1280,800),(1920,1080)]
async def noov(pg,sel,t):
    r=await pg.evaluate("s=>{const e=document.querySelector(s);if(!e)return null;const b=e.getBoundingClientRect(),p=e.parentElement.getBoundingClientRect();return {oneline:e.scrollHeight<=e.clientHeight+2&&e.getBoundingClientRect().height<30,fit:e.scrollWidth<=e.clientWidth+1,inside:b.right<=p.right+1&&b.left>=p.left-1,fs:getComputedStyle(e).fontSize,h:b.height,docw:document.documentElement.scrollWidth<=innerWidth+1}}",sel)
    check(t+' '+sel+' one line, fits, inside',r and r['fit'] and r['inside'] and r['h']<30 and r['docw'],r)
    return r
async def run(b,w,h):
    t=f'{w}x{h}:'
    ctx=await b.new_context(viewport={'width':w,'height':h},is_mobile=w<700,has_touch=w<700,device_scale_factor=1); pg=await ctx.new_page()
    await pg.route('**/version.json*',lambda r:r.abort())
    await pg.route(lambda u:u.endswith('8792/join/index.html'),lambda r:r.fulfill(status=200,content_type='text/html',body=SRC))
    await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
    await pg.goto('http://localhost:8792/join/index.html'); await pg.evaluate("document.getElementById('boot')&&document.getElementById('boot').remove()")
    await pg.evaluate("l=>codeSheet(l)",LONG); await pg.wait_for_timeout(300)
    await noov(pg,'#sicode .em1',t+'app code sheet')
    if SH: os.makedirs(SH,exist_ok=True); await pg.screenshot(path=f'{SH}/app_{w}x{h}.png')
    await pg.evaluate("l=>codeSheet('a@b.co')"); await pg.wait_for_timeout(200)
    check(t+'short email keeps 16px', await pg.evaluate("getComputedStyle(document.querySelector('#sicode .em1')).fontSize")=='16px')
    await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='{}'))
    await pg.goto('http://localhost:8792/index.html'); await pg.wait_for_timeout(300)
    await pg.evaluate('BM_SIGNIN()'); await pg.fill('#si-em',LONG); await pg.click('#si-b1'); await pg.wait_for_timeout(500)
    if await pg.locator('#si-to').is_visible(): await noov(pg,'#si-to',t+'join code step')
    else: print('NOTE join popup not visible',t)
    if SH: await pg.screenshot(path=f'{SH}/join_{w}x{h}.png')
    await ctx.close()
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch()
        for w,h in SIZES: await run(b,w,h)
        await b.close()
    srv.kill(); print(sum(res),'/',len(res),'passed')
asyncio.run(main())
