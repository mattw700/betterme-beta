# Profile photo is saved to the account (profiles.avatar) and follows the member to another phone.
import asyncio, json, os, io
from playwright.async_api import async_playwright
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SH = os.environ.get('SHOTS')
M = '33333333-3333-3333-3333-333333333333'
buf = io.BytesIO(); Image.new('RGB', (600, 400), (200, 30, 40)).save(buf, 'JPEG'); JPG = buf.getvalue()
async def main():
  res = []
  def check(n, c, x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n, '' if c else str(x)[:300])
  async with async_playwright() as p:
    b = await p.chromium.launch(executable_path='/opt/pw-browsers/chromium', args=['--no-sandbox'])
    for w, hgt in [(320, 640), (360, 740), (375, 812), (390, 844), (430, 932), (568, 320), (844, 390), (820, 1180), (1024, 768), (1280, 800), (1440, 900), (1920, 1080)]:
      pre = f'{w}x{hgt}'; server = {'avatar': None}; fail = {'on': False}; calls = []
      src = open(ROOT + '/join/index.html', encoding='utf-8').read().replace('<script>\n{\n', '<script>\n', 1)
      k = src.rindex('\n}\n</script>'); src = src[:k] + '\n</script>' + src[k + len('\n}\n</script>'):]
      async def h(r):
        u = r.request.url; path = u.split('supabase.co')[1]; m = r.request.method; post = r.request.post_data
        if 'rest/v1/profiles' in path and m == 'PATCH':
          calls.append(json.loads(post))
          if fail['on']: return await r.fulfill(status=500, content_type='application/json', body='{"message":"x"}')
          server.update(json.loads(post)); return await r.fulfill(status=204, body='')
        body = '[]' if 'rest/v1' in path else '{}'
        if 'rest/v1/profiles' in path: body = json.dumps([{'id': M, 'name': 'Member One', 'email': 'one@x.com', 'phone': '5125551212', 'role': 'client', 'avatar': server['avatar'], 'gender': 'male'}])
        await r.fulfill(status=200, content_type='application/json', body=body)
      async def boot(clear):
        ctx = await b.new_context(viewport={'width': w, 'height': hgt}, device_scale_factor=1); pg = await ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.route('**/version.json*', lambda r: r.abort()); await pg.route('**/index.html', lambda r: r.fulfill(body=src, content_type='text/html')); await pg.route('**/*.supabase.co/**', h)
        await pg.goto('http://localhost:8773/join/index.html'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)
        await pg.evaluate(f"""S.users=[{{id:'{M}',uid:'{M}',name:'Member One',email:'one@x.com',role:'client',live:true}}]; S.me='{M}'; S.setup={{'{M}':{{home:true,push:true,done:true}}}};
          sb.keep({{at:'a',rt:'r',exp:Date.now()+3e6,uid:'{M}',email:'one@x.com'}}); closeSheet(); render()""")
        await pg.evaluate("hydrate(true)"); await pg.wait_for_timeout(700)
        await pg.evaluate("document.getElementById('boot')?.remove(); document.head.insertAdjacentHTML('beforeend','<style>*{animation:none!important;transition:none!important}</style>')")
        await pg.evaluate("closeSheet(); ui.tab='profile'; render()"); await pg.wait_for_timeout(300)
        return pg, errs
      pg, errs = await boot(True)
      await pg.set_input_files('#av-file', {'name': 'a.jpg', 'mimeType': 'image/jpeg', 'buffer': JPG}); await pg.wait_for_timeout(800)
      check(pre + ' upload PATCHes profiles.avatar with a data URL', calls and str(calls[-1].get('avatar', '')).startswith('data:image/jpeg'), calls[-1:] )
      check(pre + ' shown in app', await pg.evaluate("!!me().photo"))
      if SH: await pg.screenshot(path=f'{SH}/av_{pre}.png')
      # second phone: fresh storage, same account
      pg2, errs2 = await boot(True)
      check(pre + ' second phone shows the saved photo', await pg2.evaluate("!!me().photo && me().photo.startsWith('data:image/jpeg')"))
      # remove
      await pg2.evaluate("document.querySelector('[data-act=avrm]').click()"); await pg2.wait_for_timeout(600)
      check(pre + ' remove clears it on the server', server['avatar'] is None and calls[-1] == {'avatar': None}, calls[-1:])
      pg3, errs3 = await boot(True)
      check(pre + ' third phone has no photo', await pg3.evaluate("!me().photo"))
      # a photo that only lived on this phone (picked before the fix) is sent up, not dropped, when the app opens
      fail['on'] = False; server['avatar'] = None; calls.clear()
      pg4, errs4 = await boot(True)
      await pg4.evaluate("(() => { const u = me(); u.photo = 'data:image/jpeg;base64,/9j/AAAA'; DB.save(); })()")
      await pg4.evaluate("hydrate(true)"); await pg4.wait_for_timeout(800)
      check(pre + ' local-only photo kept after relaunch load', await pg4.evaluate("!!me().photo"))
      check(pre + ' local-only photo uploaded to the account', server['avatar'] == 'data:image/jpeg;base64,/9j/AAAA', server)
      server['avatar'] = None
      # failure: not saved, not shown
      fail['on'] = True
      await pg3.set_input_files('#av-file', {'name': 'a.jpg', 'mimeType': 'image/jpeg', 'buffer': JPG}); await pg3.wait_for_timeout(800)
      check(pre + ' failed save does not show photo', await pg3.evaluate("!me().photo"))
      check(pre + ' no sideways scroll', not await pg.evaluate("document.documentElement.scrollWidth > innerWidth + 1"))
      check(pre + ' no page errors', not (errs + errs2 + errs3), errs + errs2 + errs3)
    await b.close()
  print(f'{sum(res)}/{len(res)} passed'); raise SystemExit(0 if all(res) else 1)
asyncio.run(main())
