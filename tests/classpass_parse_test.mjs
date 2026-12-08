// Parser tests. The emails below are SYNTHETIC (made from the layouts other studios' systems describe), not real ClassPass mail.
// Replace/add a real sample from Kwan's inbox before launch. Run: node tests/classpass_parse_test.mjs
import { parse, classify, parseWhen, fromClassPass, toText } from '../supabase/functions/_shared/classpass.ts';
let bad = 0; const ok = (n, c, e) => { console.log((c ? 'PASS ' : 'FAIL ') + n + (c ? '' : ' -> ' + JSON.stringify(e))); if (!c) bad++; };

ok('subject booking', classify('ClassPass user reservation') === 'booking');
ok('subject booking with Fwd', classify('Fwd: ClassPass user reservation') === 'booking');
ok('subject cancel', classify('ClassPass reservation canceled by user') === 'cancel');
ok('subject cancel (British spelling)', classify('ClassPass reservation cancelled by user') === 'cancel');
ok('subject roster', classify('ClassPass Daily Roster') === 'roster');
ok('subject marketing ignored', classify('Your ClassPass payout is on the way') === 'other');
ok('sender check', fromClassPass('ClassPass <noreply@info.classpass.com>', '') && !fromClassPass('evil@x.com', 'hi'));

ok('when: long form', parseWhen('Tuesday, December 10, 2026 at 6:00 AM') === '2026-12-10T06:00');
ok('when: pm', parseWhen('Dec 10, 2026 6:30 PM') === '2026-12-10T18:30');
ok('when: noon', parseWhen('Dec 10 2026 12:00 PM') === '2026-12-10T12:00' && parseWhen('Dec 10 2026 12:15 AM') === '2026-12-10T00:15');
ok('when: slashes', parseWhen('12/10/2026 5:45pm') === '2026-12-10T17:45');
ok('when: iso', parseWhen('2026-12-10 18:00') === '2026-12-10T18:00');
ok('when: no time -> null', parseWhen('December 10, 2026') === null);
ok('when: garbage -> null', parseWhen('soon') === null);

const plain = `Hi BetterMe,

A ClassPass user has reserved a spot in your class.

Reservation key: 0123456789abcdef0123456789abcdef
Class: Boot Camp
Location: BetterMe Fitness - Main
Date: Tuesday, December 10, 2026
Time: 6:00 AM

Reservation made by: Jane Doe
Email: Jane.Doe@Example.com
`;
let p = parse('ClassPass user reservation', plain);
ok('plain: fields', p.kind === 'booking' && p.reservation === '0123456789abcdef0123456789abcdef' && p.className === 'Boot Camp' && p.localStart === '2026-12-10T06:00' && p.name === 'Jane Doe' && p.email === 'jane.doe@example.com' && p.location === 'BetterMe Fitness - Main', p);

const html = `<html><body><table><tr><td>Reservation ID</td><td>0123456789ABCDEF0123456789ABCDEF</td></tr>
<tr><td>Class name</td><td>Yoga &amp; Mobility</td></tr><tr><td>Location</td><td>Main</td></tr>
<tr><td>Date and time</td><td>Dec 10, 2026 at 7:00 PM</td></tr></table>
<p>Member information</p><table><tr><td>Name</td><td>Sam O&#39;Neil</td></tr><tr><td>Email</td><td>sam@example.com</td></tr></table>
<p>Questions? support@classpass.com</p></body></html>`;
p = parse('ClassPass user reservation', html);
ok('html: fields', p.reservation === '0123456789abcdef0123456789abcdef' && p.className === 'Yoga & Mobility' && p.localStart === '2026-12-10T19:00' && p.name === "Sam O'Neil" && p.email === 'sam@example.com', p);

const noEmail = plain.replace(/Email: .*\n/, '');
p = parse('ClassPass user reservation', noEmail);
ok('no member email: name kept, email null (Matt unsure ClassPass sends one)', p.name === 'Jane Doe' && p.email === null && p.reservation, p);

p = parse('ClassPass reservation canceled by user', plain.replace('reserved', 'canceled'));
ok('cancel parsed', p.kind === 'cancel' && p.reservation === '0123456789abcdef0123456789abcdef', p);

p = parse('ClassPass user reservation', 'Something completely different');
ok('unreadable booking: nothing guessed', p.kind === 'booking' && !p.reservation && !p.localStart && !p.name, p);
p = parse('ClassPass Daily Roster', plain);
ok('roster: no fields read', p.kind === 'roster' && !p.reservation, p);
ok('classpass address never taken as the rider email', parse('ClassPass user reservation', plain.replace(/Email: .*/, 'Email: noreply@info.classpass.com')).email === null);
process.exit(bad ? 1 : 0);
