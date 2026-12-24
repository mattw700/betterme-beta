# View as / open app must show bookings made after load. Run from repo root: python3 tests/viewas_fresh_test.py (needs http.server on 8769)
import asyncio, json, os, datetime
from playwright.async_api import async_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SU='55555555-5555-5555-5555-555555555555'; CO='44444444-4444-4444-4444-444444444444'; CL='33333333-3333-3333-3333-333333333333'
PROF=[{'id':SU,'name':'Super','email':'super@bettermefitness.app','phone':'','role':'admin','avatar':None,'super_user':True},
 {'id':CO,'name':'Kwan','email':'k@x.com','phone':'','role':'coach','avatar':None,'super_user':False},
 {'id':CL,'name':'Pat Client','email':'p@x.com','phone':'','role':'client','avatar':None,'super_user':False}]
T=(datetime.datetime.utcnow()+datetime.timedelta(days=1)).strftime('%Y-%m-%dT11:00:00+00:00')
async def main():
  res=[]
  def check(n,c,x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n,'' if c else str(x)[:300])
  src=open(ROOT+'/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
  k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
  async with async_playwright() as p:
    b=await p.chromium.launch(executable_path=os.environ.get('CHROME') or None, args=['--no-sandbox'])
    for w,hh in ((320,640),(375,812),(430,932),(820,1180),(1024,768),(1280,800),(1920,1080),(844,390)):
      st={'booked':False}
      pg=await b.new_page(viewport={'width':w,'height':hh}); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
      await pg.add_init_script("const _si=window.setInterval; window.setInterval=(f,t)=>_si(f,t===45000?400:t);")
      async def h(r):
        u=r.request.url; J=lambda x:r.fulfill(status=200,content_type='application/json',body=json.dumps(x))
        if 'grant_type=password' in u: return await J({'access_token':'a','refresh_token':'r','expires_in':3600,'user':{'id':SU,'email':'super@bettermefitness.app'}})
        if '/auth/v1/user' in u: return await J({'id':SU,'email':'super@bettermefitness.app'})
        if '/rest/v1/profiles' in u: return await J([PROF[0]] if 'id=eq.'+SU in u else PROF)
        if '/rest/v1/locations' in u: return await J([{'id':'L1','name':'BetterMe','address':'x','lat':None,'lng':None,'is_main':True}])
        if '/rest/v1/classes' in u: return await J([{'id':'c0','starts_at':T,'name':'Morning Workout','cap':10,'location_id':'L1','note':None}])
        if '/rest/v1/bookings' in u: return await J([{'class_id':'c0','user_id':CL,'via':'member','guest_name':None,'no_show_at':None,'checked_in_at':None}] if st['booked'] else [])
        if '/rpc/class_counts' in u: return await J([{'class_id':'c0','booked':1 if st['booked'] else 0}])
        if '/rest/v1/business_settings' in u: return await J([{'rules':{'cap':10,'ahead':60,'cutoff':0,'credit':'vagaro','trialOnce':True,'founderOff':25,'biz':'BetterMe Fitness','email':'','phone':''},'prices':{}}])
        return await J([])
      await pg.route('**/version.json*',lambda r:r.abort())
      await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html'))
      await pg.route('**/*.supabase.co/**',h)
      await pg.goto('http://localhost:8769/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.evaluate("document.getElementById('boot')&&document.getElementById('boot').remove()")
      await pg.evaluate("location.hash='#super'"); await pg.wait_for_timeout(400)
      await pg.fill('#sp-pw','good-pw'); await pg.click('#superlogin button[type=submit]'); await pg.wait_for_timeout(1000)
      # someone books AFTER the app loaded
      st['booked']=True
      await pg.evaluate("document.getElementById('boot')&&document.getElementById('boot').remove()")
      await pg.wait_for_timeout(1300)  # background refresh
      n=await pg.evaluate("S.classes.reduce((a,c)=>a+c.booked.length+c.extra,0)")
      check(f'{w}: open app picks up a new booking by itself', n==1, n)
      st['booked']=False; await pg.evaluate("hydrate(true)"); await pg.wait_for_timeout(300)
      st['booked']=True
      await pg.click('.vasbtn'); await pg.wait_for_timeout(300)
      await pg.click('[data-act=viewas][data-u="'+CL+'"]'); await pg.wait_for_timeout(900)
      txt=await pg.evaluate("document.getElementById('main').innerText")
      check(f'{w}: View as member shows the booked class', 'Morning Workout' in txt and 'No class booked' not in txt, txt[:120])
      await pg.screenshot(path=f'/tmp/va_member_{w}.png')
      check(f'{w}: no sideways scroll', not await pg.evaluate("document.documentElement.scrollWidth>innerWidth+1"))
      st['booked']=False; await pg.evaluate("hydrate(true)"); await pg.wait_for_timeout(300); st['booked']=True
      await pg.click('.vasbtn'); await pg.wait_for_timeout(300)
      await pg.click('[data-act=viewas][data-u=coach]'); await pg.wait_for_timeout(900)
      await pg.evaluate("document.querySelector('[data-act=tab][data-t=schedule]').click()"); await pg.wait_for_timeout(300)
      await pg.evaluate("ui.day=S.classes[0].date; render()"); await pg.wait_for_timeout(300)
      txt=await pg.evaluate("document.getElementById('main').innerText")
      check(f'{w}: View as coach counts the booking', '1 / 10' in txt or 'Pat' in txt, txt[:200])
      await pg.screenshot(path=f'/tmp/va_coach_{w}.png')
      check(f'{w}: no page errors', not errs, errs)
      await pg.close()
    await b.close()
  print('ALL PASS' if all(res) else 'FAILURES', sum(res),'/',len(res))
asyncio.run(main())
