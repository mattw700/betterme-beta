import asyncio, subprocess, time, os
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SH = os.environ.get('SHOTS')
srv = subprocess.Popen(['python3','-m','http.server','8792'], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
res=[]
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)[:300]))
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
    await pg.goto('http://localhost:8792/index.html'); await pg.wait_for_timeout(300)
    await pg.click('#open-si'); await pg.fill('#si-em',LONG); await pg.click('#si-b1'); await pg.wait_for_timeout(500)
    await noov(pg,'#si-to',t+'sign in, code step')
    if SH: os.makedirs(SH,exist_ok=True); await pg.screenshot(path=f'{SH}/signin_{w}x{h}.png')
    await pg.click('#si-x'); await pg.click('nav a[data-join]'); await pg.fill('#jn-nm','Pat Lee'); await pg.fill('#jn-em',LONG); await pg.fill('#jn-ph','9725550142'); await pg.click('#jn-b'); await pg.wait_for_timeout(500)
    await noov(pg,'#si-to',t+'create account, code step')
    if SH: await pg.screenshot(path=f'{SH}/join_{w}x{h}.png')
    await pg.click('#si-x'); await pg.click('#open-si'); await pg.fill('#si-em','a@b.co'); await pg.click('#si-b1'); await pg.wait_for_timeout(500)
    check(t+'short email keeps 16px', await pg.evaluate("getComputedStyle(document.getElementById('si-to')).fontSize")=='16px')
    await ctx.close()
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch()
        for w,h in SIZES: await run(b,w,h)
        await b.close()
    srv.kill(); print(sum(res),'/',len(res),'passed')
asyncio.run(main())
