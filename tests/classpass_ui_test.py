# ClassPass riders on the coach roster + "needs a look" sheet, at phone/tablet/desktop/landscape sizes. SHOTS=dir saves screenshots.
import asyncio, os, sys
from playwright.async_api import async_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SH=os.environ.get('SHOTS')
res=[]
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)))
SIZES=[(320,640,1),(360,740,1),(375,812,1),(390,844,1),(430,932,1),(768,1024,1),(1024,768,0),(1280,800,0),(1440,900,0),(1920,1080,0),(568,320,1),(844,390,1)]
async def run(b,w,h,mob):
    tag=f'{w}x{h} '
    ctx=await b.new_context(viewport={'width':w,'height':h},is_mobile=bool(mob),has_touch=bool(mob)); pg=await ctx.new_page(); errs=[]
    pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.route('**/version.json*',lambda r:r.abort())
    src=open(ROOT+'/index.html').read().replace('<script>\n{\n','<script>\n').replace('\n}\n</script>','\n</script>')
    await pg.route('**/index.html',lambda r:r.fulfill(status=200,content_type='text/html',body=src))
    await pg.route('**/*.supabase.co/**',lambda r:r.abort())
    await pg.goto('file://'+ROOT+'/index.html') if False else await pg.goto('http://localhost:8791/index.html')
    await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(400)
    await pg.add_style_tag(content='#boot{display:none!important}*{animation:none!important;transition:none!important}')
    await pg.evaluate("""S.guideSeen={coach:true,admin:true}; S.me='coach'; S.users.find(u=>u.id==='coach').live=true;
      const c=S.classes.filter(c=>!isPast(c)).sort(byWhen)[0]; window.C=c; c.cap=30; c.extra=0; c.booked=[{u:'u1',via:'member'}];
      c.cp=[{id:'r1',name:'Amy Lee',u:'u1',also:true},{id:'r2',name:'Jane Doe',u:'',also:false},{id:'r3',name:'Sam O\\'Neil-Fitzgerald-Hernandez',u:'u2',also:false}];
      ui.cpAt=Date.now()+1e9; ui.cpRev=[{id:'i1',reason:'no class on the schedule at that time',class_name:'Boot Camp',local_start:'2026-12-10T06:00:00',rider_name:'Bob Stone',rider_email:'b@x.com'},{id:'i2',reason:'two classes at that time and the name did not pick one',class_name:'Yoga',local_start:'2026-12-10T07:00:00',rider_name:'Kate Long Name Example',rider_email:''}];
      ui.tab='today'; render();""")
    await pg.wait_for_timeout(300)
    t=await pg.inner_text('#main')
    check(tag+'today shows the review button with a count','ClassPass needs a look · 2' in t,t[:300])
    check(tag+'counted: member + 2 non-duplicate riders = 3', await pg.evaluate("count(C)")==3, await pg.evaluate("count(C)"))
    await pg.evaluate("classSheet(C.id)"); await pg.wait_for_timeout(250)
    t=await pg.inner_text('#sheetIn')
    check(tag+'roster header counts riders','3 / 30 booked' in t,t[:200])
    check(tag+'also-booked member flagged once, not listed twice','Also on ClassPass' in t and t.count('Amy Lee')==0,t)
    check(tag+'unlinked rider listed with ClassPass tag','Jane Doe' in t and 'ClassPass' in t,t)
    ov=await pg.evaluate("(()=>{const e=document.getElementById('sheetIn');return e.scrollWidth-e.clientWidth})()")
    check(tag+'roster sheet has no sideways scroll',ov<=1,ov)
    if SH: await pg.screenshot(path=f'{SH}/cp_roster_{w}x{h}.png')
    await pg.evaluate("closeSheet()"); await pg.evaluate("cpSheet()"); await pg.wait_for_timeout(250)
    t=await pg.inner_text('#sheetIn')
    check(tag+'review sheet lists both items with their reason','Bob Stone' in t and 'Kate Long Name Example' in t and 'no class on the schedule' in t and 'Place on class' in t and 'Dismiss' in t,t[:300])
    check(tag+'review sheet: a class picker per item', await pg.evaluate("document.querySelectorAll('#sheetIn select').length")==2)
    ov=await pg.evaluate("(()=>{const e=document.getElementById('sheetIn');return e.scrollWidth-e.clientWidth})()")
    check(tag+'review sheet has no sideways scroll',ov<=1,ov)
    small=await pg.evaluate("[...document.querySelectorAll('#sheetIn button')].filter(b=>b.getBoundingClientRect().height<36).length")
    check(tag+'buttons are at least 36px tall',small==0,small)
    if SH: await pg.screenshot(path=f'{SH}/cp_review_{w}x{h}.png')
    await pg.evaluate("document.querySelector('#sheetIn select').selectedIndex=1")
    check(tag+'no page errors',not errs,errs)
    await ctx.close()
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch()
        for w,h,m in SIZES: await run(b,w,h,m)
        await b.close()
    print(f'{sum(res)}/{len(res)} passed'); sys.exit(0 if all(res) else 1)
asyncio.run(main())
