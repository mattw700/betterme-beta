import asyncio, subprocess, time
from playwright.async_api import async_playwright
SIGNIN = """<div class="login"><img src="logo.png" alt="BetterMe Fitness and Performance"><div class="hero"><div class="quote big">Become a better<br>version of yourself</div><span class="hdiv" aria-hidden="true"></span><p class="tag">Book classes, buy packages<br>and train with Coach Kwan Sadler.</p></div>
<form class="card stack" novalidate><div class="hd" style="font-size:22px">Sign in</div>
<label class="f" for="li-email">Email<input id="li-email" type="email" autocomplete="email" placeholder="you@email.com"></label>
<label class="f" for="li-pw">Password<input id="li-pw" type="password" autocomplete="current-password" placeholder="Your password"></label>
<button class="btn" type="button">Sign in</button>
<button class="btn o" type="button" style="border:0;min-height:36px">Forgot password?</button></form>
<div class="card row" style="justify-content:space-between"><div class="sp"><div style="font-weight:600">New to BetterMe?</div><div class="mut sm">Create an account to book classes.</div></div><button class="btn o s" type="button" style="border-color:var(--red);color:var(--red)">Create account</button></div>
LEGAL</div>"""
SIGNUP = """<div class="login"><img src="logo.png" alt="BetterMe Fitness and Performance"><div class="hero"><div class="quote big">Become a better<br>version of yourself</div><span class="hdiv" aria-hidden="true"></span></div>
<form class="card stack" novalidate><div class="hd" style="font-size:22px">Create your account</div>
<label class="f" for="su-name">Name<input id="su-name" autocomplete="name" placeholder="First and last name"></label>
<label class="f" for="su-email">Email<input id="su-email" type="email" placeholder="you@email.com"></label>
<label class="f" for="su-pw">Password<input id="su-pw" type="password" placeholder="At least 8 characters"></label>
<label class="f" for="su-dob">Date of birth<input id="su-dob" type="text" placeholder="MM / DD / YYYY"><span class="sm">You must be 18 or older to create an account.</span></label>
<button class="btn" type="button">Create account</button>
<p class="mut sm" style="margin:0;text-align:center">We'll email you a link to confirm your address. You'll sign the waiver before your first class.</p></form>
<button class="btn o" type="button" style="border:0">I already have an account</button>
LEGAL</div>"""
async def main():
    srv=subprocess.Popen(['python3','-m','http.server','8813'],cwd='/home/claude/betterme-beta',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
        for name,html in (('signin',SIGNIN),('signup',SIGNUP)):
            pg=await (await b.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,device_scale_factor=2)).new_page()
            await pg.route('**/version.json*',lambda r:r.abort())
            src=open('/home/claude/betterme-beta/join/index.html').read().replace('<script>\n{\n','<script>\n').replace('\n}\n</script>','\n</script>')
            await pg.route('**/index.html*',lambda r:r.fulfill(status=200,content_type='text/html',body=src))
            await pg.goto('http://localhost:8813/join/index.html?signups=1'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(400)
            await pg.evaluate("S.me=null; render()"); await pg.wait_for_timeout(200)
            await pg.evaluate("(h)=>{const l=document.querySelector('.login'); const legal=l.querySelector('.legal, .legalrow, p:last-child'); document.getElementById('main').innerHTML=h.replace('LEGAL', legalLinks());}", html)
            await pg.wait_for_timeout(300); await pg.screenshot(path=f'/tmp/live_{name}.png')
        await b.close()
    srv.terminate()
asyncio.run(main())
