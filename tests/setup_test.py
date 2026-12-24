import asyncio, subprocess, time
from playwright.async_api import async_playwright
srv=subprocess.Popen(['python3','-m','http.server','8772'],cwd='/home/user/betterme-beta',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
res=[]
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)))
UA_IOS='Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148'
async def page(b,w,h,ua=None,standalone=False):
    ctx=await b.new_context(viewport={'width':w,'height':h},is_mobile=True,has_touch=True,device_scale_factor=2,**({'user_agent':ua} if ua else {}))
    await ctx.add_init_script("\nwindow.__sub=null; window.__perm='granted';\nconst sub={endpoint:'https://push.example/abc',toJSON(){return {endpoint:this.endpoint,keys:{p256dh:'PKEY',auth:'AKEY'}}}};\nconst reg={pushManager:{getSubscription:async()=>window.__sub,subscribe:async(o)=>{window.__sub=sub;window.__subOpts=o;return sub}}};\nObject.defineProperty(navigator,'serviceWorker',{value:{register:async()=>reg,ready:Promise.resolve(reg),getRegistration:async()=>reg},configurable:true});\nwindow.PushManager=function(){}; window.Notification=function(){}; Notification.permission='default'; Notification.requestPermission=async()=>window.__perm;\n")  # headless Chromium has no real push, so fake it (PUSH_LIVE is on)
    await ctx.add_init_script("Object.defineProperty(navigator,'standalone',{get:()=>%s,configurable:true})"%str(standalone).lower())
    pg=await ctx.new_page(); pg.errs=[]; pg.on('pageerror',lambda e:pg.errs.append(str(e)))
    await pg.route('**/version.json*',lambda r:r.abort())
    src=open('/home/user/betterme-beta/join/index.html').read().replace('<script>\n{\n','<script>\n').replace('\n}\n</script>','\n</script>').replace('const SIGNUPS_OPEN = false','const SIGNUPS_OPEN = true')
    await pg.route('**/index.html*',lambda r:r.fulfill(status=200,content_type='text/html',body=src))
    import json as _j
    async def _sb(r):
        u=r.request.url
        if '/auth/v1/verify' in u: return await r.fulfill(status=200,content_type='application/json',body=_j.dumps({'access_token':'a','refresh_token':'r','expires_in':3600,'user':{'id':'22222222-2222-2222-2222-222222222222','email':'pat@test.com'}}))
        if '/rest/v1/profiles' in u and r.request.method=='GET': return await r.fulfill(status=200,content_type='application/json',body='[{"name":"Pat Adult","email":"pat@test.com","phone":"","role":"client"}]')
        return await r.fulfill(status=200,content_type='application/json',body='{}')
    await pg.route('**/*.supabase.co/**',_sb)
    await pg.goto('http://localhost:8772/join/index.html?signups=1'); await pg.wait_for_timeout(400)
    await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(400)
    return pg
async def signup(pg):
    await pg.evaluate("S.me='u1'; S.setup={}; S.pushOk={}; setupSheet()"); await pg.wait_for_timeout(300)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
        for tag,w,h in [('portrait: ',390,844),('landscape: ',844,390)]:
            pg=await page(b,w,h,UA_IOS)
            await signup(pg)
            t=await pg.inner_text('#sheetIn')
            check(tag+'setup pop up opens after signing','Set up your app' in t and 'Add to your Home Screen' in t and 'Turn on notifications' in t, t[:120])
            check(tag+'two separate step cards', await pg.locator('#sheetIn .card').count()==2)
            check(tag+'Continue never blocked', await pg.locator('[data-act=setupgo]').is_enabled())
            check(tag+'Safari tab: no dead notifications button, clear hint', await pg.locator('[data-act=setuppush]').count()==0 and 'Open BetterMe from your Home Screen' in (await pg.inner_text('#sheetIn')).replace('Open <b>BetterMe</b>','Open BetterMe') or 'from your Home Screen icon' in await pg.inner_text('#sheetIn'))
            await pg.screenshot(path=f'/tmp/setup1_{w}.png')
            await pg.mouse.click(5,5); await pg.keyboard.press('Escape'); await pg.wait_for_timeout(200)
            check(tag+'cannot dismiss by backdrop or Escape', await pg.evaluate("sheet.classList.contains('on') && ui.sheetKind==='setup'"))
            await pg.tap('[data-act=setupgo]'); await pg.wait_for_timeout(300)
            check(tag+'closes and app is usable', await pg.evaluate("!sheet.classList.contains('on') && setupDone(S.me)"))
            await pg.evaluate("render()"); await pg.wait_for_timeout(150)
            check(tag+'does not come back', not await pg.evaluate("sheet.classList.contains('on')"))
            check(tag+'no errors', not pg.errs, pg.errs); await pg.context.close()
        # already on Home Screen: step 1 pre-done
        pg=await page(b,390,844,UA_IOS,True); await signup(pg)
        t=await pg.inner_text('#sheetIn')
        check('Home Screen app: step 1 already done','Done. BetterMe is on your Home Screen' in t and await pg.locator('[data-act=setuphome]').count()==0, t[:200])
        check('Home Screen app: notifications button present, Continue enabled', await pg.locator('[data-act=setuppush]').count()==1 and await pg.locator('[data-act=setupgo]').is_enabled())
        await pg.tap('[data-act=setuppush]'); await pg.wait_for_timeout(200)
        check('Home Screen app: turning on works', 'Done. You' in await pg.inner_text('#sheetIn'))
        await pg.context.close()
        # android/desktop wording
        pg=await page(b,390,844,'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36'); await signup(pg)
        check('Android: browser-menu steps', 'Install app' in await pg.inner_text('#sheetIn'))
        await pg.context.close()
        # returning client who finished does not see it; coach/webmaster never see it
        pg=await page(b,390,844,UA_IOS)
        await pg.evaluate("S.guideSeen={coach:true,admin:true}; S.me='coach'; render();"); await pg.wait_for_timeout(200)
        check('coach never sees setup', not await pg.evaluate("sheet.classList.contains('on')"))
        await pg.evaluate("S.me='admin'; render();"); await pg.wait_for_timeout(200)
        check('webmaster never sees setup', not await pg.evaluate("sheet.classList.contains('on')"))
        check('no errors', not pg.errs, pg.errs)
        await b.close()
    print('RESULT','PASS' if all(res) else 'FAIL',f'{sum(res)}/{len(res)}')
asyncio.run(main()); srv.terminate()
