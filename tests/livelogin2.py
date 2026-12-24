import asyncio, subprocess, time
from playwright.async_api import async_playwright
async def main():
    srv=subprocess.Popen(['python3','-m','http.server','8815'],cwd='/home/claude/betterme-beta',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
        for name,vp in (('beta',None),('live',None)):
            pg=await (await b.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,device_scale_factor=2)).new_page()
            await pg.route('**/version.json*',lambda r:r.abort())
            src=open('/home/claude/betterme-beta/join/index.html').read().replace('<script>\n{\n','<script>\n').replace('\n}\n</script>','\n</script>')
            await pg.route('**/index.html',lambda r:r.fulfill(status=200,content_type='text/html',body=src))
            await pg.goto('http://localhost:8815/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(400)
            await pg.evaluate("S.me=null; render()"); await pg.wait_for_timeout(250)
            if name=='live':
                await pg.evaluate("""(()=>{const l=document.querySelector('.login'); l.querySelectorAll('.lbl,.grid2,.betabar').forEach(e=>e.remove()); const m=document.getElementById('main'); const bb=m.querySelector('.betabar'); if(bb) bb.remove();})()""")
            await pg.wait_for_timeout(200); await pg.screenshot(path=f'/tmp/login_{name}.png')
            print(name, await pg.evaluate("document.querySelector('.login').innerText.replace(/\\n+/g,' | ')"))
        await b.close()
    srv.terminate()
asyncio.run(main())
