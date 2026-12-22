// Private one-tap payment links for the Founder reminder email, plus the email itself.
// Pure code (Web Crypto only) so it can be tested with Node.

export const LINK_DAYS = 14;
const enc = new TextEncoder();
const b64 = (b: ArrayBuffer) => btoa(String.fromCharCode(...new Uint8Array(b))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');

async function mac(data: string, secret: string): Promise<string> {
  const key = await crypto.subtle.importKey('raw', enc.encode('paylink-v1:' + secret), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  return b64(await crypto.subtle.sign('HMAC', key, enc.encode(data)));
}

export async function signToken(userId: string, secret: string, now = Date.now()): Promise<string> {
  const data = userId + '.' + (Math.floor(now / 1000) + LINK_DAYS * 86400);
  return data + '.' + await mac(data, secret);
}

export async function readToken(token: string, secret: string, now = Date.now()): Promise<{ userId: string } | { error: 'bad' | 'expired' }> {
  const m = /^([0-9a-f-]{36})\.(\d{10})\.([A-Za-z0-9_-]{43})$/i.exec(token);
  if (!m) return { error: 'bad' };
  const good = await mac(m[1] + '.' + m[2], secret);
  let diff = 0;
  for (let i = 0; i < good.length; i++) diff |= good.charCodeAt(i) ^ m[3].charCodeAt(i);
  if (diff) return { error: 'bad' };
  if (Number(m[2]) * 1000 < now) return { error: 'expired' };
  return { userId: m[1] };
}

const esc = (s: string) => s.replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]!));

export const daysLeft = (today: string, end: string) => Math.round((Date.parse(end + 'T00:00:00Z') - Date.parse(today + 'T00:00:00Z')) / 864e5);
const longDate = (d: string) => new Intl.DateTimeFormat('en-US', { timeZone: 'UTC', weekday: 'long', month: 'short', day: 'numeric' }).format(new Date(d + 'T00:00:00Z'));

export function reminderEmail(o: { first: string; today: string; end: string; link: string; site: string }): { subject: string; html: string } {
  const n = daysLeft(o.today, o.end), when = longDate(o.end);
  const subject = n > 1 ? `${n} days left on your Founder membership` : n === 1 ? '1 day left on your Founder membership' : 'Set up your Founder membership payment';
  const F = 'Helvetica,Arial,sans-serif', H = "'Russo One',Impact,'Arial Black',Arial,sans-serif";
  const side = 'border-left:1px solid #2A2A2E;border-right:1px solid #2A2A2E;background:#151517;';
  const count = n >= 1 ? `<tr><td align="center" bgcolor="#151517" style="${side}padding:14px 20px 0;font-family:${H};"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="border:2px solid #E6373C;border-radius:14px;border-collapse:separate;"><tr><td align="center" style="padding:6px 12px 18px;"><div style="font-size:96px;line-height:1.05;color:#E6373C;">${n}</div><div style="font-size:20px;letter-spacing:3px;color:#FFFFFF;">${n === 1 ? 'DAY' : 'DAYS'} LEFT</div></td></tr></table></td></tr>` : '';
  const name = o.first ? esc(o.first) + ', don&rsquo;t' : 'Don&rsquo;t';
  const ends = n >= 1 ? `Your Founder membership ends <b style="color:#FFFFFF">${when}</b>.` : n === 0 ? `Your Founder membership ends <b style="color:#FFFFFF">today</b>.` : `Your Founder membership ended <b style="color:#FFFFFF">${when}</b>.`;
  // Stripe needs 2 days' notice to put off a first charge (see pay-link), so inside that window they pay at once.
  const later = n >= 3;
  const steps: [string, string][] = [
    ['Tap Set up payment', 'Secure checkout opens with your Founder price. No sign-in.'],
    ['Add your card', 'Card, Apple Pay or Cash App Pay, on Stripe&rsquo;s page.'],
    ['You&rsquo;re all set', later ? `Your first charge is ${when}. Stripe may call the days until then a free trial.` : 'Your first payment goes through right away.'],
  ];
  const list = steps.map(([t, d], i) => { const gap = i < steps.length - 1 ? 18 : 0; return `<tr><td width="44" valign="top" style="padding:0 0 ${gap}px;"><div style="width:28px;height:28px;line-height:28px;border-radius:16px;border:2px solid #E6373C;text-align:center;font-weight:700;font-size:14px;color:#FFFFFF;">${i + 1}</div></td><td valign="top" align="left" style="padding:4px 0 ${gap}px;"><div style="font-size:16px;font-weight:700;line-height:1.35;color:#FFFFFF;">${t}</div><div style="margin-top:3px;font-size:14px;line-height:1.45;color:#ABABB0;">${d}</div></td></tr>`; }).join('');
  const html = `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark light"><title>${esc(subject)}</title></head>
<body style="margin:0;padding:0;background:#0B0B0C;"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="#0B0B0C"><tr><td align="center" style="padding:20px 12px;"><table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0" style="width:100%;max-width:600px;font-family:${F};">
<tr><td align="center" bgcolor="#151517" style="${side}border-top:1px solid #2A2A2E;border-radius:18px 18px 0 0;padding:22px 20px 8px;"><img src="${o.site}/logo.png" width="190" alt="BetterMe Fitness &amp; Performance" style="display:block;width:190px;height:auto;border:0;"></td></tr>
${count}
<tr><td align="center" bgcolor="#151517" style="${side}padding:22px 24px 26px;"><div style="font-size:20px;font-weight:700;line-height:1.35;color:#FFFFFF;">${name} lose your spot in class.</div><p style="margin:10px 0 0;font-size:16px;line-height:1.5;color:#ABABB0;">${ends} Add your card to keep booking at your Founder price.</p></td></tr>
<tr><td bgcolor="#151517" style="${side}padding:0 20px 24px;"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="border:1px solid #2A2A2E;border-radius:14px;"><tr><td style="padding:18px 16px;"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">${list}</table></td></tr></table></td></tr>
<tr><td align="center" bgcolor="#151517" style="${side}border-bottom:1px solid #2A2A2E;border-radius:0 0 18px 18px;padding:0 20px 26px;"><a href="${esc(o.link)}" style="display:block;background:#E6373C;border-radius:12px;padding:18px;text-align:center;font-size:18px;font-weight:700;color:#FFFFFF;text-decoration:none;">Set up payment</a><p style="margin:14px 0 0;font-size:13px;line-height:1.5;color:#ABABB0;">This link is just for you, so please don&rsquo;t forward it.</p></td></tr>
<tr><td align="center" style="padding:16px 12px 0;font-size:12px;color:#8A8A90;">Questions? Just reply to this email.</td></tr></table></td></tr></table></body></html>`;
  return { subject, html };
}
