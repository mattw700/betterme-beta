import asyncio, subprocess, time
from playwright.async_api import async_playwright
srv=subprocess.Popen(['python3','-m','http.server','8811'],cwd='/home/claude/betterme-beta',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
res=[]
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)))
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
        for w,h,tag in [(390,844,'portrait: '),(844,390,'landscape: ')]:
            pg=await (await b.new_context(viewport={'width':w,'height':h},is_mobile=True,has_touch=True)).new_page(); errs=[]
            pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.route('**/version.json*',lambda r:r.abort())
            src=open('/home/claude/betterme-beta/join/index.html').read().replace('<script>\n{\n','<script>\n').replace('\n}\n</script>','\n</script>')
            await pg.route('**/index.html',lambda r:r.fulfill(status=200,content_type='text/html',body=src))
            await pg.goto('http://localhost:8811/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(400)
            check(tag+'creed fixed', 'self created and I can remove it' in await pg.evaluate("CREED.join(' ')"))
            await pg.evaluate("S.guideSeen={coach:true,admin:true}; S.me='coach'; ui.tab='schedule'; render()")
            calls=["memberSheet('u1')","rulesSheet()","priceSheet('pack8')","chForm('')","addSheet()","editSheet('u1')","confirmSheet('Test?','docancel','x','Yes')","chPaySheet(S.challenges[0].id)"]
            for c in calls:
                await pg.evaluate(f"try{{{c}}}catch(e){{}}"); await pg.wait_for_timeout(150)
                n=await pg.locator('#sheetIn .xbtn').count()
                check(tag+c+' has one X', n==1, n)
                if n==1:
                    await pg.click('#sheetIn .xbtn'); await pg.wait_for_timeout(150)
                    check(tag+c+' X closes it', not await pg.evaluate("sheet.classList.contains('on')"))
                else: await pg.evaluate("closeSheet()")
            # X does not cover the title
            await pg.evaluate("rulesSheet()"); await pg.wait_for_timeout(150)
            check(tag+'X does not overlap the title', await pg.evaluate("(()=>{const x=document.querySelector('#sheetIn .xbtn').getBoundingClientRect(), t=document.querySelector('#sheetIn .hd'); const r=document.createRange(); r.selectNodeContents(t); const tr=r.getBoundingClientRect(); return tr.right<=x.left+2 || tr.bottom<=x.top || tr.top>=x.bottom})()"))
            await pg.evaluate("closeSheet()")
            # setup sheet stays un-dismissable
            await pg.evaluate("S.me='u4'; S.setup={}; ui.tab='home'; setupSheet()"); await pg.wait_for_timeout(200)
            check(tag+'first-login setup has no X', await pg.locator('#sheetIn .xbtn').count()==0)
            check(tag+'no errors', not errs, errs); await pg.close()
        await b.close()
    print('RESULT','PASS' if all(res) else 'FAIL',f'{sum(res)}/{len(res)}')
asyncio.run(main()); srv.terminate()
