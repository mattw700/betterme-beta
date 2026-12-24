import asyncio, subprocess, time, os
from playwright.async_api import async_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
srv=subprocess.Popen(['python3','-m','http.server','8792'],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
res=[]; SHOTS=os.environ.get('SHOTS')
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)))
SRC=open(ROOT+'/join/index.html').read().replace('<script>\n{\n','<script>\n').replace('\n}\n</script>','\n</script>')
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch()
        for w,h in [(320,640),(360,740),(375,812),(390,844),(430,932),(768,1024),(1024,768),(1440,900),(1920,1080),(812,375)]:
            tag=f'{w}x{h} '
            ctx=await b.new_context(viewport={'width':w,'height':h}); pg=await ctx.new_page(); errs=[]
            pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.route('**/version.json*',lambda r:r.abort())
            await pg.route('**/index.html*',lambda r:r.fulfill(status=200,content_type='text/html',body=SRC))
            await pg.goto('http://localhost:8792/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(400)
            await pg.evaluate("""S.guideSeen={coach:true,admin:true}; S.me='coach'; const c=S.classes[0];
              S.gw=[{id:'g1',token:'a'.repeat(32),name:'Jamie Fox',email:'jamie@x.com',cls:c.id,host:'u1',at:Date.now(),phone:'5125550100',ok:false},
                    {id:'g2',token:'b'.repeat(32),name:'Joined Jo',email:'jo@x.com',cls:c.id,host:'u1',at:Date.now(),phone:'5125550101',status:'joined'},
                    {id:'g3',token:'c'.repeat(32),name:'Gone Gus',email:'gus@x.com',cls:c.id,host:'u1',at:Date.now(),phone:'5125550102',optout:1}];
              DB.save(); ui.tab='today'; render(); leadsSheet()""")
            await pg.wait_for_timeout(300)
            check(tag+'one send button (only Jamie)', await pg.locator('[data-act=leadmail]').count()==1)
            check(tag+'unsubscribed shown', 'Unsubscribed from emails' in await pg.inner_text('#sheetIn'))
            check(tag+'button >=36px', (await pg.locator('[data-act=leadmail]').bounding_box())['height']>=36)
            if SHOTS: await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important}'); await pg.screenshot(path=f'{SHOTS}/lead_{w}x{h}.png')
            await pg.click('[data-act=leadmail]'); await pg.wait_for_timeout(300)
            t=await pg.inner_text('#sheetIn')
            check(tag+'marked sent + offers again', 'Marketing email sent' in t and 'Send marketing email again' in t, t)
            check(tag+'no sideways scroll', await pg.evaluate("document.documentElement.scrollWidth<=innerWidth"))
            check(tag+'no js errors', not errs, errs)
            await ctx.close()
        await b.close()
asyncio.run(main()); srv.terminate(); print(sum(res),'/',len(res)); raise SystemExit(0 if all(res) else 1)
