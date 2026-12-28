# Webmaster's Social links reach the server and members get them; a refused save says so. Edit price wording. SHOTS=dir saves pictures.
import asyncio, json, os
from playwright.async_api import async_playwright
SH=os.environ.get('SHOTS','/tmp/links'); os.makedirs(SH,exist_ok=True)
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZES=[(320,640),(360,740),(375,812),(390,844),(430,932),(568,320),(844,390),(820,1180),(1024,768),(1280,800),(1440,900),(1920,1080)]
UID='55555555-5555-4555-8555-555555555555'; NEW='https://www.instagram.com/new_name'
async def main():
  res=[]
  def ck(n,ok,e=''):
    res.append(bool(ok))
    if not ok: print('FAIL',n,e)
  async with async_playwright() as p:
    b=await p.chromium.launch(executable_path='/opt/pw-browsers/chromium' if os.path.exists('/opt/pw-browsers/chromium') else None,args=['--no-sandbox'])
    src=open(ROOT+'/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    async def one(w,h):
      db={'links':{'ig':'https://www.instagram.com/betterme_fp'},'mode':'ok'}; calls=[]; errs=[]
      ctx=await b.new_context(viewport={'width':w,'height':h}); pg=await ctx.new_page(); pg.on('pageerror',lambda e:errs.append(str(e)))
      async def sv(r):
        q=r.request; u=q.url; J=lambda x,c=200:r.fulfill(status=c,content_type='application/json',body=json.dumps(x))
        if '/auth/v1/user' in u: return await J({'id':UID,'email':'m@x.com'})
        if '/site_settings' in u:
          if q.method=='PATCH':
            calls.append(json.loads(q.post_data))
            if db['mode']=='refused': return await J([])
            if db['mode']=='down': return await r.abort()
            db['links']=json.loads(q.post_data)['links']
          return await J([{'links':db['links']}])
        if '/profiles' in u: return await J([{'id':UID,'name':'Sam','email':'m@x.com','phone':'(555) 010-0100','role':db.get('role','admin')}])
        await J([])
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/*.supabase.co/**',sv); await pg.route('**/*ytimg.com/**',lambda r:r.abort())
      await pg.route('**/join/index.html*',lambda r:r.fulfill(body=src,content_type='text/html'))
      await pg.goto('http://localhost:8773/join/index.html'); await pg.wait_for_timeout(400)
      await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')
      async def sign(role,tab):
        db['role']=role
        await pg.evaluate("([r,t,U])=>{S.links=null;S.users=[{id:'me',uid:U,name:'Sam',email:'m@x.com',phone:'(555) 010-0100',role:r,live:true}];S.me='me';S.setup={me:{done:true}};ui.tab=t;sb.keep({at:'a',rt:'r',exp:Date.now()+3e8,uid:U,email:'m@x.com'});closeSheet();render()}",[role,tab])
        await pg.evaluate("hydrate(true)"); await pg.wait_for_timeout(250)
      save=lambda: pg.evaluate("document.querySelector('#links').requestSubmit()")
      toast=lambda: pg.evaluate("document.getElementById('toast').innerText")
      tag=f'{w}x{h} '
      await sign('admin','site'); await pg.fill('#ln-ig',NEW); await save(); await pg.wait_for_timeout(250)
      ck(tag+'sent',calls and calls[-1]['links']['ig']==NEW,calls); ck(tag+'says saved','Links saved' in await toast(),await toast())
      await pg.screenshot(path=f'{SH}/site_{w}x{h}.png')
      await pg.evaluate("hydrate(true)"); await pg.wait_for_timeout(250); ck(tag+'still there after refresh',await pg.input_value('#ln-ig')==NEW)
      for m in ('refused','down'):
        db['mode']=m; await pg.fill('#ln-ig','https://www.instagram.com/other'); await save(); await pg.wait_for_timeout(250)
        ck(f'{tag}{m} is not called saved','Could not save' in await toast(),await toast()); ck(f'{tag}{m} keeps typing, can retry',await pg.input_value('#ln-ig')=='https://www.instagram.com/other' and await pg.is_enabled('#links button'))
      db['mode']='ok'; n=len(calls); await pg.fill('#ln-ig','http://x.com'); await save(); await pg.wait_for_timeout(100); ck(tag+'http refused',len(calls)==n)
      await sign('client','home'); await pg.evaluate("closeSheet()"); hr=await pg.evaluate("[...document.querySelectorAll('a.soc')].map(a=>a.href)"); ck(tag+'member gets the new link',NEW in hr,hr)
      await pg.evaluate("S.users[0].role='coach';priceSheet('founder')"); await pg.wait_for_timeout(100); t=await pg.inner_text('#sheetIn'); ck(tag+'price wording','keep their old price' in t and 'next renewal' not in t)
      ck(tag+'price sheet fits',await pg.evaluate("sheetIn.scrollWidth<=sheetIn.clientWidth+1&&document.documentElement.scrollWidth<=innerWidth")); await pg.screenshot(path=f'{SH}/price_{w}x{h}.png')
      ck(tag+'errors',not errs,errs[:2]); await ctx.close()
    for i in range(0,12,4): await asyncio.gather(*(one(*s) for s in SIZES[i:i+4]))
    await b.close()
  print('RESULT','PASS' if all(res) else 'FAIL',sum(res),'/',len(res))
asyncio.run(main())
