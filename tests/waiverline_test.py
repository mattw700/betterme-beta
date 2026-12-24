import asyncio, os
from playwright.async_api import async_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SHOTS=os.environ.get('SHOTS')
SRC=open(ROOT+'/join/index.html').read().replace('<script>\n{\n','<script>\n').replace('\n}\n</script>','\n</script>')
res=[]
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)[:300]))
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch()
        for w,h in [(320,640),(360,740),(375,812),(390,844),(430,932),(768,1024),(1024,768),(1280,800),(1440,900),(1920,1080),(844,390)]:
            tag=f'{w}x{h}: '; ctx=await b.new_context(viewport={'width':w,'height':h},is_mobile=w<700,has_touch=w<700); pg=await ctx.new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html*',lambda r:r.fulfill(status=200,content_type='text/html',body=SRC))
            await pg.goto('http://localhost:8787/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(400)
            await pg.evaluate("S.guideSeen={coach:true}; const u=S.users.filter(x=>x.role==='client'); delete S.signs[u[1].id]; S.me='coach'; ui.tab='members'; render()"); await pg.wait_for_timeout(300)
            t=await pg.inner_text('#main')
            check(tag+'list shows Waiver signed ✓ for signed members', 'Waiver signed ✓' in t, t[:200]); check(tag+'list shows Waiver not signed for unsigned', 'Waiver not signed' in t)
            check(tag+'no sideways scroll', await pg.evaluate("document.documentElement.scrollWidth<=innerWidth+1"))
            if SHOTS:
                await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}'); await pg.screenshot(path=f'{SHOTS}/{tag}list.png')
            await pg.evaluate("memberSheet(S.users.filter(x=>x.role==='client')[0].id)"); await pg.wait_for_timeout(250)
            st=await pg.inner_text('#sheetIn') + await pg.inner_text('#main'); check(tag+'member sheet shows Waiver signed ✓ under Plan', 'Waiver signed ✓' in st, st)
            if SHOTS: await pg.screenshot(path=f'{SHOTS}/{tag}sheet.png')
            check(tag+'no errors', not errs, errs); await ctx.close()
        await b.close()
    print('RESULT','PASS' if all(res) else 'FAIL',f'{sum(res)}/{len(res)}')
asyncio.run(main())
