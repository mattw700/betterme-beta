import asyncio, os
from playwright.async_api import async_playwright
SHOTS=os.environ.get('SHOTS')
SIZES=[(320,568),(360,740),(375,667),(390,844),(430,932),(768,1024),(1024,768),(1280,800),(1440,900),(1920,1080),(844,390)]
async def main():
  res=[]
  def check(n,c,x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n,'' if c else str(x)[:300])
  async with async_playwright() as p:
    b=await p.chromium.launch(); ctx=await b.new_context(viewport={'width':390,'height':844}); pg=await ctx.new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
    src=open('join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
    await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(500)
    await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')
    await pg.evaluate("document.querySelector('[data-act=as][data-u=\"coach\"]').click()"); await pg.wait_for_timeout(300)
    check('default cap 40', await pg.evaluate("R('cap')")==40)
    await pg.evaluate("ui.day=today(); addSheet()"); await pg.wait_for_timeout(200)
    check('spots field defaults 40', await pg.input_value('#ac-cap')=='40')
    check('7 day chips', await pg.locator('.dchip').count()==7)
    check('one day preselected', await pg.locator('.dchip[aria-pressed=true]').count()==1)
    await pg.select_option('#ac-weeks','3'); await pg.wait_for_timeout(100)
    t=await pg.inner_text('#ac-sum'); print(t)
    await pg.evaluate("document.getElementById('ac-date').value=addDays(today(),1); document.getElementById('ac-date').dispatchEvent(new Event('change',{bubbles:true}))")
    await pg.evaluate("document.getElementById('ac-time').value='23:00'")
    await pg.click('.dchip[data-d="1"]'); await pg.click('.dchip[data-d="3"]'); await pg.wait_for_timeout(100)
    sel=await pg.evaluate("document.getElementById('ac-days').value")
    n=await pg.evaluate("acDates(document.getElementById('ac-date').value,'23:00',document.getElementById('ac-days').value,3).length")
    check('summary matches count', (str(n)+' classes') in await pg.inner_text('#ac-sum') or (str(n)+' class ') in await pg.inner_text('#ac-sum'), await pg.inner_text('#ac-sum'))
    before=await pg.evaluate("S.classes.length")
    await pg.fill('#ac-name','Multi Test'); await pg.click('#addcls button[type=submit]'); await pg.wait_for_timeout(300)
    after=await pg.evaluate("S.classes.filter(c=>c.name==='Multi Test').length")
    check('classes created = summary', after==n and n>=3, (after,n,sel))
    dows=await pg.evaluate("[...new Set(S.classes.filter(c=>c.name==='Multi Test').map(c=>dow(c.date)))].sort().join(',')")
    check('only chosen weekdays', set(dows.split(','))<=set(sel.split(',')), (dows,sel))
    check('cap 40 saved', await pg.evaluate("S.classes.filter(c=>c.name==='Multi Test').every(c=>c.cap===40)"))
    # none selected
    await pg.evaluate("addSheet()"); await pg.wait_for_timeout(100)
    await pg.click('.dchip[aria-pressed=true]'); await pg.fill('#ac-name','Zero'); await pg.click('#addcls button[type=submit]'); await pg.wait_for_timeout(200)
    check('no day rejected', await pg.evaluate("!S.classes.some(c=>c.name==='Zero')"))
    await pg.evaluate("closeSheet()")
    # challenges
    cid=await pg.evaluate("S.challenges[0].id"); await pg.evaluate("chSheet('%s')"%cid); await pg.wait_for_timeout(200)
    t=await pg.inner_text('#sheetIn'); check('delete button on active/any challenge', 'Delete challenge' in t)
    check('comments toggle present', 'Turn comments off' in t)
    await pg.click('[data-act=chcm]'); await pg.wait_for_timeout(200)
    t=await pg.inner_text('#sheetIn'); check('coach sees comments-off note', 'Comments are off' in t and 'Turn comments on' in t)
    check('coach has no post box when off', await pg.locator('#cmform').count()==0)
    await pg.evaluate("closeSheet(); S.me='u1'; render()"); await pg.evaluate("chSheet('%s')"%cid); await pg.wait_for_timeout(200)
    t=await pg.inner_text('#sheetIn'); check('member sees off notice, no form, no comments', 'Comments are turned off' in t and await pg.locator('#cmform').count()==0 and await pg.locator('.cm').count()==0, t[-200:])
    await pg.evaluate("closeSheet(); S.me='coach'; render()"); await pg.evaluate("chSheet('%s')"%cid)
    await pg.click('[data-act=chdel]'); await pg.wait_for_timeout(200); await pg.click('[data-act=chdel2]'); await pg.wait_for_timeout(300)
    check('challenge deleted', await pg.evaluate("!S.challenges.some(c=>c.id==='%s')"%cid))
    check('no page errors', not errs, errs)
    # screenshots
    for w,h in SIZES:
      await pg.set_viewport_size({'width':w,'height':h}); await pg.evaluate("S.me='coach'; render(); ui.day=today(); ui.clsDraft=null; addSheet()"); await pg.wait_for_timeout(200)
      ov=await pg.evaluate("document.documentElement.scrollWidth>innerWidth+1 || document.getElementById('sheetIn').scrollWidth>document.getElementById('sheetIn').clientWidth+1")
      check('no sideways scroll addsheet %dx%d'%(w,h), not ov)
      small=await pg.evaluate("[...document.querySelectorAll('.dchip')].some(b=>b.getBoundingClientRect().height<36)"); check('chip tap size',not small)
      if SHOTS: await pg.screenshot(path=f'{SHOTS}/add_{w}.png')
      await pg.evaluate("closeSheet(); S.challenges.length||0"); 
  print(sum(res),'/',len(res)); 
asyncio.run(main())
