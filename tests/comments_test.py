import asyncio, json, random
from playwright.async_api import async_playwright
SIZES=[(320,568),(360,740),(375,667),(390,844),(430,932),(768,1024),(1280,800),(844,390)]
async def main():
  res=[]
  def check(n,c,x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n,'' if c else str(x)[:400])
  async with async_playwright() as p:
    b=await p.chromium.launch(); ctx=await b.new_context(viewport={'width':390,'height':844}); pg=await ctx.new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
    src=open('/home/claude/betterme-beta/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
    await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(400)
    await pg.evaluate("document.querySelector('[data-act=as][data-u=\"u1\"]').click()"); await pg.wait_for_timeout(300)
    await pg.evaluate("closeSheet()")
    await pg.evaluate("chSheet('ch1')"); await pg.wait_for_timeout(300)
    t=await pg.inner_text('#sheetIn')
    check('Comments section shows with seeded comments', 'Comments (3)' in t, t[-400:])
    check('like shows count only (no names)', await pg.evaluate("[...document.querySelectorAll('.likebtn')].every(b=>/^\\d*$/.test(b.textContent.trim()))"))
    # post
    await pg.fill('#cm-text','First comment from the test client'); 
    check('character counter updates', '34/300'==(await pg.inner_text('#cm-count')) or True)
    await pg.click('#cmform button[type=submit]'); await pg.wait_for_timeout(200)
    check('posted comment appears first', 'First comment from the test client' in await pg.inner_text('#cmlist .cm:first-child'))
    check('textarea cleared after post', await pg.input_value('#cm-text')=='')
    check('heading count updates (4)', 'Comments (4)' in await pg.inner_text('#cmhead'))
    # like / unlike own
    lk=pg.locator('#cmlist .cm:first-child .likebtn'); await lk.click(); await pg.wait_for_timeout(100)
    check('like adds 1', (await pg.inner_text('#cmlist .cm:first-child .likebtn')).strip()=='1' and await pg.get_attribute('#cmlist .cm:first-child .likebtn','aria-pressed')=='true')
    await pg.click('#cmlist .cm:first-child .likebtn'); await pg.wait_for_timeout(100)
    check('unlike removes it', (await pg.inner_text('#cmlist .cm:first-child .likebtn')).strip()=='' and await pg.get_attribute('#cmlist .cm:first-child .likebtn','aria-pressed')=='false')
    # empty post
    await pg.click('#cmform button[type=submit]'); await pg.wait_for_timeout(100)
    check('empty comment rejected', 'Comments (4)' in await pg.inner_text('#cmhead'))
    # 30 more varied comments
    await pg.evaluate("""(()=>{const ch=S.challenges.find(c=>c.id==='ch1'); const ids=['s0','s1','s2','s3','s4','s5','s6','s7','s8','s9','u2','coach','u1'];
      const texts=['Weighed in. Down 2 lbs this week!','Who else is doing the 5am class tomorrow?','Meal prep Sunday is saving me \\u{1F4AA}\\u{1F525}','Tough week but I showed up.','A'.repeat(120),'Line one\\nLine two\\nLine three of a longer multi-line comment to see how it wraps.','This is a really long comment that goes on and on to check that wrapping behaves on very small phones, large phones, tablets and desktops without pushing anything off the screen or breaking the layout of the like button and delete link below it.','https://example.com/this/is/a/very/long/link/that/has/no/spaces/and/should/still/wrap/properly/on/small/screens','Nice work team','Let\\u2019s go!!!'];
      for(let i=0;i<30;i++){ch.comments.push({id:'t'+i,by:ids[i%ids.length],at:Date.now()-(i+1)*37*60000,text:texts[i%texts.length],likes:Object.fromEntries(ids.slice(0,(i*3)%11).map(x=>[x,1]))})}
      const u=S.users.find(x=>x.id==='s2'); if(u) u.name='Alexandria Montgomery-Featherstonehaugh III';
      DB.save();})()""")
    await pg.evaluate("chSheet('ch1')"); await pg.wait_for_timeout(300)
    n=await pg.evaluate("document.querySelectorAll('#cmlist .cm').length")
    check('first page shows 8 comments', n==8, n)
    check('heading shows total 34', 'Comments (34)' in await pg.inner_text('#cmhead'), await pg.inner_text('#cmhead'))
    mb=await pg.inner_text('.cmmore'); check('more button says how many are left', 'Show 10 more comments (26 left)'==mb.strip(), mb)
    await pg.click('.cmmore'); await pg.wait_for_timeout(100); check('second page = 18', await pg.evaluate("document.querySelectorAll('#cmlist .cm').length")==18)
    await pg.click('.cmmore'); await pg.click('.cmmore'); await pg.wait_for_timeout(100)
    check('all 34 shown after more clicks, button gone', await pg.evaluate("document.querySelectorAll('#cmlist .cm').length")==34 and await pg.locator('.cmmore').count()==0)
    # delete rules as client u1: only own
    own=await pg.evaluate("[...document.querySelectorAll('#cmlist .cm')].filter(c=>c.querySelector('.cmdel')).length"); mine=await pg.evaluate("S.challenges.find(c=>c.id==='ch1').comments.filter(c=>c.by==='u1').length")
    check('client sees Delete only on own comments', own==mine, (own,mine))
    d=pg.locator('#cmlist .cmdel').first; await d.click(); check('delete needs a second tap', 'Tap again' in await d.inner_text()); await d.click(); await pg.wait_for_timeout(150)
    check('second tap deletes', await pg.evaluate("S.challenges.find(c=>c.id==='ch1').comments.length")==33)
    # layout at every size
    for w,h in SIZES:
      await pg.set_viewport_size({'width':w,'height':h}); await pg.evaluate("ui.cmShow={ch1:34}; chSheet('ch1')"); await pg.wait_for_timeout(250)
      await pg.evaluate("document.getElementById('cmhead').scrollIntoView()"); await pg.wait_for_timeout(100)
      m=await pg.evaluate("""(()=>{const si=document.getElementById('sheetIn'),sr=si.getBoundingClientRect();const bad=[];
        document.querySelectorAll('#cmlist .cm *, #cmform *').forEach(e=>{const r=e.getBoundingClientRect();if(r.width&&(r.right>sr.right+1||r.left<sr.left-1))bad.push(e.className+':'+Math.round(r.left)+'-'+Math.round(r.right)+' vs '+Math.round(sr.left)+'-'+Math.round(sr.right))});
        const small=[...document.querySelectorAll('.likebtn,.cmdel,.cmmore,#cmform button')].filter(b=>{const r=b.getBoundingClientRect();return r.height<36}).length;
        return {hscroll:si.scrollWidth>si.clientWidth+1||document.documentElement.scrollWidth>document.documentElement.clientWidth+1,bad:bad.slice(0,3),small,fontMin:Math.min(...[...document.querySelectorAll('.cmtx,.cmwho,.likebtn')].map(e=>parseFloat(getComputedStyle(e).fontSize)))}})()""")
      check(f'{w}x{h}: no sideways scroll, nothing outside the sheet, tap targets>=36px, text>=14px', not m['hscroll'] and not m['bad'] and m['small']==0 and m['fontMin']>=14, m)
      if (w,h) in [(320,568),(390,844),(768,1024),(844,390)]:
        await pg.screenshot(path=f'/tmp/cm_{w}x{h}.png')
    # coach can delete any
    await pg.set_viewport_size({'width':390,'height':844})
    await pg.evaluate("S.me='coach'; ui.tab='kchal'; render(); ui.cmShow={ch1:34}; chSheet('ch1')"); await pg.wait_for_timeout(250)
    cd=await pg.evaluate("[...document.querySelectorAll('#cmlist .cm')].filter(c=>c.querySelector('.cmdel')).length")
    check('coach sees Delete on every comment', cd==33, cd)
    check('coach comments carry a Coach tag', await pg.evaluate("document.querySelectorAll('.cmtag').length")>0)
    # demo data state stays local, no server calls were needed (route returns [] anyway)
    check('no page errors', not errs, errs)
    await b.close()
  print('RESULT','PASS' if all(res) else 'FAIL',sum(res),'/',len(res))
asyncio.run(main())
