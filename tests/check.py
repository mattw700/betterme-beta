# Pre-publish check: loads the app in a phone-sized browser, signs in as each role,
# visits every tab, checks for script errors, and confirms the content scrolls with a fixed tab bar.
import asyncio, subprocess, time, sys
from playwright.async_api import async_playwright
srv = subprocess.Popen(['python3','-m','http.server','8765'], cwd='/home/claude/betterme-beta', stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
async def main():
    errs=[]; ok=True
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        ctx = await b.new_context(viewport={'width':390,'height':700}, is_mobile=True, has_touch=True, device_scale_factor=2)
        pg = await ctx.new_page()
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.route('**/version.json*', lambda r: r.abort())
        await pg.goto('http://localhost:8765/join/index.html'); await pg.wait_for_timeout(700)
        cdp = await ctx.new_cdp_session(pg)
        for role, tabs in [('u1',['home','classes','shop','videos','chal','profile']),('coach',['today','alerts','schedule','members','kvideos','kchal']),('admin',['schedule','members','kvideos','site'])]:
            await pg.evaluate("document.querySelector('.av') && document.querySelector('.av').click(); document.querySelector('[data-act=signout]') && document.querySelector('[data-act=signout]').click()")
            await pg.evaluate("document.getElementById('sheet').classList.remove('on')")
            await pg.click(f'[data-u="{role}"]'); await pg.wait_for_timeout(300)
            await pg.evaluate("document.getElementById('sheet').classList.remove('on')")
            for t in tabs:
                await pg.click(f'nav [data-t="{t}"]'); await pg.wait_for_timeout(150)
                m = await pg.evaluate("(()=>{const m=document.getElementById('main'),n=document.getElementById('nav').getBoundingClientRect();return {sh:m.scrollHeight,ch:m.clientHeight,navBottom:Math.round(n.bottom),vh:innerHeight}})()")
                scrolled = 0
                if m['sh'] > m['ch'] + 5:
                    await cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':200,'y':500}]})
                    for y in range(500,250,-25):
                        await cdp.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':200,'y':y}]}); await pg.wait_for_timeout(16)
                    await cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]}); await pg.wait_for_timeout(400)
                    scrolled = await pg.evaluate("document.getElementById('main').scrollTop")
                    await pg.evaluate("document.getElementById('main').scrollTop=0")
                bad = (m['sh'] > m['ch'] + 5 and scrolled == 0) or m['navBottom'] > m['vh']
                if bad: ok=False
                print(f"{role:6} {t:9} content={m['sh']} visible={m['ch']} scrolled={scrolled} nav_in_view={m['navBottom']<=m['vh']} {'FAIL' if bad else 'ok'}")
        await pg.screenshot(path='/tmp/check.png')
        await b.close()
    if errs: ok=False; print('SCRIPT ERRORS:', errs)
    print('RESULT:', 'PASS' if ok else 'FAIL')
try: asyncio.run(main())
finally: srv.terminate()
