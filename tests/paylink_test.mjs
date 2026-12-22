// node --experimental-strip-types tests/paylink_test.mjs
import { signToken, readToken, reminderEmail, LINK_DAYS } from '../supabase/functions/_shared/paylink.ts';
let fail = 0; const check = (n, c) => { console.log((c ? 'PASS ' : 'FAIL ') + n); if (!c) fail++; };
const id = '11111111-2222-3333-4444-555555555555', now = Date.parse('2026-12-22T08:00:00Z');
const t = await signToken(id, 's3cret', now);
check('good token reads back', (await readToken(t, 's3cret', now)).userId === id);
check('wrong key refused', (await readToken(t, 'other', now)).error === 'bad');
check('other member id refused', (await readToken(t.replace('11111111', '99999999'), 's3cret', now)).error === 'bad');
check('longer expiry refused', (await readToken(t.replace(/\.(\d{10})\./, (_, e) => '.' + (+e + 999999) + '.'), 's3cret', now)).error === 'bad');
check('expires after ' + LINK_DAYS + ' days', (await readToken(t, 's3cret', now + (LINK_DAYS * 864e5) + 2000)).error === 'expired');
check('junk refused', (await readToken('hello', 's3cret', now)).error === 'bad');
const mail = (end, first = 'Jo') => reminderEmail({ first, today: '2026-12-22', end, link: 'https://x/pay/#t=abc', site: 'https://x' });
check('5 days', mail('2026-12-27').subject.startsWith('5 days') && mail('2026-12-27').html.includes('first charge is Sunday, Dec 27'));
check('last days still charge on the date', mail('2026-12-23').html.includes('first charge is Wednesday, Dec 23'));
check('charge day', mail('2026-12-22').html.includes('first charge is today'));
check('1 day singular', mail('2026-12-23').subject.startsWith('1 day ') && mail('2026-12-23').html.includes('>DAY LEFT<'));
check('ends today: no count', !mail('2026-12-22').html.includes('LEFT<'));
check('name escaped', !mail('2026-12-27', '<img>').html.includes('<img>,'));
process.exit(fail ? 1 : 0);
