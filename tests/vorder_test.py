import asyncio, subprocess, time
from playwright.async_api import async_playwright
srv = subprocess.Popen(['python3','-m','http.server','8771'], cwd='/home/claude/betterme-beta', stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
R=[]
def check(n,c,x=''): R.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else '  -> '+str(x)[:200]))
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        for w,h,tag in [(390,844,'portrait'),(844,390,'landscape')]:
            ctx = await b.new_context(viewport={'width':w,'height':h}, is_mobile=True, has_touch=True, device_scale_factor=2)
            pg = await ctx.new_page(); errs=[]; pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.route('**/version.json*', lambda r: r.abort())
            await pg.goto('http://localhost:8771/join/index.html'); await pg.wait_for_timeout(500)
            titles = lambda sel: pg.evaluate(f"[...document.querySelectorAll('{sel}')].map(e=>e.textContent)")
            await pg.click('[data-u="admin"]'); await pg.wait_for_timeout(300)
            await pg.tap('nav [data-t=kvideos]'); await pg.wait_for_timeout(200)
            t0 = await titles('#main .cls .sp > div:first-child')
            check(f'{tag}: first up and last down disabled', await pg.evaluate("(()=>{const b=[...document.querySelectorAll('.mvb')];return b[0].disabled && b[b.length-1].disabled && !b[1].disabled})()"))
            await pg.tap('.cls >> nth=0 >> [data-dir="1"]'); await pg.wait_for_timeout(200)
            t1 = await titles('#main .cls .sp > div:first-child')
            check(f'{tag}: down swaps first and second', t1[:2] == [t0[1], t0[0]] and t1[2:] == t0[2:], (t0[:3], t1[:3]))
            # move last to top by repeated up taps
            n = len(t0); last = t1[-1]
            for i in range(n - 1):
                await pg.tap(f'[data-vrow] >> nth={n-1-i} >> [data-dir="-1"]'); await pg.wait_for_timeout(120)
            t2 = await titles('#main .cls .sp > div:first-child')
            check(f'{tag}: repeated up moves last video to the top', t2[0] == last and sorted(t2) == sorted(t0), t2[:3])
            check(f'{tag}: numbers shown 1..n', await titles('.mvn') == [str(i) for i in range(1, n+1)])
            check(f'{tag}: focus stays on the moved row', await pg.evaluate("document.activeElement.closest('[data-vrow]') === document.querySelector('[data-vrow]')"))
            # client sees same order
            await pg.evaluate("document.querySelector('.av').click()"); await pg.wait_for_timeout(150)
            await pg.evaluate("document.querySelector('[data-act=signout]').click()"); await pg.wait_for_timeout(150)
            await pg.click('[data-u="u1"]'); await pg.wait_for_timeout(300)
            await pg.tap('nav [data-t=videos]'); await pg.wait_for_timeout(200)
            check(f'{tag}: client list follows the new order', await titles('.vrow .sp > div:first-child') == t2)
            check(f'{tag}: client cannot move videos', await pg.locator('.mvb').count() == 0)
            if tag == 'portrait':
                await pg.evaluate("document.querySelector('.av').click()"); await pg.wait_for_timeout(150)
                await pg.evaluate("document.querySelector('[data-act=signout]').click()"); await pg.wait_for_timeout(150)
                await pg.click('[data-u="coach"]'); await pg.wait_for_timeout(300); await pg.evaluate("document.getElementById('sheet').classList.remove('on')")
                await pg.tap('nav [data-t=kvideos]'); await pg.wait_for_timeout(200)
                await pg.screenshot(path='/tmp/vorder.png')
            else: await pg.screenshot(path='/tmp/vorder_l.png')
            check(f'{tag}: no script errors', not errs, errs); await ctx.close()
        await b.close()
    print('RESULT:', 'PASS' if all(R) else 'FAIL', f'({sum(R)}/{len(R)})')
asyncio.run(main()); srv.terminate()
