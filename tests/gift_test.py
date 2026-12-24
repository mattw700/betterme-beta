import asyncio, subprocess, time
from playwright.async_api import async_playwright
srv=subprocess.Popen(['python3','-m','http.server','8803'],cwd='/home/claude/betterme-beta',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
res=[]
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)))
async def run(b,w,h,tag):
    pg=await (await b.new_context(viewport={'width':w,'height':h},is_mobile=True,has_touch=True)).new_page(); errs=[]
    pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.route('**/version.json*',lambda r:r.abort())
    src=open('/home/claude/betterme-beta/join/index.html').read().replace('<script>\n{\n','<script>\n').replace('\n}\n</script>','\n</script>')
    await pg.route('**/index.html',lambda r:r.fulfill(status=200,content_type='text/html',body=src))
    await pg.goto('http://localhost:8803/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(400)
    await pg.evaluate("S.guideSeen={coach:true,admin:true}; S.me='coach'; S.plans.u1={id:'founder',start:today(),end:addDays(today(),20)}; ui.tab='members'; render(); memberSheet('u1')"); await pg.wait_for_timeout(300)
    t=await pg.inner_text('#sheetIn')
    check(tag+'one list, no long button stack', await pg.locator('#sheetIn select#gv-plan').count()==1 and await pg.locator('#sheetIn [data-act=comp]').count()==0 and 'Add 1 class to package' not in t, t[-300:])
    check(tag+'list holds every option', await pg.evaluate("[...document.querySelectorAll('#gv-plan option')].map(o=>o.value)")==['founder','trial','dropin','pack8','pack12'])
    assert await pg.input_value('#gv-plan')=='dropin'; await pg.select_option('#gv-plan','dropin'); await pg.click('#sheetIn [data-act=give]'); await pg.wait_for_timeout(300)
    r=await pg.evaluate("[S.plans.u1.id, S.plans.u1.credits, S.plans.u1.extra&&S.plans.u1.extra.n]")
    check(tag+'founder stays founder after gifting a drop-in', r[0]=='founder' and r[1] is None and r[2]==1, r)
    t=await pg.inner_text('#sheetIn'); check(tag+'member sheet still says Founder and shows the bonus', 'Founder Membership' in t and '+1 bonus class' in t, t[:200])
    await pg.evaluate("closeSheet(); S.me='u1'; ui.tab='profile'; render()"); await pg.wait_for_timeout(200)
    check(tag+'member sees Founder plus bonus note', 'Founder Membership' in await pg.inner_text('#main') and 'Bonus classes: 1' in await pg.inner_text('#main'))
    # weekend class uses the bonus, weekday uses membership
    await pg.evaluate("""window.WE=S.classes.find(c=>[0,6].includes(dow(c.date))&&!isPast(c)); window.WD=S.classes.find(c=>dow(c.date)>=1&&dow(c.date)<=5&&!isPast(c)&&!c.booked.some(b=>b.u==='u1')&&count(c)<c.cap);
      if(!WE){S.classes.push(window.WE={id:'we1',key:null,loc:'main',note:'',date:addDays(today(),(6-dow(today())+7)%7||7),time:'09:00',name:'Sat',cap:10,booked:[],extra:0});} WE.booked=WE.booked.filter(b=>b.u!=='u1'); WE.cap=10; WE.date<=S.plans.u1.extra.end||(S.plans.u1.extra.end=NEVER);""")
    check(tag+'weekday still covered by membership', await pg.evaluate("cover('u1',WD).via")=='member')
    r=await pg.evaluate("cover('u1',WE)"); check(tag+'weekend uses the bonus class', r['ok'] and r['via']=='credit', r)
    await pg.evaluate("S.plans.u1.end=NEVER; book(WE)"); await pg.wait_for_timeout(200)
    check(tag+'booking spends the bonus', await pg.evaluate("S.plans.u1.extra.n")==0 and await pg.evaluate("S.plans.u1.id")=='founder')
    await pg.evaluate("cancel(WE)"); await pg.wait_for_timeout(150)
    check(tag+'cancelling gives it back', await pg.evaluate("S.plans.u1.extra.n")==1)
    check(tag+'with no bonus, weekend is refused', await pg.evaluate("(S.plans.u1.extra.n=0, cover('u1',WE).ok)")==False)
    # gifting a drop-in to a non-founder still works as before
    await pg.evaluate("S.me='coach'; S.plans.u3={id:'pack8',start:today(),end:addDays(today(),10),credits:2}; grant('u3','dropin','Coach',0)")
    check(tag+'package member: drop-in adds a class and keeps the plan name', await pg.evaluate("[S.plans.u3.id,S.plans.u3.credits]")==['pack8',3])
    await pg.evaluate("S.me='coach'; ui.tab='members'; render(); memberSheet('u3')"); await pg.wait_for_timeout(250)
    check(tag+'member sheet still names the 8 Class Package', '8 Class Package' in (await pg.inner_text('#sheetIn')).split('Waiver')[0] and 'Drop-in' not in (await pg.inner_text('#sheetIn')).split('Waiver')[0], (await pg.inner_text('#sheetIn'))[:400])
    await pg.evaluate("closeSheet()")
    # expired founder gets a normal credit plan
    await pg.evaluate("S.plans.u4={id:'founder',start:addDays(today(),-40),end:addDays(today(),-10)}; grant('u4','dropin','Coach',0)")
    check(tag+'expired founder gets the drop-in as a plan', await pg.evaluate("[S.plans.u4.id,S.plans.u4.credits]")==['dropin',1])
    # gift record
    await pg.evaluate("S.me='coach'; S.sales=[]; S.gifts=[]; S.plans.s0={id:'founder',start:today(),end:addDays(today(),20)}; grant('s0','dropin','Coach',0); grant('u3','pack8','Coach',0); grant('u2','pack12','Card',95)")
    r=await pg.evaluate("[S.gifts.length, S.sales.length, S.gifts[0].plan, S.gifts[0].u, S.gifts[1].plan]"); check(tag+'gifts logged apart from sales', r==[2,1,'pack8','u3','dropin'], r)
    await pg.evaluate("ui.tab='sales'; ui.kview='money'; render()"); await pg.wait_for_timeout(250)
    t=await pg.inner_text('#main'); g=t.split('Gifts given')[1] if 'Gifts given' in t else ''
    check(tag+'Sales tab lists the gifts', 'Gifts given' in t and '8 Class Package' in g and 'Drop-in Class' in g and 'given by Coach Kwan' in g and '2 in all' in t, t[-600:])
    check(tag+'gifts not counted as purchases', '1 purchase ' in t, t[:300])
    await pg.evaluate("memberSheet('s0')"); await pg.wait_for_timeout(250)
    check(tag+'member sheet shows that member gift history', 'Gifts given' in await pg.inner_text('#sheetIn') and 'Drop-in Class' in (await pg.inner_text('#sheetIn')).split('Gifts given')[1], (await pg.inner_text('#sheetIn'))[:500])
    await pg.evaluate("closeSheet(); S.gifts=undefined; S.sales.push({u:'u1',plan:'dropin',amount:0,method:'Coach',at:Date.now()}); localStorage.setItem('betterme-beta-v1', JSON.stringify(S));"); await pg.reload(); await pg.wait_for_timeout(400)
    check(tag+'older $0 gifts move into the gift record', await pg.evaluate("S.gifts.length")==1 and await pg.evaluate("S.sales.filter(x=>x.method==='Coach').length")==0)
    check(tag+'a gifted trial still counts as used', await pg.evaluate("(S.gifts.push({id:'z',u:'u2',plan:'trial',by:'Coach Kwan',at:Date.now()}), hadTrial('u2'))"))
    # gift note
    await pg.evaluate("S.me='coach'; ui.tab='members'; render(); memberSheet('s1')"); await pg.wait_for_timeout(250)
    await pg.fill('#gv-note','  Make-up for the <b>cancelled</b> Tuesday class  '); await pg.click('#sheetIn [data-act=give]'); await pg.wait_for_timeout(300)
    check(tag+'note saved with the gift', await pg.evaluate("S.gifts[0].note")=='Make-up for the <b>cancelled</b> Tuesday class' and await pg.evaluate("S.gifts[0].u")=='s1', await pg.evaluate("S.gifts[0]"))
    t=await pg.inner_text('#sheetIn'); check(tag+'member sheet shows the note as text', 'Make-up for the <b>cancelled</b> Tuesday class' in t and await pg.locator('#sheetIn b').count()==0, t[:300])
    check(tag+'note box clears after giving', await pg.input_value('#gv-note')=='')
    await pg.evaluate("closeSheet(); ui.tab='sales'; ui.kview='money'; render()"); await pg.wait_for_timeout(250)
    check(tag+'Sales gift log shows the note', 'Note: Make-up for the' in await pg.inner_text('#main'))
    await pg.evaluate("memberSheet('s2')"); await pg.wait_for_timeout(200); await pg.click('#sheetIn [data-act=give]'); await pg.wait_for_timeout(250)
    check(tag+'gift without a note is fine', await pg.evaluate("S.gifts[0].u")=='s2' and await pg.evaluate("S.gifts[0].note")=='')
    await pg.evaluate("closeSheet(); ui.tab='sales'; ui.kview='money'; render()"); await pg.wait_for_timeout(200)
    check(tag+'no empty Note line', 'Note: \n' not in await pg.inner_text('#main'))
    check(tag+'no errors', not errs, errs); await pg.close()
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
        for w,h,t in [(390,844,'portrait: '),(844,390,'landscape: ')]: await run(b,w,h,t)
        await b.close()
    print('RESULT','PASS' if all(res) else 'FAIL',f'{sum(res)}/{len(res)}')
asyncio.run(main()); srv.terminate()
