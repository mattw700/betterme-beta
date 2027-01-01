# The live copy of the guide is scrambled: only a signed-in coach or webmaster gets it through the ? button. SHOTS=dir saves pictures.
# Builds its own locked copy with a made-up key from the guide sources (GUIDE, default /mnt/project-files/kwan-guide).
# Serve the repo first: python3 -m http.server 8773
import asyncio, json, os, shutil, subprocess, sys, tempfile, time
from playwright.async_api import async_playwright
SH = os.environ.get('SHOTS', '/tmp/guidelock'); os.makedirs(SH, exist_ok=True)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUIDE = os.environ.get('GUIDE', '/mnt/project-files/kwan-guide/')
if not os.path.isdir(GUIDE): sys.exit('no guide sources at ' + GUIDE)
T = tempfile.mkdtemp(); shutil.copytree(GUIDE, T + '/src', ignore=shutil.ignore_patterns('__pycache__', 'preview'))
KEY = 'test-key-not-the-real-one'; open(T + '/key', 'w').write(KEY); os.makedirs(T + '/app')
subprocess.run([sys.executable, 'build.py'], cwd=T + '/src', check=True, stdout=subprocess.DEVNULL)
subprocess.run([sys.executable, 'tools/to_app.py', T + '/app', T + '/key'], cwd=T + '/src', check=True, stdout=subprocess.DEVNULL)
LOCKED = T + '/app/guide/'
SIZES = [(320, 568), (375, 667), (390, 844), (430, 932), (844, 390), (820, 1180), (1024, 768), (1440, 900)]
CORS = {'access-control-allow-origin': '*', 'access-control-allow-headers': '*', 'access-control-allow-methods': '*'}


