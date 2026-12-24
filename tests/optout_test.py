import asyncio, subprocess, time, os
from playwright.async_api import async_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
srv=subprocess.Popen(['python3','-m','http.server','8791'],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
res=[]; SHOTS=os.environ.get('SHOTS')
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)))
SRC=open(ROOT+'/join/index.html').read().replace('<script>\n{\n','<script>\n').replace('\n}\n</script>','\n</script>')
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch()
        for w,h in [(320,640),(360,740),(375,812),(390,844),(430,932),(768,1024),(1024,768),(1440,900),(1920,1080),(812,375),(568,320)]:
            ctx=await b.new_context(viewport={'width':w,'height':h}); pg=await ctx.new_page(); errs=[]
            pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.route('**/version.json*',lambda r:r.abort())
            await pg.route('**/index.html*',lambda r:r.fulfill(status=200,content_type='text/html',body=SRC))
            await pg.goto('http://localhost:8791/join/index.html'); await pg.evaluate("localStorage.clear()")
            await pg.reload(); await pg.wait_for_timeout(300)
            await pg.evaluate("S.gw=[{id:'g1',token:'a'.repeat(32),name:'Jamie Fox',email:'Jamie@x.com',cls:'x',host:'u1'},{id:'g2',token:'b'.repeat(32),name:'Jamie',email:'jamie@x.com',cls:'x',host:'u1'},{id:'g3',token:'c'.repeat(32),name:'Other',email:'o@x.com',cls:'x',host:'u1'}]; DB.save()")
            await pg.goto('http://localhost:8791/join/index.html#/optout/'+'a'*32); await pg.reload(); await pg.wait_for_timeout(500)
            t=await pg.inner_text('#main'); tag=f'{w}x{h} '
            check(tag+'unsubscribed page', "You're unsubscribed" in t, t)
            check(tag+'no nav', await pg.evaluate("nav.hidden"))
            check(tag+'no sideways scroll', await pg.evaluate("document.documentElement.scrollWidth<=innerWidth"))
            check(tag+'no js errors', not errs, errs)
            if w==375: 
                check('all rows for that email opted out', await pg.evaluate("JSON.parse(localStorage.getItem('betterme-beta-v1')).gw.filter(g=>g.email.toLowerCase()==='jamie@x.com').every(g=>g.optout) && !JSON.parse(localStorage.getItem('betterme-beta-v1')).gw[2].optout"))
            if SHOTS:
                await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important}'); await pg.screenshot(path=f'{SHOTS}/optout_{w}x{h}.png')
            await ctx.close()
        await b.close()
asyncio.run(main()); srv.terminate(); print(sum(res),'/',len(res)); raise SystemExit(0 if all(res) else 1)
