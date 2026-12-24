import asyncio, json, os, re
from playwright.async_api import async_playwright
UID='55555555-5555-5555-5555-555555555555'; SHOTS=os.environ.get('SHOTS')
SRC=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','join/index.html'),encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
k=SRC.rindex('\n}\n</script>'); SRC=SRC[:k]+'\n</script>'+SRC[k+len('\n}\n</script>'):]
async def main():
  res=[]
  def check(n,c,x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n, '' if c else str(x)[:300])
  async with async_playwright() as p:
    b=await p.chromium.launch()
    for w,hh in [(320,640),(375,812),(430,932),(820,1180),(1280,800)]:
      pg=await b.new_page(viewport={'width':w,'height':hh}); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
      state={'user':{'id':UID,'email':'old@x.com','new_email':'new@x.com'}}
      async def h(r):
        u=r.request.url
        if '/auth/v1/user' in u: return await r.fulfill(status=200,content_type='application/json',body=json.dumps(state['user']))
        if 'profiles' in u: return await r.fulfill(status=200,content_type='application/json',body=json.dumps([{'id':UID,'name':'Matt','email':'old@x.com','phone':'','role':'client','avatar':None}]))
        return await r.fulfill(status=200,content_type='application/json',body='[]' if 'rest/v1' in u else '{}')
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=SRC,content_type='text/html')); await pg.route('**/*.supabase.co/**',h)
      await pg.goto('http://localhost:8770/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.evaluate("document.getElementById('boot')?.remove(); S.users=[{id:'c',uid:'%s',name:'Matt',email:'old@x.com',role:'client',live:true}]; S.me='c'; ui.tab='profile'; sb.keep({at:'a',rt:'r',exp:Date.now()+3e6,uid:'%s',email:'old@x.com'}); closeSheet(); render()"%(UID,UID))
      await pg.evaluate("hydrate(true)"); await pg.wait_for_timeout(500)
      t=await pg.evaluate("document.body.innerText")
      check(f'{w}: pending shown', 'Waiting for confirmation: new@x.com' in t, t[:200])
      state['user']={'id':UID,'email':'new@x.com'}
      await pg.evaluate("hyAt=0"); await pg.evaluate("hydrate(true)"); await pg.wait_for_timeout(500)
      t=await pg.evaluate("document.body.innerText")
      check(f'{w}: new email shown, no pending', 'new@x.com' in t and 'old@x.com' not in t and 'Waiting for' not in t, t[:300])
      check(f'{w}: no sideways scroll', await pg.evaluate("document.documentElement.scrollWidth<=innerWidth"))
      if SHOTS:
        state['user']={'id':UID,'email':'old@x.com','new_email':'new@x.com'}; await pg.evaluate("hydrate(true)"); await pg.wait_for_timeout(400)
        await pg.evaluate('closeSheet()'); await pg.wait_for_timeout(300); await pg.screenshot(path=f'{SHOTS}/pending_{w}.png')
      await pg.evaluate("editSheet('c')"); await pg.wait_for_timeout(300)
      check(f'{w}: edit sheet explains both emails', 'old and your new address' in await pg.evaluate("document.querySelector('#editacct').innerText"))
      check(f'{w}: no page errors', not errs, errs)
      await pg.close()
    # landing flows
    for name,hash_,exp in [('message','#message=Confirmation+link+accepted','One more step'),('error','#error=access_denied&error_code=otp_expired','did not work'),('done','#access_token=a&refresh_token=r&expires_in=3600&type=email_change','Email confirmed')]:
      pg=await b.new_page(viewport={'width':390,'height':844})
      async def h(r):
        u=r.request.url
        if '/auth/v1/user' in u: return await r.fulfill(status=200,content_type='application/json',body=json.dumps({'id':UID,'email':'new@x.com'}))
        if 'profiles' in u: return await r.fulfill(status=200,content_type='application/json',body=json.dumps([{'name':'Matt','email':'old@x.com','phone':'','role':'client','avatar':None}]))
        return await r.fulfill(status=200,content_type='application/json',body='[]' if 'rest/v1' in u else '{}')
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=SRC,content_type='text/html')); await pg.route('**/*.supabase.co/**',h)
      await pg.goto('http://localhost:8770/join/index.html?x=1'); await pg.evaluate("localStorage.clear()")
      await pg.goto('http://localhost:8770/join/index.html'+hash_); await pg.wait_for_timeout(1500)
      await pg.evaluate("document.getElementById('boot')?.remove()")
      t=await pg.evaluate("document.querySelector('#sheet').innerText")
      check('landing '+name, exp in t, t)
      if SHOTS: await pg.screenshot(path=f'{SHOTS}/landing_{name}.png')
      await pg.close()
    await b.close()
  print('RESULT','PASS' if all(res) else 'FAIL',sum(res),'/',len(res))
asyncio.run(main())
