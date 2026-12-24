# Campaigns (beta demo coach): menu, compose, preview, schedule, send, report; no sideways scroll at all sizes.
import os, sys, functools, threading, http.server, socketserver
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.environ.get('SHOTS', '')
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), functools.partial(H, directory=ROOT)); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = 'http://127.0.0.1:%d/join/index.html' % srv.server_address[1]
SIZES = [(320,640),(360,740),(375,812),(390,844),(430,932),(820,1180),(1024,768),(1280,800),(1440,900),(1920,1080),(568,320),(844,390)]
fails = []
def check(c, m):
    if not c: fails.append(m); print('FAIL', m)
with sync_playwright() as p:
    b = p.chromium.launch()
    for w, h in SIZES:
        ctx = b.new_context(viewport={'width': w, 'height': h}, has_touch=w < 1024, service_workers='block')
        pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.route('**/version.json*', lambda r: r.abort())
        pg.route(lambda u: not u.startswith('http://127.0.0.1'), lambda r: r.abort())
        pg.goto(URL); pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')
        tag = '%dx%d' % (w, h)
        def shot(n):
            pg.evaluate('toastHide()')
            over = pg.evaluate("(()=>{const e=document.querySelector('#sheet.on .in')||document.getElementById('main');return e.scrollWidth-e.clientWidth})()")
            check(over <= 1, f'{tag} {n} sideways scroll {over}')
            if SHOTS: pg.screenshot(path=f'{SHOTS}/{n}_{tag}.png')
        pg.click('[data-act=as][data-u=coach]'); shot('today')
        pg.click('main [data-act=msgmenu]'); shot('menu')
        pg.click('.msgrow[data-act=camps]'); shot('list')
        check(pg.locator('#sheet .annrow').count() == 2, tag + ' sample campaigns')
        pg.click('[data-act=campnew]'); pg.click('#camp-go'); check(pg.locator('#camp-subject').count() == 1, tag + ' empty send blocked')
        pg.fill('#camp-subject', 'Bring a friend week'); pg.fill('.cblk input[data-f=t]', 'Bring a friend'); pg.fill('.cblk textarea', 'All week, friends train free.\n\nSee you there <b>.')
        pg.click('[data-act=campadd][data-k=pic]'); pg.set_input_files('.camppic', os.path.join(ROOT, 'icon-512.png')); pg.wait_for_selector('.cblk img.chphoto')
        pg.click('[data-act=campadd][data-k=btn]'); pg.fill('input[data-f=t][data-i="3"]', 'Book a class'); pg.fill('input[data-f=url]', 'https://bettermefitness.app')
        pg.click('[data-act=campup][data-i="2"]'); check(pg.locator('.cblk .ct b').nth(1).inner_text() == 'Picture', tag + ' reorder')
        shot('editor')
        if pg.locator('.campprevbtn').is_visible():
            pg.click('.campprevbtn'); check('<b>' in pg.inner_text('#sheet .emp'), tag + ' text escaped'); shot('preview'); pg.click('[data-act=campback]')
        else: check(pg.locator('.campside .emp figure img').count() == 1, tag + ' live preview')
        pg.click('[data-act=campmode][data-m=later]'); pg.locator('#camp-go').scroll_into_view_if_needed(); shot('schedule')
        pg.click('#camp-go'); check('Bring a friend week' in pg.inner_text('#sheet'), tag + ' scheduled listed'); shot('scheduled')
        pg.locator('.annrow', has_text='Bring a friend week').locator('button').click(); pg.click('[data-act=campmode][data-m=now]'); pg.click('#camp-go'); shot('confirm')
        pg.click('[data-act=campsend]'); check('Sent ' in pg.locator('.annrow', has_text='Bring a friend week').inner_text(), tag + ' sent')
        pg.locator('.annrow', has_text='Bring a friend week').locator('button').click(); shot('report')
        pg.click('[data-act=campdup]'); check(pg.input_value('#camp-subject') == 'Bring a friend week', tag + ' duplicate')
        pg.click('[data-act=campdel]'); pg.click('[data-act=campdel2]'); check(pg.locator('.annrow').count() == 3, tag + ' delete')
        perm = ctx.new_page(); perm.route(lambda u: not u.startswith('http://127.0.0.1'), lambda r: r.fulfill(status=200, content_type='application/json', body='null', headers={'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*'})); perm.goto(URL.replace('join/index.html', 'news/')); perm.wait_for_selector('#news h1'); check('Nothing new' in perm.inner_text('#news'), tag + ' permanent link empty'); perm.close()
        pg.click('[data-act=campnew]'); pg.click('[data-act=camppub][data-m=web]'); check(pg.locator('#camp-aud').count() == 0 and pg.locator('[data-act=camptest]').count() == 0, tag + ' web only hides email fields')
        pg.fill('#camp-subject', 'Open house Saturday'); pg.fill('.cblk input[data-f=t]', 'Open house'); pg.fill('.cblk textarea', 'Come train with us for free.')
        pg.click('[data-act=camppub][data-m=both]'); check(pg.locator('#camp-aud').count() == 1, tag + ' both shows audience'); shot('webeditor')
        pg.click('[data-act=camppub][data-m=web]'); pg.click('#camp-go'); pg.click('[data-act=campsend]'); check('page views' in pg.inner_text('#sheet'), tag + ' web report'); shot('webreport')
        href = pg.get_attribute('.clink a', 'href')
        perm = ctx.new_page(); perm.route(lambda u: not u.startswith('http://127.0.0.1'), lambda r: r.abort()); perm.goto(URL.replace('join/index.html', 'news/')); check('Open house' in perm.inner_text('#news'), tag + ' permanent link newest'); perm.close()
        pg.click('[data-act=camps]'); check(pg.get_attribute('.clink a', 'href').endswith('/news/'), tag + ' permanent link box'); shot('permlist')
        pub = ctx.new_page(); pub.on('pageerror', lambda e: errs.append(str(e))); pub.route(lambda u: not u.startswith('http://127.0.0.1'), lambda r: r.abort())
        pub.goto(href); check('Open house' in pub.inner_text('#news'), tag + ' public page'); check(pub.get_attribute('#joinbox a.btn', 'href') == '../join/?app=join', tag + ' join link')
        check(pub.evaluate('document.documentElement.scrollWidth - innerWidth') <= 1, tag + ' public page sideways scroll')
        if SHOTS: pub.screenshot(path=f'{SHOTS}/publicpage_{tag}.png', full_page=True)
        pub.evaluate("(()=>{const k='betterme-beta-v1',s=JSON.parse(localStorage.getItem(k));s.me=null;localStorage.setItem(k,JSON.stringify(s))})()")
        pub.click('#joinbox a.btn'); pub.wait_for_selector('#signup'); pub.close()
        check(not errs, f'{tag} errors {errs}')
        ctx.close()
    b.close()
print('FAILED %d' % len(fails) if fails else 'ALL PASS'); sys.exit(1 if fails else 0)
