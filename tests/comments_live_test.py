# Live-wired challenge comments and likes, with a mocked Supabase. Run from repo root with: python3 -m http.server 8773
import asyncio, json, sys
from playwright.async_api import async_playwright
UID='33333333-3333-3333-3333-333333333333'; CID='44444444-4444-4444-4444-444444444444'; AID='55555555-5555-5555-5555-555555555555'; OTH='66666666-6666-6666-6666-666666666666'
CH='77777777-7777-7777-7777-777777777777'
SIZES=[(320,568),(360,740),(375,667),(390,844),(430,932),(768,1024),(1280,800),(844,390)]
def mk(role):
    me={'client':UID,'coach':CID,'admin':AID}[role]
    st={'calls':[], 'n':1, 'rows':[{'id':'k0','user_id':OTH,'name':'Olive Other','is_coach':False,'body':'Weighed in. Let us go!','created_at':'2026-12-05T10:00:00+00:00','likes':2,'liked':False},
                                  {'id':'k1','user_id':CID,'name':'Kwan Sadler','is_coach':True,'body':'Great start everyone.','created_at':'2026-12-05T12:00:00+00:00','likes':0,'liked':False}], 'fail':None}
    async def h(r):
        u=r.request.url; m=r.request.method; body=r.request.post_data
        path=u.split('supabase.co')[1]; st['calls'].append(m+' '+path[:50]+((' '+body) if body and 'rpc' in path else ''))
        J=lambda b,s=200:r.fulfill(status=s,content_type='application/json',body=json.dumps(b))
        if '/auth/v1/verify' in u: return await J({'access_token':'a','refresh_token':'r','expires_in':3600,'user':{'id':me,'email':'t@x.com'}})
        if '/rest/v1/profiles' in u:
            rows=[{'id':me,'name':{'client':'Pat Client','coach':'Kwan Sadler','admin':'Matt'}[role],'email':'t@x.com','phone':'','role':role,'avatar':None}]
            if role!='client': rows+= [{'id':UID,'name':'Pat Client','email':'p@x.com','phone':'','role':'client','avatar':None}] if role=='coach' else []
            return await J(rows)
        if '/rest/v1/challenges' in u: return await J([{'id':CH,'title':'New Year Shred','type':'run','description':'d','starts_on':'2026-12-01','ends_on':'2027-01-10','goal':5,'unit':'','prize':'','private':False,'photo_url':None,'entry_fee_cents':0}])
        if '/rpc/leaderboard' in u: return await J([])
        if '/rpc/challenge_comments' in u:
            if st['fail']=='load': return await J({'message':'nope'},400)
            return await J(sorted(st['rows'],key=lambda x:x['created_at'],reverse=True))
        if '/rpc/post_challenge_comment' in u:
            b=json.loads(body)
            if st['fail']=='post': return await J({'message':'Slow down a little. Try again in a minute.'},400)
            st['n']+=1; st['rows'].append({'id':'k%d'%(st['n']+1),'user_id':me,'name':'Me','is_coach':role=='coach','body':b['p_body'],'created_at':'2026-12-06T09:%02d:00+00:00'%st['n'],'likes':0,'liked':False}); return await J('x')
        if '/rpc/toggle_comment_like' in u:
            b=json.loads(body); x=[z for z in st['rows'] if z['id']==b['p_comment']][0]; x['liked']=not x['liked']; x['likes']+=1 if x['liked'] else -1; return await J({'liked':x['liked'],'likes':x['likes']})
        if '/rpc/delete_challenge_comment' in u:
            b=json.loads(body); st['rows']=[z for z in st['rows'] if z['id']!=b['p_comment']]; return await J(None,204)
        if '/rpc/' in u: return await J([])
        if '/rest/v1/business_settings' in u: return await J([{'rules':{'cap':10,'ahead':60,'cutoff':0,'credit':'vagaro','trialOnce':True,'founderOff':25,'biz':'BetterMe Fitness','email':'','phone':''},'prices':{'founder':9900}}])
        if '/rest/v1/signatures' in u: return await J([{'doc':d,'version':'1.0','signed_at':'2026-12-05T10:00:00+00:00','signed_name':'x'} for d in ('waiver','terms','privacy')])
        return await J([])
    return st,h
