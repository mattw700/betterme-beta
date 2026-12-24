# Coach discount on a member's monthly membership (demo mode). Run from repo root.
import asyncio, subprocess, time, re
from playwright.async_api import async_playwright
ROOT='/home/claude/betterme-beta'
srv=subprocess.Popen(['python3','-m','http.server','8784'],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
res=[]
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)[:400]))
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--no-sandbox'])
        ctx=await b.new_context(viewport={'width':390,'height':844}); pg=await ctx.new_page(); errs=[]; net=[]
        pg.on('pageerror',lambda e:errs.append(str(e)))
        pg.on('request',lambda r:net.append(r.url) if 'supabase' in r.url else None)
        await pg.route('**/version.json*',lambda r:r.abort())
        src=open(ROOT+'/join/index.html').read().replace('<script>\n{\n','<script>\n').replace('\n}\n</script>','\n</script>')
        await pg.route('**/index.html',lambda r:r.fulfill(status=200,content_type='text/html',body=src))
        await pg.goto('http://localhost:8784/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(400)
        await pg.evaluate("S.guideSeen={coach:true,admin:true,u1:true}; S.prices=S.prices||{}; S.prices.founder=99; S.plans.u1={id:'founder',start:addDays(today(),-10),end:addDays(today(),20)}; delete S.plans.u2; S.signs=S.signs||{}; S.me='coach'; ui.tab='members'; render()")
        # helpers
        r=await pg.evaluate("[addMonths('2026-01-31',1), addMonths('2026-12-05',3), addMonths('2027-02-28',12), discPrice({kind:'pct',val:25},99), discPrice({kind:'amt',val:20},99), discPrice({kind:'amt',val:120},99), discPrice({kind:'pct',val:15},99.99)]")
        check('date and price math', r==['2026-02-28','2027-03-05','2028-02-28',74.25,79,0,84.99], r)
        await pg.evaluate("memberSheet('u1')"); await pg.wait_for_timeout(250)
        t=await pg.inner_text('#sheetIn'); check('coach sees discount section', 'Membership discount' in t, t[:500])
        await pg.click('#sheetIn [data-act="discsheet"]'); await pg.wait_for_timeout(250)
        await pg.fill('#dc-val','25'); await pg.select_option('#dc-len','3'); await pg.wait_for_timeout(100)
        prev=await pg.inner_text('#dc-prev'); first=await pg.evaluate("nextPay('u1')"); exp=await pg.evaluate("fmtDate(addDays(addMonths(nextPay('u1'),3),-1))")
        check('preview shows new price and end', '$74.25/month' in prev and exp in prev and 'next 3 monthly payments' in prev, prev)
        check('date field hidden unless chosen', not await pg.is_visible('#dc-until'))
        await pg.select_option('#dc-len','date'); await pg.wait_for_timeout(100); check('date field shows for Until a date', await pg.is_visible('#dc-until'))
        await pg.select_option('#dc-len','3')
        await pg.click('#discform button[type=submit]'); await pg.wait_for_timeout(300)
        d=await pg.evaluate("S.discounts.u1"); check('saved pct 3 months', d['kind']=='pct' and d['val']==25 and d['n']==3 and d['until']==await pg.evaluate("addDays(addMonths(nextPay('u1'),3),-1)"), d)
        t=await pg.inner_text('#sheetIn'); check('member sheet shows the discount', '25% off: $74.25/month' in t and 'Remove' in t, t[:600])
        await pg.evaluate("closeSheet(); render()"); t=await pg.inner_text('#main'); check('member list flags it', '25% off to ' in t, t[:400])
        check('member got an alert', await pg.evaluate("S.notices.some(n=>n.to==='u1' && /25% off your Founder Membership/.test(n.text))"))
        # client view
        await pg.evaluate("S.me='u1'; ui.tab='profile'; render()"); await pg.wait_for_timeout(200)
        t=await pg.inner_text('#main'); check('client plan card shows price', 'Your price: $74.25/month' in t, t[:600])
        await pg.evaluate("ui.tab='shop'; render()"); t=await pg.inner_text('#main'); check('client shop shows discounted founder price', '$74.25' in t and 'Coach discount: 25% off' in t, t[:500])
        await pg.evaluate("checkoutSheet('founder')"); await pg.wait_for_timeout(200)
        t=await pg.inner_text('#sheetIn'); check('checkout shows discounted price', '$74.25' in t and '$99' in t, t[:300])
        await pg.click('#sheetIn [data-m="Card"]'); await pg.wait_for_timeout(300)
        check('payment recorded at discounted price', await pg.evaluate("S.sales[0].amount")==74.25, await pg.evaluate("S.sales[0]"))
        # challenge founder discount unaffected (no stacking)
        check('challenge founder % still separate', await pg.evaluate("founderOff()")==25)
        # admin must not see it
        await pg.evaluate("S.me='admin'; ui.tab='members'; render()"); t=await pg.inner_text('#main'); check('admin list hides discount', '% off membership' not in t)
        await pg.evaluate("memberSheet('u1')"); await pg.wait_for_timeout(200); t=await pg.inner_text('#sheetIn'); check('admin sheet hides discount', 'discount' not in t.lower() and '74.25' not in t, t)
        await pg.evaluate("closeSheet(); ui.tab='shop'; render()"); t=await pg.inner_text('#main'); check('admin shop shows normal price', '$99' in t and '74.25' not in t)
        # dollars off, until a date
        await pg.evaluate("S.me='coach'; discSheet('u1')"); await pg.wait_for_timeout(200)
        check('change form prefilled', await pg.input_value('#dc-val')=='25')
        await pg.select_option('#dc-kind','amt'); await pg.fill('#dc-val','20'); await pg.select_option('#dc-len','date')
        bad=await pg.evaluate("addDays(nextPay('u1'),-1)"); await pg.fill('#dc-until',bad); await pg.wait_for_timeout(100)
        check('too-early date warned', 'or later' in await pg.inner_text('#dc-prev'))
        await pg.click('#discform button[type=submit]'); await pg.wait_for_timeout(200)
        check('too-early date refused', await pg.evaluate("S.discounts.u1.kind")=='pct')
        good=await pg.evaluate("addDays(nextPay('u1'),40)"); await pg.fill('#dc-until',good); await pg.click('#discform button[type=submit]'); await pg.wait_for_timeout(300)
        d=await pg.evaluate("S.discounts.u1"); check('saved $20 off to date', d['kind']=='amt' and d['val']==20 and d['until']==good and d['n']==0, d)
        check('price $79 until then, $99 after', await pg.evaluate(f"[founderPriceFor('u1', '{good}'), founderPriceFor('u1', addDays('{good}',1))]")==[79,99])
        # validation
        await pg.evaluate("discSheet('u1')"); await pg.wait_for_timeout(200); await pg.select_option('#dc-kind','pct'); await pg.fill('#dc-val','150'); await pg.click('#discform button[type=submit]'); await pg.wait_for_timeout(200)
        check('150% refused', await pg.evaluate("S.discounts.u1.kind")=='amt')
        await pg.fill('#dc-val','10'); await pg.select_option('#dc-len','none'); await pg.click('#discform button[type=submit]'); await pg.wait_for_timeout(300)
        check('no end date saved', await pg.evaluate("S.discounts.u1.until")==await pg.evaluate("NEVER"))
        # expiry
        await pg.evaluate("S.discounts.u1.until=addDays(today(),-1)"); check('expired discount ignored', await pg.evaluate("[discOf('u1'), founderPriceFor('u1')]")==[None,99])
        await pg.evaluate("S.discounts.u1.until=NEVER; memberSheet('u1')"); await pg.wait_for_timeout(200)
        await pg.click('#sheetIn [data-act="rmdisc"]'); await pg.wait_for_timeout(300)
        check('remove works', await pg.evaluate("!S.discounts.u1") and 'Add' in await pg.inner_text('#sheetIn'))
        # client cannot open or save
        await pg.evaluate("S.me='u1'"); await pg.evaluate("document.body.insertAdjacentHTML('beforeend','<button id=x data-act=discsheet data-u=u1>x</button>')"); await pg.click('#x'); await pg.wait_for_timeout(200)
        check('client blocked from discount sheet', not await pg.evaluate("!!document.getElementById('discform')"))
        # non-member: discount applies when they join
        await pg.evaluate("S.me='coach'; delete S.plans.u2; discSheet('u2')"); await pg.wait_for_timeout(200)
        check('non-member note', 'applies when they join' in await pg.inner_text('#sheetIn'))
        await pg.fill('#dc-val','50'); await pg.select_option('#dc-len','1'); await pg.click('#discform button[type=submit]'); await pg.wait_for_timeout(300)
        await pg.evaluate("S.me='u2'; checkoutSheet('founder')"); await pg.wait_for_timeout(200)
        check('non-member pays $49.50 joining', '$49.50' in await pg.inner_text('#sheetIn'))
        # live mode without the table: hidden, no calls to member_discounts
        await pg.evaluate("S.me='coach'; DISC_LIVE=false; me().live=true; memberSheet('u1')"); await pg.wait_for_timeout(200)
        check('live mode hides it when the switch is off', 'Membership discount' not in await pg.inner_text('#sheetIn'))
        await pg.evaluate("me().live=false; DISC_LIVE=true")
        check('no server calls', not any('member_discounts' in u for u in net), net)
        check('no page errors', not errs, errs)
        await b.close()
asyncio.run(main()); srv.terminate()
print(f'{sum(res)}/{len(res)} passed')
