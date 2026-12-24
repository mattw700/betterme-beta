# Post a challenge: demo (no server calls) and live (Supabase mocked). Run with a server on 8773 in the beta repo.
import asyncio, json, re
from playwright.async_api import async_playwright
UID='33333333-3333-3333-3333-333333333333'; CID='44444444-4444-4444-4444-444444444444'; AID='55555555-5555-5555-5555-555555555555'
res=[]
def check(n,c,x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n, '' if c else str(x)[:300])
SRC=open('/home/claude/betterme-beta/join/index.html',encoding='utf-8').read()
def strip(src):
    src=src.replace('<script>\n{\n','<script>\n',1); k=src.rindex('\n}\n</script>'); return src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
SRC_S=strip(SRC)
def server(role):
    db={'ch':[], 'ent':[], 'logs':[], 'calls':[], 'msgs':[]}
    me={'client':UID,'coach':CID,'admin':AID}[role]
    profs=[{'id':CID,'name':'Kwan Sadler','email':'k@x.com','phone':'','role':'coach','avatar':None},{'id':UID,'name':'Pat Client','email':'t@x.com','phone':'','role':'client','avatar':None},{'id':AID,'name':'Matt','email':'m@x.com','phone':'','role':'admin','avatar':None}]
    async def h(r):
        u=r.request.url; m=r.request.method; path=u.split('supabase.co')[1]; db['calls'].append(m+' '+path[:90])
        J=lambda b,s=200:r.fulfill(status=s,content_type='application/json',body=json.dumps(b))
        if '/rest/v1/profiles' in u:
            mm=re.search(r'id=eq\.([0-9a-f-]+)',u)
            return await J([p for p in profs if p['id']==mm.group(1)] if mm else profs)
        if '/rest/v1/challenges' in u:
            if m=='POST':
                b=json.loads(r.request.post_data); b['id']='aaaaaaaa-0000-0000-0000-%012d'%(len(db['ch'])+1); db['ch'].append(b); return await J([b],201)
            if m=='PATCH':
                cid=re.search(r'id=eq\.([0-9a-f-]+)',u).group(1); b=json.loads(r.request.post_data)
                for c in db['ch']:
                    if c['id']==cid: c.update(b)
                return await r.fulfill(status=204,body='')
            if m=='DELETE':
                cid=re.search(r'id=eq\.([0-9a-f-]+)',u).group(1); db['ch']=[c for c in db['ch'] if c['id']!=cid]; db['ent']=[e for e in db['ent'] if e['challenge_id']!=cid]; return await r.fulfill(status=204,body='')
            return await J(db['ch'])
        if '/rest/v1/challenge_entries' in u:
            if m=='DELETE': db['ent']=[e for e in db['ent'] if not (e['user_id']==me and e['challenge_id'] in u)]; return await r.fulfill(status=204,body='')
            return await J(db['ent'])
        if '/rest/v1/challenge_logs' in u:
            if m=='POST': b=json.loads(r.request.post_data); b['logged_at']='2026-12-05T12:00:%02d+00:00'%len(db['logs']); db['logs'].append(b); return await r.fulfill(status=201,body='')
            return await J([l for l in db['logs'] if l['user_id']==me])
        if '/rpc/join_challenge' in u:
            b=json.loads(r.request.post_data); db['ent'].append({'challenge_id':b['p_challenge'],'user_id':me,'joined_at':'2026-12-05T10:00:00+00:00'}); return await J({'ok':True})
        if '/rpc/leaderboard' in u:
            b=json.loads(r.request.post_data); return await J([{'user_id':e['user_id'],'name':'Pat Client' if e['user_id']==UID else 'Sam Other','value':sum(l['value'] for l in db['logs'] if l['user_id']==e['user_id'] and l['challenge_id']==b['p_challenge'])} for e in db['ent'] if e['challenge_id']==b['p_challenge']])
        if '/rpc/coach_message' in u: b=json.loads(r.request.post_data); db['msgs'].append(b); return await J(len(b['p_users']))
        if '/rest/v1/locations' in u: return await J([{'id':'L1','name':'BetterMe Fitness','address':'x','lat':None,'lng':None,'is_main':True}])
        if '/rest/v1/signatures' in u: return await J([{'doc':d,'version':'1.0','signed_at':'2026-12-05T10:00:00+00:00','signed_name':'Pat'} for d in ('waiver','terms','privacy')])
        if '/rest/v1/business_settings' in u: return await J([])
        if any(x in u for x in ('/rest/v1/challenge_payments','/rest/v1/classes','/rest/v1/bookings','/rest/v1/plans','/rest/v1/notices','/rest/v1/videos','/rpc/class_counts')): return await J([])
        return await J({})
    return db,me,h
