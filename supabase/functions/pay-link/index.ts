// One-tap Founder payment from the reminder email. The page bettermefitness.app/pay/ posts the private token from the
// link; this starts the same Stripe Checkout the app would (member discount, first charge date). No sign-in.
// verify_jwt off. Secrets already set: STRIPE_KEY, SITE_URL.
import Stripe from 'npm:stripe@17';
import { createClient } from 'npm:@supabase/supabase-js@2';
import { buildSession, cors, paymentsUntil, type MemberDiscount } from '../_shared/logic.ts';
import { readToken } from '../_shared/paylink.ts';

const addDaysStr = (d: string, n: number) => new Date(Date.parse(d + 'T00:00:00Z') + n * 864e5).toISOString().slice(0, 10);
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { ...cors, 'Content-Type': 'application/json' } });

Deno.serve(async (req) => {
  if (req.method === 'OPTIONS') return new Response('ok', { headers: cors });
  if (req.method !== 'POST') return json({ state: 'bad' }, 405);
  try {
    const body = await req.json().catch(() => ({}));
    const token = String(body.t || '');
    const key = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!;
    const who = await readToken(token, key);
    if ('error' in who) return json({ state: who.error });
    const uid = who.userId;
    const admin = createClient(Deno.env.get('SUPABASE_URL')!, key, { auth: { persistSession: false } });
    const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Chicago' }).format(new Date());

    const [settings, account, signed, founder, disc] = await Promise.all([
      admin.from('business_settings').select('prices, rules, legal').eq('id', 1).single(),
      admin.auth.admin.getUserById(uid),
      admin.rpc('has_signed', { uid }),
      admin.from('plans').select('ends_on, billing, stripe_subscription_id').eq('user_id', uid).eq('plan_id', 'founder'),
      admin.from('member_discounts').select('kind, pct, amount_cents, ends_on, months').eq('user_id', uid).maybeSingle(),
    ]);
    if (settings.error || !settings.data || founder.error || disc.error) return json({ state: 'error' }, 500);
    const rows = (founder.data || []) as { ends_on: string; billing: string | null; stripe_subscription_id: string | null }[];
    if (rows.some((r) => r.stripe_subscription_id && r.ends_on >= today)) return json({ state: 'done' });
    // only while the coach-set Founder membership is still on the account
    const manual = rows.filter((r) => r.billing === 'manual' && !r.stripe_subscription_id).map((r) => r.ends_on).sort().reverse();
    const user = account.data?.user;
    if (!user?.email || !manual.length) return json({ state: 'bad' });

    let firstDay = today, trial: { end: number; days: number } | null = null, memberDiscount: MemberDiscount | null = null;
    // Stripe needs the first charge at least 2 days out; sooner than that they pay now.
    if (manual[0] >= addDaysStr(today, 3)) {
      firstDay = manual[0];
      const [y, m, d] = firstDay.split('-').map(Number);
      trial = { end: Math.floor(Date.UTC(y, m - 1, d, 18) / 1000), days: Math.round((Date.UTC(y, m - 1, d) - Date.parse(today + 'T00:00:00Z')) / 864e5) };
    }
    const x = disc.data as { kind: string; pct: number | null; amount_cents: number | null; ends_on: string | null; months: number | null } | null;
    if (x && (!x.ends_on || x.ends_on >= today)) {
      const payments = x.months ?? (x.ends_on ? paymentsUntil(firstDay, x.ends_on) : null);
      memberDiscount = { pct: x.kind === 'pct' ? x.pct : null, amount_cents: x.kind === 'amt' ? x.amount_cents : null, payments };
    }

    const site = (Deno.env.get('SITE_URL') || 'https://bettermefitness.app').replace(/\/$/, '');
    const out = buildSession({ plan: 'founder', prices: settings.data.prices || {}, rules: settings.data.rules || {}, siteUrl: site, legal: settings.data.legal,
      user: { id: uid, email: user.email, signed: signed.data === true, hadTrial: false, onTrial: false }, memberDiscount, trial });
    if ('error' in out) return json({ state: 'contact' });

    const stripe = new Stripe(Deno.env.get('STRIPE_KEY')!, { httpClient: Stripe.createFetchHttpClient() });
    const params = out.params as Stripe.Checkout.SessionCreateParams;
    params.success_url = site + '/pay/?s=done';
    params.cancel_url = site + '/pay/?s=cancelled#t=' + token;
    if (out.coupon) {
      const c = await stripe.coupons.create(out.coupon as Stripe.CouponCreateParams);
      params.discounts = [{ coupon: c.id }];
      delete params.allow_promotion_codes;
    }
    const session = await stripe.checkout.sessions.create(params);
    return json({ url: session.url });
  } catch (e) {
    console.error('pay-link', e);
    return json({ state: 'error' }, 500);
  }
});
