import asyncio, subprocess, time
from playwright.async_api import async_playwright
srv=subprocess.Popen(['python3','-m','http.server','8785'],cwd='/home/user/betterme-beta',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
res=[]
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)))
async def run(b,w,h,tag):
    ctx=await b.new_context(viewport={'width':w,'height':h},is_mobile=True,has_touch=True); pg=await ctx.new_page(); errs=[]
    pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.route('**/version.json*',lambda r:r.abort())
    src=open('/home/user/betterme-beta/join/index.html').read().replace('<script>\n{\n','<script>\n').replace('\n}\n</script>','\n</script>')
    await pg.route('**/index.html',lambda r:r.fulfill(status=200,content_type='text/html',body=src))
    await pg.goto('http://localhost:8785/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(400)
    await pg.evaluate("""S.guideSeen={coach:true,admin:true}; S.me='u1'; S.plans.u1={id:'founder',start:today(),end:addDays(today(),25)}; S.plans.u2={id:'pack12',start:today(),end:addDays(today(),20),credits:5};
      const wd=S.classes.filter(c=>dow(c.date)>=1&&dow(c.date)<=5&&!isPast(c)).sort(byWhen); window.A=wd[0]; window.B=wd.find(c=>c.id!==A.id&&c.date.slice(0,7)===A.date.slice(0,7))||wd[1];
      for(const c of [A,B]){ c.cap=10; c.booked=c.booked.filter(b=>b.u!=='u1'); c.booked.push({u:'u1',via:'member'}); } ui.tab='classes'; ui.day=A.date; render();""")
    await pg.wait_for_timeout(300)
    n0=await pg.evaluate("count(A)")
    check(tag+'shop lists the guest pass', '1 free guest pass every month' in await pg.evaluate("(ui.tab='shop',render(),document.getElementById('main').innerText)"))
    await pg.evaluate("ui.tab='classes'; ui.day=A.date; render()")
    await pg.click(f'#main [data-act=mybook][data-id="{await pg.evaluate("A.id")}"]'); await pg.wait_for_timeout(250)
    t=await pg.inner_text('#sheetIn'); check(tag+'booked sheet offers a free guest', 'Bring a guest, free' in t and 'Cancel booking' in t, t[:200])
    await pg.fill('#gu-name','  Jamie   Fox '); await pg.fill('#gu-email','jamie@example.com'); await pg.click('#addguest button[type=submit]'); await pg.wait_for_timeout(300)
    t=await pg.inner_text('#sheetIn'); check(tag+'waiver link sheet appears after adding', 'Send Jamie Fox the waiver' in t and 'Copy link' in t, t[:200])
    await pg.evaluate("bookSheet(A.id)"); await pg.wait_for_timeout(200)
    t=await pg.inner_text('#sheetIn'); check(tag+'guest added and shown with waiver pending', 'Guest: Jamie Fox' in t and 'Waiver pending' in t, t[:300])
    check(tag+'guest takes a spot', await pg.evaluate("count(A)")==n0+1)
    await pg.click('#sheetIn [data-act=close]:last-child'); await pg.wait_for_timeout(200)
    check(tag+'class row shows +1', '+1' in await pg.inner_text('#main'))
    check(tag+'pass used for the month on the other class', await pg.evaluate("guestUsed('u1',B)"))
    await pg.evaluate("bookSheet(B.id)"); await pg.wait_for_timeout(200)
    check(tag+'second class says pass used', 'Guest pass used for' in await pg.inner_text('#sheetIn') and await pg.locator('#addguest').count()==0)
    await pg.evaluate("closeSheet()"); h=await pg.evaluate("roster(A)")
    check(tag+'coach roster shows the guest', 'Jamie Fox' in h and 'Guest of' in h, h[:200])
    await pg.evaluate("S.me='u1'; ui.tab='profile'; render()"); await pg.wait_for_timeout(200)
    check(tag+'profile shows pass used', 'Guest pass used for' in await pg.inner_text('#main'))
    # remove gives it back
    await pg.evaluate("bookSheet(A.id)"); await pg.click('#sheetIn [data-act=rmguest]'); await pg.wait_for_timeout(250)
    check(tag+'removing frees the pass', await pg.evaluate("!guestUsed('u1',A)") and await pg.evaluate("count(A)")==n0)
    # cancelling the class gives it back
    await pg.evaluate("S.classes.find(c=>c.id===A.id).booked.find(b=>b.u==='u1').guest='Pat'")
    check(tag+'used again', await pg.evaluate("guestUsed('u1',B)"))
    await pg.evaluate("S.classes=S.classes.filter(c=>c.id!==A.id)")
    check(tag+'coach cancelling the class returns the pass', await pg.evaluate("!guestUsed('u1',B)"))
    # non-founder: no guest option, plain cancel
    await pg.evaluate("S.me='u2'; const b=S.classes.find(c=>c.id===B.id); b.booked.push({u:'u2',via:'credit'}); ui.tab='classes'; ui.day=b.date; render()"); await pg.wait_for_timeout(250)
    check(tag+'non-founder Booked button just cancels', await pg.locator(f'#main [data-act=askcancel][data-id="{await pg.evaluate("B.id")}"]').count()==1 and await pg.locator('#main [data-act=mybook]').count()==0)
    # full class
    await pg.evaluate("S.me='u1'; S.classes.find(c=>c.id===B.id).cap=count(B); render(); bookSheet(B.id)"); await pg.wait_for_timeout(200)
    check(tag+'full class: no guest form', await pg.locator('#addguest').count()==0)
    check(tag+'no errors', not errs, errs); await ctx.close()
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--no-sandbox'])
        for w,h,t in [(390,844,'portrait: '),(844,390,'landscape: ')]: await run(b,w,h,t)
        await b.close()
    print('RESULT','PASS' if all(res) else 'FAIL',f'{sum(res)}/{len(res)}')
asyncio.run(main()); srv.terminate()
