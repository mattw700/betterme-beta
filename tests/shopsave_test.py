import asyncio, subprocess, time
from playwright.async_api import async_playwright
srv=subprocess.Popen(['python3','-m','http.server','8787'],cwd='/home/claude/betterme-beta',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
res=[]
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)))
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
        for w,h,tag in [(390,844,'portrait: '),(320,640,'small: '),(844,390,'landscape: ')]:
            pg=await (await b.new_context(viewport={'width':w,'height':h},is_mobile=True,has_touch=True,device_scale_factor=2)).new_page(); errs=[]
            pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.route('**/version.json*',lambda r:r.abort())
            src=open('/home/claude/betterme-beta/join/index.html').read().replace('<script>\n{\n','<script>\n').replace('\n}\n</script>','\n</script>')
            await pg.route('**/index.html',lambda r:r.fulfill(status=200,content_type='text/html',body=src))
            await pg.goto('http://localhost:8787/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(400)
            await pg.evaluate("S.guideSeen={coach:true,admin:true}; S.me='u4'; S.plans.u4=null; ui.tab='shop'; render()"); await pg.wait_for_timeout(300)
            t=await pg.inner_text('#main')
            check(tag+'pack % hidden (SHOW_PKG_PERCENT off)', 'offred' not in await pg.inner_html('#main') and '$8.75' not in t and '$7.92' not in t, t[-500:])
            check(tag+'flag on shows pack %', await pg.evaluate("SHOW_PKG_PERCENT")==False)
            check(tag+'founder up to 50% off', 'Up to 50% off' in t and 'Pays for itself in 10 classes' in t, t[:500])
            check(tag+'founder % is red', await pg.evaluate("getComputedStyle(document.querySelector('.founderoff b')).color")=='rgb(230, 55, 60)')
            check(tag+'no horizontal overflow', await pg.evaluate("document.documentElement.scrollWidth<=innerWidth+1"))
            await pg.screenshot(path=f'/tmp/shop_{w}.png')
            await pg.evaluate("S.prices={dropin:1}; render()")
            check(tag+'follows price edits, never negative', await pg.evaluate("[packOff(planById('pack8')),founderSave()]")==[0,0])
            await pg.evaluate("S.prices={}; render()")
            check(tag+'no errors', not errs, errs)
        await b.close()
    print('RESULT','PASS' if all(res) else 'FAIL',f'{sum(res)}/{len(res)}')
asyncio.run(main()); srv.terminate()
