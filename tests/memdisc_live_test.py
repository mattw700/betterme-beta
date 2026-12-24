# Membership discount in live mode: server calls (mocked Supabase). Needs server on 8773.
import asyncio, json
from playwright.async_api import async_playwright
async def main():
  res=[]
  def check(n,c,x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n, '' if c else str(x)[:400])
  async with async_playwright() as p:
    b=await p.chromium.launch(); pg=await b.new_page(viewport={'width':390,'height':844}); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
    src=open('/home/claude/betterme-beta/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    calls=[]; C='44444444-4444-4444-4444-444444444444'; M='55555555-5555-5555-5555-555555555555'
    rows={'v':[]}
    async def h(r):
      u=r.request.url; m=r.request.method; calls.append((m,u.split('supabase.co')[1][:90],r.request.post_data))
      if m=='GET' and '/rest/v1/member_discounts' in u: return await r.fulfill(status=200,content_type='application/json',body=json.dumps(rows['v']))
      if m=='GET' and '/rest/v1/profiles' in u: return await r.fulfill(status=200,content_type='application/json',body=json.dumps([{'id':C,'name':'Kwan','email':'k@x.com','role':'coach'},{'id':M,'name':'Jordan M.','email':'j@x.com','role':'client','phone':''}]))
      if m=='GET' and '/rest/v1/plans' in u: return await r.fulfill(status=200,content_type='application/json',body=json.dumps([{'user_id':M,'plan_id':'founder','starts_on':'2026-12-01','ends_on':'2026-12-31','credits':None}]))
      return await r.fulfill(status=200 if m!='POST' or 'rpc' in u else 201,content_type='application/json',body='[]' if 'rest/v1' in u and 'rpc' not in u else '1')
    await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',h)
    await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
    await pg.evaluate(f"""S.users=[{{id:'coach',uid:'{C}',name:'Kwan',email:'k@x.com',role:'coach',live:true}}]; S.me='coach'; S.guideSeen={{coach:true}};
      S.prices={{founder:99}}; sb.keep({{at:'a',rt:'r',exp:Date.now()+3e6,uid:'{C}',email:'k@x.com'}}); closeSheet(); render()""")
    await pg.evaluate("hydrate(true)"); await pg.wait_for_timeout(600)
    mid=await pg.evaluate(f"(S.users.find(u=>u.uid==='{M}')||{{}}).id"); check('member loaded', mid, await pg.evaluate("S.users"))
    check('hydrate asks for discounts', any(m=='GET' and 'member_discounts' in u for m,u,_ in calls), calls)
    await pg.evaluate(f"memberSheet('{mid}')"); await pg.wait_for_timeout(200)
    check('coach sees discount section live', 'Membership discount' in await pg.inner_text('#sheetIn'))
    calls.clear(); await pg.evaluate(f"discSheet('{mid}')"); await pg.wait_for_timeout(200)
    await pg.fill('#dc-val','25'); await pg.select_option('#dc-len','3'); await pg.fill('#dc-note','test'); await pg.click('#discform button[type=submit]'); await pg.wait_for_timeout(600)
    po=[c for c in calls if c[0]=='POST' and c[1].startswith('/rest/v1/member_discounts')]
    bd=json.loads(po[0][2]) if po else {}
    check('upsert posted', bd.get('user_id')==M and bd.get('kind')=='pct' and bd.get('pct')==25 and bd.get('amount_cents') is None and bd.get('months')==3 and bd.get('note')=='test' and len(bd.get('ends_on',''))==10, calls)
    cm=[c for c in calls if 'rpc/coach_message' in c[1]]
    check('member alerted', cm and M in cm[0][2] and '25% off' in cm[0][2], calls)
    calls.clear(); await pg.click('#sheetIn [data-act="rmdisc"]'); await pg.wait_for_timeout(500)
    check('delete sent', any(m=='DELETE' and 'member_discounts?user_id=eq.'+M in u for m,u,_ in calls), calls)
    # hydrate maps a row ($ off, no end)
    rows['v']=[{'user_id':M,'kind':'amt','pct':None,'amount_cents':2000,'ends_on':None,'months':None,'note':'','created_at':'2026-12-05T00:00:00Z'}]
    await pg.evaluate("hydrate(true)"); await pg.wait_for_timeout(600)
    d=await pg.evaluate(f"S.discounts['{mid}']"); check('row mapped', d and d['kind']=='amt' and d['val']==20 and d['until']=='9999-12-31', d)
    check('price $79', await pg.evaluate(f"founderPriceFor('{mid}')")==79)
    check('no page errors', not errs, errs)
    await b.close()
  print('RESULT','PASS' if all(res) else 'FAIL',sum(res),'/',len(res))
asyncio.run(main())