async def page(b,w,h,src):
    pg=await (await b.new_context(viewport={'width':w,'height':h},is_mobile=True,has_touch=True)).new_page(); errs=[]
    pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.route('**/version.json*',lambda r:r.abort())
    await pg.route('**/index.html',lambda r:r.fulfill(status=200,content_type='text/html',body=src))
    return pg,errs
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch()
    # ---- demo, real page (script wrapper kept), tapping like a phone at every phone size
    for w,h in [(320,568),(360,740),(375,667),(390,844),(430,932),(768,1024),(1280,800),(844,390)]:
        tag=f'demo {w}x{h}: '
        pg,errs=await page(b,w,h,SRC); calls=[]
        pg.on('request',lambda r:calls.append(r.url) if 'supabase.co' in r.url else None)
        await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(700)
        await pg.evaluate("document.getElementById('boot')&&document.getElementById('boot').remove()")
        await pg.tap('[data-act=as][data-u=coach]'); await pg.wait_for_timeout(400)
        for _ in range(3):
            if await pg.locator('#sheet.on .xbtn').count(): await pg.tap('#sheet.on .xbtn'); await pg.wait_for_timeout(350)
        await pg.tap('[data-act=tab][data-t=kchal]'); await pg.wait_for_timeout(300)
        await pg.tap('[data-act=chnew]'); await pg.wait_for_timeout(400)
        check(tag+'Post a challenge opens the form', await pg.locator('#chform').count()==1)
        await pg.fill('#ch-title','Test Shred %d'%w)
        await pg.locator('#chform button[type=submit]').scroll_into_view_if_needed(); await pg.tap('#chform button[type=submit]'); await pg.wait_for_timeout(500)
        check(tag+'challenge posted and shown', await pg.locator('#sheetIn .hd', has_text='Test Shred %d'%w).count()==1 and 'posted' in await pg.text_content('#toast'), await pg.text_content('#toast'))
        await pg.tap('#sheet.on .xbtn'); await pg.wait_for_timeout(300)
        check(tag+'listed on Challenges', await pg.locator('main', has_text='Test Shred %d'%w).count()==1)
        check(tag+'no sideways scroll', await pg.evaluate("document.documentElement.scrollWidth<=innerWidth"))
        check(tag+'no server calls, no errors', not calls and not errs, (calls,errs))
        await pg.context.close()
    # ---- live (mocked Supabase)
    async def login(role, db_from=None):
        pg,errs=await page(b,390,844,SRC_S); db,me,h=server(role)
        if db_from: db.update({k:db_from[k] for k in ('ch','ent','logs')})
        await pg.route('**/*.supabase.co/**',h)
        await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
        await pg.evaluate("ui.pendingSignup=null; S.guideSeen={coach:true,admin:true}; sb.keep({at:'a',rt:'r',exp:Date.now()+3e6,uid:'%s',email:'x@x.com'}); finishLogin('x@x.com')"%me); await pg.wait_for_timeout(900)
        await pg.evaluate("closeSheet(); document.getElementById('boot')&&document.getElementById('boot').remove()")
        return pg,errs,db
    pg,errs,db=await login('coach')
    await pg.tap('[data-act=tab][data-t=kchal]'); await pg.wait_for_timeout(300)
    await pg.tap('[data-act=chnew]'); await pg.wait_for_timeout(300)
    check('live coach: form opens', await pg.locator('#chform').count()==1)
    await pg.fill('#ch-title','Live Miles'); await pg.select_option('#ch-type','run'); await pg.fill('#ch-goal','40'); await pg.fill('#ch-prize','Free month'); await pg.fill('#ch-start', await pg.evaluate('today()'))
    await pg.tap('#chform button[type=submit]'); await pg.wait_for_timeout(1200)
    check('live coach: saved to the server', len(db['ch'])==1 and db['ch'][0]['title']=='Live Miles' and db['ch'][0]['type']=='run' and db['ch'][0]['goal']==40 and db['ch'][0]['prize']=='Free month' and db['ch'][0]['entry_fee_cents']==0, db['ch'])
    check('live coach: members notified on the server', db['msgs'] and db['msgs'][0]['p_users']==[UID] and 'Live Miles' in db['msgs'][0]['p_body'], db['msgs'])
    check('live coach: toast says posted', 'posted and 1 member notified' in await pg.text_content('#toast'), await pg.text_content('#toast'))
    check('live coach: challenge sheet shows it', await pg.locator('#sheetIn .hd', has_text='Live Miles').count()==1)
    await pg.screenshot(path='/tmp/w/live_coach_posted.png')
    await pg.evaluate("closeSheet()")
    check('live coach: listed after reload from server', await pg.locator('main', has_text='Live Miles').count()==1)
    # edit
    cid=db['ch'][0]['id']
    await pg.evaluate("chSheet('%s')"%cid); await pg.wait_for_timeout(200); await pg.tap('[data-act=chedit]'); await pg.wait_for_timeout(300)
    await pg.fill('#ch-title','Live Miles 2'); await pg.tap('#chform button[type=submit]'); await pg.wait_for_timeout(1000)
    check('live coach: edit saves to the server', db['ch'][0]['title']=='Live Miles 2' and len(db['ch'])==1 and len(db['msgs'])==1, db['ch'])
    check('live coach: no errors', not errs, errs); await pg.context.close()
    # client sees it, joins, logs, leaves
    pg,errs,db2=await login('client', db)
    await pg.evaluate("S.setup=Object.assign({},S.setup,{[S.me]:{done:true}}); closeSheet(); ui.tab='chal'; render(); closeSheet()"); await pg.wait_for_timeout(300)
    check('live client: sees the posted challenge', await pg.locator('main', has_text='Live Miles 2').count()==1)
    await pg.evaluate("chSheet('%s')"%cid); await pg.wait_for_timeout(200)
    await pg.tap('[data-act=chjoin]'); await pg.wait_for_timeout(1000)
    check('live client: join goes to the server', any(e['user_id']==UID for e in db2['ent']), db2['ent'])
    check('live client: shows joined', await pg.locator('#chlog').count()==1 and await pg.locator('[data-act=chleave]').count()==1)
    await pg.fill('#cl-val','3.5'); await pg.tap('#chlog button[type=submit]'); await pg.wait_for_timeout(1000)
    check('live client: log saved to the server', db2['logs'] and db2['logs'][-1]['value']==3.5 and db2['logs'][-1]['user_id']==UID, db2['logs'])
    check('live client: progress shows the logged miles', await pg.locator('#sheetIn', has_text='3.5 miles').count()>=1)
    await pg.tap('[data-act=chleave]'); await pg.wait_for_timeout(1000)
    check('live client: leave removes the entry', not any(e['user_id']==UID for e in db2['ent']), db2['ent'])
    check('live client: no errors', not errs, errs); await pg.context.close()
    # admin view only: no post button
    pg,errs,db3=await login('admin', db2)
    await pg.evaluate("S.setup=Object.assign({},S.setup,{[S.me]:{done:true}}); closeSheet(); ui.tab='chal'; render(); closeSheet()"); await pg.wait_for_timeout(300)
    check('live webmaster: sees it, no Post button', await pg.locator('main', has_text='Live Miles 2').count()==1 and await pg.locator('[data-act=chnew]').count()==0)
    check('live webmaster: no errors', not errs, errs); await pg.context.close()
    # coach ends then deletes
    pg,errs,db4=await login('coach', db2)
    await pg.evaluate("chSheet('%s')"%cid); await pg.wait_for_timeout(200); await pg.tap('[data-act=chend]'); await pg.wait_for_timeout(1000)
    check('live coach: End now saves', db4['ch'][0]['ends_on']<'2026-12-05' or db4['ch'][0]['ends_on']<await pg.evaluate("today()"), db4['ch'])
    await pg.tap('[data-act=chdel]'); await pg.wait_for_timeout(300); await pg.tap('#sheetIn [data-act=chdel2]'); await pg.wait_for_timeout(1000)
    check('live coach: delete removes it on the server', not db4['ch'] and await pg.locator('main', has_text='Live Miles 2').count()==0, db4['ch'])
    check('live coach end/delete: no errors', not errs, errs); await pg.context.close()
    await b.close()
  print('RESULT','PASS' if all(res) else 'FAIL',f'{sum(res)}/{len(res)}')

