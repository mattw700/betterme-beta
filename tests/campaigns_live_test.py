# Campaigns for a signed-in Coach Kwan, with a mocked Supabase: save, test, schedule, edit, send, report, take down, public page, unsubscribe.
import functools, http.server, json, os, socketserver, sys, threading
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SHOTS = os.environ.get('SHOTS', '')
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), functools.partial(H, directory=ROOT)); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = 'http://127.0.0.1:%d/' % srv.server_address[1]
KID = '44444444-4444-4444-4444-444444444444'; IMG = 'https://bxgukawnchpgbauiofmc.supabase.co/storage/v1/object/public/announcements/'
SIZES = [(320,640),(360,740),(375,812),(390,844),(430,932),(820,1180),(1024,768),(1280,800),(1440,900),(1920,1080),(844,390)]
if os.environ.get('PART'): i, n = map(int, os.environ['PART'].split('/')); SIZES = SIZES[i::n]   # PART=0/3 runs a third of the sizes
ARGS = {'campaign_save': {'p_id','p_subject','p_aud','p_pub','p_blocks'}, 'campaign_go': {'p_id','p_subject','p_aud','p_pub','p_blocks','p_at'}, 'campaign_remove': {'p_id'}, 'campaign_page': {'p_slug'}, 'campaign_hit': {'p_slug','p_join'}, 'campaign_unsub': {'p_token'}, 'campaign_list': set(), 'campaign_counts': set()}
fails = []
def check(c, m):
    if not c: fails.append(m); print('FAIL', m)
def mock(role):
    st = {'rows': {}, 'calls': [], 'n': 0}
    def h(r):
        u, m = r.request.url, r.request.method; body = None if '/storage/' in r.request.url else r.request.post_data
        J = lambda b, s=200: r.fulfill(status=s, content_type='application/json', body=json.dumps(b), headers={'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*'})
        if m == 'OPTIONS': return J({})
        if '/storage/v1/object/announcements/' in u: st['calls'].append(('upload', None)); return J({})
        if '/storage/' in u: return r.fulfill(path=os.path.join(ROOT, 'icon-512.png'))
        if '/functions/v1/send-campaign' in u: b = json.loads(body); st['calls'].append(('fn', b)); return J({'ok': True, 'email': 'kwan@x.com'})
        if '/rpc/campaign_' in u:
            n = u.split('/rpc/')[1]; a = json.loads(body or '{}'); st['calls'].append((n, a)); check(set(a) <= ARGS[n], n + ' unknown argument ' + str(a.keys())); R = st['rows']
            if n == 'campaign_counts': return J({'all': 23, 'active': 20, 'none': 3, 'founder': 18})
            if n == 'campaign_list': return J(sorted(R.values(), key=lambda x: -x['o']))
            if n in ('campaign_save', 'campaign_go'):
                if a['p_id'] in R and R[a['p_id']]['status'] in ('sent', 'sending'): return J({'message': 'This campaign already went out.'}, 400)
                st['n'] += 1; go = n == 'campaign_go'; now = go and not a.get('p_at')
                R[a['p_id']] = {'o': st['n'], 'id': a['p_id'], 'slug': a['p_id'][:8], 'subject': a['p_subject'], 'aud': a['p_aud'], 'pub': a['p_pub'], 'blocks': a['p_blocks'], 'status': 'sent' if now else 'sched' if go else 'draft', 'send_at': a.get('p_at'), 'sent_at': '2026-12-24T09:00:00+00:00' if now else None, 'views': 12, 'joins': 2, 'total': 23 if now and a['p_pub'] != 'web' else 0, 'sent': 22 if now and a['p_pub'] != 'web' else 0, 'failed': 1 if now and a['p_pub'] != 'web' else 0}
                return J(a['p_id'][:8])
            if n == 'campaign_remove': R.pop(a['p_id'], None); return J(None)
            if n == 'campaign_page':
                l = [x for x in sorted(R.values(), key=lambda x: -x['o']) if x['pub'] != 'email' and x['status'] == 'sent' and a['p_slug'] in (None, x['slug'])]
                return J(l and {k: l[0][k] for k in ('slug', 'subject', 'blocks')} or None)
            if n == 'campaign_unsub': return J(a['p_token'] == 'good')
            return J(None)
        if '/rest/v1/profiles' in u: return J([{'id': KID, 'name': 'Kwan Sadler', 'email': 'kwan@x.com', 'phone': '', 'role': role, 'avatar': None}])
        if '/rest/v1/business_settings' in u: return J([{'rules': {'cap': 10, 'ahead': 60, 'biz': 'BetterMe Fitness'}, 'prices': {'founder': 9900}}])
        if '/rest/v1/signatures' in u: return J([{'doc': d, 'version': '1.0', 'signed_at': '2026-12-05T10:00:00+00:00', 'signed_name': 'x'} for d in ('waiver', 'terms', 'privacy')])
        return J([])
    return st, h
def login(b, role, w, h):
    ctx = b.new_context(viewport={'width': w, 'height': h}, has_touch=w < 1024, service_workers='block'); pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    st, fn = mock(role); src = open(ROOT + '/index.html', encoding='utf-8').read().replace('<script>\n{\n', '<script>\n', 1); k = src.rindex('\n}\n</script>'); src = src[:k] + '\n</script>' + src[k + len('\n}\n</script>'):]
    ctx.route(lambda u: not u.startswith('http://127.0.0.1'), lambda r: r.abort()); ctx.route('**/*.supabase.co/**', fn); ctx.route('**/version.json*', lambda r: r.abort()); ctx.route('**/index.html', lambda r: r.fulfill(body=src, content_type='text/html'))
    pg.goto(BASE + 'index.html'); pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')
    pg.evaluate("sb.keep({at:'a',rt:'r',exp:Date.now()+3e6,uid:'%s',email:'kwan@x.com'}); finishLogin('kwan@x.com')" % KID); pg.wait_for_timeout(700); pg.evaluate('closeSheet()')
    return ctx, pg, st, errs
