import asyncio, os
from playwright.async_api import async_playwright
SHOTS=os.environ.get('SHOTS')
SIZES=[(320,568),(360,740),(375,667),(390,844),(430,932),(768,1024),(1280,800),(844,390)]
async def main():
  res=[]
  def check(n,c,x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n,'' if c else str(x)[:300])
  async with async_playwright() as p:
    b=await p.chromium.launch(); pg=await (await b.new_context(viewport={'width':390,'height':844})).new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
    src=open('join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
    await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(500)
    await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')
    await pg.evaluate("document.querySelector('[data-act=as][data-u=\"coach\"]').click()"); await pg.wait_for_timeout(300)
    await pg.evaluate("chForm('')"); await pg.wait_for_timeout(150)
    check('new form: fields editable', await pg.evaluate("!document.getElementById('ch-goal').readOnly && !document.getElementById('ch-type').disabled && !document.getElementById('ch-fee').readOnly"))
    check('new form: no lock note', await pg.locator('.lknote').count()==0)
    await pg.evaluate("closeSheet(); chForm('ch1')"); await pg.wait_for_timeout(150)
    check('edit: goal/fee/prize/unit/desc/start readonly', await pg.evaluate("['ch-goal','ch-fee','ch-prize','ch-unit','ch-desc','ch-start'].every(i=>document.getElementById(i).readOnly)"))
    check('edit: type + private disabled', await pg.evaluate("document.getElementById('ch-type').disabled && document.getElementById('ch-priv').disabled"))
    check('edit: title, end, comments editable', await pg.evaluate("!document.getElementById('ch-title').readOnly && !document.getElementById('ch-end').readOnly && !document.getElementById('ch-cmoff').disabled"))
    check('lock note shown', await pg.locator('.lknote').count()==1)
    before=await pg.evaluate("JSON.stringify(['goal','prize','unit','desc','start','type','priv'].map(k=>S.challenges.find(c=>c.id==='ch1')[k]))")
    end0=await pg.evaluate("S.challenges.find(c=>c.id==='ch1').end")
    # try tampering via DOM then save with shorter end
    await pg.evaluate("for(const i of ['ch-goal','ch-fee','ch-prize']){const e=document.getElementById(i);e.readOnly=false;e.value='99'}; document.getElementById('ch-end').value=addDays('%s',-3)"%end0)
    await pg.fill('#ch-title','Renamed'); await pg.click('#chform button[type=submit]'); await pg.wait_for_timeout(250)
    check('shorter end rejected', await pg.evaluate("S.challenges.find(c=>c.id==='ch1').title")!='Renamed')
    await pg.evaluate("document.getElementById('ch-end').value=addDays('%s',7)"%end0); await pg.click('#chform button[type=submit]'); await pg.wait_for_timeout(250)
    after=await pg.evaluate("JSON.stringify(['goal','prize','unit','desc','start','type','priv'].map(k=>S.challenges.find(c=>c.id==='ch1')[k]))")
    check('tampered rules ignored', before==after, (before,after))
    check('title changed + end extended', await pg.evaluate("S.challenges.find(c=>c.id==='ch1').title")=='Renamed' and await pg.evaluate("S.challenges.find(c=>c.id==='ch1').end")==await pg.evaluate("addDays('%s',7)"%end0))
    check('no page errors', not errs, errs)
    for w,h in SIZES:
      await pg.set_viewport_size({'width':w,'height':h}); await pg.evaluate("closeSheet(); chForm('ch1')"); await pg.wait_for_timeout(150)
      ov=await pg.evaluate("document.getElementById('sheetIn').scrollWidth>document.getElementById('sheetIn').clientWidth+1 || document.documentElement.scrollWidth>innerWidth+1")
      check('no sideways scroll %dx%d'%(w,h), not ov)
      if SHOTS: await pg.screenshot(path=f'{SHOTS}/lock_{w}.png')
  print(sum(res),'/',len(res))
asyncio.run(main())