async def main():
    res = []
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        src = open(ROOT + '/join/index.html', encoding='utf-8').read().replace('<script>\n{\n', '<script>\n', 1)
        k = src.rindex('\n}\n</script>'); src = src[:k] + '\n</script>' + src[k + len('\n}\n</script>'):]
        for w, h in SIZES:
            ctx = await b.new_context(viewport={'width': w, 'height': h}, is_mobile=w < 900, has_touch=w < 900); pg = await ctx.new_page(); errs = []; asked = []
            pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('request', lambda r: asked.append(r.url))
            server = {'key': KEY}

            def ck(name, ok, why=''):
                res.append(bool(ok))
                if not ok: print('FAIL', w, h, name, why)

            async def supa(r):
                if r.request.method == 'OPTIONS': return await r.fulfill(status=200, headers=CORS)
                if '/rest/v1/guide_key' in r.request.url:
                    ok = r.request.headers.get('authorization') == 'Bearer staff-token' and server['key']
                    return await r.fulfill(status=200, content_type='application/json', body=json.dumps([{'k': server['key']}] if ok else []), headers=CORS)
                await r.fulfill(status=200, content_type='application/json', body='[]', headers=CORS)

            async def guide(r):
                f = LOCKED + r.request.url.split('/guide/', 1)[1].split('?')[0].split('#')[0]
                if not os.path.exists(f): return await r.fulfill(status=404, body='no')
                await r.fulfill(path=f, content_type='text/html' if f.endswith('.html') else 'application/octet-stream')
            await pg.route('**/version.json*', lambda r: r.abort()); await pg.route('**/*.supabase.co/**', supa); await pg.route('**/*ytimg.com/**', lambda r: r.abort())
            await pg.route('**/join/index.html*', lambda r: r.fulfill(body=src, content_type='text/html'))
            await pg.route('http://localhost:8773/guide/**', guide)
            await pg.goto('http://localhost:8773/join/index.html'); await pg.wait_for_timeout(500)
            await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')

            async def sign_in(token):
                await pg.evaluate("t => { localStorage.setItem('betterme-auth-v1', JSON.stringify({at: t, rt: 'r', exp: Date.now() + 36e5, uid: t})); S.me = 'coach'; ui.tab = 'today'; render(); }", token)

            async def open_guide():
                await pg.click('#hdr .helpq'); await pg.wait_for_function("document.querySelector('#guide.ready')", timeout=8000)
                return await (await pg.query_selector('#guide iframe')).content_frame()
            shown = "() => [...document.querySelectorAll('.view.on img, header.hero img')].filter(i => { const r = i.getBoundingClientRect(); return r.width && r.height && r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth && getComputedStyle(i.closest('header') || document.body).display !== 'none' })"
            async def pictures(fr, where):
                try: await fr.wait_for_function("() => { const l = (" + shown + ")(); return l.length && l.every(i => i.complete && i.naturalWidth > 0 && i.src.startsWith('blob:')) }", timeout=8000); ck(where + ' pictures show', True)
                except Exception: ck(where + ' pictures show', False, await fr.evaluate("() => (" + shown + ")().map(i => [i.getAttribute('src'), i.dataset.p, i.naturalWidth]).slice(0, 4)"))

            # the coach, signed in for real
            await sign_in('staff-token'); t0 = time.time(); fr = await open_guide()
            await fr.wait_for_selector('.view.on#home', timeout=8000)
            ck('front page words', "Coach Kwan's app guide" in await fr.inner_text('body'))
            await pictures(fr, 'front page'); first = time.time() - t0
            ck('one close button', await fr.locator('.appx').count() == 1)
            await pg.screenshot(path=f'{SH}/home_{w}x{h}.png')
            await fr.click('.view.on a.feat[href="#updates"]'); await fr.wait_for_selector('.view.on#updates'); await pictures(fr, 'News')
            await fr.click('.view.on a[href="#push"] >> nth=0'); await fr.wait_for_selector('.view.on#push'); await pictures(fr, 'first step')
            for n in range(3):
                await fr.click('.view.on .fwd'); await pg.wait_for_timeout(450); await pictures(fr, f'step {n + 2}')
            await pg.screenshot(path=f'{SH}/step_{w}x{h}.png')
            await fr.fill('#q', 'refund'); await fr.wait_for_selector('.view.on#results li'); await pictures(fr, 'search results')
            await fr.fill('#q', ''); await pg.wait_for_timeout(200)
            await fr.click('.appx'); await pg.wait_for_timeout(150)
            ck('closes', await pg.evaluate("!document.getElementById('guide') && !document.getElementById('app').inert"))
            fr = await open_guide(); await fr.wait_for_selector('.view.on#home', timeout=8000); await pictures(fr, 'second opening')
            await fr.evaluate("document.activeElement.blur()"); await fr.press('body', 'Escape'); await pg.wait_for_timeout(150); ck('Escape closes', await pg.evaluate("!document.getElementById('guide')"))
            ck('only scrambled files asked for', not [u for u in asked if '/guide/p/' in u and not u.endswith('.bin')], [u for u in asked if u.endswith('.webp') and '/guide/' in u][:3])

            # someone who is signed in but is not staff: the database gives no key
            await sign_in('member-token'); fr = await open_guide(); await fr.wait_for_selector('#wait .appx', timeout=8000)
            text = await fr.inner_text('body')
            ck('no key, no guide', 'opens only for Coach Kwan and the webmaster' in text and "app guide" not in text and await fr.locator('img').count() == 0, text[:150])
            await pg.screenshot(path=f'{SH}/locked_{w}x{h}.png')
            await fr.click('#wait .appx'); await pg.wait_for_timeout(150); ck('locked page closes', await pg.evaluate("!document.getElementById('guide')"))
            # a wrong key opens nothing either
            server['key'] = 'some-other-key'; await sign_in('staff-token'); await pg.evaluate("sb.keep({at: 'staff-token', rt: 'r', exp: Date.now() + 36e5, uid: 'another'})"); fr = await open_guide(); await fr.wait_for_selector('#wait .appx', timeout=8000)
            ck('wrong key opens nothing', await fr.locator('img').count() == 0); await pg.evaluate('closeGuide()'); server['key'] = KEY
            # ...and trying again with the right one works (nothing broken is kept)
            await pg.evaluate("sb.keep({at: 'staff-token', rt: 'r', exp: Date.now() + 36e5, uid: 'third'})"); fr = await open_guide(); await fr.wait_for_selector('.view.on#home', timeout=8000); ck('works after a failure', True); await pg.evaluate('closeGuide()')
            # the page opened on its own shows nothing
            alone = await ctx.new_page(); await alone.route('http://localhost:8773/guide/**', guide)
            await alone.goto('http://localhost:8773/guide/index.html'); await alone.wait_for_timeout(400)
            text = await alone.inner_text('body'); ck('opened on its own', 'from inside the BetterMe app' in text and 'app guide' not in text, text[:150]); await alone.close()
            ck('no errors', not errs, errs[:3]); await ctx.close()
            print(f'{w}x{h}: front page ready in {first:.1f}s')
        await b.close()
    shutil.rmtree(T)
    print(f'{sum(res)} of {len(res)} checks passed'); raise SystemExit(0 if all(res) else 1)
asyncio.run(main())
