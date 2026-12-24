# temporary super user: #super password screen, View as switcher, view-only guards. Run from repo root: python3 tests/super_test.py
import asyncio, json, os
from playwright.async_api import async_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SU='55555555-5555-5555-5555-555555555555'; CO='44444444-4444-4444-4444-444444444444'; CL='33333333-3333-3333-3333-333333333333'
PROF=[{'id':SU,'name':'Super','email':'super@bettermefitness.app','phone':'','role':'admin','avatar':None,'super_user':True},
 {'id':CO,'name':'Kwan','email':'k@x.com','phone':'','role':'coach','avatar':None,'super_user':False},
 {'id':CL,'name':'Pat Client','email':'p@x.com','phone':'','role':'client','avatar':None,'super_user':False}]
async def main():
  res=[]
  def check(n,c,x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n,'' if c else str(x)[:300])
  src=open(ROOT+'/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
  k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
  async with async_playwright() as p:
    b=await p.chromium.launch()
    for w,hh in ((320,640),(375,812),(430,932),(820,1180),(1280,800)):
      pg=await b.new_page(viewport={'width':w,'height':hh}); errs=[]; calls=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
      async def h(r):
        u=r.request.url; calls.append(r.request.method+' '+u.split('supabase.co')[1][:70]); J=lambda x:r.fulfill(status=200,content_type='application/json',body=json.dumps(x))
        if 'grant_type=password' in u:
          body=json.loads(r.request.post_data)
          if body['password']!='good-pw' or body['email']!='super@bettermefitness.app': return await r.fulfill(status=400,content_type='application/json',body=json.dumps({'msg':'Invalid login credentials'}))
          return await J({'access_token':'a','refresh_token':'r','expires_in':3600,'user':{'id':SU,'email':'super@bettermefitness.app'}})
        if '/auth/v1/user' in u: return await J({'id':SU,'email':'super@bettermefitness.app'})
        if '/rest/v1/profiles' in u: return await J([PROF[0]] if 'id=eq.'+SU in u else PROF)
        if '/rest/v1/locations' in u: return await J([{'id':'L1','name':'BetterMe','address':'x','lat':None,'lng':None,'is_main':True}])
        if '/rest/v1/classes' in u: return await J([{'id':'c0','starts_at':'2026-12-08T11:00:00+00:00','name':'Morning Workout','cap':10,'location_id':'L1','note':None}])
        if '/rest/v1/business_settings' in u: return await J([{'rules':{'cap':10,'ahead':60,'cutoff':0,'credit':'vagaro','trialOnce':True,'founderOff':25,'biz':'BetterMe Fitness','email':'','phone':''},'prices':{}}])
        if '/rpc/' in u: return await J([])
        return await J([])
      await pg.route('**/version.json*',lambda r:r.abort())
      await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html'))
      await pg.route('**/*.supabase.co/**',h)
      await pg.goto('http://localhost:8769/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.evaluate("document.getElementById('boot')&&document.getElementById('boot').remove()")
      check(f'{w}: normal login has no password field and no super link', await pg.locator('#superlogin').count()==0 and 'super' not in (await pg.inner_html('#main')).lower())
      await pg.evaluate("location.hash='#super'"); await pg.wait_for_timeout(400)
      check(f'{w}: #super opens password-only form', await pg.locator('#superlogin input').count()==1 and await pg.locator('#superlogin input[type=password]').count()==1)
      await pg.screenshot(path=f'/tmp/super_form_{w}.png')
      await pg.fill('#sp-pw','wrong'); await pg.click('#superlogin button[type=submit]'); await pg.wait_for_timeout(500)
      check(f'{w}: wrong password stays signed out', await pg.evaluate("!sb.sess() && !S.me"))
      await pg.fill('#sp-pw','good-pw'); await pg.click('#superlogin button[type=submit]'); await pg.wait_for_timeout(1200)
      info=await pg.evaluate("({me:S.me, role:me()&&me().role, sup:!!superReal(), tab:ui.tab, btn:!!document.querySelector('.vasbtn')})")
      check(f'{w}: signed in as super (admin role, View as button)', info['me']=='super' and info['role']=='admin' and info['sup'] and info['btn'], info)
      await pg.wait_for_timeout(3500); await pg.screenshot(path=f'/tmp/super_web_{w}.png')
      ov=await pg.evaluate("document.documentElement.scrollWidth>innerWidth+1")
      check(f'{w}: no sideways scroll', not ov)
      await pg.click('.vasbtn'); await pg.wait_for_timeout(300); await pg.screenshot(path=f'/tmp/super_sheet_{w}.png')
      check(f'{w}: switcher lists webmaster, coach, member', await pg.locator('[data-act=viewas]').count()==3)
      await pg.click('[data-act=viewas][data-u=coach]'); await pg.wait_for_timeout(500)
      check(f'{w}: viewing as coach, full access (not look-only)', await pg.evaluate("me().role==='coach' && !viewingAs() && !viewOnly() && ui.tab==='today'"))
      await pg.screenshot(path=f'/tmp/super_coach_{w}.png')
      await pg.evaluate("document.querySelector('[data-act=tab][data-t=schedule]').click()"); await pg.wait_for_timeout(300)
      await pg.evaluate("(()=>{const b=document.createElement('button');b.dataset.act='rules';document.body.appendChild(b);b.click();b.remove();})()"); await pg.wait_for_timeout(300)
      check(f'{w}: coach actions open (rules sheet)', await pg.locator('#sheet.on, .sheet.on').count()>0 and not await pg.evaluate("/View only/.test(document.getElementById('toast')?.textContent||'')"))
      await pg.evaluate("closeSheet()")
      check(f'{w}: webmaster view is not look-only', await pg.evaluate("(S.me='super', render(), !viewOnly())"))
      await pg.click('.vasbtn'); await pg.wait_for_timeout(300)
      await pg.click('[data-act=viewas][data-u="'+CL+'"]'); await pg.wait_for_timeout(500)
      check(f'{w}: viewing as member, no waiver prompt', await pg.evaluate("me().role==='client' && viewingAs()") and await pg.locator('#sign').count()==0)
      await pg.screenshot(path=f'/tmp/super_member_{w}.png')
      await pg.evaluate("(()=>{const b=document.createElement('button');b.dataset.act='book';b.dataset.id='c0';document.body.appendChild(b);b.click();b.remove();})()"); await pg.wait_for_timeout(300)
      check(f'{w}: booking blocked as member', not any('book_class' in c for c in calls), calls[-4:])
      check(f'{w}: password never written to storage', 'good-pw' not in await pg.evaluate("JSON.stringify(localStorage)"))
      check(f'{w}: no page errors', not errs, errs)
      await pg.close()
    await b.close()
  print('ALL PASS' if all(res) else 'FAILURES', sum(res),'/',len(res))
asyncio.run(main())
