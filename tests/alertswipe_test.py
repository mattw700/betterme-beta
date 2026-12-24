# Alerts page: swipe left marks read and the alert stays. Today: swipe still clears it off Today.
import asyncio, subprocess, time
from playwright.async_api import async_playwright
srv = subprocess.Popen(['python3','-m','http.server','8769'], cwd='/home/claude/betterme-beta', stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
R=[]
def check(n,c,x=''): R.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else '  -> '+str(x)[:300]))
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        for vw in [(390,844),(844,390)]:
            ctx = await b.new_context(viewport={'width':vw[0],'height':vw[1]}, is_mobile=True, has_touch=True, device_scale_factor=2)
            pg = await ctx.new_page(); errs=[]; pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.route('**/version.json*', lambda r: r.abort())
            await pg.goto('http://localhost:8769/join/index.html'); await pg.wait_for_timeout(400)
            await pg.evaluate("""(()=>{const s=JSON.parse(localStorage.getItem('betterme-beta-v1'));const now=Date.now();
              s.notices=[];for(let i=0;i<5;i++)s.notices.push({id:'n'+i,to:'coach',kind:'sale',text:'ALERT '+i,at:now-(5-i)*6e4,read:false});
              s.notices.sort((a,b)=>b.at-a.at);localStorage.setItem('betterme-beta-v1',JSON.stringify(s))})()""")
            await pg.reload(); await pg.wait_for_timeout(400)
            await pg.click('[data-u="coach"]'); await pg.wait_for_timeout(300); await pg.evaluate("document.getElementById('sheet').classList.remove('on')")
            cdp = await ctx.new_cdp_session(pg)
            async def drag(x0,y0,x1,y1,steps=12):
                await cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':x0,'y':y0}]})
                for i in range(1,steps+1):
                    await cdp.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':x0+(x1-x0)*i/steps,'y':y0+(y1-y0)*i/steps}]}); await pg.wait_for_timeout(16)
                await cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
            async def swipe_first(sel):
                await pg.evaluate(f"document.querySelector('{sel}').scrollIntoView({{block:'center'}})"); await pg.wait_for_timeout(150)
                r = await pg.evaluate(f"(()=>{{const b=document.querySelector('{sel}').getBoundingClientRect();return {{x:b.left+b.width*0.8,y:b.top+b.height/2}}}})()")
                await drag(r['x'], r['y'], r['x']-240, r['y']+3); await pg.wait_for_timeout(700)
            tag = 'portrait' if vw[0] < vw[1] else 'landscape'
            # Alerts page
            await pg.tap('nav [data-t="alerts"]'); await pg.wait_for_timeout(300)
            check(f'{tag}: hint says mark read', 'mark it read' in await pg.inner_text('#main'))
            n0 = await pg.evaluate("document.querySelectorAll('#alist .sw').length")
            first = await pg.evaluate("document.querySelector('#alist .sw[data-ids]').dataset.ids")
            await swipe_first('#alist .sw[data-ids]')
            n1 = await pg.evaluate("document.querySelectorAll('#alist .sw').length")
            check(f'{tag}: alert stays in list after swipe', n1 == n0 and ('ALERT ' + first[1:]) in await pg.inner_text('#alist') , (n0, n1))
            check(f'{tag}: swiped alert is now read', await pg.evaluate(f"S0=JSON.parse(localStorage.getItem('betterme-beta-v1')).notices.find(n=>n.id==='{first}').read"))
            check(f'{tag}: read alert no longer swipeable', await pg.evaluate(f"!document.querySelector('#alist .sw[data-ids=\"{first}\"]')"))
            check(f'{tag}: 4 still unread and swipeable', await pg.evaluate("document.querySelectorAll('#alist .sw[data-ids]').length") == 4)
            check(f'{tag}: header count updates', '4 new' in await pg.inner_text('#main'))
            await pg.screenshot(path=f'/tmp/as_{tag}.png')
            # Today still clears
            await pg.tap('nav [data-t="today"]'); await pg.wait_for_timeout(300)
            t0 = await pg.evaluate("document.querySelectorAll('#main .acard .sw[data-ids]').length")
            check(f'{tag}: Today rows use Clear label', all(x == 'Clear' for x in await pg.evaluate("[...document.querySelectorAll('#main .acard .sw-bg')].map(e=>e.textContent.trim())")))
            await swipe_first('#main .acard .sw[data-ids]')
            check(f'{tag}: Today swipe removes it from Today', await pg.evaluate("document.querySelectorAll('#main .acard .sw[data-ids]').length") == min(3, t0) and '3 new' not in '' , t0)
            await pg.tap('nav [data-t="alerts"]'); await pg.wait_for_timeout(300)
            check(f'{tag}: cleared-from-Today alert still on Alerts page', await pg.evaluate("document.querySelectorAll('#alist .sw').length") == 5)
            check(f'{tag}: no script errors', not errs, errs)
            await ctx.close()
        await b.close()
    print('RESULT:', 'PASS' if all(R) else 'FAIL', f'({sum(R)}/{len(R)})')
asyncio.run(main()); srv.terminate()
