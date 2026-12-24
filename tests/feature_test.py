# Flow tests for business settings, waiver/terms signing and the Vagaro import.
import asyncio, subprocess, time, sys, json
from playwright.async_api import async_playwright
srv = subprocess.Popen(['python3','-m','http.server','8766'], cwd='/home/claude/betterme-beta', stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
results = []
def check(name, cond, extra=''):
    results.append((name, bool(cond)))
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(extra)) if extra and not cond else ''))

CSV = ('Customer List Report\nPrinted 12/04/2026\n\n'
       'First Name,Last Name,Email,Mobile Phone,Last Visit\n'
       'maria,lopez,Maria@Example.com,(469) 555-0101,11/30/2026\n'
       '"Smith, Jr.",Robert,rob@example.com,469-555-0102,\n'
       'Jordan,M.,jordan@sample.test,,\n'
       'No,Email,,469-555-0103,\n'
       'Dup,Row,maria@example.com,,\n')
HTMLXLS = ('<html><body><table><tr><th>Customer Name</th><th>Email Address</th><th>Cell Phone</th></tr>'
           '<tr><td>Ann Lee</td><td>ann@example.com</td><td>4695550199</td></tr>'
           '<tr><td>Ben Ortiz</td><td>ben@example.com</td><td></td></tr></table></body></html>')

