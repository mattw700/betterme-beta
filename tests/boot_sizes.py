# Home Screen app logo screen: the logo fits at every size. A browser never shows it (boot_test.py).
import asyncio
from playwright.async_api import async_playwright
bad = 0
async def main():
    global bad
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, h in [(320,568),(360,740),(375,667),(390,844),(430,932),(440,956),(844,390),(667,375),(820,1180),(1280,800)]:
            ctx = await b.new_context(viewport={'width': w, 'height': h}); pg = await ctx.new_page(); await pg.add_init_script("Object.defineProperty(navigator,'standalone',{get:()=>true})")
            await pg.route('**/*.supabase.co/**', lambda r: r.fulfill(status=200, content_type='application/json', body='[]')); await pg.route('**/version.json*', lambda r: r.abort())
            await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("document.querySelector('[data-act=as][data-u=u1]').click()"); await pg.goto('http://localhost:8773/join/', wait_until='commit'); await pg.wait_for_selector('#boot img')
            r = await pg.evaluate("(()=>{const r=document.querySelector('#boot img').getBoundingClientRect();return [Math.round(r.x),Math.round(r.y),Math.round(r.width),Math.round(r.height)]})()")
            fits = r[0] >= 0 and r[1] >= 0 and r[0] + r[2] <= w and r[1] + r[3] <= h; bad += not fits
            print('PASS' if fits else 'FAIL', f'{w}x{h}: logo {r[2]}x{r[3]} at ({r[0]},{r[1]}) | width {round(r[2]/w*100)}%')
            await ctx.close()
        await b.close()
    print('RESULT', 'FAIL' if bad else 'PASS'); raise SystemExit(1 if bad else 0)
asyncio.run(main())
