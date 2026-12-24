import os, sys, json
from playwright.sync_api import sync_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SHOTS=os.environ.get('SHOTS','/tmp/wkshots'); os.makedirs(SHOTS,exist_ok=True)
res=[]
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)))
src=open(ROOT+'/join/index.html').read().replace('<script>\n{\n','<script>\n').replace('\n}\n</script>','\n</script>')
RPC={"avg":4.2,"end":"2026-12-06","held":12,"next":{"open":88,"empty":[{"name":"Yoga","at":"Fri 6:00 PM"},{"name":"HIIT","at":"Sat 8:00 AM"}],"booked":40,"classes":14},"sales":{"cents":18950,"count":3},"start":"2026-11-30","booked":50,"busiest":{"at":"Thu 5:30 PM","cap":30,"name":"Bootcamp","booked":19},"clients":23,"capacity":360,"fill_pct":14,"next_end":"2026-12-13","new_names":["Ann Lee","Bob Smith","Christopher Alexander-Montgomery","D","E","F","G"],"next_start":"2026-12-07","new_members":7,"payment_due":[{"name":"Sam R."}],"empty_classes":1,"prev_booked":42,"prev_fill_pct":12,"slots":{"best":[{"label":"Thu 5:30 PM","avg":19},{"label":"Mon 6:00 AM","avg":12.5}],"weakest":{"label":"Fri 6:00 PM","avg":1.5}},"lapsed":{"count":9,"names":["Pat K.","Lee M.","Jo T."]},"ending":[{"name":"Sam R.","on":"2026-12-09"},{"name":"Dee P.","on":"2026-12-11"}]}
calls=[]
def mk(b,w,h,mobile=True):
    ctx=b.new_context(viewport={'width':w,'height':h},is_mobile=mobile,has_touch=mobile); pg=ctx.new_page(); errs=[]
    pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.route('**/version.json*',lambda r:r.abort()); pg.route('**/index.html',lambda r:r.fulfill(status=200,content_type='text/html',body=src))
    def sbr(r):
        if 'coach_weekly_summary' in r.request.url: calls.append(1); r.fulfill(status=200,content_type='application/json',body=json.dumps(RPC))
        else: r.abort()
    pg.route('**/*supabase.co/**',sbr)
    pg.goto('http://localhost:8773/join/index.html'); pg.evaluate("localStorage.clear()"); pg.reload(); pg.wait_for_timeout(300)
    pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')
    return pg,errs
def noscroll(pg,n): check(n+' no sideways scroll', pg.evaluate("document.documentElement.scrollWidth<=innerWidth+1 && (!document.querySelector('#sheetIn')||document.querySelector('#sheetIn').scrollWidth<=document.querySelector('#sheetIn').clientWidth+1)"))
SIZES=[(320,640,1),(360,740,1),(375,780,1),(390,844,1),(430,932,1),(568,320,1),(820,1180,1),(1024,768,0),(1280,800,0),(1440,900,0),(1920,1080,0)]
with sync_playwright() as p:
    b=p.chromium.launch()
    for w,h,m in SIZES:
        pg,errs=mk(b,w,h,bool(m)); tag=f'{w}x{h}'
        pg.evaluate("S.guideSeen={coach:true,admin:true,u1:true}; S.me='coach'; ui.tab='today'; render()"); pg.wait_for_timeout(200)
        txt=pg.inner_text('#main'); check(tag+' demo card shows',"Last week" in txt and "Details" in txt,txt[:200])
        noscroll(pg,tag+' today')
        pg.screenshot(path=f'{SHOTS}/today_{tag}.png')
        pg.click('[data-act=weeksum]'); pg.wait_for_timeout(200)
        st=pg.inner_text('#sheetIn'); check(tag+' demo sheet sections',all(k in st for k in ['Weekly summary','bookings','new members','Coming up']),st[:300])
        check(tag+' sheet has red X', pg.locator('#sheetIn .xbtn').count()==1)
        noscroll(pg,tag+' sheet'); pg.screenshot(path=f'{SHOTS}/sheet_{tag}.png'); pg.click('#sheetIn .xbtn'); pg.wait_for_timeout(100)
        check(tag+' no errors',not errs,errs)
        if w in (320,375,1280):
            pg.evaluate("S.users.find(u=>u.id==='coach').live=true; ui.wsum=null; render()"); pg.wait_for_timeout(600)
            check(tag+' live card from RPC', pg.evaluate("ui.wsum&&ui.wsum.d&&ui.wsum.d.booked")==50 and '50' in pg.inner_text('#main'))
            n=len(calls); pg.evaluate("render();render();render()"); check(tag+' cached, no refetch loop', len(calls)==n)
            pg.click('[data-act=weeksum]'); pg.wait_for_timeout(200); st=pg.inner_text('#sheetIn')
            check(tag+' live sheet values','$189.50' in st and '8 more' in st and '3+ weeks away' in st and 'Payment due' in st and 'Sam R.' in st and 'Yoga' in st and 'Fri 6:00 PM' in st and 'Best times' not in st and '% full' not in st,st)
            check(tag+' sheet points to Profile', 'Change this in Profile' in pg.inner_text('#sheetIn'))
            pg.evaluate("closeSheet(); ui.tab='sales'; ui.kview='profile'; render()"); pg.wait_for_timeout(200)
            check(tag+' profile toggle starts on', pg.get_attribute('[data-k=weeklymail]','aria-checked')=='true' and 'Weekly summary email' in pg.inner_text('#main'))
            pg.click('[data-k=weeklymail]'); pg.wait_for_timeout(150)
            check(tag+' toggle off saved', pg.get_attribute('[data-k=weeklymail]','aria-checked')=='false' and pg.evaluate("S.rules.weeklyEmail")==False)
            pg.click('[data-k=weeklymail]'); pg.wait_for_timeout(150); check(tag+' toggle back on', pg.evaluate("R('weeklyEmail')")==True)
            noscroll(pg,tag+' profile'); pg.screenshot(path=f'{SHOTS}/profile_{tag}.png')
            pg.evaluate("ui.tab='today'; render()"); pg.click('[data-act=weeksum]'); pg.wait_for_timeout(200)
            noscroll(pg,tag+' live sheet'); pg.screenshot(path=f'{SHOTS}/live_sheet_{tag}.png'); pg.evaluate("closeSheet()")
        pg.evaluate("S.me='admin'; ui.tab='schedule'; render()"); check(tag+' admin sees no weekly card', 'Last week' not in pg.inner_text('#main'))
        pg.evaluate("S.me='coach'; ui.tab='today'; S.users.find(u=>u.id==='coach').live=false; render()")
        pg.context.close()
    b.close()
print(sum(res),'/',len(res)); sys.exit(0 if all(res) else 1)
