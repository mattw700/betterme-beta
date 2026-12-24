import asyncio
from playwright.async_api import async_playwright
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(); pg=await (await b.new_context(viewport={'width':390,'height':844})).new_page()
    src=open('/home/claude/betterme-beta/join/index.html',encoding='utf-8').read().replace('<script>\n{\n','<script>\n',1)
    k=src.rindex('\n}\n</script>'); src=src[:k]+'\n</script>'+src[k+len('\n}\n</script>'):]
    calls=[]
    async def h(r): calls.append(r.request.url); await r.fulfill(status=200,content_type='application/json',body='[]')
    await pg.route('**/version.json*',lambda r:r.abort()); await pg.route('**/index.html',lambda r:r.fulfill(body=src,content_type='text/html')); await pg.route('**/*.supabase.co/**',h)
    await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
    U='55555555-5555-5555-5555-555555555555'
    await pg.evaluate(f"S.users=[{{id:'{U}',uid:'{U}',name:'Pat',email:'p@x.com',role:'client',live:true}}]; S.me='{U}'; sb.keep({{at:'a',rt:'r',exp:Date.now()+3e6,uid:'{U}',email:'p@x.com'}}); closeSheet(); render()"); await pg.wait_for_timeout(300); calls.clear()
    await pg.evaluate("pushSheet()"); await pg.wait_for_timeout(150); await pg.click('[data-act=pushon]'); await pg.wait_for_timeout(300)
    print('switch off: live user turns on (simulated), no push server calls:', await pg.evaluate("pushOn(S.me)") and not [c for c in calls if 'push' in c], '| PUSH_LIVE =', await pg.evaluate("PUSH_LIVE"))
    await b.close()
asyncio.run(main())
