"""Things Coach Kwan saves have to reach the server and still be there after the app refreshes:
messages, alerts marked read, his alert switches and class locations. A stand-in server keeps the rows, nothing real is contacted.
Run from anywhere with a web server on port 8773 serving this repo."""
import asyncio, json, os, re
from playwright.async_api import async_playwright
HERE = os.path.dirname(os.path.abspath(__file__))
U = lambda n: '00000000-0000-4000-8000-%012d' % n
KWAN, ANA, BEN, MAIN = U(1), U(11), U(12), U(50)
SOON, LATER, EMPTY = U(101), U(102), U(103)

class Server:
    def __init__(s):
        s.calls, s.fail = [], ''
        s.t = {
            'profiles': [dict(id=KWAN, name='Kwan Sadler', email='coach@example.com', phone='(555) 010-0100', role='coach'), dict(id=ANA, name='Ana Sample', email='ana@example.com', phone='', role='client'), dict(id=BEN, name='Ben Sample', email='ben@example.com', phone='', role='client')],
            'locations': [dict(id=MAIN, name='BetterMe Fitness', address='1 Gym Rd', lat=None, lng=None, is_main=True)],
            'classes': [dict(id=SOON, starts_at='2026-12-16T18:00:00Z', name='HIIT', cap=40, location_id=MAIN, note=None, description=None), dict(id=LATER, starts_at='2026-12-26T18:00:00Z', name='Park day', cap=40, location_id=MAIN, note=None, description=None), dict(id=EMPTY, starts_at='2026-12-27T18:00:00Z', name='Quiet class', cap=40, location_id=MAIN, note=None, description=None)],
            'bookings': [dict(class_id=SOON, user_id=ANA, via='member'), dict(class_id=SOON, user_id=BEN, via='member'), dict(class_id=LATER, user_id=BEN, via='member')],
            'notices': [dict(id=U(200 + i), kind=k, body=b, created_at='2026-12-16T1%d:00:00Z' % (5 - i), read=False) for i, (k, b) in enumerate([('book', 'Ana Sample booked HIIT.'), ('cancel', 'Ben Sample cancelled HIIT.'), ('sale', 'Ana Sample bought Drop-in Class.')])],
            'business_settings': [dict(id=1, rules=dict(biz='BetterMe Fitness', cap=40, ahead=30, credit=30, cutoff=0, email='info@example.com', phone='(555) 010-0100', trialOnce=True, founderOff=25, weeklyEmail=True), prices=dict(founder=9900, pack8=7000, pack12=9000, trial=1999, dropin=1000))],
            'plans': [], 'videos': [], 'signatures': [], 'waitlist': [], 'promos': [], 'purchases': [], 'member_discounts': [], 'notice_prefs': [], 'class_templates': [], 'plan_requests': [], 'announcements': [], 'challenges': []}
    async def handle(s, r):
        q = r.request; path = q.url.split('supabase.co')[1]; m = q.method; body = json.loads(q.post_data) if q.post_data else None
        J = lambda b, c=200: r.fulfill(status=c, content_type='application/json', body=json.dumps(b), headers={'access-control-allow-origin': '*', 'access-control-allow-headers': '*', 'access-control-allow-methods': '*'})
        if m == 'OPTIONS': return await J({})
        if '/auth/v1/user' in path: return await J({'id': KWAN, 'email': 'coach@example.com'})
        name = path.split('?')[0].split('/')[-1]; rpc = '/rpc/' in path
        if m != 'GET' and not (rpc and re.match(r'(class_counts|list_|imported_|welcome_|my_|member_|guest_|coach_weekly|note_)', name)): s.calls.append((m, name, path, body))
        if s.fail and name == s.fail: return await J({'message': 'Only Coach Kwan can do that.'}, 400)
        if rpc:
            if name == 'coach_message': return await J(len(body['p_users']))
            if name in ('add_classes', 'edit_class'): return await J(len(body.get('p_starts') or []) if name == 'add_classes' else 0)
            return await J([])
        rows = s.t.get(name, []); ids = re.search(r'[?&]id=(?:eq\.([\w-]+)|in\.\(([^)]*)\))', path)
        hit = [x for x in rows if not ids or str(x['id']) in ((ids.group(1) or ids.group(2)).split(','))]
        if m == 'GET': return await J(hit)
        if m == 'POST': row = dict(body, id=U(900 + len(rows))); row.setdefault('is_main', False); rows.append(row); return await J([row], 201)
        if m == 'PATCH':
            if 'read=eq.false' in path: hit = [x for x in rows if not x['read']]
            for x in hit: x.update(body)
            return await J(hit)
        return await J([])
    def sent(s, name, m=None): return [c for c in s.calls if c[1] == name and (not m or c[0] == m)]