with sync_playwright() as p:
    b = p.chromium.launch()
    for w, h in SIZES:
        tag = '%dx%d' % (w, h); ctx, pg, st, errs = login(b, 'coach', w, h)
        names = lambda: [c[0] for c in st['calls']]
        def shot(n, page=None):
            q = page or pg
            if not page: pg.evaluate('toastHide()')
            over = q.evaluate("(()=>{const e=document.querySelector('#sheet.on .in')||document.documentElement;return e.scrollWidth-e.clientWidth})()"); check(over <= 1, f'{tag} {n} sideways scroll {over}')
            if SHOTS: q.screenshot(path=f'{SHOTS}/live_{n}_{tag}.png', full_page=bool(page))
        pg.click('main [data-act=msgmenu]'); pg.click('.msgrow[data-act=camps]'); pg.wait_for_selector('[data-act=campnew]'); shot('empty')
        check('Beta preview' not in pg.inner_text('#sheet') and 'No campaigns yet' in pg.inner_text('#sheet'), tag + ' no sample data for the real coach')
        pg.click('[data-act=campnew]'); check('(23)' in pg.inner_text('#camp-aud'), tag + ' real member count')
        pg.fill('#camp-subject', 'Open house'); pg.fill('.cblk input[data-f=t]', 'Open house'); pg.fill('.cblk textarea', 'Bring a friend.'); pg.wait_for_timeout(1300)
        check(names().count('campaign_save') == 1, tag + ' draft autosaves once')
        pg.click('[data-act=campadd][data-k=pic]'); pg.set_input_files('.camppic', os.path.join(ROOT, 'icon-512.png')); pg.wait_for_selector('.cblk img.chphoto'); check(pg.get_attribute('.cblk img.chphoto', 'src').startswith(IMG), tag + ' picture uploaded')
        pg.click('[data-act=camptest]'); pg.wait_for_timeout(150); check(('fn', 'test') in [(n, a.get('action')) for n, a in st['calls'] if a], tag + ' test email'); check('kwan@x.com' in pg.inner_text('#toast'), tag + ' test toast')
        pg.click('[data-act=camppub][data-m=both]'); shot('editor'); pg.click('[data-act=campmode][data-m=later]'); pg.click('#camp-go'); pg.wait_for_selector('.annrow'); pg.wait_for_timeout(1300)
        check('Sends ' in pg.inner_text('.annrow') and list(st['rows'].values())[0]['status'] == 'sched', tag + ' stays scheduled (no late draft save)'); shot('scheduled')
        n0 = len([1 for n in names() if n == 'campaign_save']); pg.click('.annrow button'); pg.fill('#camp-subject', 'Open house Saturday'); pg.wait_for_timeout(1200); check(names().count('campaign_save') == n0, tag + ' editing a scheduled one does not unschedule it')
        pg.click('[data-act=campmode][data-m=now]'); pg.click('#camp-go'); check('23 members' in pg.inner_text('#sheet'), tag + ' confirm count'); pg.click('[data-act=campsend]'); pg.wait_for_selector('text=emails sent'); shot('report')
        t = pg.inner_text('#sheet'); check('22' in t and 'not sent' in t and 'Sample' not in t, tag + ' real numbers'); check(st['calls'][[i for i, c in enumerate(st['calls']) if c[0] == 'campaign_go'][-1]][1]['p_at'] is None, tag + ' sends now'); check(any(c[0] == 'fn' and c[1].get('action') == 'send' for c in st['calls']), tag + ' sender woken')
        href = pg.get_attribute('.clink a', 'href'); pub = ctx.new_page(); pub.goto(href); pub.wait_for_selector('#news h1'); check('Open house' in pub.inner_text('#news') and pub.locator('#news img').count() == 1, tag + ' public page'); shot('publicpage', pub)
        pub.goto(BASE + 'news/'); pub.wait_for_selector('#news h1'); check('Open house' in pub.inner_text('#news'), tag + ' permanent link'); pub.click('#joinbox a.btn'); pub.wait_for_timeout(200)
        hits = [c[1] for c in st['calls'] if c[0] == 'campaign_hit']; check(len(hits) == 2 and hits[1].get('p_join'), tag + ' one view, one join %s' % hits)
        pub.goto(BASE + 'news/unsubscribe.html?u=good'); check('campaign_unsub' not in names(), tag + ' no unsubscribe before the tap'); shot('unsub', pub); pub.click('#go'); pub.wait_for_function("document.getElementById('h').textContent.includes('unsubscribed')")
        pg.click('[data-act=campdel]'); check('link will stop' in pg.inner_text('#sheet'), tag + ' take down asks'); pg.click('[data-act=campdel2]'); pg.wait_for_selector('text=No campaigns yet')
        pub.goto(href); pub.wait_for_selector('#news h1'); check('no longer available' in pub.inner_text('#news'), tag + ' page offline'); pub.close()
        check(not errs, f'{tag} errors {errs}'); ctx.close()
    ctx, pg, st, errs = login(b, 'admin', 390, 844); check(pg.locator('[data-act=msgmenu]').count() == 0, 'webmaster has no button'); check(pg.evaluate("campClick('camps',{}), !document.querySelector('#sheet.on')"), 'webmaster cannot open'); ctx.close(); b.close()
print('FAILED %d' % len(fails) if fails else 'ALL PASS'); sys.exit(1 if fails else 0)
