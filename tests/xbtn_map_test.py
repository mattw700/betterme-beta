import asyncio, os
from playwright.async_api import async_playwright
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),'..'))
STUB="""window.__tiles=[];window.__mode='ok';window.L={map:function(){var m={setView:function(){return m},on:function(){return m},invalidateSize:function(){},addLayer:function(){return m},removeLayer:function(){return m}};return m},
tileLayer:function(u,o){var h={},t={addTo:function(){window.__tiles.push(u);setTimeout(function(){var md=window.__mode,ok=md==='ok'||(md==='osmFail'&&u.indexOf('cartocdn')>-1);for(var i=0;i<3;i++){(h[ok?'tileload':'tileerror']||[]).forEach(function(f){f()})}},60);return t},on:function(e,f){(h[e]=h[e]||[]).push(f);return t}};return t},
marker:function(){var k={addTo:function(){return k},on:function(){return k},setLatLng:function(){}};return k},divIcon:function(){return {}}};"""
async def main():
  res=[]
  def check(n,c,x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n, '' if c else str(x)[:300])
  async with async_playwright() as p:
    b=await p.chromium.launch(); errs=[]
    src=open(ROOT+'/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    for (w,h) in ((390,844),(1440,900),(1100,800)):
      ctx=await b.new_context(viewport={'width':w,'height':h}); pg=await ctx.new_page(); pg.on('pageerror',lambda e:errs.append(str(e)))
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
      await pg.route('**/leaflet.css',lambda r:r.fulfill(status=200,content_type='text/css',body='')); await pg.route('**/leaflet.js',lambda r:r.fulfill(status=200,content_type='text/javascript',body=STUB))
      await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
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
      # pin map: map-picture sources, fallback and notice
      for host in ('localhost','127.0.0.1'):
        pg2=await ctx.new_page(); pg2.on('pageerror',lambda e:errs.append(str(e)))
        await pg2.route('**/version.json*',lambda r:r.abort()); await pg2.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg2.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
        await pg2.route('**/leaflet.css',lambda r:r.fulfill(status=200,content_type='text/css',body='')); await pg2.route('**/leaflet.js',lambda r:r.fulfill(status=200,content_type='text/javascript',body=STUB))
        await pg2.goto(f'http://{host}:8773/join/index.html'); await pg2.evaluate("localStorage.clear()"); await pg2.reload(); await pg2.wait_for_timeout(300)
        await pg2.evaluate("document.querySelector('[data-act=as][data-u=coach]').click()"); await pg2.wait_for_timeout(200); await pg2.evaluate("closeSheet()")
        for mode in ('ok','osmFail','allFail'):
          await pg2.evaluate(f"window.L||0; closeSheet()")
          await pg2.evaluate(f"loadLeaflet().then(()=>{{window.__mode='{mode}';window.__tiles=[];ui.locDraft={{id:'',name:'T',address:'',lat:null,lng:null}};pinSheet()}})"); await pg2.wait_for_timeout(900)
          r=await pg2.evaluate("({tiles:window.__tiles.map(u=>u.includes('openstreetmap')?'osm':'carto'),note:!!document.querySelector('#pinmap .mapnote'),msg:document.getElementById('pinmsg').textContent})")
          first='osm' if host=='localhost' else 'carto'; other='carto' if first=='osm' else 'osm'
          if mode=='ok': check(f'{t} {host} tiles ok: uses {first} only, no notice',r['tiles']==[first] and not r['note'],r)
          elif mode=='osmFail': check(f'{t} {host} osm refused: ends up on a working source, no notice',(r['tiles'][-1]=='carto') and not r['note'],r)
          else: check(f'{t} {host} all sources fail: both tried, then a clear notice',r['tiles']==[first,other] and r['note'] and "aren't loading" in r['msg'],r)
        await pg2.close()
      await ctx.close()
    check('no page errors',not errs,errs)
    await b.close()
  print('RESULT','PASS' if all(res) else 'FAIL',sum(res),'/',len(res))
asyncio.run(main())