async def codetest():
  async with async_playwright() as p:
    b=await p.chromium.launch(); pg,errs=await page(b,390,844,SRC_S); db,me,h=server('admin')
    await pg.route('**/*.supabase.co/**',h)
    await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
    await pg.evaluate("window.__t=[]; window.__n=0; const o=toast; toast=m=>{__t.push(m);o(m)}; sb.verify=async()=>{ __n++; if(__n>1) throw new Error('Token has expired or is invalid'); await new Promise(r=>setTimeout(r,150)); sb.keep({at:'a',rt:'r',exp:Date.now()+3e6,uid:'%s',email:'x@x.com'}); }; codeSheet('x@x.com')"%me); await pg.wait_for_timeout(200)
    await pg.fill('input[name=code]','123456')
    await pg.evaluate("const f=document.getElementById('sicode'); f.requestSubmit(); f.requestSubmit(); setTimeout(()=>{const g=document.getElementById('sicode'); g&&g.requestSubmit()},60)"); await pg.wait_for_timeout(1500)
    check('sign-in: double submit uses the code once, no error toast', await pg.evaluate("__n")==1 and not [m for m in await pg.evaluate("__t") if 'code' in m.lower()], await pg.evaluate("__t"))
    check('sign-in: still signed in', await pg.evaluate("isLive()"))
    await b.close()

async def both():
  await main()
  await codetest()
  print('RESULT','PASS' if all(res) else 'FAIL',f'{sum(res)}/{len(res)}')
asyncio.run(both())
