import asyncio, os
from playwright.async_api import async_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS=os.environ.get('SHOTS','/tmp/dup_shots'); os.makedirs(SHOTS,exist_ok=True)
res=[]
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)[:300]))
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch()
    src=open(ROOT+'/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1).replace('\n}\n</script>','\n</script>')
    for w,h in ((320,640),(360,740),(375,812),(390,844),(430,932),(768,1024),(1024,768),(1280,800),(1440,900),(1920,1080),(568,320),(844,390)):
      pg=await (await b.new_context(viewport={'width':w,'height':h})).new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html'))
      await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.evaluate("document.getElementById('boot')?.remove(); document.head.insertAdjacentHTML('beforeend','<style>*{animation:none!important;transition:none!important}</style>')")
      ov="document.documentElement.scrollWidth<=innerWidth+1"
      # unit checks
      check(f'{w}: gmail dots/plus same key', await pg.evaluate("mailKey('J.Ane+x@gmail.com')===mailKey('jane@googlemail.com')"))
      check(f'{w}: other domains keep dots', await pg.evaluate("mailKey('a.b@work.com')!==mailKey('ab@work.com')"))
      await pg.evaluate("""(()=>{S.me='coach'; ui.tab='members';
        S.users.push({id:'dj1',name:'Jane Smith',email:'jane@gmail.com',phone:'(555) 111-2222',role:'client',since:today()},{id:'dj2',name:'Jane Smith',email:'jane.work@acme.com',phone:'',role:'client',since:today()},{id:'dj3',name:'Jane S',email:'j.ane@gmail.com',phone:'',role:'client',since:today(),pending:true});
        const c=S.classes.find(c=>!isPast(c)); window.__c=c.id; c.booked.push({u:'dj2',via:'member'}); S.plans['dj2']={id:'founder',start:today(),end:addDays(today(),20)}; ui.mem='dj1'; render(); memberSheet('dj1');})()""")
      await pg.wait_for_timeout(300)
      check(f'{w}: dup card shows', await pg.evaluate("!!document.querySelector('.dupcard')") )
      check(f'{w}: card names same name + same email(gmail)', await pg.evaluate("(()=>{const t=document.querySelector('.dupcard').innerText;return /same name/.test(t)&&/same email/.test(t)})()"))
      check(f'{w}: no sideways scroll', await pg.evaluate(ov))
      await pg.screenshot(path=f'{SHOTS}/card_{w}.png')
      await pg.evaluate("mergeSheet('dj1','dj2')"); await pg.wait_for_timeout(250)
      check(f'{w}: merge sheet no overflow', await pg.evaluate(ov+" && !!document.querySelector('#mergeform')"))
      await pg.screenshot(path=f'{SHOTS}/merge_{w}.png')
      await pg.evaluate("document.querySelector('#mergeform input[value=dj1]').click()")
      await pg.evaluate("document.querySelector('#mergeform button[type=submit]').click()"); await pg.wait_for_timeout(300)
      check(f'{w}: duplicate removed', await pg.evaluate("!S.users.some(u=>u.id==='dj2') && S.users.some(u=>u.id==='dj1')"))
      check(f'{w}: booking + plan moved', await pg.evaluate("S.classes.find(c=>c.id===window.__c).booked.some(b=>b.u==='dj1') && !!S.plans['dj1']"))
      # pending: fix email
      await pg.evaluate("fixEmailSheet('dj3')"); await pg.wait_for_timeout(200)
      await pg.screenshot(path=f'{SHOTS}/fix_{w}.png')
      check(f'{w}: fix sheet no overflow', await pg.evaluate(ov))
      await pg.fill('#fe-email','jane.fixed@acme.com'); await pg.evaluate("document.querySelector('#fixemail button[type=submit]').click()"); await pg.wait_for_timeout(250)
      check(f'{w}: email fixed', await pg.evaluate("S.users.find(u=>u.id==='dj3').email==='jane.fixed@acme.com'"))
      # add-member warning
      await pg.evaluate("addMemberSheet()"); await pg.wait_for_timeout(200)
      await pg.fill('#am-name','Jane Smith'); await pg.fill('#am-email','jane+new@gmail.com'); await pg.fill('#am-phone','5559990000')
      await pg.evaluate("document.querySelector('#addmem button[type=submit]').click()"); await pg.wait_for_timeout(250)
      check(f'{w}: add warns about dup', await pg.evaluate("!!document.getElementById('am-dup') && !S.users.some(u=>u.email==='jane+new@gmail.com')"))
      check(f'{w}: add warning no overflow', await pg.evaluate(ov))
      await pg.screenshot(path=f'{SHOTS}/addwarn_{w}.png')
      await pg.evaluate("document.querySelector('#addmem button[type=submit]').click()"); await pg.wait_for_timeout(250)
      check(f'{w}: add anyway works', await pg.evaluate("S.users.some(u=>u.email==='jane+new@gmail.com')"))
      check(f'{w}: no page errors', not errs, errs)
      await pg.context.close()
    await b.close()
  print(f'{sum(res)}/{len(res)} passed'); raise SystemExit(0 if all(res) else 1)
asyncio.run(main())
