import asyncio, subprocess, time
from playwright.async_api import async_playwright
srv=subprocess.Popen(['python3','-m','http.server','8771'],cwd='/home/claude/betterme-beta',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
res=[]
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)))
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
        for w,h in [(390,844),(320,640),(844,390)]:
            pg=await (await b.new_context(viewport={'width':w,'height':h},is_mobile=True,has_touch=True,device_scale_factor=2)).new_page(); errs=[]
            pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.route('**/version.json*',lambda r:r.abort())
            src=open('/home/claude/betterme-beta/join/index.html').read().replace('<script>\n{\n','<script>\n').replace('\n}\n</script>','\n</script>')
            await pg.route('**/index.html',lambda r:r.fulfill(status=200,content_type='text/html',body=src))
            await pg.goto('http://localhost:8771/join/index.html'); await pg.wait_for_timeout(400)
            await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(400)
            tag=f'{w}x{h}: '
            # founder client
            fid = await pg.evaluate("(()=>{const id=Object.keys(S.plans).find(k=>S.plans[k].id==='founder'&&S.users.find(u=>u.id===k&&u.role==='client')); return id})()")
            await pg.evaluate(f"S.me='{fid}'; S.pushSkip={{}}; ui.tab='home'; render();"); await pg.wait_for_timeout(250)
            await pg.evaluate("ui.tab='profile'; render();"); await pg.wait_for_timeout(250)
            await pg.screenshot(path=f'/tmp/ringp_{w}.png')
            d = await pg.evaluate("(()=>{const c=[...document.querySelectorAll('svg[role=img] circle')].filter(e=>e.getAttribute('stroke')==='#E6373C'); return c.map(e=>[e.getAttribute('stroke-dasharray'),e.getAttribute('stroke-linecap')])})()")
            check(tag+'founder ring is a full solid circle', d and d[0][0].split(' ')[0]==d[0][0].split(' ')[1] and d[0][1]=='butt', d)
            await pg.evaluate("ui.tab='home'; render();"); await pg.wait_for_timeout(250)
            check(tag+'no class notifications card on Home', 'Class notifications' not in await pg.inner_text('#main'))
            await pg.screenshot(path=f'/tmp/ring_{w}.png')
            # pack client ring still partial
            pid = await pg.evaluate("Object.keys(S.plans).find(k=>S.plans[k].credits!==undefined&&S.users.find(u=>u.id===k&&u.role==='client'))")
            if pid:
                await pg.evaluate(f"S.me='{pid}'; ui.tab='profile'; render();"); await pg.wait_for_timeout(200)
                d2 = await pg.evaluate("[...document.querySelectorAll('svg[role=img] circle')].filter(e=>e.getAttribute('stroke')==='#E6373C').map(e=>e.getAttribute('stroke-linecap'))")
                check(tag+'package ring still shows progress', d2==[] or d2[0]=='round', d2)
            check(tag+'no errors', not errs, errs); await pg.close()
        await b.close()
    print('RESULT','PASS' if all(res) else 'FAIL',f'{sum(res)}/{len(res)}')
asyncio.run(main()); srv.terminate()
