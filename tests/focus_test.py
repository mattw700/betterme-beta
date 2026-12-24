import asyncio, subprocess, time
from playwright.async_api import async_playwright
srv=subprocess.Popen(['python3','-m','http.server','8775'],cwd='/home/claude/betterme-beta',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
res=[]
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)))
async def run(b,w,h,tag):
    pg=await (await b.new_context(viewport={'width':w,'height':h},is_mobile=True,has_touch=True,device_scale_factor=2)).new_page(); errs=[]
    pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.route('**/version.json*',lambda r:r.abort())
    src=open('/home/claude/betterme-beta/join/index.html').read().replace('<script>\n{\n','<script>\n').replace('\n}\n</script>','\n</script>')
    await pg.route('**/index.html',lambda r:r.fulfill(status=200,content_type='text/html',body=src))
    await pg.goto('http://localhost:8775/join/index.html'); await pg.wait_for_timeout(400)
    await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(400)
    await pg.evaluate("S.guideSeen={coach:true,admin:true}; S.me='coach'; ui.tab='kchal'; render(); chForm('')"); await pg.wait_for_timeout(300)
    # file input must sit inside the form area, not float to the corner of the app
    pos = await pg.evaluate("(()=>{const i=document.getElementById('ch-photo').getBoundingClientRect(), b=document.getElementById('ch-photo-box').getBoundingClientRect(); return {inI:i.top>=b.top-2&&i.bottom<=b.bottom+60&&i.left<=b.left+4}})()")
    check(tag+'hidden file input sits inside its own field', pos['inI'], pos)
    # tab through every field: the sheet and the page must not jump unexpectedly
    ids = await pg.evaluate("[...document.querySelectorAll('#chform input,#chform select,#chform textarea')].map(e=>e.id).filter(Boolean)")
    prev = None; worst = 0; pagejump = 0
    for i in ids:
        before = await pg.evaluate("sheetIn.scrollTop")
        await pg.evaluate(f"document.getElementById('{i}').focus({{preventScroll:true}})"); await pg.wait_for_timeout(450)
        vis = await pg.evaluate(f"(()=>{{const b=sheetIn.getBoundingClientRect(), r=document.getElementById('{i}').getBoundingClientRect(); return r.top>=b.top-1&&r.bottom<=b.bottom+1}})()")
        after = await pg.evaluate("sheetIn.scrollTop")
        pj = await pg.evaluate("[document.scrollingElement.scrollTop, appEl.scrollTop, document.querySelector('#app').scrollLeft]")
        if sum(pj): pagejump += 1
        if i!='ch-photo': check(tag+f'{i} ends up visible', vis, (before, after))
        if vis and before>=0:
            # a field already in view should not make the sheet jump
            pass
    check(tag+'the page behind never scrolled', pagejump==0, pagejump)
    # focusing a field that is already comfortably visible does not move the sheet
    await pg.evaluate("sheetIn.scrollTop=0; document.getElementById('ch-title').focus({preventScroll:true})"); await pg.wait_for_timeout(500)
    check(tag+'visible field does not scroll the sheet', await pg.evaluate("sheetIn.scrollTop")==0)
    check(tag+'no errors', not errs, errs); await pg.close()
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
        await run(b,390,844,'portrait: '); await run(b,844,390,'landscape: ')
        await b.close()
    print('RESULT','PASS' if all(res) else 'FAIL',f'{sum(res)}/{len(res)}')
asyncio.run(main()); srv.terminate()
