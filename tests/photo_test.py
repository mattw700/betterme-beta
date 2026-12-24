import asyncio, subprocess, time
from playwright.async_api import async_playwright
srv=subprocess.Popen(['python3','-m','http.server','8774'],cwd='/home/claude/betterme-beta',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
res=[]
def check(n,c,e=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+n+('' if c else ' -> '+str(e)))
async def run(b,w,h,tag):
    pg=await (await b.new_context(viewport={'width':w,'height':h},is_mobile=True,has_touch=True,device_scale_factor=2)).new_page(); errs=[]
    pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.route('**/version.json*',lambda r:r.abort())
    src=open('/home/claude/betterme-beta/join/index.html').read().replace('<script>\n{\n','<script>\n').replace('\n}\n</script>','\n</script>')
    await pg.route('**/index.html',lambda r:r.fulfill(status=200,content_type='text/html',body=src))
    await pg.goto('http://localhost:8774/join/index.html'); await pg.wait_for_timeout(400)
    await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(400)
    await pg.evaluate("S.guideSeen={coach:true,admin:true}; S.me='coach'; ui.tab='kchal'; render(); chForm('')"); await pg.wait_for_timeout(250)
    check(tag+'form has photo picker', await pg.locator('#ch-photo').count()==1 and 'Add a photo' in await pg.inner_text('#ch-photo-box'))
    await pg.set_input_files('#ch-photo','/tmp/not_photo.txt'); await pg.wait_for_timeout(250)
    check(tag+'non-photo refused', 'Pick a photo' in await pg.inner_text('#toast') and not await pg.evaluate("ui.chPhoto"))
    await pg.set_input_files('#ch-photo','/tmp/big_photo.jpg'); await pg.wait_for_timeout(700)
    info = await pg.evaluate("(()=>{const i=document.querySelector('#ch-photo-box img'); return i?{w:i.naturalWidth,h:i.naturalHeight,len:ui.chPhoto.length,jpg:ui.chPhoto.startsWith('data:image/jpeg')}:null})()")
    check(tag+'preview shows, shrunk to 1000px JPEG', info and info['w']==1000 and info['h']==625 and info['jpg'] and info['len']<400000, info)
    check(tag+'Change and Remove buttons appear', 'Change photo' in await pg.inner_text('#ch-photo-box') and 'Remove' in await pg.inner_text('#ch-photo-box'))
    await pg.screenshot(path=f'/tmp/photo_form_{w}.png')
    await pg.fill('#ch-title','Photo Challenge'); await pg.fill('#ch-goal','5')
    await pg.fill('#ch-start', await pg.evaluate("today()")); await pg.fill('#ch-end', await pg.evaluate("addDays(today(),20)"))
    await pg.evaluate("document.getElementById('chform').requestSubmit()"); await pg.wait_for_timeout(300)
    ch = await pg.evaluate("S.challenges.find(c=>c.title==='Photo Challenge')")
    check(tag+'photo saved with challenge', ch and ch['photo'].startswith('data:image/jpeg'))
    check(tag+'photo shows in the challenge sheet', await pg.locator('#sheetIn img.chphoto').count()==1)
    await pg.screenshot(path=f'/tmp/photo_sheet_{w}.png')
    await pg.evaluate("closeSheet()"); await pg.wait_for_timeout(150)
    check(tag+'photo shows on the list card', await pg.locator('#main .chcard img.chphoto').count()>=1)
    await pg.screenshot(path=f'/tmp/photo_list_{w}.png')
    # persists through reload
    await pg.reload(); await pg.wait_for_timeout(500)
    await pg.evaluate("S.guideSeen={coach:true,admin:true}; S.me='coach'; ui.tab='kchal'; render()"); await pg.wait_for_timeout(200)
    check(tag+'photo survives reload', await pg.locator('#main .chcard img.chphoto').count()>=1)
    # client sees it
    await pg.evaluate("S.me='u1'; ui.tab='chal'; render()"); await pg.wait_for_timeout(200)
    check(tag+'client sees photo on card', await pg.locator('#main .chcard img.chphoto').count()>=1)
    # edit: remove photo
    await pg.evaluate("S.me='coach'; ui.tab='kchal'; render(); chForm('%s')"%ch['id']); await pg.wait_for_timeout(250)
    check(tag+'edit form shows the saved photo', await pg.locator('#ch-photo-box img').count()==1)
    await pg.tap('#sheetIn [data-act=chphotorm]'); await pg.wait_for_timeout(150)
    check(tag+'Remove clears preview', 'Add a photo' in await pg.inner_text('#ch-photo-box'))
    await pg.evaluate("document.getElementById('chform').requestSubmit()"); await pg.wait_for_timeout(300)
    check(tag+'photo removed from challenge', await pg.evaluate("S.challenges.find(c=>c.title==='Photo Challenge').photo")=='' and await pg.locator('#sheetIn img.chphoto').count()==0)
    # challenge without photo unchanged on edit
    await pg.evaluate("chForm('%s')"%ch['id']); await pg.wait_for_timeout(200)
    check(tag+'no photo by default on edit', 'Add a photo' in await pg.inner_text('#ch-photo-box'))
    check(tag+'no errors', not errs, errs); await pg.close()
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
        await run(b,390,844,'portrait: '); await run(b,844,390,'landscape: ')
        await b.close()
    print('RESULT','PASS' if all(res) else 'FAIL',f'{sum(res)}/{len(res)}')
asyncio.run(main()); srv.terminate()
