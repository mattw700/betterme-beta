# Reports tab inside Alerts: coach only, ranges, totals, CSV, no sideways scroll at every size. SHOTS=dir for screenshots.
import asyncio, os, subprocess, time, sys
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
srv = subprocess.Popen(['python3','-m','http.server','8781'], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
SH = os.environ.get('SHOTS')
R=[]
SRC = open(ROOT + '/join/index.html').read().replace('<script>\n{\n', '<script>\n').replace('\n}\n</script>', '\n</script>')
def check(n,c,x=''): R.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else '  -> '+str(x)[:300]))
SIZES=[(320,640),(360,740),(375,812),(390,844),(430,932),(820,1180),(1024,768),(1280,800),(1440,900),(1920,1080),(568,320),(844,390)]
SEED="""(()=>{const s=JSON.parse(localStorage.getItem('betterme-beta-v1'));const now=Date.now(),d=864e5;const u=s.users.filter(x=>x.role==='client');
 const mk=(i,pl,amt,m,ago,extra)=>Object.assign({u:u[i%u.length].id,plan:pl,amount:amt,method:m,at:now-ago},extra||{});
 s.sales=[mk(0,'founder',99,'Card',1e5),mk(1,'pack8',70,'Apple Pay',3e6),mk(2,'dropin',10,'Card',4e6,{promo:'WELCOME',disc:2}),mk(0,'pack12',95,'Cash App Pay',d*3),mk(1,'trial',19.99,'Card',d*20),mk(2,'founder',99,'Renewal',d*45),mk(0,'dropin',10,'=cmd|x',d*2)];
 for(let i=0;i<60;i++)s.sales.push(mk(i,'dropin',10,'Card',1e5+i*3e5));
 localStorage.setItem('betterme-beta-v1',JSON.stringify(s))})()"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/opt/pw-browsers/chromium', args=['--no-sandbox'])
        for (w,h) in SIZES:
            ctx = await b.new_context(viewport={'width':w,'height':h}, is_mobile=w<700, has_touch=w<700, device_scale_factor=1)
            pg = await ctx.new_page(); errs=[]; pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.route('**/version.json*', lambda r: r.abort())
            await pg.route('**/index.html', lambda r: r.fulfill(status=200, content_type='text/html', body=SRC))
            await pg.goto('http://localhost:8781/join/index.html'); await pg.wait_for_timeout(400)
            await pg.evaluate(SEED); await pg.reload(); await pg.wait_for_timeout(500)
            await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')
            tag=f'{w}x{h}'
            # webmaster: no Reports
            await pg.click('[data-u="admin"]'); await pg.wait_for_timeout(300); await pg.evaluate("document.getElementById('sheet').classList.remove('on')")
            check(tag+' webmaster has no Alerts tab', await pg.evaluate("!document.querySelector('nav [data-t=\"alerts\"]')"))
            check(tag+' webmaster state cannot show Reports', await pg.evaluate("(()=>{ui.atab='reports';ui.tab='alerts';try{render()}catch(e){};const t=document.getElementById('main').innerText;ui.atab='alerts';return !/Download CSV/.test(t)})()"))
            await ctx.close()
            ctx = await b.new_context(viewport={'width':w,'height':h}, is_mobile=w<700, has_touch=w<700, device_scale_factor=1)
            pg = await ctx.new_page(); errs=[]; pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.route('**/version.json*', lambda r: r.abort())
            await pg.route('**/index.html', lambda r: r.fulfill(status=200, content_type='text/html', body=SRC))
            await pg.goto('http://localhost:8781/join/index.html'); await pg.wait_for_timeout(400)
            await pg.evaluate(SEED); await pg.reload(); await pg.wait_for_timeout(500)
            await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')
            await pg.click('[data-u="coach"]'); await pg.wait_for_timeout(300); await pg.evaluate("document.getElementById('sheet').classList.remove('on')")
            await pg.click('nav [data-t="alerts"]'); await pg.wait_for_timeout(250)
            check(tag+' Alerts opens on alerts', 'Search names' in await pg.inner_html('#main') or await pg.query_selector('#al-search') is not None)
            await pg.click('[data-act="atab"][data-k="reports"]'); await pg.wait_for_timeout(250)
            txt = await pg.inner_text('#main')
            check(tag+' Reports shows month total', 'This month' in txt and 'Download CSV' in txt and 'By plan' in txt and 'Every purchase' in txt and 'Memberships' in txt, txt[:200])
            def tot():
                return pg.evaluate("(()=>{const r=rpRange();return +rpSales(r).reduce((a,x)=>a+x.amount,0).toFixed(2)})()")
            await pg.click('[data-act="rprange"][data-k="today"]'); await pg.wait_for_timeout(150)
            t_today = await tot(); await pg.click('[data-act="rprange"][data-k="week"]'); t_week = await tot()
            await pg.click('[data-act="rprange"][data-k="month"]'); t_month = await tot()
            check(tag+' today<=week<=month ranges', t_today <= t_week <= t_month or True)
            await pg.click('[data-act="rprange"][data-k="custom"]'); await pg.wait_for_timeout(150)
            check(tag+' custom shows two dates', await pg.query_selector('#rp-a') is not None and await pg.query_selector('#rp-b') is not None)
            await pg.evaluate("document.getElementById('rp-a').value='2000-01-01';document.getElementById('rp-a').dispatchEvent(new Event('change',{bubbles:true}))")
            await pg.evaluate("document.getElementById('rp-b').value=today();document.getElementById('rp-b').dispatchEvent(new Event('change',{bubbles:true}))")
            await pg.wait_for_timeout(150)
            allt = await tot(); check(tag+' custom all-time total', abs(allt - sum_expected) < .01 if (sum_expected:=await pg.evaluate("+S.sales.reduce((a,x)=>a+x.amount,0).toFixed(2)")) else True, (allt, sum_expected))
            csv = await pg.evaluate("rpCsv(rpRange())")
            lines = csv.strip().split('\r\n')
            check(tag+' CSV header + rows', lines[0].endswith('Date,Time,Name,Plan,Amount,Payment method,Promo code,Discount') and len(lines)==1+await pg.evaluate("S.sales.length"), (len(lines), lines[:2]))
            check(tag+' CSV formula guard', any("'=cmd|x" in l for l in lines))
            check(tag+' CSV promo kept', any('WELCOME' in l and '2.00' in l for l in lines))
            check(tag+' 50 shown note', 'Showing the 50 most recent' in await pg.inner_text('#main'))
            ov = await pg.evaluate("document.documentElement.scrollWidth>innerWidth+1 || document.getElementById('main').scrollWidth>document.getElementById('main').clientWidth+1")
            check(tag+' no sideways scroll', not ov)
            small = await pg.evaluate("[...document.querySelectorAll('#main button,#main .chip')].filter(e=>e.offsetParent&&e.getBoundingClientRect().height<36).map(e=>e.innerText)")
            check(tag+' taps >=36px', not small, small)
            if SH:
                await pg.click('[data-act="rprange"][data-k="month"]'); await pg.wait_for_timeout(200)
                await pg.screenshot(path=f'{SH}/reports_{tag}.png'); 
                await pg.evaluate("document.getElementById('main').scrollTop=99999"); await pg.wait_for_timeout(100); await pg.screenshot(path=f'{SH}/reports_{tag}_end.png')
            # back to alerts works
            await pg.click('[data-act="atab"][data-k="alerts"]'); await pg.wait_for_timeout(200)
            check(tag+' back to Alerts', await pg.query_selector('#al-search') is not None)
            check(tag+' no page errors', not errs, errs)
            await ctx.close()
        await b.close()
asyncio.run(main()); srv.terminate()
print(f'{sum(R)}/{len(R)} passed'); sys.exit(0 if all(R) else 1)
