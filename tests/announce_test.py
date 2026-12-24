import os, sys
from playwright.sync_api import sync_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SHOTS=os.environ.get('SHOTS','/tmp/annshots'); os.makedirs(SHOTS,exist_ok=True)
res=[]
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)))
src=open(ROOT+'/join/index.html').read().replace('<script>\n{\n','<script>\n').replace('\n}\n</script>','\n</script>')
def mk(b,w,h,mobile=True):
    ctx=b.new_context(viewport={'width':w,'height':h},is_mobile=mobile,has_touch=mobile); pg=ctx.new_page(); errs=[]
    pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.route('**/version.json*',lambda r:r.abort()); pg.route('**/index.html',lambda r:r.fulfill(status=200,content_type='text/html',body=src))
    pg.route('**/*supabase.co/**',lambda r:r.abort())
    pg.goto('file:///x/join/index.html') if False else pg.goto('http://localhost:8773/join/index.html')
    pg.evaluate("localStorage.clear()"); pg.reload(); pg.wait_for_timeout(300)
    pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')
    return pg,errs
with sync_playwright() as p:
    b=p.chromium.launch()
    pg,errs=mk(b,375,780)
    pg.evaluate("S.guideSeen={coach:true,admin:true,u1:true}; S.me='coach'; ui.tab='today'; render()"); pg.wait_for_timeout(200)
    check('coach Today has Share an update button','Share an update' in pg.inner_text('#main'))
    pg.click('[data-act=msgmenu]'); pg.wait_for_timeout(200); pg.click('[data-act=annmgr]'); pg.wait_for_timeout(200); check('manager opens empty','Nothing posted yet' in pg.inner_text('#sheetIn'))
    pg.click('[data-act=annnew]'); pg.wait_for_timeout(200)
    pg.set_input_files('#ann-photo','/tmp/promo.jpg'); pg.wait_for_timeout(600)
    info=pg.evaluate("ui.annImg ? {t:ui.annImg.url.slice(0,22), n:ui.annImg.blob.size} : null"); check('image shrunk to jpeg <450KB',info and info['t'].startswith('data:image/jpeg') and info['n']<450e3,info)
    check('title capped at 32', pg.evaluate("document.getElementById('ann-title').maxLength")==32)
    pg.fill('#ann-title','FRIEND WEEK: TRAIN FREE W/ A BUDDY!!'); pg.fill('#ann-body','Bring a friend to any class this week and they train on us. No catch.'); pg.fill('#ann-url','http://bad.com'); pg.fill('#ann-label','Claim it')
    check('title truncated by field', len(pg.input_value('#ann-title'))<=32)
    pg.screenshot(path=SHOTS+'/form_375.png')
    pg.click('#annform button[type=submit]'); pg.wait_for_timeout(200); check('http link rejected', pg.evaluate("annList().length")==0)
    pg.fill('#ann-url','https://example.com/promo'); pg.click('#annform button[type=submit]'); pg.wait_for_timeout(300)
    check('posted', pg.evaluate("annList().length")==1 and 'Showing now' in pg.inner_text('#sheetIn') and 'Only one announcement shows at a time' in pg.inner_text('#sheetIn'))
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
    pg.evaluate("S.me='coach'; closeSheet(); S.anns=[{id:'n1',title:'Newer',body:'',img:'',url:'',label:'',start:'',end:'',hidden:false},{id:'o1',title:'Older',body:'',img:'',url:'',label:'',start:'',end:'',hidden:false}]; annMgr()"); pg.wait_for_timeout(150)
    tx=pg.inner_text('#sheetIn'); check('newest shows, older marked replaced', 'Showing now' in tx and 'Replaced by a newer one' in tx, tx[:300])
    pg.evaluate("S.anns[0].hidden=true; S.me='u1'; ui.tab='home'; closeSheet(); render()"); pg.wait_for_timeout(150)
    check('hiding newest brings the older back', 'Older' in pg.locator('.annsec').inner_text())
    # admin cannot manage
    pg.evaluate("closeSheet(); S.me='admin'; ui.tab='schedule'; render()"); check('admin no announcements button','Announcements' not in pg.inner_text('#main'))
    check('no JS errors',not errs,errs)
    pg.close()
    # layouts
    def mkimg(w,h,col):
        return "(()=>{const c=document.createElement('canvas');c.width=%d;c.height=%d;const x=c.getContext('2d');x.fillStyle='%s';x.fillRect(0,0,%d,%d);x.fillStyle='#fff';x.lineWidth=14;x.strokeStyle='#fff';x.strokeRect(7,7,%d,%d);x.font='bold %dpx sans-serif';x.fillText('POSTER',%d,%d);return c.toDataURL('image/jpeg',.8)})()"%(w,h,col,w,h,w-14,h-14,max(30,w//8),w//10,h//2)
    A=[{'id':'a','title':'FRIEND WEEK: TRAIN FREE W BUDDY','body':'Bring a friend to any class this week and they train on us.','url':'https://example.com','label':'Claim your pass'},
       {'id':'b','title':'New Pure Barre Studio','body':'First class free for members','url':'','label':''},
       {'id':'c','title':'Holiday hours','body':'No classes Dec 24-25','url':'','label':''}]
    sizes=[(320,640,True,'320'),(360,740,True,'360'),(375,780,True,'375'),(390,844,True,'390'),(430,900,True,'430'),(820,1100,True,'tablet'),(1024,768,False,'1024'),(1280,800,False,'1280'),(1440,900,False,'1440'),(1920,1080,False,'1920'),(844,390,True,'land')]
    for (w,h,m,tag) in sizes:
        pg,errs=mk(b,w,h,m)
        imgs=[pg.evaluate(mkimg(1600,700,'#c81e28')),pg.evaluate(mkimg(800,1200,'#1e5ac8')),pg.evaluate(mkimg(1000,1000,'#28a05a'))]
        for n in (0,1,2,3):
            anns=[dict(x,img=(imgs[i] if i!=1 or n==3 and False else imgs[i]) if i!=1 else '',start='',end='',hidden=False) for i,x in enumerate(A[:n])]
            pg.evaluate("a=>{S.guideSeen={coach:true,admin:true,u1:true}; S.me='u1'; ui.tab='home'; S.anns=a; render(); document.getElementById('main').scrollTop=0}",anns); pg.wait_for_timeout(200)
            t=f'{tag} n{n}'
            if n==0: check(t+' no section when empty', pg.locator('.annsec').count()==0 and 'Announcements' not in pg.inner_text('#main')); continue
            check(t+' only one announcement shows (newest)', pg.locator('.annsec .ann').count()==1)
            check(t+' section title', pg.locator('.annsec .lbl').inner_text().strip()=='Announcements')
            wk=pg.evaluate("""(()=>{const m=document.getElementById('main');const card=m.querySelector('.hcols .card');const days=m.querySelector('.hcols .days');const sec=m.querySelector('.annsec');const r=e=>e.getBoundingClientRect();const wide=innerWidth>=700&&innerWidth<1024; return [!!days, (card.compareDocumentPosition(days)&4)>0, (days.compareDocumentPosition(sec)&4)>0, wide||r(days).bottom<=r(sec).top+1]})()""")
            check(t+' This week above announcements, below class box', all(wk), wk)
            order=pg.evaluate("""(()=>{const m=document.getElementById('main');const h=[...m.querySelectorAll('*')];const ti=h.findIndex(e=>/locked in|Ready to/.test(e.textContent)&&e.children.length<3);const card=m.querySelector('.hcols .card');const sec=m.querySelector('.annsec');const tb=[...m.querySelectorAll('h1,.ttl,.hd')].find(e=>/locked in|Ready to/.test(e.textContent));return tb&&card&&sec?[tb.getBoundingClientRect().bottom<=card.getBoundingClientRect().top+1, (card.getBoundingClientRect().bottom<=sec.getBoundingClientRect().top+1||sec.getBoundingClientRect().left>=card.getBoundingClientRect().right-1), (card.compareDocumentPosition(sec)&4)>0]:null})()""")
            check(t+' heading above class box, announcements below', order and all(order), order)
            check(t+' no sideways scroll', not pg.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth"))
            bx=pg.evaluate("[...document.querySelectorAll('.ann .annm')].map(e=>{const r=e.getBoundingClientRect();return [Math.round(r.width),Math.round(r.height)]})")
            check(t+' media boxes same ratio, images fit inside', all(abs(w_/h_-4/3)<0.02 for w_,h_ in bx) and pg.evaluate("[...document.querySelectorAll('.ann .annm img')].every(i=>{const b=i.getBoundingClientRect(),p=i.parentElement.getBoundingClientRect();return b.width<=p.width+1&&b.height<=p.height+1&&getComputedStyle(i).objectFit==='contain'})"), bx)
            if n==1: check(t+' button tappable', pg.evaluate("document.querySelector('.ann .abtn').getBoundingClientRect().height>=36"))
            pg.evaluate("(()=>{const s=document.querySelector('.annsec');const m=document.getElementById('main');m.scrollTop=Math.max(0,s.offsetTop-m.offsetTop-260);window.scrollTo(0,Math.max(0,s.getBoundingClientRect().top+scrollY-260))})()")
            pg.wait_for_timeout(100); pg.screenshot(path=f'{SHOTS}/home_{tag}_n{n}.png')
        check(tag+' no errors',not errs,errs); pg.close()
    # lightbox: poster opens large, closes by X, backdrop and Escape
    for (w,h,m,tag) in [(375,780,True,'lb375'),(1440,900,False,'lb1440')]:
        pg,errs=mk(b,w,h,m)
        pg.evaluate("a=>{S.guideSeen={coach:true,admin:true,u1:true}; S.me='u1'; ui.tab='home'; S.anns=a; render()}",[{'id':'a','title':'Portrait poster','body':'tap me','img':pg.evaluate(mkimg(800,1200,'#1e5ac8')),'url':'','label':'','start':'','end':'','hidden':False}]); pg.wait_for_timeout(200)
        pg.click('.ann .annm'); pg.wait_for_timeout(200)
        r=pg.evaluate("(()=>{const b=document.getElementById('annbox');if(!b)return null;const i=b.querySelector('img').getBoundingClientRect();return {w:i.width,h:i.height,fit:i.right<=innerWidth&&i.bottom<=innerHeight&&i.left>=0&&i.top>=0,x:!!b.querySelector('.x')}})()")
        check(tag+' lightbox opens, fits screen', r and r['fit'] and r['x'], r)
        check(tag+' lightbox shows image larger than the card thumb', r and r['h']>pg.evaluate("document.querySelector('.ann .annm').getBoundingClientRect().height")-1, r)
        pg.screenshot(path=f'{SHOTS}/lightbox_{tag}.png')
        pg.click('#annbox .x'); check(tag+' X closes', pg.locator('#annbox').count()==0)
        pg.click('.ann .annm'); pg.mouse.click(5,h//2); pg.wait_for_timeout(100); check(tag+' backdrop closes', pg.locator('#annbox').count()==0)
        pg.click('.ann .annm'); pg.keyboard.press('Escape'); pg.wait_for_timeout(100); check(tag+' Escape closes', pg.locator('#annbox').count()==0)
        check(tag+' no errors', not errs, errs); pg.close()
    b.close()
print('ALL PASS' if all(res) else 'FAILURES', sum(res),'/',len(res)); sys.exit(0 if all(res) else 1)
