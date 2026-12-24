import asyncio, subprocess, time, json, os
from playwright.async_api import async_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
srv=subprocess.Popen(['python3','-m','http.server','8786'],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
res=[]; SHOTS=os.environ.get('SHOTS')
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)))
SRC=open(ROOT+'/join/index.html').read().replace('<script>\n{\n','<script>\n').replace('\n}\n</script>','\n</script>')
async def newpage(b,w,h):
    ctx=await b.new_context(viewport={'width':w,'height':h},is_mobile=w<700,has_touch=w<700); pg=await ctx.new_page(); pg.errs=[]
    pg.on('pageerror',lambda e:pg.errs.append(str(e)))
    await pg.route('**/version.json*',lambda r:r.abort())
    await pg.route('**/index.html*',lambda r:r.fulfill(status=200,content_type='text/html',body=SRC))
    return ctx,pg
async def shot(pg,name):
    if SHOTS:
        await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}'); await pg.screenshot(path=f'{SHOTS}/{name}.png')
async def demo(b,w,h,tag):
    ctx,pg=await newpage(b,w,h)
    await pg.goto('http://localhost:8786/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(400)
    await pg.evaluate("""S.guideSeen={coach:true,admin:true}; S.me='u1'; S.plans.u1={id:'founder',start:today(),end:addDays(today(),25)};
      window.A=S.classes.filter(c=>dow(c.date)>=1&&dow(c.date)<=5&&!isPast(c)).sort(byWhen)[0]; A.cap=10; A.booked=A.booked.filter(b=>b.u!=='u1'); A.booked.push({u:'u1',via:'member'}); ui.tab='classes'; ui.day=A.date; render(); bookSheet(A.id)""")
    await pg.wait_for_timeout(200)
    await pg.fill('#gu-name','Jamie Fox'); await pg.fill('#gu-email','bad'); await pg.click('#addguest button[type=submit]'); await pg.wait_for_timeout(200)
    check(tag+'bad email blocked', await pg.evaluate("!(S.gw||[]).length"))
    await pg.fill('#gu-email','jamie@example.com'); await pg.click('#addguest button[type=submit]'); await pg.wait_for_timeout(300)
    await shot(pg,f'{tag}share')
    t=await pg.inner_text('#sheetIn'); check(tag+'share sheet: copy only, no email button', 'email it yourself' not in t.lower() and 'Copy link' in t and 'automatically' in t and 'jamie@example.com' in t, t)
    tok=await pg.evaluate("S.gw[0].token"); check(tag+'token is 32 hex', len(tok)==32)
    # guest opens link
    await pg.goto('http://localhost:8786/join/index.html#/waiver/'+tok); await pg.reload(); await pg.wait_for_timeout(500)
    t=await pg.inner_text('#main'); check(tag+'public page shows waiver form', 'Sign your waiver' in t and 'Liability Waiver' in t and 'Jamie' in t, t[:200])
    check(tag+'no nav on public page', await pg.evaluate("nav.hidden"))
    await shot(pg,f'{tag}sign')
    await pg.click('#gwform button[type=submit]'); check(tag+'must tick waiver', 'Tick the box' in await pg.inner_text('#toast') if await pg.locator('#toast').count() else True)
    await pg.check('#gw-w'); await pg.fill('#gw-name','Jamie Fox'); await pg.click('#gwform button[type=submit]'); await pg.wait_for_timeout(250)
    check(tag+'phone required', await pg.evaluate("!S.gw[0].at"))
    await pg.fill('#gw-phone','(512) 555-0100'); await pg.check('#gw-ok'); await pg.click('#gwform button[type=submit]'); await pg.wait_for_timeout(300)
    t=await pg.inner_text('#main'); check(tag+'done page', "You're all set, Jamie" in t, t)
    await shot(pg,f'{tag}done')
    check(tag+'record saved', await pg.evaluate("S.gw[0].at>0 && S.gw[0].phone==='5125550100' && S.gw[0].ok"))
    # host sees signed, coach sees lead
    await pg.goto('http://localhost:8786/join/index.html'); await pg.reload(); await pg.wait_for_timeout(400)
    await pg.evaluate("S.me='u1'; render(); bookSheet(A.id)" if False else "window.A=findCls(S.gw[0].cls); S.me='u1'; ui.tab='classes'; ui.day=A.date; render(); bookSheet(A.id)"); await pg.wait_for_timeout(200)
    check(tag+'host sees Waiver signed', 'Waiver signed' in await pg.inner_text('#sheetIn'))
    await pg.evaluate("closeSheet(); S.me='coach'; ui.tab='today'; render()"); await pg.wait_for_timeout(250)
    t=await pg.inner_text('#main'); check(tag+'coach Today has leads button', 'Guest leads · 1 new' in t, t[:300])
    await pg.evaluate("classSheet(S.gw[0].cls)"); await pg.wait_for_timeout(250)
    check(tag+'coach roster shows guest + Waiver signed', 'Waiver signed' in await pg.inner_text('#sheetIn'))
    await shot(pg,f'{tag}roster')
    await pg.evaluate("closeSheet()")
    await pg.click('[data-act=leads]'); await pg.wait_for_timeout(250)
    t=await pg.inner_text('#sheetIn'); check(tag+'lead shows contact + consent', 'Jamie Fox' in t and '5125550100' in t and 'jamie@example.com' in t, t)
    await shot(pg,f'{tag}leads')
    await pg.click('[data-act=leadst][data-s=contacted]'); await pg.wait_for_timeout(250)
    check(tag+'mark contacted clears new badge', 'Contacted' in await pg.inner_text('#sheetIn') and 'new' not in (await pg.inner_text('#main')).split('Guest leads')[1][:12] if 'Guest leads' in await pg.inner_text('#main') else True)
    # admin does not see leads
    await pg.evaluate("closeSheet(); S.me='admin'; ui.tab='schedule'; render()")
    check(tag+'webmaster has no leads button', await pg.locator('[data-act=leads]').count()==0)
    # no horizontal scroll on public page
    await pg.goto('http://localhost:8786/join/index.html#/waiver/'+tok); await pg.reload(); await pg.wait_for_timeout(400)
    check(tag+'no sideways scroll', await pg.evaluate("document.documentElement.scrollWidth<=innerWidth+1"))
    check(tag+'no errors', not pg.errs, pg.errs); await ctx.close()
async def live(b):
    ctx,pg=await newpage(b,390,844); calls=[]
    async def h(r):
        u=r.request.url; calls.append(u)
        if u.endswith('guest_waiver_get'):
            body=json.loads(r.request.post_data); 
            if body['p_token']=='deadbeefdeadbeefdeadbeef': return await r.fulfill(status=400,content_type='application/json',body=json.dumps({'message':"This waiver link isn't valid. Ask your host to resend it."}))
            return await r.fulfill(status=200,content_type='application/json',body=json.dumps({'guest_name':'Pat Lee','email':'p@x.com','host':'Sam','class_name':'Boot Camp','starts_at':'2026-12-09T09:00:00-06:00','signed':False,'version':'1.0'}))
        if u.endswith('guest_waiver_sign'): calls.append(r.request.post_data); return await r.fulfill(status=200,content_type='application/json',body='{"ok":true}')
        await r.fulfill(status=200,content_type='application/json',body='[]')
    await pg.route('**/*.supabase.co/**',h)
    await pg.goto('http://localhost:8786/join/index.html#/waiver/aaaabbbbccccddddeeeeffff00001111'); await pg.wait_for_timeout(600)
    t=await pg.inner_text('#main'); check('live: shows guest + class from server', 'Hi Pat' in t and 'Boot Camp' in t, t[:200])
    await pg.check('#gw-w'); await pg.fill('#gw-name','Pat Lee'); await pg.fill('#gw-phone','512-555-0111'); await pg.click('#gwform button[type=submit]'); await pg.wait_for_timeout(400)
    check('live: done page', "You're all set" in await pg.inner_text('#main'))
    sent=[json.loads(c) for c in calls if isinstance(c,str) and c.startswith('{') and 'p_phone' in c]
    check('live: sign RPC payload', sent and sent[0]['p_phone']=='5125550111' and sent[0]['p_contact_ok'] is False and sent[0]['p_token'].startswith('aaaabbbb'), sent)
    await pg.goto('http://localhost:8786/join/index.html#/waiver/deadbeefdeadbeefdeadbeef'); await pg.reload(); await pg.wait_for_timeout(600)
    check('live: bad link message', "isn't valid" in await pg.inner_text('#main'))
    check('live: no errors', not pg.errs, pg.errs); await ctx.close()
async def autoemail(b):
    ctx,pg=await newpage(b,390,844)
    await pg.goto('http://localhost:8786/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(400)
    CID='11111111-1111-1111-1111-111111111111'
    for ok in (True,False):
        await pg.evaluate("(ok)=>{ S.me='u1'; S.users.find(u=>u.id==='u1').live=true; window.CALLS=[]; sb.authed=(p,o)=>{CALLS.push([p,o.body]); return ok?Promise.resolve({ok:true}):Promise.reject(new Error('x'))}; gwShareSheet({token:'a'.repeat(32),email:'jamie@example.com',name:'Jamie Fox',cls:'"+CID+"'}) }",ok)
        await pg.wait_for_timeout(300)
        t=await pg.inner_text('#sheetIn'); calls=await pg.evaluate("CALLS")
        check(f'auto email ok={ok}: calls function with class id only', bool(calls) and calls[0][0]=='/functions/v1/send-guest-waiver' and json.loads(calls[0][1])=={'class_id':CID}, calls)
        check(f'auto email ok={ok}: sheet message', ('Already emailed to jamie@example.com automatically' in t) if ok else ("couldn't email it automatically" in t and 'Copy link' in t), t)
    check('auto email: no errors', not pg.errs, pg.errs); await ctx.close()
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch()
        for w,h in [(320,640),(360,740),(375,812),(390,844),(430,932),(768,1024),(1024,768),(1280,800),(1440,900),(1920,1080),(844,390)]: await demo(b,w,h,f'{w}x{h}: ')
        await live(b); await autoemail(b); await b.close()
    print('RESULT','PASS' if all(res) else 'FAIL',f'{sum(res)}/{len(res)}')
asyncio.run(main()); srv.terminate()
