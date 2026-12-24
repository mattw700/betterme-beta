# Checks the app fills the whole screen with no gap, in normal browser mode and simulated
# iPhone Home Screen mode, on the sign-in screen and every tab, and after a simulated keyboard shrink.
import asyncio, subprocess, time
from playwright.async_api import async_playwright
srv = subprocess.Popen(['python3','-m','http.server','8765'], cwd='/home/claude/betterme-beta', stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
TABS = {'u1':['home','classes','shop','videos','chal','profile'],'coach':['today','alerts','schedule','members','kvideos','kchal'],'admin':['schedule','members','kvideos','site']}
MEASURE = "(()=>{const a=document.getElementById('app').getBoundingClientRect(),n=document.getElementById('nav');const nb=n.hidden?null:Math.round(n.getBoundingClientRect().bottom);return {app:Math.round(a.bottom),nav:nb}})()"
async def run(standalone):
    fails=[]
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        # iPhone-like: real screen 844 tall; the WebView reports 790 (the iOS bug) in standalone
        ctx = await b.new_context(viewport={'width':390,'height':790 if standalone else 700}, screen={'width':390,'height':844}, is_mobile=True, has_touch=True, device_scale_factor=2)
        if standalone: await ctx.add_init_script("Object.defineProperty(navigator,'standalone',{get:()=>true});Object.defineProperty(screen,'height',{get:()=>844});Object.defineProperty(screen,'width',{get:()=>390})")
        pg = await ctx.new_page(); errs=[]; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.route('**/version.json*', lambda r: r.abort())
        await pg.goto('http://localhost:8765/join/index.html'); await pg.wait_for_timeout(600)
        want = 844 if standalone else 700
        def chk(where, m):
            okk = m['app']==want and (m['nav'] is None or m['nav']==want)
            if not okk: fails.append((where,m))
            return okk
        chk('sign-in', await pg.evaluate(MEASURE))
        for role,tabs in TABS.items():
            await pg.evaluate("document.querySelector('.av')&&document.querySelector('.av').click();document.querySelector('[data-act=signout]')&&document.querySelector('[data-act=signout]').click()")
            await pg.evaluate("document.getElementById('sheet').classList.remove('on')")
            await pg.click(f'[data-u="{role}"]'); await pg.wait_for_timeout(250)
            await pg.evaluate("document.getElementById('sheet').classList.remove('on')")
            for t in tabs:
                await pg.click(f'nav [data-t="{t}"]'); await pg.wait_for_timeout(120)
                chk(f'{role}/{t}', await pg.evaluate(MEASURE))
        if standalone:
            # simulate the keyboard bug: viewport shrinks by 59 after typing, app must stay full height
            await pg.set_viewport_size({'width':390,'height':731}); await pg.wait_for_timeout(300)
            await pg.evaluate("document.dispatchEvent(new FocusEvent('focusout',{bubbles:true}))"); await pg.wait_for_timeout(400)
            chk('after keyboard', await pg.evaluate(MEASURE))
        await pg.screenshot(path=f"/tmp/screen_{'standalone' if standalone else 'browser'}.png")
        await b.close()
    return fails, errs
async def main():
    allok=True
    for sa in (False, True):
        f,e = await run(sa)
        label='Home Screen mode' if sa else 'Browser mode'
        print(f"{label}: {'PASS' if not f and not e else 'FAIL'}", f[:3], e[:2]); allok &= not f and not e
    print('RESULT:', 'PASS' if allok else 'FAIL')
try: asyncio.run(main())
finally: srv.terminate()
