import asyncio, json
from playwright.async_api import async_playwright
async def main():
  res=[]
  def check(n,c,x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n, '' if c else str(x)[:300])
  async with async_playwright() as p:
    b=await p.chromium.launch(); pg=await b.new_page(viewport={'width':390,'height':844}); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
    src=open('/home/claude/betterme-beta/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    calls=[]
    async def h(r):
      u=r.request.url; calls.append((r.request.method,u.split('supabase.co')[1][:50],r.request.post_data))
      return await r.fulfill(status=200,content_type='application/json',body='[]' if 'rest/v1' in u else '{}')
    await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',h)
    await pg.goto('http://localhost:8770/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
    await pg.evaluate("S.users=[{id:'admin',uid:'55555555-5555-5555-5555-555555555555',name:'Matt',email:'m@x.com',role:'admin',live:true}]; S.me='admin'; ui.tab='site'; sb.keep({at:'a',rt:'r',exp:Date.now()+3e6,uid:'55555555-5555-5555-5555-555555555555',email:'m@x.com'}); closeSheet(); render()")
    await pg.wait_for_timeout(300)
    await pg.evaluate("document.querySelector('[data-act=gotit],#sheet [data-act=close]')?.click()")
    check('webmaster page has an Edit button', await pg.locator('.phcard [data-act=editacct]').count()==1)
    await pg.evaluate("closeSheet()"); await pg.click('.phcard [data-act=editacct]'); await pg.wait_for_timeout(300)
    await pg.fill('#ea-name','Matt W'); await pg.fill('#ea-email','new@x.com'); await pg.click('#editacct button[type=submit]'); await pg.wait_for_timeout(700)
    names=[(m,u) for m,u,_ in calls]
    check('name saved to profile', any(m=='PATCH' and '/profiles?id=eq.5555' in u for m,u in names), names)
    check('email change sent to auth', any(m=='PUT' and u.startswith('/auth/v1/user') for m,u in names), names)
    check('name updated on screen', await pg.evaluate("me().name")=='Matt W')
    await pg.evaluate("codeSheet('a@b.com')"); t=await pg.evaluate("document.querySelector('#sicode').innerText")
    check('code screen mentions only a code', 'link' not in t.lower() and '6-digit code' in t, t)
    check('no page errors', not errs, errs)
    await b.close()
  print('RESULT','PASS' if all(res) else 'FAIL',sum(res),'/',len(res))
asyncio.run(main())
