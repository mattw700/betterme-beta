import asyncio, subprocess, time
from playwright.async_api import async_playwright
srv=subprocess.Popen(['python3','-m','http.server','8781'],cwd='/home/claude/betterme-beta',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
        pg=await (await b.new_context(viewport={'width':390,'height':844})).new_page()
        await pg.route('**/version.json*',lambda r:r.abort())
        src=open('/home/claude/betterme-beta/join/index.html').read().replace('<script>\n{\n','<script>\n').replace('\n}\n</script>','\n</script>')
        await pg.route('**/index.html',lambda r:r.fulfill(status=200,content_type='text/html',body=src))
        await pg.goto('http://localhost:8781/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(400)
        await pg.evaluate("S.guideSeen={coach:true,admin:true}; S.me='u4'; S.plans.u4=null; ui.tab='shop'; render()"); await pg.wait_for_timeout(300)
        t=await pg.inner_text('#main'); print(t.replace('\n',' | ')[:600])
        r=await pg.evaluate("grant('u4','dropin','Card',10); [S.plans.u4.credits, S.plans.u4.id, planDesc(planById('dropin'))]"); print(r)
        await b.close()
asyncio.run(main()); srv.terminate()
