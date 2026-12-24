import asyncio, json
from playwright.async_api import async_playwright
UID='33333333-3333-3333-3333-333333333333'; CID='44444444-4444-4444-4444-444444444444'
def mk(role):
    st={'booked':[], 'calls':[], 'signed':False}
    cls=[{'id':'c%d'%i,'starts_at':'2026-12-%02dT11:00:00+00:00'%(8+i),'name':'Morning Workout','cap':10,'location_id':'L1','note':None} for i in range(3)]
    async def h(r):
        u=r.request.url; m=r.request.method; st['calls'].append(m+' '+u.split('supabase.co')[1][:60]); J=lambda b:r.fulfill(status=200,content_type='application/json',body=json.dumps(b))
        if '/auth/v1/verify' in u: return await J({'access_token':'a','refresh_token':'r','expires_in':3600,'user':{'id':UID if role=='client' else CID,'email':'t@x.com'}})
        if '/rest/v1/profiles' in u: return await J([{'id':UID,'name':'Pat Client','email':'t@x.com','phone':'','role':'client','avatar':None}] + ([{'id':CID,'name':'Kwan','email':'k@x.com','phone':'','role':'coach','avatar':None}] if role!='client' else []) if role=='client' else [{'id':CID,'name':'Kwan Sadler','email':'k@x.com','phone':'','role':'coach','avatar':None},{'id':UID,'name':'Pat Client','email':'t@x.com','phone':'','role':'client','avatar':None}])
        if '/rest/v1/classes' in u: return await J(cls)
        if '/rest/v1/locations' in u: return await J([{'id':'L1','name':'BetterMe Fitness','address':'15691 FM 423','lat':None,'lng':None,'is_main':True}])
        if '/rest/v1/bookings' in u: return await J([{'class_id':'c0','user_id':UID,'via':'member','guest_name':None}] if st['booked'] else [])
        if '/rpc/class_counts' in u: return await J([{'class_id':'c0','booked':(1 if st['booked'] else 0)+3},{'class_id':'c1','booked':10}])
        if '/rpc/book_class' in u: st['booked'].append(1); return await J({'ok':True})
        if '/rpc/cancel_booking' in u: st['booked'].clear(); return await J({'ok':True})
        if '/rest/v1/plans' in u: return await J([{'user_id':UID,'plan_id':'founder','starts_on':'2026-12-01','ends_on':'2027-01-01','credits':None}])
        if '/rest/v1/signatures' in u:
            if m=='POST': st['signed']=True; return await r.fulfill(status=201,body='')
            if role=='coach' and 'user_id=eq.' not in u: return await J([{'user_id':UID,'doc':d,'version':'1.0','signed_at':'2026-12-05T10:00:00+00:00','signed_name':'Pat Client'} for d in ('waiver','terms','privacy')])
            return await J([{'doc':d,'version':'1.0','signed_at':'2026-12-05T10:00:00+00:00','signed_name':'Pat Client'} for d in ('waiver','terms','privacy')] if st['signed'] else [])
        if '/rest/v1/business_settings' in u: return await J([{'rules':{'cap':10,'ahead':60,'cutoff':0,'credit':'vagaro','trialOnce':True,'founderOff':25,'biz':'BetterMe Fitness','email':'','phone':''},'prices':{'founder':9900,'pack12':9500}}])
        if '/rest/v1/notices' in u or '/rest/v1/videos' in u: return await J([])
        return await J({})
    return st,h
async def main():
  res=[]; 
  def check(n,c,x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n, '' if c else str(x)[:300])
  async with async_playwright() as p:
    b=await p.chromium.launch(); 
    src=open('/home/user/betterme-beta/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    for role in ('client','coach'):
      pg=await b.new_page(viewport={'width':390,'height':844}); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
      st,h=mk(role)
      await pg.route('**/version.json*',lambda r:r.abort())
      await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html'))
      await pg.route('**/*.supabase.co/**',h)
      await pg.goto('http://localhost:8769/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.evaluate("ui.pendingSignup=null; sb.keep({at:'a',rt:'r',exp:Date.now()+3e6,uid:'%s',email:'t@x.com'}); finishLogin('t@x.com')"%(UID if role=='client' else CID)); await pg.wait_for_timeout(900)
      info=await pg.evaluate("({me:S.me, role:me().role, users:S.users.length, cls:S.classes.length, c0:S.classes[0]&&{d:S.classes[0].date,t:S.classes[0].time,extra:S.classes[0].extra,n:count(S.classes[0])}, plan:S.plans[S.me]&&S.plans[S.me].id, sample:S.users.some(u=>u.sample), ahead:R('ahead')})")
      print(role,info)
      check(role+': signed in as a '+role, info['role']==role and (info['me']==('coach' if role=='coach' else UID)))
      check(role+': 3 classes loaded, 5 AM Central', info['cls']==3 and info['c0']['t']=='05:00' and info['c0']['d']=='2026-12-08', info)
      check(role+': no demo users', not info['sample'])
      check(role+': spots counted without names', info['c0']['n']==3, info)
      if role=='client':
        check('client: phone prompt appears first (no phone on file)', await pg.locator('#editacct').count()==1 and await pg.locator('#sign').count()==0)
        await pg.fill('#ea-phone','4695550123'); await pg.evaluate("document.querySelector('#editacct').requestSubmit()"); await pg.wait_for_timeout(700)
        check('client: after the phone is saved, the waiver prompt appears (not signed yet)', await pg.locator('#sign').count()==1)
        await pg.evaluate("document.querySelector('#sign') && closeSheet()")
        await pg.evaluate("ui.afterSign=null; S.me && book(findCls('c0'))"); await pg.wait_for_timeout(400)
        check('client: waiver form opens before booking', await pg.locator('#sign').count()==1)
        await pg.evaluate("document.querySelector('#sg-w, [name=w]').checked=true; document.querySelector('[name=t]').checked=true; document.getElementById('sg-name').value='Pat Client'; document.querySelector('#sign').requestSubmit()"); await pg.wait_for_timeout(900)
        check('client: signature saved and booking made', st['signed'] and any('book_class' in c for c in st['calls']) and len(st['booked'])==1, st['calls'][-8:])
        check('client: now booked in class 1', await pg.evaluate("findCls('c0').booked.some(b=>b.u===S.me)"))
        await pg.evaluate("cancel(findCls('c0'))"); await pg.wait_for_timeout(700)
        check('client: cancel goes to the database', any('cancel_booking' in c for c in st['calls']) and not await pg.evaluate("findCls('c0').booked.some(b=>b.u===S.me)"))
        await pg.evaluate("S.me && (ui.tab='shop'); render()"); await pg.evaluate("grant && 0"); 
        await pg.evaluate("document.dispatchEvent(new Event('x'))")
      else:
        check('coach: sees the client in roster data', await pg.evaluate("S.users.some(u=>u.name==='Pat Client')"))
        check('coach: members list knows the client signed the waiver', await pg.evaluate("signed(%r)"%UID) and 'Waiver not signed' not in await pg.evaluate("kMembers()"))
      check(role+': no page errors', not errs, errs)
      await pg.evaluate("document.querySelector('[data-act=signout]') ? 0 : 0")
      await pg.close()
    await b.close()
  print('RESULT', 'PASS' if all(res) else 'FAIL', sum(res), '/', len(res))
asyncio.run(main())
