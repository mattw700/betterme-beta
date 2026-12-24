import asyncio, json
from playwright.async_api import async_playwright
async def main():
  res=[]
  def check(n,c,x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n, '' if c else str(x)[:300])
  async with async_playwright() as p:
    b=await p.chromium.launch(executable_path='/opt/pw-browsers/chromium',args=['--no-sandbox'],); pg=await b.new_page(viewport={'width':390,'height':844}); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
    src=open('/home/user/beta/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    calls=[]
    async def h(r):
      calls.append((r.request.method,r.request.url)); return await r.fulfill(status=200,content_type='application/json',body='[]')
    await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',h)
    await pg.goto('http://localhost:8773/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(400)
    for who,exp in (('coach','Kwan'),('admin',''),('u1','')):
      await pg.evaluate("S.me=null; DB.save()"); await pg.reload(); await pg.wait_for_timeout(500)
      await pg.evaluate("document.querySelector('#sheet [data-act=close]')?.click()")
      await pg.evaluate(f"document.querySelector('[data-act=as][data-u=\"{who}\"]').click()"); await pg.wait_for_timeout(400)
      await pg.evaluate("closeSheet()"); 
      st=await pg.evaluate("({me:S.me, live:isLive(), clients:S.users.filter(u=>u.role==='client').length, classes:S.classes.length, plans:Object.keys(S.plans||{}).length})")
      check(f'{who}: demo login works, not live', st['me'] and not st['live'], st)
      check(f'{who}: dummy data present', st['clients']>0 and st['classes']>0, st)
    # exercise a write as demo coach; must not hit the server
    n0=len(calls)
    await pg.evaluate("S.me='coach'; ui.tab='kvideos'; render()")
    await pg.evaluate("S.prices.pack12=80; S.rules.cap=12; DB.save(); hydrate(true)"); await pg.wait_for_timeout(400)
    check('demo mode makes no server calls', len(calls)==n0, calls[n0:])
    check('no page errors', not errs, errs)
    await b.close()
  print('RESULT','PASS' if all(res) else 'FAIL',sum(res),'/',len(res))
asyncio.run(main())
