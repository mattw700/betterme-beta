# Meeting point: add-class saves the note; clients see it on class rows and the booked card.
import asyncio, subprocess, time
from playwright.async_api import async_playwright
srv = subprocess.Popen(['python3','-m','http.server','8767'], cwd='/home/claude/betterme-beta', stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
res=[]
def check(n,c,e=''):
    res.append(c); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)))
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        ctx = await b.new_context(viewport={'width':390,'height':844}, is_mobile=True, has_touch=True)
        pg = await ctx.new_page(); errs=[]
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.route('**/version.json*', lambda r: r.abort())
        src = open('/home/claude/betterme-beta/join/index.html').read()
        test_src = src.replace('<script>\n{\n', '<script>\n').replace('\n}\n</script>', '\n</script>')
        await pg.route('**/index.html', lambda r: r.fulfill(status=200, content_type='text/html', body=test_src))
        await pg.goto('http://localhost:8767/join/index.html'); await pg.wait_for_timeout(500)
        await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(500)
        # coach adds a class with a meeting point
        await pg.evaluate("S.me='coach'; ui.tab='schedule'; render(); addSheet();"); await pg.wait_for_timeout(200)
        check('form has meeting point field', await pg.locator('#ac-note').count()==1)
        await pg.fill('#ac-name','Boot Camp'); await pg.fill('#ac-date', await pg.evaluate("today()"))
        await pg.fill('#ac-time','07:00'); await pg.fill('#ac-cap','8')
        await pg.fill('#ac-note','North pavilion, parking lot 2')
        await pg.evaluate("document.getElementById('addcls').requestSubmit()"); await pg.wait_for_timeout(300)
        saved = await pg.evaluate("S.classes.filter(c=>c.name==='Boot Camp').map(c=>c.note)")
        check('note saved on class', saved==['North pavilion, parking lot 2'], saved)
        # client books and sees note on the class row and booked card
        await pg.evaluate("S.me=S.users.find(u=>u.role==='client')?.id || S.me; ui.day=today(); ui.tab='classes'; render();")
        await pg.wait_for_timeout(200)
        html = await pg.evaluate("document.getElementById('app').innerHTML")
        check('class row shows Meet line', 'Meet: North pavilion' in html)
        await pg.evaluate("const c=S.classes.find(c=>c.name==='Boot Camp'); c.time='23:30'; c.booked.push({u:S.me}); DB.save(); render(); ui.tab='home'; render();")
        await pg.wait_for_timeout(200)
        html = await pg.evaluate("document.getElementById('app').innerHTML")
        check('booked card shows meeting point', 'Meet: North pavilion' in html)
        check('no script errors', not errs, errs)
        await b.close()
    print('RESULT', 'PASS' if all(res) else 'FAIL', f'{sum(res)}/{len(res)}')
asyncio.run(main()); srv.terminate()