async def toast(pg):
    await pg.wait_for_timeout(120)
    return await pg.inner_text('#toast')

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        ctx = await b.new_context(viewport={'width':390,'height':844}, is_mobile=True, has_touch=True, device_scale_factor=2)
        pg = await ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.route('**/version.json*', lambda r: r.abort())
        src = open('/home/claude/betterme-beta/join/index.html').read()
        assert src.count('<script>\n{\n') == 1 and src.count('\n}\n</script>') == 1
        test_src = src.replace('<script>\n{\n', '<script>\n').replace('\n}\n</script>', '\n</script>')
        await pg.route('**/index.html*', lambda r: r.fulfill(status=200, content_type='text/html', body=test_src))
        await pg.goto('http://localhost:8766/join/index.html?signups=1'); await pg.wait_for_timeout(600)
        await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(600)

        # ---- login footer legal links
        check('login shows legal links', await pg.locator('.legalfoot [data-k=terms]').count() == 1)
        await pg.tap('.legalfoot [data-k=privacy]'); await pg.wait_for_timeout(250)
        check('privacy opens from login', 'Privacy Policy' in await pg.inner_text('#sheetIn'))
        await pg.tap('#sheetIn .xbtn'); await pg.wait_for_timeout(150)

        check('no date of birth on sign-up', await pg.locator('#su-dob').count() == 0)
        # ---- adult sign-up -> sign sheet
        await pg.fill('#su-name', 'Pat Adult'); await pg.fill('#su-email', 'pat@test.com')
        await pg.tap('#signup button[type=submit]'); await pg.wait_for_timeout(300)
        check('sign sheet after sign-up', await pg.locator('#sign').count() == 1)
        check('waiver text shows negligence release', 'NEGLIGENCE' in (await pg.inner_text('#sheetIn')).upper())
        check('no guardian box', await pg.locator('#sg-g').count() == 0)
        await pg.screenshot(path='/tmp/ft_sign.png')
        await pg.tap('#sign button[type=submit]'); check('must tick waiver', 'waiver' in (await toast(pg)).lower())
        await pg.tap('label[for=sg-w]'); await pg.fill('#sg-name', 'Pat'); await pg.tap('#sign button[type=submit]')
        check('needs first and last name', 'first and last' in await toast(pg))
        await pg.fill('#sg-name', 'Pat Adult'); await pg.tap('#sign button[type=submit]')
        check('must tick terms', 'terms' in (await toast(pg)).lower())
        await pg.tap('[data-act=peek][data-k=terms]'); await pg.wait_for_timeout(150)
        check('terms peek opens inline', 'Automatic renewal' in await pg.inner_text('#peek'))
        check('tapping terms link did not tick box', not await pg.is_checked('#sg-t'))
        await pg.tap('label[for=sg-t] > input'); await pg.tap('#sign button[type=submit]'); await pg.wait_for_timeout(300)
        st = await pg.evaluate("JSON.stringify(S.signs[S.me])")
        check('signature saved with version and name', '"v":"1.0"' in st and 'Pat Adult' in st, st)
        check('setup pop up follows signing', 'Set up your app' in await pg.inner_text('#sheetIn'))
        await pg.tap('[data-act=setuphome]'); await pg.tap('[data-act=setuppush]'); await pg.tap('[data-act=setupgo]'); await pg.wait_for_timeout(250)
        # profile legal section
        await pg.tap('nav [data-t=profile]'); await pg.wait_for_timeout(150)
        txt = await pg.inner_text('#main')
        check('profile shows Legal with signed date', 'Legal' in txt and 'Signed' in txt)
        await pg.tap('[data-act=legal][data-k=waiver]'); await pg.wait_for_timeout(200)
        check('waiver sheet shows signed by', 'Pat Adult' in await pg.inner_text('#sheetIn'))
        await pg.evaluate("closeSheet()")
        await pg.evaluate("document.querySelector('[data-act=signout]').click()"); await pg.wait_for_timeout(150)

        await pg.evaluate("closeSheet(); S.me=null; DB.save(); render()"); await pg.wait_for_timeout(150)
        # ---- unsigned existing client: prompted at login, Not now, then Book re-prompts and resumes
        await pg.evaluate("delete S.signs.u3; DB.save(); render()")
        await pg.evaluate("S.me='u3'; ui.signAsked=false; ui.tab='home'; ui.day=today(); DB.save(); render()"); await pg.wait_for_timeout(300)
        check('unsigned client prompted at login', await pg.locator('#sign').count() == 1)
        await pg.tap('#sign [data-act=close]'); await pg.wait_for_timeout(150)
        await pg.evaluate("S.plans.u3 = {id:'pack12', start:today(), end:addDays(today(), 20), credits:5}; DB.save(); render()")
        await pg.tap('nav [data-t=classes]'); await pg.wait_for_timeout(150)
        # pick tomorrow
        await pg.tap('.day >> nth=1'); await pg.wait_for_timeout(150)
        before = await pg.evaluate("S.classes.filter(c => c.booked.some(b => b.u === 'u3')).length")
        await pg.tap('[data-act=book] >> nth=0'); await pg.wait_for_timeout(250)
        check('book re-prompts signing', await pg.locator('#sign').count() == 1)
        await pg.tap('label[for=sg-w]'); await pg.fill('#sg-name', 'Sam Rivera'); await pg.tap('label[for=sg-t] > input')
        await pg.tap('#sign button[type=submit]'); await pg.wait_for_timeout(300)
        after = await pg.evaluate("S.classes.filter(c => c.booked.some(b => b.u === 'u3')).length")
        check('booking resumes after signing', after == before + 1, (before, after))
        # members flag for coach
        await pg.evaluate("S.me=null; DB.save(); render()"); await pg.tap('[data-u=coach]'); await pg.wait_for_timeout(300); await pg.evaluate("closeSheet()")

        # ---- business settings
        await pg.tap('.av'); await pg.wait_for_timeout(200)
        check('business settings card on coach account', 'Business settings' in await pg.inner_text('#main'))
        await pg.tap('[data-act=rules]'); await pg.wait_for_timeout(250)
        await pg.screenshot(path='/tmp/ft_rules.png')
        await pg.fill('#ru-email', 'bad'); await pg.tap('#rules button[type=submit]')
        check('rules validate email', 'email' in (await toast(pg)).lower())
        await pg.fill('#ru-email', 'info@bettermefitness.app'); await pg.fill('#ru-phone', '(469) 555-0100')
        await pg.select_option('#ru-cutoff', '2'); await pg.select_option('#ru-credit', '60'); await pg.select_option('#ru-ahead', '7')
        await pg.fill('#ru-cap', '12')
        check('no under-18 setting', await pg.locator('#ru-minors').count() == 0)
        await pg.tap('#rules button[type=submit]'); await pg.wait_for_timeout(250)
        r = await pg.evaluate("JSON.stringify(S.rules)")
        check('rules saved with right types', '"cutoff":2' in r and '"credit":60' in r and '"ahead":7' in r and '"cap":12' in r, r)
        check('settings card shows new values', '2 hours before class' in await pg.inner_text('#main'))
        # default class size in add form
        await pg.tap('nav [data-t=schedule]'); await pg.wait_for_timeout(150)
        await pg.tap('[data-act=addform]'); await pg.wait_for_timeout(200)
        check('add class uses default size 12', await pg.input_value('#ac-cap') == '12')
        # add a class 1 hour from now for cutoff test
        hm = await pg.evaluate("(()=>{const d=new Date(Date.now()+65*60000);return [ymd(d), String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0')]})()")
        await pg.fill('#ac-name', 'Cutoff Test'); await pg.fill('#ac-date', hm[0]); await pg.fill('#ac-time', hm[1])
        await pg.tap('#addcls button[type=submit]'); await pg.wait_for_timeout(250)
        cid = await pg.evaluate("S.classes.find(c => c.name === 'Cutoff Test').id")
        # client u1 books it, cancel blocked
        await pg.evaluate(f"S.me='u1'; ui.signAsked=true; DB.save(); render(); book(findCls('{cid}'))"); await pg.wait_for_timeout(200)
        check('client booked soon class', await pg.evaluate(f"findCls('{cid}').booked.some(b=>b.u==='u1')"))
        await pg.evaluate(f"document.body.insertAdjacentHTML('beforeend','<button id=tcx data-act=askcancel data-id={cid}>x</button>')")
        await pg.click('#tcx'); t = await toast(pg)
        check('cancel blocked inside cutoff', 'closes 2 hours' in t, t)
        check('still booked after blocked cancel', await pg.evaluate(f"findCls('{cid}').booked.some(b=>b.u==='u1')"))
        await pg.evaluate("document.getElementById('tcx').remove()")
        # booking window: strip has 7 days; class 10 days out refused
        await pg.tap('nav [data-t=classes]'); await pg.wait_for_timeout(150)
        check('client day strip shows 7 days', await pg.locator('#main .day').count() == 7)
        far = await pg.evaluate("(()=>{const c=S.classes.find(c=>daysBetween(today(),c.date)>=8 && c.cap>count(c)); if(!c) return 'none'; book(c); return document.getElementById('toast').textContent})()")
        check('booking past window refused', '7 days ahead' in far, far)
        check('cut text on classes screen', 'Cancel up to 2 hours before class' in await pg.inner_text('#main'))
        # shop: 60 day packages, trial once
        await pg.tap('nav [data-t=shop]'); await pg.wait_for_timeout(150)
        shop = await pg.inner_text('#main')
        check('shop shows 60 day package wording', 'valid for 60 days from purchase' in shop, shop[:400])
        await pg.evaluate("S.sales.push({u:'u1', plan:'trial', amount:19.99, method:'Card', at:Date.now()-40*864e5}); render()")
        check('trial greyed as used', 'already used your intro trial' in await pg.inner_text('#main'))
        await pg.evaluate("S.plans.u1=null; render()")
        await pg.evaluate("document.querySelector('[data-act=checkout][data-p=pack8]').click()"); await pg.wait_for_timeout(200)
        await pg.evaluate("document.querySelector('[data-act=pay][data-m=Card]').click()"); await pg.wait_for_timeout(200)
        end = await pg.evaluate("S.plans.u1.end"); exp = await pg.evaluate("addDays(today(), 59)")
        check('package expiry follows 60 day rule', end == exp, (end, exp))
        await pg.evaluate("S.rules.credit='never'; grant('u1','pack12','Card',165); DB.save(); ui.tab='profile'; render()")
        check('never-expire package shows No expiry', 'No expiry' in await pg.inner_text('#main'))
        terms = await pg.evaluate("legalText('terms')")
        check('terms reflect settings', 'info@bettermefitness.app' in terms and '2 hours before class' in terms and 'must be 18 or older to create an account' in terms)
        await pg.evaluate("S.me=null; DB.save(); render()")
        check('privacy no longer mentions birth date', 'birth' not in await pg.evaluate("legalText('privacy')"))
        # ---- Vagaro import (coach, CSV)
        await pg.tap('[data-u=coach]'); await pg.wait_for_timeout(250); await pg.evaluate("closeSheet()")
        await pg.tap('nav [data-t=members]'); await pg.wait_for_timeout(150)
        await pg.tap('[data-act=import]'); await pg.wait_for_timeout(200)
        await pg.set_input_files('#vgfile', files=[{'name':'customers.csv','mimeType':'text/csv','buffer':CSV.encode()}]); await pg.wait_for_timeout(400)
        prev = await pg.inner_text('#sheetIn')
        await pg.screenshot(path='/tmp/ft_import.png')
        check('import preview: 2 new', 'new clients to add' in prev and '\n2\n' in ('\n' + prev), prev)
        check('import preview: 1 already in app', '1 already in the app' in prev, prev)
        check('import preview: 1 bad row', '1 row without' in prev, prev)
        check('quoted comma name parsed', 'Smith, Jr. Robert' in prev and 'Maria Lopez' in prev, prev)
        n0 = await pg.evaluate("S.users.length")
        await pg.tap('[data-act=doimport]'); await pg.wait_for_timeout(250)
        check('import adds 2 users', await pg.evaluate("S.users.length") == n0 + 2)
        u = await pg.evaluate("JSON.stringify(S.users.find(u=>u.email==='maria@example.com'))")
        check('imported user has phone and flag', '(469) 555-0101' in u and '"imported":"vagaro"' in u, u)
        mtxt = await pg.inner_text('#main')
        check('imported shows waiver not signed', 'Waiver not signed' in mtxt)
        vid = await pg.evaluate("S.users.find(u=>u.email==='maria@example.com').id")
        await pg.tap(f'[data-act=member][data-u="{vid}"]'); await pg.wait_for_timeout(200)
        ms = await pg.inner_text('#sheetIn')
        check('member sheet waiver + import line', 'Waiver not signed yet' in ms and 'Imported from Vagaro' in ms, ms)
        await pg.evaluate("closeSheet()")
        # bad file
        await pg.tap('[data-act=import]'); await pg.wait_for_timeout(200)
        await pg.set_input_files('#vgfile', files=[{'name':'junk.csv','mimeType':'text/csv','buffer':b'a,b,c\n1,2,3\n'}]); await pg.wait_for_timeout(300)
        check('bad file explained', 'name and email columns' in await pg.inner_text('#vgmsg'))
        # ---- admin import with HTML-style .xls, coach notified
        await pg.evaluate("closeSheet(); S.me=null; DB.save(); render()"); await pg.tap('[data-u=admin]'); await pg.wait_for_timeout(200)
        await pg.tap('nav [data-t=members]'); await pg.wait_for_timeout(150)
        await pg.tap('[data-act=import]'); await pg.wait_for_timeout(200)
        await pg.set_input_files('#vgfile', files=[{'name':'CustomerList.xls','mimeType':'application/vnd.ms-excel','buffer':HTMLXLS.encode()}]); await pg.wait_for_timeout(400)
        check('html xls preview 2 new', 'Ben Ortiz' in await pg.inner_text('#sheetIn'))
        await pg.tap('[data-act=doimport]'); await pg.wait_for_timeout(200)
        check('coach notified of webmaster import', await pg.evaluate("S.notices.some(n=>n.to==='coach' && /imported 2 clients/.test(n.text))"))
        check('admin cannot open business settings', 'Only Coach Kwan' in (await pg.evaluate("(()=>{document.body.insertAdjacentHTML('beforeend','<button id=tr data-act=rules>r</button>');document.getElementById('tr').click();document.getElementById('tr').remove();return document.getElementById('toast').textContent})()")))
        # ---- real .xlsx through SheetJS (needs the CDN)
        try:
            await pg.tap('[data-act=import]'); await pg.wait_for_timeout(200)
            ok = await pg.evaluate("loadXLSX().then(()=>true).catch(()=>false)")
            if ok:
                xb = await pg.evaluate("(()=>{const ws=XLSX.utils.aoa_to_sheet([['First Name','Last Name','Email'],['Cara','Diaz','cara@example.com']]);const wb=XLSX.utils.book_new();XLSX.utils.book_append_sheet(wb,ws,'S');return Array.from(XLSX.write(wb,{type:'array',bookType:'xlsx'}))})()")
                await pg.set_input_files('#vgfile', files=[{'name':'list.xlsx','mimeType':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet','buffer':bytes(xb)}]); await pg.wait_for_timeout(500)
                check('real xlsx import preview', 'Cara Diaz' in await pg.inner_text('#sheetIn'))
            else:
                print('SKIP real xlsx: SheetJS CDN not reachable from this test browser')
        except Exception as ex: print('SKIP xlsx', ex)
        # unsigned client taps Buy -> signs -> checkout opens
        await pg.evaluate("closeSheet(); delete S.signs.u2; S.me='u2'; ui.signAsked=true; ui.tab='shop'; DB.save(); render()"); await pg.wait_for_timeout(150)
        await pg.tap('[data-act=checkout][data-p=pack8]'); await pg.wait_for_timeout(250)
        check('buy re-prompts signing', await pg.locator('#sign').count() == 1)
        await pg.tap('label[for=sg-w]'); await pg.fill('#sg-name', 'Taylor King'); await pg.tap('label[for=sg-t] > input')
        await pg.tap('#sign button[type=submit]'); await pg.wait_for_timeout(300)
        check('checkout opens after signing', 'Checkout' in await pg.inner_text('#sheetIn'))
        # landscape screenshots of new sheets
        await pg.set_viewport_size({'width':844,'height':390}); await pg.evaluate("closeSheet(); S.me='u2'; ui.signAsked=true; render(); signSheet()"); await pg.wait_for_timeout(250)
        await pg.screenshot(path='/tmp/ft_sign_land.png')
        await pg.evaluate("closeSheet(); S.me='coach'; ui.tab='sales'; render(); rulesSheet()"); await pg.wait_for_timeout(250)
        await pg.screenshot(path='/tmp/ft_rules_land.png')
        await b.close()
    check('no script errors', not errs, errs)
    print('RESULT:', 'PASS' if all(r[1] for r in results) else 'FAIL', f"({sum(r[1] for r in results)}/{len(results)})")
try: asyncio.run(main())
finally: srv.terminate()
