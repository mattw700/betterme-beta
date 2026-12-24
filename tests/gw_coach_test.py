import asyncio, subprocess, time, os
from playwright.async_api import async_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
srv=subprocess.Popen(['python3','-m','http.server','8787'],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
res=[]; SHOTS=os.environ.get('SHOTS')
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)))
SRC=open(ROOT+'/join/index.html').read().replace('<script>\n{\n','<script>\n').replace('\n}\n</script>','\n</script>')
async def shot(pg,name):
    if SHOTS:
        await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}'); await pg.screenshot(path=f'{SHOTS}/{name}.png')
async def run(b,w,h):
    tag=f'{w}x{h}: '
    ctx=await b.new_context(viewport={'width':w,'height':h},is_mobile=w<700,has_touch=w<700); pg=await ctx.new_page(); errs=[]
    pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.route('**/version.json*',lambda r:r.abort())
    await pg.route('**/index.html*',lambda r:r.fulfill(status=200,content_type='text/html',body=SRC))
    await pg.goto('http://localhost:8787/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(400)
    await pg.evaluate("""S.guideSeen={coach:true,admin:true}; S.me='coach';
      window.A=S.classes.filter(c=>c.date===today()&&!isPast(c)).sort(byWhen)[0] || S.classes.filter(c=>!isPast(c)).sort(byWhen)[0];
      A.booked=A.booked.filter(b=>b.u!=='u1'); A.booked.push({u:'u1',via:'member',guest:'Jamie Fox'});
      S.gw=[{id:'g1',cls:A.id,host:'u1',name:'Jamie Fox',email:'jamie@example.com',token:'a'.repeat(32),created:'x'}];
      A.date=today(); A.time='23:30'; ui.tab='today'; render()""")
    await pg.wait_for_timeout(300)
    # today card needs leads in local mode (leadRows from S.gw); starts_at = class date
    t=await pg.inner_text('#main'); check(tag+"Today lists unsigned guest", "hasn't signed the waiver" in t and 'Jamie Fox' in t, t[:400])
    check(tag+'no sideways scroll today', await pg.evaluate("document.documentElement.scrollWidth<=innerWidth+1"))
    await shot(pg,f'{tag.strip(": ")}_today')
    await pg.evaluate("classSheet(A.id)"); await pg.wait_for_timeout(250)
    t=await pg.inner_text('#sheetIn'); check(tag+'roster banner + Waiver not signed + buttons', "hasn't signed the waiver yet" in t and 'Waiver not signed' in t and 'Sign now' in t and 'Email the link' in t, t)
    await shot(pg,f'{tag.strip(": ")}_roster')
    check(tag+'sheet no sideways scroll', await pg.evaluate("(e=>e.scrollWidth<=e.clientWidth+1)(document.getElementById('sheetIn'))"))
    # email link
    await pg.click('#sheetIn [data-act=gwremind]'); await pg.wait_for_timeout(250)
    check(tag+'email-the-link sheet', 'Send Jamie Fox the waiver' in await pg.inner_text('#sheetIn'))
    # sign now
    await pg.evaluate("classSheet(A.id)"); await pg.wait_for_timeout(200)
    await pg.click('#sheetIn [data-act=gwnow]'); await pg.wait_for_timeout(300)
    t=await pg.inner_text('#main'); check(tag+'kiosk form + back button', 'Sign your waiver' in t and 'Back to the app' in t and 'Hi Jamie' in t, t[:200])
    await shot(pg,f'{tag.strip(": ")}_kiosk')
    await pg.click('#main [data-act=gwback]'); await pg.wait_for_timeout(250)
    check(tag+'back restores app + nav', not await pg.evaluate("nav.hidden") and 'Today' in await pg.inner_text('#main') and await pg.evaluate("!GW_TOK"))
    await pg.evaluate("classSheet(A.id)"); await pg.click('#sheetIn [data-act=gwnow]'); await pg.wait_for_timeout(300)
    await pg.check('#gw-w'); await pg.fill('#gw-name','Jamie Fox'); await pg.fill('#gw-phone','512-555-0100'); await pg.click('#gwform button[type=submit]'); await pg.wait_for_timeout(300)
    t=await pg.inner_text('#main'); check(tag+'signed on the spot', "You're all set, Jamie" in t and 'Back to the app' in t, t)
    await shot(pg,f'{tag.strip(": ")}_kioskdone')
    await pg.click('#main [data-act=gwback]'); await pg.wait_for_timeout(250)
    t=await pg.inner_text('#main'); check(tag+"Today card gone after signing", "haven't signed" not in t)
    await pg.evaluate("classSheet(A.id)"); await pg.wait_for_timeout(200)
    t=await pg.inner_text('#sheetIn'); check(tag+'roster now Waiver signed, no buttons', 'Waiver signed' in t and 'Sign now' not in t, t)
    # member and admin never see the buttons
    for who in ('u1','admin'):
        await pg.evaluate("(w)=>{S.gw[0].at=null; closeSheet(); S.me=w; render(); }",who)
        check(tag+who+' has no Sign now', await pg.locator('[data-act=gwnow]').count()==0)
    check(tag+'no errors', not errs, errs); await ctx.close()
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch()
        for w,h in [(320,640),(360,740),(375,812),(390,844),(430,932),(768,1024),(1024,768),(1280,800),(1440,900),(1920,1080),(844,390),(568,320)]: await run(b,w,h)
        await b.close()
    print('RESULT','PASS' if all(res) else 'FAIL',f'{sum(res)}/{len(res)}')
asyncio.run(main()); srv.terminate()
