# Vagaro spreadsheet mapping: names, phone, gender, customer since, membership -> Founder.
import asyncio, os
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
async def main():
  res = []
  def check(n, c, x=''): res.append(bool(c)); print(('PASS ' if c else 'FAIL ') + n, '' if c else str(x)[:300])
  async with async_playwright() as p:
    b = await p.chromium.launch(); pg = await b.new_page()
    src = open(ROOT + '/join/index.html', encoding='utf-8').read().replace('<script>\n{\n', '<script>\n', 1)
    k = src.rindex('\n}\n</script>'); src = src[:k] + '\n</script>' + src[k + len('\n}\n</script>'):]
    await pg.route('**/version.json*', lambda r: r.abort()); await pg.route('**/index.html', lambda r: r.fulfill(body=src, content_type='text/html'))
    await pg.goto('http://localhost:8773/join/index.html')
    r = await pg.evaluate("""mapClients([['Customer Since','First Name','Last Name','Email','Mobile Phone','Gender','Membership'],
      ['12/3/26','ann','lee','Ann@X.com ','(469) 555-0101','Female','Founder Membership'],
      ['2024-01-15','bob','ray','bob@x.com','','M',''],
      ['Jan 5, 2023','cat','sky','cat@x.com','','Non-binary','None'],
      ['','dan','poe','dan@x.com','','Unknown','Expired'],
      ['3/4/99','eve','fox','eve@x.com','','','Gold'],
      ['','fay','roe','fay@x.com','','','---'],['','gus','lee','gus@x.com','','','-']])""")
    L = {c['email']: c for c in r['list']}
    check('names joined', L['ann@x.com']['name'] == 'Ann Lee')
    check('2-digit year', L['ann@x.com']['since'] == '2026-12-03', L['ann@x.com'])
    check('iso + text dates', L['bob@x.com']['since'] == '2024-01-15' and L['cat@x.com']['since'] == '2023-01-05', L)
    check('gender mapped', [L[e]['gender'] for e in ('ann@x.com','bob@x.com','cat@x.com','dan@x.com')] == ['female','male','',''])
    check('founder only for real memberships', [L[e]['founder'] for e in ('ann@x.com','bob@x.com','cat@x.com','dan@x.com','eve@x.com')] == [True, False, False, False, True], L)
    check('dash membership is not founder', not L['fay@x.com']['founder'] and not L['gus@x.com']['founder'], L)
    check('1999 two-digit year', L['eve@x.com']['since'] == '1999-03-04')
    await b.close()
  print('RESULT', 'PASS' if all(res) else 'FAIL', sum(res), '/', len(res))
asyncio.run(main())
