import asyncio, os, subprocess, time
from playwright.async_api import async_playwright
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),'..'))
SHOTS=os.environ.get('SHOTS')
if SHOTS: os.makedirs(SHOTS,exist_ok=True)
SIZES=[(1024,768),(1280,800),(1440,900),(1920,1080),(820,1180),(320,640),(360,740),(375,812),(390,844),(430,932),(844,390),(568,320)]
async def main():
  ok=[]
  def check(n,c,x=''): ok.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n,'' if c else str(x)[:300])
  srv=subprocess.Popen(['python3','-m','http.server','8773'],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
  try:
   async with async_playwright() as p:
    b=await p.chromium.launch()
    src=open(ROOT+'/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    for w,h in SIZES:
      ctx=await b.new_context(viewport={'width':w,'height':h}); pg=await ctx.new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
      await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(250)
      await pg.add_style_tag(content='*{animation:none!important;transition:none!important}#boot{display:none!important}')
      await pg.evaluate("document.querySelector('[data-act=as][data-u=\"coach\"]').click()"); await pg.wait_for_timeout(150); await pg.evaluate("closeSheet()")
      # add messy names incl. lowercase + a due member to prove due-first is gone
      await pg.evaluate("""(()=>{['zed zane','Bella Ng','adam Cole','Émile Roy'].forEach((n,i)=>S.users.push({id:'t'+i,name:n,role:'client',email:'t'+i+'@x.co'}));
        ui.tab='members'; render();})()"""); await pg.wait_for_timeout(120)
      r=await pg.evaluate("""(()=>{const ids=[...document.querySelectorAll('#main [data-act=member]')].map(e=>e.dataset.u);
        const nm=ids.map(i=>S.users.find(u=>u.id===i).name), c=new Intl.Collator(undefined,{sensitivity:'base',numeric:true});
        return {nm, ok:nm.every((n,i)=>!i||c.compare(nm[i-1],n)<=0)}})()""")
      check(f'{w}x{h} members A-Z ({len(r["nm"])})',len(r['nm'])>=5 and r['ok'] and r['nm'][0]=='adam Cole' and r['nm'][-1]=='zed zane',r)
      check(f'{w}x{h} no page errors',not errs,errs)
      if SHOTS: await pg.screenshot(path=f'{SHOTS}/members_sort_{w}x{h}.png')
      await ctx.close()
    await b.close()
  finally: srv.terminate()
  print(f'{sum(ok)}/{len(ok)} passed'); raise SystemExit(0 if all(ok) else 1)
asyncio.run(main())
