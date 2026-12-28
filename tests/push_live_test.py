import asyncio, json
from playwright.async_api import async_playwright
STUB="""
window.__sub=null; window.__perm='granted';
const sub={endpoint:'https://push.example/abc',toJSON(){return {endpoint:this.endpoint,keys:{p256dh:'PKEY',auth:'AKEY'}}}};
const reg={pushManager:{getSubscription:async()=>window.__sub,subscribe:async(o)=>{window.__sub=sub;window.__subOpts=o;return sub}}};
Object.defineProperty(navigator,'serviceWorker',{value:{register:async()=>reg,ready:Promise.resolve(reg),getRegistration:async()=>reg},configurable:true});
window.PushManager=function(){}; window.Notification=function(){}; Notification.permission='default'; Notification.requestPermission=async()=>window.__perm;
"""
async def main():
  res=[]
  def check(n,c,x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n,'' if c else str(x)[:300])
  async with async_playwright() as p:
    b=await p.chromium.launch(); pg=await (await b.new_context(viewport={'width':390,'height':844})).new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
    src=open('/home/claude/betterme-beta/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    calls=[]
    async def h(r):
      u=r.request.url; calls.append((r.request.method,u.split('supabase.co')[1][:60],r.request.post_data)); await r.fulfill(status=200,content_type='application/json',body='[]' if 'rest/v1' in u else '{}')
    await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',h)
    await pg.add_init_script(STUB)
    await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
    U='55555555-5555-5555-5555-555555555555'
    live=f"""S.users=[{{id:'{U}',uid:'{U}',name:'Pat',email:'p@x.com',role:'client',live:true}}]; S.me='{U}'; S.setup={{'{U}':{{home:true,done:true}}}}; S.signs={{'{U}':{{waiver:{{at:1}},terms:{{at:1}},privacy:{{at:1}}}}}};
      sb.keep({{at:'a',rt:'r',exp:Date.now()+3e6,uid:'{U}',email:'p@x.com'}}); closeSheet(); render()"""
    await pg.evaluate('PUSH_LIVE = true'); await pg.evaluate(live); await pg.wait_for_timeout(300); calls.clear()
    # 1 enable
    await pg.evaluate("pushSheet()"); await pg.wait_for_timeout(150)
    check('live sheet has no "simulated" note', 'simulated' not in await pg.inner_text('#sheet'))
    await pg.click('[data-act=pushon]'); await pg.wait_for_timeout(500)
    rc=[c for c in calls if 'save_push_sub' in c[1]]
    body=json.loads(rc[0][2]) if rc else {}
    check('subscribed and saved address', rc and body.get('p_endpoint')=='https://push.example/abc' and body.get('p_p256dh')=='PKEY' and body.get('p_auth')=='AKEY', calls)
    check('asked with the right public key', await pg.evaluate("window.__subOpts.userVisibleOnly===true && window.__subOpts.applicationServerKey.length===65"))
    check('app now shows notifications on', await pg.evaluate("pushOn(S.me)"))
    # 2 denied
    await pg.evaluate("S.pushOk={}; window.__sub=null; window.__perm='denied'; calls=0"); calls.clear()
    await pg.evaluate("pushSheet()"); await pg.wait_for_timeout(150); await pg.click('[data-act=pushon]'); await pg.wait_for_timeout(400)
    check('denied: nothing saved, not marked on', not [c for c in calls if 'save_push_sub' in c[1]] and not await pg.evaluate("pushOn(S.me)"))
    check('denied: shows a helpful message', 'blocked' in (await pg.inner_text('#toast')).lower(), await pg.inner_text('#toast'))
    # 3 sign out removes this phone first
    await pg.evaluate("window.__perm='granted'; window.__sub={endpoint:'https://push.example/abc',toJSON(){return {}}}; closeSheet(); ui.tab='profile'; render()"); await pg.wait_for_timeout(300); calls.clear()
    await pg.evaluate("document.querySelector('[data-act=signout]').click()"); await pg.wait_for_timeout(800)
    dr=[c for c in calls if 'drop_push_sub' in c[1]]
    check('sign-out removes this phone address', dr and json.loads(dr[0][2]).get('p_endpoint')=='https://push.example/abc', calls)
    check('sign-out still signs out', await pg.evaluate("S.me===null"))
    # 4 staff card
    await pg.evaluate("""S.users=[{id:'coach',uid:'66666666-6666-6666-6666-666666666666',name:'Kwan',email:'k@x.com',role:'coach',live:true}]; S.me='coach'; S.pushOk={}; sb.keep({at:'a',rt:'r',exp:Date.now()+3e6,uid:'66666666-6666-6666-6666-666666666666',email:'k@x.com'}); ui.tab='sales'; ui.kview='profile'; closeSheet(); render()"""); await pg.wait_for_timeout(300)
    check('coach Profile shows Phone alerts card', 'Phone alerts' in await pg.inner_text('#main'))
    # 5 demo stays simulated, no network
    await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(500); calls.clear()
    await pg.evaluate("document.querySelector('[data-act=as][data-u=\"u1\"]')?.click()"); await pg.wait_for_timeout(300)
    await pg.evaluate("closeSheet(); pushSheet()"); await pg.wait_for_timeout(150)
    check('demo sheet keeps the simulated note', 'simulated' in await pg.inner_text('#sheet'))
    await pg.click('[data-act=pushon]'); await pg.wait_for_timeout(400)
    check('demo: turns on locally, no server calls', await pg.evaluate("pushOn(S.me)") and not calls, calls)
    check('no page errors', not errs, errs)
    await b.close()
  print('RESULT','PASS' if all(res) else 'FAIL',sum(res),'/',len(res))
asyncio.run(main())
