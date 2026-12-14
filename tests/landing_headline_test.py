# Regression: landing headline line 1 stays on ONE line, red line directly under it, at every size; 'Why BetterMe?' has its question mark.
# Usage: python3 tests/landing_headline_test.py [repo_root]   (needs the Russo One font installed; SHOTS=dir for screenshots)
import subprocess,time,sys,os
from playwright.sync_api import sync_playwright
srv=subprocess.Popen(['python3','-m','http.server','8781'],cwd=(sys.argv[1] if len(sys.argv)>1 else os.path.join(os.path.dirname(os.path.abspath(__file__)),'..')),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);time.sleep(1)
S=[(320,640),(360,740),(375,812),(390,844),(430,932),(568,320),(844,390),(820,1180),(1024,768),(1280,800),(1440,900),(1920,1080)]
bad=0
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/opt/pw-browsers/chromium',args=['--no-sandbox'])
    for w,h in S:
        pg=b.new_page(viewport={'width':w,'height':h},device_scale_factor=1)
        pg.goto('http://localhost:8781/join/index.html');pg.wait_for_timeout(600)
        r=pg.evaluate("""()=>{const h=document.querySelector('h1'),s=h.querySelector('span'),e=h.querySelector('em');
        const lh=parseFloat(getComputedStyle(h).lineHeight);const sr=s.getBoundingClientRect(),er=e.getBoundingClientRect();
        return {fs:getComputedStyle(h).fontSize,l1h:sr.height,l1w:s.scrollWidth,cw:h.parentElement.clientWidth,l1r:sr.right,vw:innerWidth,l2top:er.top,l1bot:sr.bottom,l2h:er.height,hx:document.documentElement.scrollWidth>innerWidth,why:[...document.querySelectorAll('h2')].some(x=>x.textContent=='Why BetterMe?'),font:document.fonts.check('20px "Russo One"')}}""")
        one=r['l1h']<=float(r["fs"][:-2])*1.4 and r['l2h']<=float(r["fs"][:-2])*1.4 and r['l2top']>=r['l1bot']-1 and r['l1r']<=r['vw'] and not r['hx'] and r['why']
        if not one: bad+=1
        print(w,h,'OK' if one else 'FAIL',r)
        if os.environ.get('SHOTS'): pg.screenshot(path=os.path.join(os.environ['SHOTS'],f'h_{w}x{h}.png'))
        pg.close()
print('FAILS',bad);srv.kill();sys.exit(1 if bad else 0)
