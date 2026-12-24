import asyncio
from playwright.async_api import async_playwright
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(); res=[]
    src=open('/home/claude/betterme-beta/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    for w,h in [(320,568),(390,844),(430,932),(768,1024),(1280,800)]:
      pg=await (await b.new_context(viewport={'width':w,'height':h})).new_page()
      await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
      await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
      await pg.evaluate("document.querySelector('[data-act=as][data-u=\"u1\"]').click()"); await pg.wait_for_timeout(300); await pg.evaluate("closeSheet()")
      await pg.evaluate("""(()=>{const ch=S.challenges.find(c=>c.id==='ch1');const ids=['s0','s1','s2','s3','u2','coach'];ch.comments=[];
        for(let i=0;i<30;i++)ch.comments.push({id:'t'+i,by:ids[i%6],at:Date.now()-(i+1)*41*6e4,text:i%3?'Meal prep Sunday is saving me \\u{1F4AA}\\u{1F525} and a long line to wrap around the edge':'A'.repeat(90),likes:{}});ui.cmShow={ch1:30};chSheet('ch1')})()""")
      await pg.add_style_tag(content='*{animation:none!important;transition:none!important}'); await pg.wait_for_timeout(300)
      bad=0; 
      for y in range(0,3000,90):
        await pg.evaluate(f"(()=>{{const s=document.getElementById('sheetIn');(s.scrollHeight>s.clientHeight?s:document.scrollingElement).scrollTop={y}}})()")
        bad+=await pg.evaluate("""(()=>{const x=document.querySelector('#sheetIn .xbtn, #sheet .xbtn, [data-act=close].x, .sx');const cands=[...document.querySelectorAll('[data-act=close]')].filter(e=>getComputedStyle(e).position==='fixed'||getComputedStyle(e).position==='sticky'||getComputedStyle(e).position==='absolute');const xb=(x||cands[0]);if(!xb)return -1000;const r=xb.getBoundingClientRect();let n=0;
          document.querySelectorAll('.cmtx,.cmwho').forEach(t=>{const range=document.createRange();range.selectNodeContents(t);[...range.getClientRects()].forEach(q=>{if(q.width&&q.left<r.right&&q.right>r.left&&q.top<r.bottom&&q.bottom>r.top)n++})});return n})()""")
      res.append((w,bad)); print(w,h,'overlaps with close button:',bad)
    print('RESULT','PASS' if all(b==0 for _,b in res) else 'FAIL'); await b.close()
asyncio.run(main())
