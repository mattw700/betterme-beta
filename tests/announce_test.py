import os, sys
from playwright.sync_api import sync_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SHOTS=os.environ.get('SHOTS','/tmp/annshots'); os.makedirs(SHOTS,exist_ok=True)
res=[]
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)))
src=open(ROOT+'/index.html').read().replace('<script>\n{\n','<script>\n').replace('\n}\n</script>','\n</script>')
def mk(b,w,h,mobile=True):
    ctx=b.new_context(viewport={'width':w,'height':h},is_mobile=mobile,has_touch=mobile); pg=ctx.new_page(); errs=[]
    pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.route('**/version.json*',lambda r:r.abort()); pg.route('**/index.html',lambda r:r.fulfill(status=200,content_type='text/html',body=src))
    pg.route('**/*supabase.co/**',lambda r:r.abort())
    pg.goto('file:///x/index.html') if False else pg.goto('http://localhost:8773/index.html')
    pg.evaluate("localStorage.clear()"); pg.reload(); pg.wait_for_timeout(300)
    pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')
    return pg,errs
with sync_playwright() as p:
    b=p.chromium.launch()
    pg,errs=mk(b,375,780)
    pg.evaluate("S.guideSeen={coach:true,admin:true,u1:true}; S.me='coach'; ui.tab='today'; render()"); pg.wait_for_timeout(200)
    check('coach Today has Announcements button','Announcements' in pg.inner_text('#main'))
    pg.click('[data-act=annmgr]'); pg.wait_for_timeout(200); check('manager opens empty','Nothing posted yet' in pg.inner_text('#sheetIn'))
    pg.click('[data-act=annnew]'); pg.wait_for_timeout(200)
    pg.set_input_files('#ann-photo','/tmp/promo.jpg'); pg.wait_for_timeout(600)
    info=pg.evaluate("ui.annImg ? {t:ui.annImg.url.slice(0,22), n:ui.annImg.blob.size} : null"); check('image shrunk to jpeg <450KB',info and info['t'].startswith('data:image/jpeg') and info['n']<450e3,info)
    check('title capped at 32', pg.evaluate("document.getElementById('ann-title').maxLength")==32)
    pg.fill('#ann-title','FRIEND WEEK: TRAIN FREE W/ A BUDDY!!'); pg.fill('#ann-body','Bring a friend to any class this week and they train on us. No catch.'); pg.fill('#ann-url','http://bad.com'); pg.fill('#ann-label','Claim it')
    check('title truncated by field', len(pg.input_value('#ann-title'))<=32)
    pg.screenshot(path=SHOTS+'/form_375.png')
    pg.click('#annform button[type=submit]'); pg.wait_for_timeout(200); check('http link rejected', pg.evaluate("annList().length")==0)
    pg.fill('#ann-url','https://example.com/promo'); pg.click('#annform button[type=submit]'); pg.wait_for_timeout(300)
    check('posted', pg.evaluate("annList().length")==1 and 'Live' in pg.inner_text('#sheetIn'))
    pg.click('[data-act=annhide]') if pg.locator('[data-act=annhide]').count() else None
    pg.evaluate("closeSheet(); S.me='u1'; ui.tab='home'; render()"); pg.wait_for_timeout(300)
    check('member Home shows it','FRIEND WEEK' in pg.inner_text('#main').upper() or 'Friend week' in pg.inner_text('#main'))
    check('link button safe', pg.evaluate("(()=>{const a=document.querySelector('.ann .abtn');return a&&a.target==='_blank'&&/noopener/.test(a.rel)&&a.href==='https://example.com/promo'})()"))
    # hide
    pg.evaluate("S.anns[0].hidden=true; render()"); check('hidden not shown', pg.locator('.ann').count()==0)
    pg.evaluate("S.anns[0].hidden=false; S.anns[0].end=addDays(today(),-1); render()"); check('ended not shown', pg.locator('.ann').count()==0)
    pg.evaluate("S.anns[0].end=''; S.anns[0].start=addDays(today(),2); render()"); check('scheduled not shown', pg.locator('.ann').count()==0)
    pg.evaluate("S.anns[0].start=''; S.anns[0].title='A very long title that keeps going and going on'; S.anns.push({id:'x2',title:'Pure Barre Studio',body:'First class free for BetterMe members',img:'',url:'https://x.co',label:'Visit',start:'',end:'',hidden:false}); render()")
    pg.wait_for_timeout(200)
    # delete test as coach
    pg.evaluate("S.me='coach'; ui.tab='today'; render()"); pg.evaluate("annMgr()"); pg.click('[data-act=annedit]'); pg.wait_for_timeout(200)
    pg.click('[data-act=anndel]'); pg.click('[data-act=anndel2]'); pg.wait_for_timeout(300); check('deleted', pg.evaluate("annList().length")==1)
    # admin cannot manage
    pg.evaluate("closeSheet(); S.me='admin'; ui.tab='schedule'; render()"); check('admin no announcements button','Announcements' not in pg.inner_text('#main'))
    check('no JS errors',not errs,errs)
    pg.close()
    # layouts
    for (w,h,m,tag) in [(320,640,True,'320'),(360,740,True,'360'),(375,780,True,'375'),(390,844,True,'390'),(430,900,True,'430'),(820,1100,True,'tablet'),(1440,900,False,'desk'),(844,390,True,'land')]:
        pg,errs=mk(b,w,h,m)
        pg.evaluate("S.guideSeen={coach:true,admin:true,u1:true}; S.me='u1'; ui.tab='home'; S.anns=[{id:'a',title:'FRIEND WEEK: TRAIN FREE W BUDDY',body:'Bring a friend to any class this week and they train on us.',img:'',url:'https://example.com',label:'Claim your pass',start:'',end:'',hidden:false},{id:'b',title:'New Pure Barre Studio',body:'First class free for members',img:'',url:'',label:'',start:'',end:'',hidden:false}]; render()")
        pg.set_input_files('input[type=file]','/tmp/promo.jpg') if False else None
        # add image via canvas data url
        pg.evaluate("""(()=>{const c=document.createElement('canvas');c.width=1200;c.height=675;const x=c.getContext('2d');x.fillStyle='#c81e28';x.fillRect(0,0,1200,675);x.fillStyle='#fff';x.font='bold 120px sans-serif';x.fillText('PROMO',400,380);S.anns[0].img=c.toDataURL('image/jpeg',.8);render()})()""")
        pg.wait_for_timeout(300)
        ov=pg.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth")
        check(tag+' no sideways scroll',not ov); check(tag+' no errors',not errs,errs)
        bt=pg.evaluate("(()=>{const a=document.querySelector('.ann .abtn').getBoundingClientRect();return a.height>=36})()"); check(tag+' button tappable',bt)
        pg.screenshot(path=f'{SHOTS}/home_{tag}.png'); pg.close()
    b.close()
print('ALL PASS' if all(res) else 'FAILURES', sum(res),'/',len(res)); sys.exit(0 if all(res) else 1)
