import asyncio, subprocess, time, os
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SH = os.environ.get('SHOTS')
srv = subprocess.Popen(['python3', '-m', 'http.server', '8793'], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
res = []
def check(n, c, e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n + ('' if c else ' -> ' + str(e)[:200]))
SRC = open(ROOT + '/join/index.html').read().replace('<script>\n{\n', '<script>\n').replace('\n}\n</script>', '\n</script>')
async def run(b, w, h):
    t = f'{w}x{h}: '
    pg = await (await b.new_context(viewport={'width': w, 'height': h}, is_mobile=w < 700, has_touch=w < 700)).new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.route('**/version.json*', lambda r: r.abort())
    await pg.route('**/index.html', lambda r: r.fulfill(status=200, content_type='text/html', body=SRC))
    await pg.route('**/*.supabase.co/**', lambda r: r.fulfill(status=200, content_type='application/json', body='[]'))
    await pg.goto('http://localhost:8793/join/index.html'); await pg.evaluate('localStorage.clear()'); await pg.reload(); await pg.wait_for_timeout(500)
    await pg.evaluate("document.getElementById('boot')&&document.getElementById('boot').remove()")
    for name, age in [('new', 5), ('old', 50)]:
        await pg.evaluate(f"""S.guideSeen={{coach:true,admin:true,u1:true}}; S.me='coach'; var u=S.users.find(x=>x.id==='u1'); u.imported='vagaro'; u.importedAt=Date.now()-{age}*864e5; ui.tab='members'; ui.mem='u1'; render(); if(!isDesk()) memberSheet && 0""")
        if w < 1024: await pg.evaluate("openSheet(memberHTML('u1'))")
        await pg.wait_for_timeout(300)
        txt = (await pg.inner_text('body'))
        check(t + f'{age} days old: label ' + ('shown' if age < 45 else 'gone'), ('Imported from Vagaro' in txt) == (age < 45))
        if SH and age < 45: os.makedirs(SH, exist_ok=True); await pg.screenshot(path=f'{SH}/label_{w}x{h}.png')
        if w < 1024: await pg.evaluate('closeSheet()')
    check(t + 'no page errors', not errs, errs)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, h in [(320, 640), (375, 812), (430, 932), (768, 1024), (1024, 768), (1440, 900), (1920, 1080), (667, 375)]: await run(b, w, h)
        await b.close()
    srv.terminate(); print(sum(res), '/', len(res)); raise SystemExit(0 if all(res) else 1)
asyncio.run(main())
