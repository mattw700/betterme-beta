import asyncio, os
from playwright.async_api import async_playwright
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),'..'))
STUB="""window.L={map:function(){var m={setView:function(){return m},on:function(){return m},invalidateSize:function(){},addLayer:function(){return m}};return m},
tileLayer:function(){var t={addTo:function(){return t},on:function(){return t}};return t},marker:function(){var k={addTo:function(){return k},on:function(){return k},setLatLng:function(){}};return k},divIcon:function(){return {}}};"""
async def main():
  res=[]
  def check(n,c,x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n, '' if c else str(x)[:300])
  async with async_playwright() as p:
    b=await p.chromium.launch(); errs=[]
    src=open(ROOT+'/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    for (w,h) in ((390,844),(1440,900),(1100,800)):
      ctx=await b.new_context(viewport={'width':w,'height':h}); pg=await ctx.new_page(); pg.on('pageerror',lambda e:errs.append(str(e)))
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
      await pg.route('**/leaflet.css',lambda r:r.fulfill(status=200,content_type='text/css',body='')); await pg.route('**/leaflet.js',lambda r:r.fulfill(status=200,content_type='text/javascript',body=STUB))
      await pg.goto('http://localhost:8773/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.add_style_tag(content='*{animation:none!important;transition:none!important}#boot{display:none!important}')
      await pg.evaluate("document.querySelector('[data-act=as][data-u=coach]').click()"); await pg.wait_for_timeout(250); await pg.evaluate("closeSheet()")
      t=f'{w}x{h}'
      # a sheet must not leave the X focused or outlined
      await pg.evaluate("ui.tab='schedule'; render(); openSheet('<div class=hd>Test</div><p>x</p><button class=btn>OK</button>')"); await pg.wait_for_timeout(150)
      st=await pg.evaluate("({xfocus:document.activeElement&&document.activeElement.classList.contains('xbtn')})")
      check(f'{t}: opening a pop up does not focus the red X',not st['xfocus'],st)
      await pg.evaluate("document.querySelector('.xbtn').focus()"); await pg.keyboard.press('Shift+Tab'); await pg.keyboard.press('Tab')
      ring=await pg.evaluate("(()=>{const x=document.querySelector('.xbtn'),c=getComputedStyle(x);return {focused:document.activeElement===x,outline:c.outlineStyle+' '+c.outlineWidth+' '+c.outlineColor,shadow:c.boxShadow.slice(0,80)}})()")
      check(f'{t}: keyboard-focused red X has no white outline',ring['focused'] and ring['outline'].startswith('none'),ring)
      # every red X in the app uses the same class
      n=await pg.evaluate("document.querySelectorAll('.xbtn').length"); check(f'{t}: one X in the open pop up',n==1,n)
      await pg.evaluate("closeSheet()")
      # pin map with tiles that never load shows the notice
      await pg.evaluate("ui.locDraft={id:'',name:'T',address:'',lat:null,lng:null}; pinSheet()"); await pg.wait_for_timeout(7600)
      m=await pg.evaluate("({note:!!document.querySelector('#pinmap .mapnote'),msg:document.getElementById('pinmsg').textContent})")
      check(f'{t}: pin map says so when map pictures do not load',m['note'] and "aren't loading" in m['msg'],m)
      await ctx.close()
    check('no page errors',not errs,errs)
    await b.close()
  print('RESULT','PASS' if all(res) else 'FAIL',sum(res),'/',len(res))
asyncio.run(main())
