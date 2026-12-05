import asyncio, json
from playwright.async_api import async_playwright
async def main():
  res=[]
  def check(n,c,x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n, '' if c else str(x)[:300])
  async with async_playwright() as p:
    b=await p.chromium.launch(); pg=await b.new_page(viewport={'width':390,'height':844}); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
    src=open('/home/claude/betterme-beta/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    calls=[]
    U1='11111111-1111-1111-1111-111111111111'; U2='22222222-2222-2222-2222-222222222222'
    async def h(r):
      u=r.request.url; m=r.request.method; calls.append((m,u.split('supabase.co')[1][:70],r.request.post_data))
      if m=='POST' and '/rest/v1/videos' in u: return await r.fulfill(status=201,content_type='application/json',body=json.dumps([{'id':'33333333-3333-3333-3333-333333333333'}]))
      return await r.fulfill(status=200,content_type='application/json',body='[]' if 'rest/v1' in u else '{}')
    await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',h)
    await pg.goto('http://localhost:8773/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
    await pg.evaluate(f"""S.users=[{{id:'coach',uid:'44444444-4444-4444-4444-444444444444',name:'Kwan',email:'k@x.com',role:'coach',live:true}}]; S.me='coach';
      S.prices={{pack8:70,trial:19.99,dropin:10,pack12:90,founder:99}};
      S.videos=[{{id:'{U1}',t:'A',c:'Strength',m:9,url:'https://youtu.be/rzF0rNWmNXM',so:1,at:2}},{{id:'{U2}',t:'B',c:'HIIT',m:17,url:'https://youtu.be/Mt4TYO3XoSw',so:2,at:5}}];
      sb.keep({{at:'a',rt:'r',exp:Date.now()+3e6,uid:'44444444-4444-4444-4444-444444444444',email:'k@x.com'}}); closeSheet(); render()""")
    await pg.wait_for_timeout(300); calls.clear()
    # price
    await pg.evaluate("priceSheet('pack12')"); await pg.wait_for_timeout(200)
    await pg.fill('#editprice input[name=price]','85'); await pg.click('#editprice button[type=submit]'); await pg.wait_for_timeout(400)
    pc=[c for c in calls if c[0]=='PATCH' and 'business_settings' in c[1]]
    check('price saved as cents', pc and json.loads(pc[-1][2])['prices']['pack12']==8500 and json.loads(pc[-1][2])['prices']['trial']==1999, calls)
    # rules
    await pg.evaluate("rulesSheet()"); await pg.wait_for_timeout(200)
    await pg.fill('#rules input[name=email]','kwan@x.com'); await pg.click('#rules button[type=submit]'); await pg.wait_for_timeout(400)
    rc=[c for c in calls if c[0]=='PATCH' and 'business_settings' in c[1] and 'rules' in (c[2] or '')]
    check('rules saved', rc and json.loads(rc[-1][2])['rules']['email']=='kwan@x.com', calls)
    # edit video
    calls.clear(); await pg.evaluate(f"vidSheet('{U1}')"); await pg.wait_for_timeout(200)
    await pg.fill('#addvid input[name=t]','A2'); await pg.click('#addvid button[type=submit]'); await pg.wait_for_timeout(400)
    check('video edit patched', any(m=='PATCH' and U1 in u and json.loads(b_)['title']=='A2' for m,u,b_ in calls), calls)
    # add video
    calls.clear(); await pg.evaluate("vidSheet()"); await pg.wait_for_timeout(200)
    await pg.fill('#addvid input[name=url]','https://youtu.be/d54aQ_Le2tM'); await pg.fill('#addvid input[name=t]','New one'); await pg.fill('#addvid input[name=m]','12'); await pg.click('#addvid button[type=submit]'); await pg.wait_for_timeout(500)
    check('video add posted', any(m=='POST' and u.startswith('/rest/v1/videos') for m,u,_ in calls), calls)
    check('new video got server id', await pg.evaluate("S.videos[0].id")=='33333333-3333-3333-3333-333333333333')
    # move
    await pg.evaluate("ui.tab='kvideos'; closeSheet(); render()"); await pg.wait_for_timeout(300)
    calls.clear(); await pg.evaluate(f"document.querySelector('[data-vrow=\"{U2}\"] [data-act=vmove][data-dir=\"-1\"]')?.click()"); await pg.wait_for_timeout(400)
    mv=[c for c in calls if c[0]=='PATCH' and 'sort_order' in (c[2] or '')]
    check('reorder saves 2 sort orders', len(mv)==2, calls)
    # remove
    calls.clear(); await pg.evaluate(f"document.querySelector('#sheet') && closeSheet(); doremovevid && 0") if False else None
    await pg.evaluate(f"confirmSheet('x','dormvid','{U2}','Remove')"); await pg.wait_for_timeout(200)
    await pg.evaluate("document.querySelector('#sheet [data-act=dormvid]').click()"); await pg.wait_for_timeout(400)
    check('video delete sent', any(m=='DELETE' and U2 in u for m,u,_ in calls), calls)
    check('no page errors', not errs, errs)
    await b.close()
  print('RESULT','PASS' if all(res) else 'FAIL',sum(res),'/',len(res))
asyncio.run(main())
