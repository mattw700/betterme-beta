import asyncio, subprocess, time
from playwright.async_api import async_playwright
srv=subprocess.Popen(['python3','-m','http.server','8779'],cwd='/home/claude/betterme-beta',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
res=[]
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)))
async def run(b,w,h,tag):
    pg=await (await b.new_context(viewport={'width':w,'height':h},is_mobile=True,has_touch=True,device_scale_factor=2)).new_page(); errs=[]
    pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.route('**/version.json*',lambda r:r.abort())
    src=open('/home/claude/betterme-beta/join/index.html').read().replace('<script>\n{\n','<script>\n').replace('\n}\n</script>','\n</script>')
    await pg.route('**/index.html',lambda r:r.fulfill(status=200,content_type='text/html',body=src))
    await pg.goto('http://localhost:8779/join/index.html'); await pg.wait_for_timeout(400)
    await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(400)
    await pg.evaluate("S.guideSeen={coach:true,admin:true}; S.me='u1'; S.notices=S.notices.filter(n=>n.to!=='u1'); notify('u1','msg','Class tomorrow is moving to the north field.'); notify('u1','classmove','HIIT (was Fri, Dec 4 at 12:00 PM) is now Fri, Dec 4 at 7:30 PM at North Field. You\\'re still booked.'); ui.tab='home'; render();"); await pg.wait_for_timeout(300)
    check(tag+'bell sits next to the initials', await pg.evaluate("(()=>{const b=document.querySelector('header .bell').getBoundingClientRect(), a=document.querySelector('header .av').getBoundingClientRect(); return b.right<=a.left && a.left-b.right<20 && Math.abs((b.top+b.bottom)/2-(a.top+a.bottom)/2)<2 && b.width===a.width})()"))
    check(tag+'bell shows unread count', await pg.inner_text('header .bell .nbadge')=='2')
    check(tag+'no alert cards on Home', await pg.locator('#main .card.alert').count()==0 and 'Class tomorrow is moving' not in await pg.inner_text('#main'))
    check(tag+'header fits without overflow', await pg.evaluate("(()=>{const h=document.querySelector('header'); return h.scrollWidth<=h.clientWidth+1})()"))
    await pg.screenshot(path=f'/tmp/bell_home_{w}.png')
    await pg.tap('header .bell'); await pg.wait_for_timeout(300)
    t=await pg.inner_text('#sheetIn')
    check(tag+'pop up lists both notifications', 'Notifications' in t and 'from coach kwan' in t.lower() and 'class changed' in t.lower() and 'north field' in t and 'North Field' in t, t[:200])
    check(tag+'says how many are new', '2 new' in t)
    check(tag+'has red X close', await pg.locator('#sheetIn .xbtn').count()==1)
    await pg.screenshot(path=f'/tmp/bell_sheet_{w}.png')
    check(tag+'badge clears after opening', await pg.locator('header .bell .nbadge').count()==0)
    await pg.tap('#sheetIn .xbtn'); await pg.wait_for_timeout(200)
    await pg.tap('header .bell'); await pg.wait_for_timeout(250)
    t=await pg.inner_text('#sheetIn')
    check(tag+'reopened: caught up, history kept', "all caught up" in t and 'north field' in t, t[:160])
    await pg.tap('#sheetIn .xbtn'); await pg.wait_for_timeout(150)
    # empty state
    await pg.evaluate("S.notices=S.notices.filter(n=>n.to!=='u1'); render(); bellSheet();"); await pg.wait_for_timeout(250)
    check(tag+'empty state', 'Nothing yet' in await pg.inner_text('#sheetIn'))
    await pg.evaluate("closeSheet()")
    # coach and webmaster have no bell
    await pg.evaluate("S.me='coach'; ui.tab='today'; render();"); await pg.wait_for_timeout(200)
    check(tag+'coach has no header bell', await pg.locator('header .bell').count()==0)
    await pg.evaluate("S.me='admin'; ui.tab='schedule'; render();"); await pg.wait_for_timeout(200)
    check(tag+'webmaster has no header bell', await pg.locator('header .bell').count()==0)
    # a new notice arriving shows on the bell
    await pg.evaluate("S.me='u2'; notify('u2','msg','Hello'); ui.tab='home'; render();"); await pg.wait_for_timeout(200)
    check(tag+'new notice shows badge for that client', await pg.inner_text('header .bell .nbadge')=='1')
    check(tag+'no errors', not errs, errs); await pg.close()
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
        for w,h,t in [(390,844,'portrait: '),(320,640,'small phone: '),(844,390,'landscape: ')]: await run(b,w,h,t)
        await b.close()
    print('RESULT','PASS' if all(res) else 'FAIL',f'{sum(res)}/{len(res)}')
asyncio.run(main()); srv.terminate()
