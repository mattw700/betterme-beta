import asyncio, subprocess, time
from playwright.async_api import async_playwright
srv=subprocess.Popen(['python3','-m','http.server','8783'],cwd='/home/claude/betterme-beta',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
res=[]
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)))
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
        pg=await (await b.new_context(viewport={'width':390,'height':844})).new_page(); errs=[]
        pg.on('pageerror',lambda e:errs.append(str(e)+' | '+str(getattr(e,'stack',''))[:300]))
        await pg.route('**/version.json*',lambda r:r.abort())
        src=open('/home/claude/betterme-beta/join/index.html').read().replace('<script>\n{\n','<script>\n').replace('\n}\n</script>','\n</script>')
        await pg.route('**/index.html',lambda r:r.fulfill(status=200,content_type='text/html',body=src))
        await pg.goto('http://localhost:8783/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(400)
        await pg.evaluate("S.guideSeen={coach:true,admin:true}; S.me='u1'; S.plans.u1={id:'founder',start:today(),end:addDays(today(),20)}; S.plans.u2={id:'pack12',start:today(),end:addDays(today(),20),credits:5}; S.waivers=S.waivers||{}; ui.tab='shop'; render()")
        await pg.evaluate("S.challenges.push(Object.assign(JSON.parse(JSON.stringify(S.challenges[0])),{id:'cf',title:'Fee Chal',start:today(),end:addDays(today(),20),fee:2000,entries:{},paid:{}})); render()")
        t=await pg.inner_text('#main'); check('shop founder card lists the benefit','25% off every challenge entry' in t, t[:300])
        r=await pg.evaluate("[chFeeFor(S.challenges.at(-1),'u1'), chFeeFor(S.challenges.at(-1),'u2'), founderFeeText(S.challenges.at(-1))]"); check('founder $15, others $20', r==[1500,2000,'$15'], r)
        await pg.evaluate("S.plans.u1.end=addDays(today(),-1)"); check('expired founder pays full', await pg.evaluate("chFeeFor(S.challenges.at(-1),'u1')")==2000)
        await pg.evaluate("S.plans.u1.end=addDays(today(),20); chPaySheet('cf')"); await pg.wait_for_timeout(250)
        t=await pg.inner_text('#sheetIn'); check('pay sheet shows discount and $15', 'Founder 25% off' in t and '$15' in t and '$20' in t, t[:200])
        await pg.click('#sheetIn [data-m="Card"]'); await pg.wait_for_timeout(300)
        check('records discounted payment', await pg.evaluate("S.challenges.at(-1).paid.u1.cents")==1500)
        await pg.evaluate("S.me='u2'; closeSheet(); render(); chSheet('cf')"); await pg.wait_for_timeout(250)
        t=await pg.inner_text('#sheetIn'); check('non-founder sees full fee and the founder price', 'Join for $20' in t and 'Founder members pay $15' in t, t[:400])
        await pg.evaluate("S.rules=S.rules||{}; S.rules.founderOff=0; render()"); check('discount off hides shop line', '% off every challenge' not in await pg.evaluate("(ui.tab='shop',render(),document.getElementById('main').innerText)") and await pg.evaluate("chFeeFor(S.challenges.at(-1),'u1')")==2000)
        await pg.evaluate("S.rules=S.rules||{}; S.rules.founderOff=50; S.me='coach'; ui.tab='site'; render(); rulesSheet()"); await pg.wait_for_timeout(250)
        check('settings form has the field', await pg.input_value('#ru-off')=='50')
        await pg.fill('#ru-off','30'); await pg.click('#rules button[type=submit]'); await pg.wait_for_timeout(300)
        check('coach can change it', await pg.evaluate("R('founderOff')")==30)
        check('no errors', not errs, errs); await b.close()
    print('RESULT','PASS' if all(res) else 'FAIL',f'{sum(res)}/{len(res)}')
asyncio.run(main()); srv.terminate()
