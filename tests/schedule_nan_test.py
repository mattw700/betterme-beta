# Regression: coach/webmaster/member Schedule must never show "undefined" or "NaN" (live coach opened Today first, which loads the weekly summary).
import os, json
from playwright.sync_api import sync_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SHOTS=os.environ.get('SHOTS','/tmp/nanshots'); os.makedirs(SHOTS,exist_ok=True)
res=[]
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)[:300]))
src=open(ROOT+'/join/index.html').read().replace('<script>\n{\n','<script>\n').replace('\n}\n</script>','\n</script>')
RPC={"start":"2026-11-30","end":"2026-12-06","booked":5,"held":3,"clients":9,"capacity":90,"fill_pct":5,"avg":2,"next":{"open":8,"empty":[],"booked":4,"classes":3},"sales":{"cents":0,"count":0},"new_members":0,"new_names":[],"payment_due":[],"empty_classes":0,"prev_booked":1,"prev_fill_pct":1,"slots":{"best":[],"weakest":None},"lapsed":{"count":0,"names":[]},"ending":[],"next_start":"2026-12-07","next_end":"2026-12-13"}
def mk(b,w,h,mobile):
    ctx=b.new_context(viewport={'width':w,'height':h},is_mobile=mobile,has_touch=mobile); pg=ctx.new_page(); errs=[]
    pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.route('**/version.json*',lambda r:r.abort()); pg.route('**/index.html',lambda r:r.fulfill(status=200,content_type='text/html',body=src))
    pg.route('**/*supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body=json.dumps(RPC)) if 'coach_weekly_summary' in r.request.url else r.abort())
    pg.goto('http://localhost:8773/join/index.html'); pg.evaluate("localStorage.clear()"); pg.reload(); pg.wait_for_timeout(300)
    pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')
    return pg,errs
def bad(pg): t=pg.inner_text('#main'); return ('undefined' in t) or ('NaN' in t)
SIZES=[(320,640,1),(360,740,1),(375,812,1),(390,844,1),(430,932,1),(568,320,1),(844,390,1),(820,1180,1),(1024,768,0),(1280,800,0),(1440,900,0),(1920,1080,0)]
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=os.environ.get('CHROME','/opt/pw-browsers/chromium'),args=['--no-sandbox'])
    for w,h,m in SIZES:
        pg,errs=mk(b,w,h,bool(m)); tag=f'{w}x{h}'
        pg.evaluate("S.guideSeen={coach:true,admin:true,u1:true}; S.me='coach'; S.users.find(u=>u.id==='coach').live=true; ui.wsum=null; ui.tab='today'; render()"); pg.wait_for_timeout(500)
        check(tag+' summary loaded', pg.evaluate("!!(ui.wsum&&ui.wsum.d)"))
        pg.evaluate("ui.tab='schedule'; render()"); pg.wait_for_timeout(200)
        check(tag+' coach schedule has no undefined/NaN', not bad(pg), pg.inner_text('#main')[:200])
        pg.screenshot(path=f'{SHOTS}/coach_{tag}.png')
        if w>=1024:
            pg.evaluate("ui.wk=1; render()"); pg.evaluate("document.querySelector('[data-act=wk]')&&0"); check(tag+' coach week 2 ok', not bad(pg))
            pg.evaluate("ui.wk=0; render()")
            pg.click('[data-act=mcpop]'); pg.wait_for_timeout(200)
            d=pg.query_selector('.mcpop .mcd.has'); 
            if d: pg.evaluate("document.querySelectorAll('.mcpop .mcd.has')[document.querySelectorAll('.mcpop .mcd.has').length-1].click()"); pg.wait_for_timeout(200); check(tag+' after month pick ok', not bad(pg) and pg.evaluate("Number.isInteger(ui.wk)"))
        pg.evaluate("S.me='admin'; ui.tab='schedule'; render()"); pg.wait_for_timeout(150); check(tag+' webmaster schedule ok', not bad(pg))
        pg.evaluate("S.me='u1'; ui.tab='classes'; render()"); pg.wait_for_timeout(150); check(tag+' member classes ok', not bad(pg))
        check(tag+' no page errors', not errs, errs)
    b.close()
print(f'{sum(res)}/{len(res)} passed'); raise SystemExit(0 if all(res) else 1)