async def main():
  res=[]
  def check(n,c,x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n, '' if c else str(x)[:400])
  async with async_playwright() as p:
    b=await p.chromium.launch()
    src=open('join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    for role in ('client','coach','admin'):
      pg=await b.new_page(viewport={'width':390,'height':844}); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
      st,h=mk(role); uid={'client':UID,'coach':CID,'admin':AID}[role]
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',h)
      await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.evaluate("ui.pendingSignup=null; sb.keep({at:'a',rt:'r',exp:Date.now()+3e6,uid:'%s',email:'t@x.com'}); finishLogin('t@x.com')"%uid); await pg.wait_for_timeout(900)
      await pg.evaluate("document.getElementById('boot')&&document.getElementById('boot').remove()")
      await pg.evaluate("closeSheet()"); await pg.evaluate("chSheet('%s')"%CH); await pg.wait_for_timeout(300)
      t=await pg.inner_text('#sheetIn')
      check(role+': comments loaded from server', 'Comments (2)' in t and 'Olive Other' in t and 'Weighed in. Let us go!' in t, t[-500:])
      check(role+': coach tag on Kwan comment', await pg.evaluate("[...document.querySelectorAll('.cm')].some(c=>c.textContent.includes('Kwan Sadler')&&c.querySelector('.cmtag'))"))
      check(role+': no email/phone shown', 'x.com' not in t)
      if role=='admin':
        check('admin: no post form', await pg.locator('#cmform').count()==0)
        check('admin: like buttons disabled', await pg.evaluate("[...document.querySelectorAll('.likebtn')].every(b=>b.disabled)"))
        n0=len([c for c in st['calls'] if 'post_challenge' in c or 'toggle' in c]); check('admin: no write calls', n0==0)
        continue
      await pg.fill('#cm-text','Hello from '+role); await pg.click('#cmform button[type=submit]'); await pg.wait_for_timeout(500)
      check(role+': post calls server and shows comment', any('post_challenge_comment' in c and 'Hello from '+role in c for c in st['calls']) and 'Hello from '+role in await pg.inner_text('#cmlist') and 'Comments (3)' in await pg.inner_text('#cmhead'))
      check(role+': textarea cleared', await pg.input_value('#cm-text')=='')
      lk=pg.locator('.cm[data-cm=k0] .likebtn'); await lk.click(); await pg.wait_for_timeout(400)
      check(role+': like saved (3, pressed)', (await lk.inner_text()).strip()=='3' and await lk.get_attribute('aria-pressed')=='true' and any('toggle_comment_like' in c for c in st['calls']))
      await lk.click(); await pg.wait_for_timeout(400)
      check(role+': unlike saved (2)', (await lk.inner_text()).strip()=='2' and await lk.get_attribute('aria-pressed')=='false')
      dels=await pg.evaluate("[...document.querySelectorAll('.cm')].map(c=>[c.dataset.cm,!!c.querySelector('.cmdel')])")
      if role=='client': check('client: can delete only own', [d for d in dels if d[1]] and all((not d[1]) or d[0] not in ('k0','k1') for d in dels), dels)
      else: check('coach: can delete everyone\'s', all(d[1] for d in dels), dels)
      tgt='k0' if role=='coach' else [d[0] for d in dels if d[1]][0]
      dl=pg.locator('.cm[data-cm=%s] .cmdel'%tgt); await dl.click(); await dl.click(); await pg.wait_for_timeout(500)
      check(role+': delete saved', any('delete_challenge_comment' in c for c in st['calls']) and await pg.locator('.cm[data-cm=%s]'%tgt).count()==0)
      st['fail']='post'; await pg.fill('#cm-text','will fail'); await pg.click('#cmform button[type=submit]'); await pg.wait_for_timeout(400)
      check(role+': server error shown in toast', 'Slow down' in await pg.inner_text('body'))
      check(role+': no page errors', not errs, errs)
      if role=='client':
        for w,hh in SIZES:
          await pg.set_viewport_size({'width':w,'height':hh}); await pg.wait_for_timeout(150)
          ov=await pg.evaluate("document.documentElement.scrollWidth>innerWidth+1")
          check('client %dx%d no sideways scroll'%(w,hh), not ov)
          if len(sys.argv)>1: await pg.screenshot(path='%s/cm_%d.png'%(sys.argv[1],w))
      await pg.close()
    # server unreachable for comments: sheet still opens
    pg=await b.new_page(viewport={'width':390,'height':844}); st,h=mk('client'); st['fail']='load'
    await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',h)
    await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
    await pg.evaluate("ui.pendingSignup=null; sb.keep({at:'a',rt:'r',exp:Date.now()+3e6,uid:'%s',email:'t@x.com'}); finishLogin('t@x.com')"%UID); await pg.wait_for_timeout(900)
    await pg.evaluate("closeSheet()"); await pg.evaluate("chSheet('%s')"%CH); await pg.wait_for_timeout(300)
    check('comments failing to load shows empty list, no crash', 'No comments yet' in await pg.inner_text('#sheetIn'))
    await b.close()
  print('%d/%d passed'%(sum(res),len(res))); sys.exit(0 if all(res) else 1)
asyncio.run(main())
