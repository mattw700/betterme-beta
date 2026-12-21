import asyncio, os
from playwright.async_api import async_playwright
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),'..'))
SHOTS=os.environ.get('SHOTS')
if SHOTS: os.makedirs(SHOTS,exist_ok=True)
SIZES=[(1024,768),(1280,800),(1440,900),(1920,1080),(820,1180),(320,640),(360,740),(375,812),(390,844),(430,932),(844,390),(568,320)]
async def main():
  res=[]; errs=[]
  def check(n,c,x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n,'' if c else str(x)[:400])
  async with async_playwright() as p:
    b=await p.chromium.launch()
    src=open(ROOT+'/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    for who in ('coach','admin','u1'):
     for (w,h) in SIZES:
      tag=f'{who} {w}x{h}'
      ctx=await b.new_context(viewport={'width':w,'height':h}); pg=await ctx.new_page(); pg.on('pageerror',lambda e:errs.append(str(e)))
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
      await pg.goto('http://localhost:8773/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(250)
      await pg.add_style_tag(content='*{animation:none!important;transition:none!important}#boot{display:none!important}')
      await pg.evaluate(f"document.querySelector('[data-act=as][data-u=\"{who}\"]').click()"); await pg.wait_for_timeout(150); await pg.evaluate("closeSheet()")
      if who=='u1':
        # members never call the staff function and never see the line
        txt=await pg.evaluate("document.body.innerText")
        check(f'{tag} member sees no Home Screen line','Home Screen app:' not in txt)
        await ctx.close(); continue
      await pg.evaluate("S.users.filter(u=>u.role==='client'&&!u.pending).forEach((u,i)=>{u.homeAt=i===0?Date.now()-36e5:0}); ui.tab='members'; render()"); await pg.wait_for_timeout(100)
      ids=await pg.evaluate("S.users.filter(u=>u.role==='client'&&!u.pending).map(u=>u.id)")
      desk=await pg.evaluate("isDesk()")
      if desk:
        chip=await pg.evaluate("[...document.querySelectorAll('.mchip')].map(c=>c.textContent.trim())")
        check(f'{tag} filter chip present',any('No Home Screen app' in c for c in chip),chip)
        await pg.evaluate("document.querySelector('[data-act=mfilter][data-k=nh]').click()"); await pg.wait_for_timeout(80)
        n=await pg.evaluate("document.querySelectorAll('[data-act=member]').length")
        want=await pg.evaluate("S.users.filter(u=>u.role==='client'&&!u.pending&&u.homeAt===0).length")
        check(f'{tag} chip filters to members not seen',n==want,(n,want))
        await pg.evaluate("document.querySelector('[data-act=mfilter][data-k=all]').click()"); await pg.wait_for_timeout(80)
      for i,exp in ((0,'Home Screen app: last opened'),(1,'Home Screen app: not seen yet')):
        await pg.evaluate(f"document.querySelector('[data-act=member][data-u=\"{ids[i]}\"]').click()"); await pg.wait_for_timeout(150)
        txt=await pg.evaluate("document.body.innerText")
        check(f'{tag} member {i}: shows "{exp}"',exp in txt,txt[:100])
        ov=await pg.evaluate("(()=>{const m=document.getElementById('main'),s=document.getElementById('sheet');return (m.scrollWidth>m.clientWidth+1)||(s&&s.scrollWidth>s.clientWidth+1)||document.documentElement.scrollWidth>innerWidth+1})()")
        check(f'{tag} member {i}: no sideways scroll',not ov)
        if SHOTS and who=='coach': await pg.screenshot(path=f'{SHOTS}/{w}x{h}-m{i}.png')
        if not desk: await pg.evaluate("closeSheet()")
      await ctx.close()
    # recording: standalone posts once, browser tab never
    for sa in (True,False):
      ctx=await b.new_context(viewport={'width':390,'height':844}); pg=await ctx.new_page(); calls=[]
      await pg.add_init_script("Object.defineProperty(navigator,'standalone',{get:()=>%s});localStorage.setItem('betterme-auth-v1',JSON.stringify({uid:'x',access_token:'t',refresh_token:'r',expires_at:9999999999}))"%('true' if sa else 'false'))
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html'))
      def h(r): calls.append(r.request.url) if 'note_home_screen' in r.request.url else None; return r.fulfill(status=200,content_type='application/json',body='[]')
      await pg.route('**/*.supabase.co/**',h)
      await pg.goto('http://localhost:8773/index.html'); await pg.wait_for_timeout(300)
      await pg.evaluate("noteHomeScreen();noteHomeScreen()"); await pg.wait_for_timeout(300)
      check(f'standalone={sa}: note_home_screen calls = '+('1 (throttled)' if sa else '0'),len(calls)==(1 if sa else 0),calls)
      await ctx.close()
    await b.close()
  check('no page errors',not errs,errs)
  print(f'{sum(res)}/{len(res)} passed'); raise SystemExit(0 if all(res) else 1)
asyncio.run(main())
