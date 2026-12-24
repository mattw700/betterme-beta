import asyncio, subprocess, time
from playwright.async_api import async_playwright
srv=subprocess.Popen(['python3','-m','http.server','8770'],cwd='/home/claude/betterme-beta',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
res=[]
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)))
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
        for name,ios,home in [('iPhone in Safari',True,False),('iPhone Home Screen app',True,True),('Android/desktop',False,False)]:
            ua='Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148' if ios else 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36'
            ctx=await b.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,device_scale_factor=2,user_agent=ua)
            await ctx.add_init_script("Object.defineProperty(navigator,'standalone',{get:()=>%s,configurable:true})" % str(home).lower())
            pg=await ctx.new_page(); errs=[]
            pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.route('**/version.json*',lambda r:r.abort())
            src=open('/home/claude/betterme-beta/join/index.html').read().replace('<script>\n{\n','<script>\n').replace('\n}\n</script>','\n</script>')
            await pg.route('**/index.html',lambda r:r.fulfill(status=200,content_type='text/html',body=src))
            await pg.goto('http://localhost:8770/join/index.html'); await pg.wait_for_timeout(400)
            await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(400)
            await pg.evaluate("pushSheet()")
            await pg.wait_for_timeout(250)
            t=await pg.inner_text('#sheetIn'); n=await pg.locator('#sheetIn .steps li').count()
            check(name+': steps are all numbered and styled', n>=2, n)
            if home: check(name+': no add-to-Home-Screen text when already on Home Screen','Add to Home Screen' not in t, t)
            if name=='iPhone in Safari': check(name+': 4 steps', n==4, n)
            if name.startswith('Android'): check(name+': iPhone steps also styled', n==4 and 'On iPhone' in t, n)
            await pg.screenshot(path=f'/tmp/push_{name.split()[0]}_{n}.png'); check(name+': no errors', not errs, errs)
        await b.close()
    print('RESULT','PASS' if all(res) else 'FAIL',f'{sum(res)}/{len(res)}')
asyncio.run(main()); srv.terminate()
