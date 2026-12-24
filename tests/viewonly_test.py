# Webmaster (admin) sees Shop, Challenges and member schedule, view only.
import asyncio, sys
from playwright.async_api import async_playwright
SHOTS = sys.argv[1] if len(sys.argv) > 1 else ''
async def main():
  res=[]
  def check(n,c,x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n, '' if c else str(x)[:300])
  async with async_playwright() as p:
    b=await p.chromium.launch(); pg=await b.new_page(viewport={'width':390,'height':844}); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
    src=open('/home/claude/betterme-beta/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    calls=[]
    async def h(r): calls.append(r.request.url); return await r.fulfill(status=200,content_type='application/json',body='[]')
    await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',h)
    await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(400)
    await pg.evaluate("document.querySelector('#sheet [data-act=close]')?.click()")
    await pg.evaluate("document.querySelector('[data-act=as][data-u=\"admin\"]').click()"); await pg.wait_for_timeout(400); await pg.evaluate("closeSheet()")
    tabs=await pg.evaluate("[...document.querySelectorAll('#nav button')].map(b=>b.dataset.t)")
    check('admin nav has shop and challenges', tabs==['schedule','members','shop','kvideos','chal','site'], tabs)
    check('admin has no sales tab', 'sales' not in tabs)
    # shop
    await pg.evaluate("document.querySelector('#nav [data-t=shop]').click()"); await pg.wait_for_timeout(200)
    sh=await pg.evaluate("({note:!!document.querySelector('#main .vonote'), plans:document.querySelectorAll('#main .cls.pk').length, live:document.querySelectorAll('#main [data-act=checkout]').length, dis:document.querySelectorAll('#main button[disabled]').length})")
    check('shop shows plans with view-only note', sh['note'] and sh['plans']>0, sh)
    check('shop has no working buy buttons', sh['live']==0 and sh['dis']>=sh['plans'], sh)
    await pg.evaluate("document.querySelector('#main button[disabled]').click()"); await pg.wait_for_timeout(200)
    check('disabled buy opens nothing', not await pg.evaluate("sheet.classList.contains('on')"))
    # forced checkout act is blocked
    await pg.evaluate("const x=document.createElement('button');x.dataset.act='checkout';x.dataset.p='dropin';document.body.append(x);x.click();x.remove()"); await pg.wait_for_timeout(200)
    check('checkout action blocked for admin', not await pg.evaluate("sheet.classList.contains('on')"))
    # challenges
    await pg.evaluate("document.querySelector('#nav [data-t=chal]').click()"); await pg.wait_for_timeout(200)
    ch=await pg.evaluate("({note:!!document.querySelector('#main .vonote'), cards:document.querySelectorAll('#main .chcard').length, post:!!document.querySelector('#main [data-act=chnew]')})")
    check('challenges list visible with note, no post button', ch['note'] and ch['cards']>0 and not ch['post'], ch)
    await pg.evaluate("document.querySelector('#main .chcard').click()"); await pg.wait_for_timeout(300)
    cs=await pg.evaluate("({open:sheet.classList.contains('on'), join:!!document.querySelector('#sheet [data-act=chjoin]'), form:!!document.querySelector('#sheet #cmform'), log:!!document.querySelector('#sheet #chlog'), edit:!!document.querySelector('#sheet [data-act=chedit]'), board:!!document.querySelector('#sheet .lbl')})")
    check('challenge sheet opens read only', cs['open'] and not cs['join'] and not cs['form'] and not cs['log'] and not cs['edit'], cs)
    n0=await pg.evaluate("S.challenges.reduce((a,c)=>a+Object.keys(c.entries).length,0)")
    await pg.evaluate("chSheet(S.challenges.find(c=>chStatus(c)!=='past').id)")
    await pg.evaluate("const x=document.createElement('button');x.dataset.act='chjoin';x.dataset.id=S.challenges.find(c=>chStatus(c)!=='past').id;document.body.append(x);x.click();x.remove()"); await pg.wait_for_timeout(200)
    n1=await pg.evaluate("S.challenges.reduce((a,c)=>a+Object.keys(c.entries).length,0)")
    check('join action blocked for admin', n0==n1, (n0,n1))
    await pg.evaluate("closeSheet()")
    # schedule member view
    await pg.evaluate("document.querySelector('#nav [data-t=schedule]').click()"); await pg.wait_for_timeout(200)
    check('schedule has Manage/Member view switch', await pg.evaluate("!!document.querySelector('#main [data-act=sview][data-v=member]') && !!document.querySelector('#main [data-act=addform]')"))
    await pg.evaluate("document.querySelector('#main [data-act=sview][data-v=member]').click()"); await pg.wait_for_timeout(200)
    sv=await pg.evaluate("({note:!!document.querySelector('#main .vonote'), rows:document.querySelectorAll('#main .cls').length, book:document.querySelectorAll('#main [data-act=book]').length, add:!!document.querySelector('#main [data-act=addform]')})")
    if not sv['rows']:
      await pg.evaluate("ui.day=S.classes.filter(c=>!isPast(c)).sort(byWhen)[0].date; render()"); sv=await pg.evaluate("({note:!!document.querySelector('#main .vonote'), rows:document.querySelectorAll('#main .cls').length, book:document.querySelectorAll('#main [data-act=book]').length, add:!!document.querySelector('#main [data-act=addform]')})")
    check('member view shows classes, no working Book', sv['note'] and sv['rows']>0 and sv['book']==0 and not sv['add'], sv)
    nb=await pg.evaluate("S.classes.reduce((a,c)=>a+c.booked.length,0)")
    await pg.evaluate("const c=S.classes.find(c=>!isPast(c)&&count(c)<c.cap);const x=document.createElement('button');x.dataset.act='book';x.dataset.id=c.id;document.body.append(x);x.click();x.remove()"); await pg.wait_for_timeout(200)
    check('book action blocked for admin', nb==await pg.evaluate("S.classes.reduce((a,c)=>a+c.booked.length,0)"))
    await pg.evaluate("document.querySelector('#main [data-act=sview][data-v=manage]').click()"); await pg.wait_for_timeout(200)
    check('back to Manage view', await pg.evaluate("!!document.querySelector('#main [data-act=addform]')"))
    # layout: no sideways scroll, nav fits, at sizes
    await pg.evaluate("ui.day=S.classes.filter(c=>!isPast(c)).sort(byWhen)[0].date; toastEl.classList.remove('on'); const st=document.createElement('style'); st.textContent='*{animation:none!important;transition:none!important}'; document.head.append(st)")
    sizes=[(320,568),(360,780),(375,667),(390,844),(430,932),(768,1024),(1280,800),(844,390)]
    for w,hh in sizes:
      await pg.set_viewport_size({'width':w,'height':hh})
      for t,sv2 in (('schedule','member'),('shop',''),('chal','')):
        await pg.evaluate(f"ui.tab='{t}'; ui.sview='{sv2 or 'manage'}'; render(); document.getElementById('boot')?.remove()"); await pg.wait_for_timeout(120)
        m=await pg.evaluate("({sx:document.documentElement.scrollWidth>innerWidth+1 || mainEl.scrollWidth>mainEl.clientWidth+1, nav:[...document.querySelectorAll('#nav button')].every(b=>{const r=b.getBoundingClientRect();return r.right<=innerWidth+1&&r.left>=-1&&r.width>=36}), small:[...document.querySelectorAll('#main .vonote span')].some(e=>parseFloat(getComputedStyle(e).fontSize)<14)})")
        check(f'{w}x{hh} {t}: no sideways scroll, nav fits, text >=14', not m['sx'] and m['nav'] and not m['small'], m)
        if SHOTS: await pg.screenshot(path=f'{SHOTS}/{t}_{w}x{hh}.png')
      if SHOTS and w in (320,390):
        await pg.evaluate("chSheet(S.challenges.find(c=>chStatus(c)!=='past').id)"); await pg.wait_for_timeout(200)
        await pg.screenshot(path=f'{SHOTS}/chsheet_{w}.png'); await pg.evaluate("document.querySelector('#sheet .in').scrollTop=99999"); await pg.screenshot(path=f'{SHOTS}/chsheet_{w}_end.png'); await pg.evaluate("closeSheet()"); await pg.wait_for_timeout(200)
    # client still can book & buy
    await pg.set_viewport_size({'width':390,'height':844})
    await pg.evaluate("S.me='u1'; ui.tab='shop'; render(); closeSheet()")
    check('client shop buttons still work', await pg.evaluate("document.querySelectorAll('#main [data-act=checkout]').length>0 && !document.querySelector('#main .vonote')"))
    await pg.evaluate("ui.tab='chal'; render()")
    await pg.evaluate("chSheet(S.challenges.find(c=>chStatus(c)!=='past'&&!c.entries.u1)?.id || S.challenges[0].id)")
    check('client challenge sheet keeps comment form', await pg.evaluate("!!document.querySelector('#sheet #cmform')"))
    check('no server calls in demo', not calls, calls)
    check('no page errors', not errs, errs)
    await b.close()
  print('RESULT','PASS' if all(res) else 'FAIL',sum(res),'/',len(res))
asyncio.run(main())
