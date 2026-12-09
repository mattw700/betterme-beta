import asyncio, json, os
from playwright.async_api import async_playwright
SHOTS=os.environ.get('SHOTS','/tmp/shots')
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAKE="window.__inits=[];window.Sentry={init:function(o){window.__inits.push(o)}};window.sentryOnLoad&&window.sentryOnLoad();"
async def main():
  res=[]
  def check(n,c,x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n, '' if c else str(x)[:300])
  base=open(ROOT+'/index.html',encoding='utf-8').read()
  base=base.replace('<script>\n{\n','<script>\n',1); k=base.rindex('\n}\n</script>'); base=base[:k]+'\n</script>'+base[k+len('\n}\n</script>'):]
  assert 'var SENTRY_KEY="";' in base
  async with async_playwright() as p:
    b=await p.chromium.launch(args=['--host-resolver-rules=MAP beta.test 127.0.0.1'])
    # 1. key empty: nothing loads, demo login still works, at many sizes
    for name,src,host in (('off',base,'localhost'),('on-localhost',base.replace('var SENTRY_KEY="";','var SENTRY_KEY="abc123";'),'localhost')):
      pg=await b.new_page(viewport={'width':390,'height':844}); errs=[]; reqs=[]
      pg.on('pageerror',lambda e:errs.append(str(e))); pg.on('request',lambda r:reqs.append(r.url))
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r,*_,s=src:r.fulfill(body=s,content_type='text/html')); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
      await pg.goto(f'http://{host}:8773/index.html'); await pg.wait_for_timeout(500)
      check(f'{name}: no sentry request',not any('sentry' in u for u in reqs),reqs)
      await pg.evaluate("document.querySelector('[data-act=as][data-u=coach]').click()"); await pg.wait_for_timeout(300)
      check(f'{name}: demo login works',await pg.evaluate("!!S.me"))
      check(f'{name}: no page errors',not errs,errs)
      await pg.close()
    # 2. key set on a real host: loader requested, init config scrubs data
    src=base.replace('var SENTRY_KEY="";','var SENTRY_KEY="abc123";')
    pg=await b.new_page(viewport={'width':390,'height':844}); reqs=[]; errs=[]
    pg.on('pageerror',lambda e:errs.append(str(e))); pg.on('request',lambda r:reqs.append(r.url))
    await pg.route('https://js.sentry-cdn.com/**',lambda r:r.fulfill(status=200,content_type='application/javascript',body=FAKE))
    await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
    await pg.goto('http://beta.test:8773/index.html#access_token=SECRET&x=1'); await pg.wait_for_timeout(700)
    check('loader requested with key',any('js.sentry-cdn.com/abc123.min.js' in u for u in reqs),reqs)
    o=await pg.evaluate("window.__inits[0]&&{pii:__inits[0].sendDefaultPii,bc:__inits[0].maxBreadcrumbs,rel:__inits[0].release,env:__inits[0].environment,tr:__inits[0].tracesSampleRate,rp:__inits[0].replaysSessionSampleRate}")
    check('init config private',o and o['pii']==False and o['bc']==0 and not o['tr'] and not o['rp'],o)
    check('release = app version',o and o['rel']==await pg.evaluate("APP_VERSION"),o)
    check('environment beta',o and o['env']=='beta',o)
    ev=await pg.evaluate("""(()=>{const e={user:{email:'a@b.com'},breadcrumbs:[{message:'click Jane'}],request:{url:location.href,headers:{cookie:'x'},data:'secret'},message:'bad for matt@x.com token=abc',exception:{values:[{value:'oops kwan@bettermefitness.app access_token=ZZZ'}]}};return __inits[0].beforeSend(e)})()""")
    s=json.dumps(ev)
    check('user removed',not ev.get('user'))
    check('breadcrumbs removed',not ev.get('breadcrumbs'))
    check('url has no hash/query',ev['request']['url'].endswith('/index.html') and 'SECRET' not in s and 'cookie' not in s,s)
    check('emails and tokens scrubbed','@' not in s and 'ZZZ' not in s and 'token=abc' not in s,s)
    check('standalone tag',ev['tags'].get('standalone')=='false')
    # live host name -> environment live
    await pg.goto('http://beta.test:8773/index.html'); 
    check('no page errors',not errs,errs)
    await pg.close()
    # 3. screenshots (should look unchanged) at many sizes
    os.makedirs(SHOTS,exist_ok=True)
    sizes=[(320,640),(360,740),(375,812),(390,844),(430,932),(820,1180),(1024,768),(1280,800),(1440,900),(1920,1080),(844,390),(568,320)]
    for w,h in sizes:
      pg=await b.new_page(viewport={'width':w,'height':h})
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=base,content_type='text/html')); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
      await pg.goto('http://localhost:8773/index.html'); await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}'); await pg.wait_for_timeout(400)
      await pg.screenshot(path=f'{SHOTS}/signin_{w}x{h}.png')
      await pg.evaluate("document.querySelector('[data-act=as][data-u=u1]').click()"); await pg.wait_for_timeout(400)
      await pg.screenshot(path=f'{SHOTS}/home_{w}x{h}.png')
      ov=await pg.evaluate("document.documentElement.scrollWidth>innerWidth+1")
      check(f'{w}x{h} no sideways scroll',not ov)
      await pg.close()
    await b.close()
  print('RESULT','PASS' if all(res) else 'FAIL',sum(res),'/',len(res))
asyncio.run(main())
