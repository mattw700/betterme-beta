import asyncio, subprocess, time
from playwright.async_api import async_playwright
srv = subprocess.Popen(['python3','-m','http.server','8765'], cwd='/home/claude/betterme-beta', stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
TABS = {'u1':['home','classes','shop','videos','chal','profile'],'coach':['today','alerts','schedule','members','kvideos','kchal'],'admin':['schedule','members','kvideos','site']}
async def run(standalone, W, H):
    fails=[]
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        ctx = await b.new_context(viewport={'width':390,'height':844}, screen={'width':390,'height':844}, is_mobile=True, has_touch=True, device_scale_factor=2)
        if standalone: await ctx.add_init_script("Object.defineProperty(navigator,'standalone',{get:()=>true});Object.defineProperty(screen,'height',{get:()=>844});Object.defineProperty(screen,'width',{get:()=>390})")
        pg = await ctx.new_page(); errs=[]; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.route('**/version.json*', lambda r: r.abort())
        await pg.goto('http://localhost:8765/join/index.html'); await pg.wait_for_timeout(500)
        # rotate to landscape
        await pg.set_viewport_size({'width':W,'height':H}); await pg.wait_for_timeout(500)
        cdp = await ctx.new_cdp_session(pg)
        async def measure(where):
            m = await pg.evaluate("""(()=>{const a=document.getElementById('app').getBoundingClientRect(),n=document.getElementById('nav'),m=document.getElementById('main');const nb=n.hidden?null:n.getBoundingClientRect();
              return {appW:Math.round(a.width),appH:Math.round(a.height),nav:nb?{l:Math.round(nb.left),w:Math.round(nb.width),t:Math.round(nb.top),b:Math.round(nb.bottom)}:null,sh:m.scrollHeight,ch:m.clientHeight,hx:document.documentElement.scrollWidth>innerWidth+1||m.scrollWidth>m.clientWidth+1}})()""")
            want = H
            bad = m['appH'] != want or m['appW'] != W or m['hx'] or (m['nav'] and (m['nav']['b'] > want or m['nav']['l'] != 0 or m['nav']['w'] > 110))
            if m['sh'] > m['ch'] + 5:
                await pg.evaluate("document.getElementById('main').scrollTop=0")
                await cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':W*0.6,'y':H*0.7}]})
                for y in range(int(H*0.7), int(H*0.25), -15):
                    await cdp.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':W*0.6,'y':y}]}); await pg.wait_for_timeout(16)
                await cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]}); await pg.wait_for_timeout(300)
                if await pg.evaluate("document.getElementById('main').scrollTop") == 0: bad = True
                await pg.evaluate("document.getElementById('main').scrollTop=0")
            if bad: fails.append((where, m))
        await measure('sign-in')
        await pg.screenshot(path=f"/tmp/land_login_{'sa' if standalone else 'br'}.png")
        for role,tabs in TABS.items():
            await pg.evaluate("document.querySelector('.av')&&document.querySelector('.av').click();document.querySelector('[data-act=signout]')&&document.querySelector('[data-act=signout]').click()")
            await pg.evaluate("document.getElementById('sheet').classList.remove('on')")
            await pg.click(f'[data-u="{role}"]'); await pg.wait_for_timeout(250)
            await pg.evaluate("document.getElementById('sheet').classList.remove('on')")
            for t in tabs:
                await pg.click(f'nav [data-t="{t}"]'); await pg.wait_for_timeout(150)
                await measure(f'{role}/{t}')
                if (role,t) in [('u1','home'),('coach','today'),('u1','chal')]: await pg.screenshot(path=f"/tmp/land_{role}_{t}_{'sa' if standalone else 'br'}.png")
        # open a sheet in landscape
        await pg.click('nav [data-t="schedule"]'); await pg.wait_for_timeout(150)
        await pg.evaluate("document.querySelector('.av').click();document.querySelector('[data-act=signout]').click()")
        await pg.click('[data-u="coach"]'); await pg.wait_for_timeout(250); await pg.evaluate("document.getElementById('sheet').classList.remove('on')")
        await pg.click('nav [data-t="schedule"]'); await pg.click('[data-act="addform"]'); await pg.wait_for_timeout(300)
        sh = await pg.evaluate("(()=>{const r=document.querySelector('#sheet .in').getBoundingClientRect();return {w:Math.round(r.width),b:Math.round(r.bottom),t:Math.round(r.top)}})()")
        await pg.screenshot(path=f"/tmp/land_sheet_{'sa' if standalone else 'br'}.png")
        # rotate back to portrait
        await pg.keyboard.press('Escape'); await pg.set_viewport_size({'width':390,'height':844}); await pg.wait_for_timeout(500)
        back = await pg.evaluate("(()=>{const n=document.getElementById('nav').getBoundingClientRect();return {navBottom:Math.round(n.bottom),navW:Math.round(n.width)}})()")
        await b.close()
    return fails, errs, sh, back
async def main():
    ok=True
    for sa in (False, True):
        f,e,sh,back = await run(sa, 844, 390)
        print('Home Screen' if sa else 'Browser', 'landscape:', 'PASS' if not f and not e else 'FAIL', f[:3], e[:2], '| sheet', sh, '| back to portrait', back)
        ok &= not f and not e and back['navBottom']==844 and back['navW']==390
    print('RESULT:', 'PASS' if ok else 'FAIL')
try: asyncio.run(main())
finally: srv.terminate()