async def main():
    res = []
    def check(n, c, x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n, '' if c else str(x)[:400])
    src = open(os.path.join(HERE, '..', 'join', 'index.html'), encoding='utf-8').read().replace('<script>\n{\n', '<script>\n', 1)
    k = src.rindex('\n}\n</script>'); src = src[:k] + '\n</script>' + src[k + len('\n}\n</script>'):]
    async with async_playwright() as p:
        b = await p.chromium.launch(); pg = await b.new_page(viewport={'width': 390, 'height': 844}); pg.set_default_timeout(4000); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.clock.set_fixed_time('2026-12-16T16:20:00Z'); sv = Server()
        await pg.route('**/*', lambda r: r.fallback() if 'localhost' in r.request.url else r.abort()); await pg.route('**/version.json*', lambda r: r.abort())
        await pg.route('**/join/index.html', lambda r: r.fulfill(body=src, content_type='text/html')); await pg.route('**/*.supabase.co/**', sv.handle)
        await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate('localStorage.clear()'); await pg.reload(); await pg.wait_for_timeout(300)
        tx = lambda sel='#toast': pg.evaluate("s=>(document.querySelector(s)||{}).innerText||''", sel)
        async def fresh(): await pg.evaluate('hydrate(true)'); await pg.wait_for_timeout(80)
        open_ = lambda: pg.evaluate("document.getElementById('sheet').classList.contains('on')")
        # ---- the demo (no server) still works the old way
        await pg.evaluate("S.me='coach';ui.tab='alerts';closeSheet();render()"); n0 = await pg.evaluate('S.locations.length')
        await pg.evaluate("ui.locDraft={id:'',name:'',address:'',lat:null,lng:null};ui.locReturn='manage';locEditSheet()"); await pg.fill('#locform [name=name]', 'Demo park'); await pg.fill('#locform [name=address]', '2 Main St'); await pg.click('#locform [type=submit]'); await pg.wait_for_timeout(60)
        check('demo: a location is added', await pg.evaluate('S.locations.length') == n0 + 1)
        await pg.evaluate('composeSheet()'); await pg.fill('#cm-title', 'Hi'); await pg.fill('#cm-msg', 'Demo'); await pg.click('#compose [type=submit]'); await pg.wait_for_timeout(60)
        check('demo: a message lands with the clients', await pg.evaluate("S.notices.some(n=>n.kind==='msg'&&n.text==='Hi: Demo'&&n.to!=='coach')") and not sv.calls, sv.calls)
        # ---- live, signed in as the coach
        await pg.evaluate("""k=>{S.users=[{id:'coach',uid:k,name:'Kwan Sadler',email:'coach@example.com',phone:'(555) 010-0100',role:'coach',live:true}];S.notices=[];S.me='coach';sb.keep({at:'a',rt:'r',exp:Date.now()+3e8,uid:k,email:'coach@example.com'});closeSheet();render()}""", KWAN)
        await fresh(); await pg.evaluate("S.users.push({id:'imp:cy@example.com',name:'Cy Pending',email:'cy@example.com',role:'client',pending:true});ui.tab='alerts';render()")
        check('live data loaded', await pg.evaluate("S.notices.length===3&&S.classes.length===3&&S.users.filter(u=>u.role==='client'&&!u.pending).length===2"), await pg.evaluate('JSON.stringify([S.notices.length,S.classes.length,S.users.length])'))
        # messages
        await pg.evaluate('composeSheet()'); check('says where clients see it', 'under the bell' in (await tx('#sheetIn')) and 'Home screen' not in (await tx('#sheetIn')))
        await pg.fill('#cm-title', 'Tonight 6:30'); await pg.fill('#cm-msg', 'See you there'); await pg.click('#compose [type=submit]'); await pg.wait_for_timeout(150)
        c = sv.sent('coach_message'); check('message to everyone goes to the server once, signed-in clients only', len(c) == 1 and sorted(c[0][3]['p_users']) == [ANA, BEN] and c[0][3]['p_title'] == 'Tonight 6:30' and c[0][3]['p_body'] == 'See you there', c)
        check('says how many it went to, and closes', 'Sent to 2 clients.' in await tx() and not await open_(), await tx())
        sv.calls.clear(); await pg.evaluate("id=>composeSheet(id)", LATER); check('a class 10 days away is picked, not everyone', await pg.evaluate("document.getElementById('cm-to').value") == 'cls:' + LATER, await pg.evaluate("document.getElementById('cm-to').value"))
        check('and its date is spelled out', 'Dec 26' in await pg.evaluate("(e=>e.options[e.selectedIndex].text)(document.getElementById('cm-to'))"), await pg.evaluate("(e=>e.options[e.selectedIndex].text)(document.getElementById('cm-to'))"))
        await pg.fill('#cm-title', 'Bring water'); await pg.fill('#cm-msg', 'It is hot'); await pg.click('#compose [type=submit]'); await pg.wait_for_timeout(150)
        c = sv.sent('coach_message'); check('only the people booked on it get it', len(c) == 1 and c[0][3]['p_users'] == [BEN] and 'Sent to 1 client.' in await tx(), (c, await tx()))
        sv.calls.clear(); await pg.evaluate("id=>composeSheet(id)", EMPTY); await pg.wait_for_timeout(60); check('a class with nobody booked: no form, a clear note', not await open_() and 'Nobody is booked' in await tx(), await tx())
        sv.fail = 'coach_message'; await pg.evaluate('composeSheet()'); await pg.fill('#cm-title', 'Keep me'); await pg.fill('#cm-msg', 'Still here'); await pg.click('#compose [type=submit]'); await pg.wait_for_timeout(150)
        check('if sending fails it says so and keeps the words', await open_() and await pg.input_value('#cm-title') == 'Keep me' and 'Sent' not in await tx() and not await pg.evaluate("document.querySelector('#compose [type=submit]').disabled"), await tx())
        sv.fail = ''; await pg.click('#compose [type=submit]'); await pg.wait_for_timeout(150); check('and a second tap sends it', 'Sent to 2 clients.' in await tx(), await tx())
        # alerts marked read
        sv.calls.clear(); first = U(200); await pg.evaluate("id=>{saveRead([id]);DB.save();render()}", first); await pg.wait_for_timeout(100)
        check('one alert marked read is saved', [n['read'] for n in sv.t['notices']] == [True, False, False] and first in sv.sent('notices')[0][2], sv.sent('notices'))
        await fresh(); check('after a refresh only that one is read', await pg.evaluate("S.notices.map(n=>n.read)") == [True, False, False])
        await pg.evaluate("ui.tab='alerts';render()"); await pg.click('#main [data-act=readall]'); await pg.wait_for_timeout(120); await fresh()
        check('Mark all read survives a refresh', all(n['read'] for n in sv.t['notices']) and await pg.evaluate("S.notices.every(n=>n.read)") and 'All caught up' in await tx('#main'), await tx('#main'))
        # alert switches
        sv.calls.clear(); await pg.evaluate("ui.tab='profile';closeSheet();render()"); sw = lambda k: pg.evaluate("k=>{const e=document.querySelector(`[data-act=pref][data-k=${k}]`);return e&&e.getAttribute('aria-checked')}", k)
        if await sw('newbook') is None: await pg.click('#hdr .av'); await pg.wait_for_timeout(120)
        before = [await sw(x) for x in ('newbook', 'cancelalert', 'weeklymail')]
        await pg.evaluate("document.querySelector('[data-act=pref][data-k=newbook]').click()"); await pg.wait_for_timeout(100); await fresh()
        rules = sv.t['business_settings'][0]['rules']; check('New booking switch is saved and stays off', before == ['true'] * 3 and rules.get('alertBook') is False and await sw('newbook') == 'false' and await sw('cancelalert') == 'true', (before, rules))
        await pg.evaluate("rulesSheet()"); await pg.click('#rules [type=submit]'); await pg.wait_for_timeout(120); rules = sv.t['business_settings'][0]['rules']
        check('saving the booking rules keeps the switches', rules.get('alertBook') is False and rules.get('alertCancel') is True and rules.get('weeklyEmail') is True and rules['cap'] == 40, rules)
        await fresh(); await pg.evaluate("document.querySelector('[data-act=pref][data-k=weeklymail]').click()"); await pg.wait_for_timeout(100); rules = sv.t['business_settings'][0]['rules']
        check('the weekly email switch still works', rules.get('weeklyEmail') is False and rules.get('alertBook') is False and 'Weekly summary email off.' in await tx(), (rules, await tx()))
        # locations
        sv.calls.clear(); await pg.evaluate("ui.locReturn='manage';ui.locDraft={id:'',name:'',address:'',lat:null,lng:null};locEditSheet()"); await pg.fill('#locform [name=name]', 'City Park'); await pg.fill('#locform [name=address]', '100 Main St')
        sv.fail = 'locations'; await pg.click('#locform [type=submit]'); await pg.wait_for_timeout(120); check('if a place cannot be saved it says so and keeps the form', await pg.input_value('#locform [name=name]') == 'City Park' and 'Location saved' not in await tx() and len(sv.t['locations']) == 1, await tx())
        sv.fail = ''; await pg.click('#locform [type=submit]'); await pg.wait_for_timeout(150); await pg.evaluate('closeSheet()'); await fresh()
        park = sv.t['locations'][-1]; check('a new place is saved and still there after a refresh', park['name'] == 'City Park' and await pg.evaluate("S.locations.map(l=>l.name).join()") == 'BetterMe Fitness,City Park', sv.t['locations'])
        await pg.evaluate("ui.day='2026-12-20';addSheet()"); await pg.fill('#ac-name', 'Park class') if await pg.query_selector('#ac-name') else await pg.fill('#addcls [name=name]', 'Park class')
        await pg.select_option('#ac-loc', park['id']); await pg.click('#addcls [type=submit]'); await pg.wait_for_timeout(200)
        c = sv.sent('add_classes'); check('a class can be published there', len(c) == 1 and c[0][3]['p_location'] == park['id'], c)
        sv.t['classes'][1]['location_id'] = park['id']; await fresh(); await pg.evaluate("id=>{const e=document.createElement('button');e.dataset.act='editcls';e.dataset.id=id;document.getElementById('main').append(e);e.click()}", LATER); await pg.wait_for_timeout(100)
        was = await pg.input_value('#ac-loc'); await pg.select_option('#ac-loc', 'main'); await pg.click('#addcls [type=submit]'); await pg.wait_for_timeout(200)
        c = sv.sent('edit_class'); check('and moved back to the main gym', was == park['id'] and len(c) == 1 and c[0][3]['p_location'] == MAIN, (was, c))
        for lid, uid, nm in ((park['id'], park['id'], 'City Park North'), ('main', MAIN, 'BetterMe Fitness Gym')):
            await pg.evaluate("id=>{closeSheet();ui.locReturn='manage';ui.locDraft={...S.locations.find(l=>l.id===id)};locEditSheet()}", lid); await pg.fill('#locform [name=name]', nm); await pg.click('#locform [type=submit]'); await pg.wait_for_timeout(120)
            check('a changed name is saved: ' + nm, [l['name'] for l in sv.t['locations'] if l['id'] == uid] == [nm] and len(sv.t['locations']) == 2, sv.t['locations'])
        await pg.evaluate("closeSheet();priceSheet('founder')"); check('price screen tells the truth about current members', 'keep their current price' in await tx('#sheetIn') and 'next renewal' not in await tx('#sheetIn'), await tx('#sheetIn'))
        check('no page errors', not errs, errs); await b.close()
    print('RESULT', 'PASS' if all(res) else 'FAIL', sum(res), '/', len(res))
asyncio.run(main())
