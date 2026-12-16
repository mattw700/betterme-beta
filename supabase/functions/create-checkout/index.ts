// Starts a Stripe Checkout for a plan. Called by the app with the signed-in client's token,
// or without one for guest checkout (the guest signs the waiver in the app first).
// Secrets (Supabase > Edge Functions > Secrets): STRIPE_KEY (Kwan's restricted key), SITE_URL.
import Stripe from 'npm:stripe@17';
import { createClient } from 'npm:@supabase/supabase-js@2';
import { buildSession, cors, paymentsUntil, type MemberDiscount, type Promo } from '../_shared/logic.ts';

const addDaysStr = (d: string, n: number) => new Date(Date.parse(d + 'T00:00:00Z') + n * 864e5).toISOString().slice(0, 10);
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { ...cors, 'Content-Type': 'application/json' } });

Deno.serve(async (req) => {
  if (req.method === 'OPTIONS') return new Response('ok', { headers: cors });
  if (req.method !== 'POST') return json({ error: 'Use POST.' }, 405);
  try {
    const url = Deno.env.get('SUPABASE_URL')!;
    const admin = createClient(url, Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!, { auth: { persistSession: false } });
    const body = await req.json().catch(() => ({}));
    const rawPlan = String(body.plan || '');
    const chalId = /^chal:[0-9a-f-]{36}$/i.test(rawPlan) ? rawPlan.slice(5) : null;
    const plan = chalId ? 'challenge' : rawPlan;

    const { data: settings, error: se } = await admin.from('business_settings').select('prices, rules, legal').eq('id', 1).single();
    if (se || !settings) return json({ error: 'Prices are not set up yet.' }, 500);

    let user = null, trial: { end: number; days: number } | null = null, memberDiscount: MemberDiscount | null = null, challenge = null, promo: Promo | null = null;
    const token = (req.headers.get('Authorization') || '').replace(/^Bearer\s+/i, '');
    const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Chicago' }).format(new Date());
    if (token && token !== Deno.env.get('SUPABASE_ANON_KEY')) {
      const { data } = await admin.auth.getUser(token);
      if (!data?.user) return json({ error: 'Please sign in again.' }, 401);
      const uid = data.user.id;
      const [signed, trials, disc, subs] = await Promise.all([
        admin.rpc('has_signed', { uid }),
        admin.from('plans').select('ends_on').eq('user_id', uid).eq('plan_id', 'trial'),
        admin.from('member_discounts').select('kind, pct, amount_cents, ends_on, months').eq('user_id', uid).maybeSingle(),
        admin.from('plans').select('ends_on').eq('user_id', uid).not('stripe_subscription_id', 'is', null).gte('ends_on', today),
      ]);
      if (plan === 'founder') {
        // Members imported from Vagaro keep their old price, so Coach Kwan starts their membership by hand.
        const prof = await admin.from('profiles').select('imported').eq('id', uid).maybeSingle();
        // ...unless Kwan already set up their membership in the app (payment due / first charge date): then they are asked to set up payment, so let them.
        const kwanSet = await admin.from('plans').select('id').eq('user_id', uid).eq('plan_id', 'founder').eq('billing', 'manual').is('stripe_subscription_id', null).limit(1);
        if (prof.data?.imported === 'vagaro' && !(kwanSet.data || []).length) return json({ error: 'Please contact Coach Kwan to start your membership.' }, 400);
        if ((subs.data || []).length) return json({ error: 'You already have a monthly membership.' }, 400);
        // Coach set a first charge date (a member moving over from Vagaro): the subscription starts then, so they aren't charged early.
        // Stripe needs the first charge at least 2 days out; sooner than that they pay now.
        let firstDay = today;
        const mp = await admin.from('plans').select('ends_on').eq('user_id', uid).eq('plan_id', 'founder').eq('billing', 'manual').is('stripe_subscription_id', null).gte('ends_on', addDaysStr(today, 3)).order('ends_on', { ascending: false }).limit(1).maybeSingle();
        if (mp.data?.ends_on) {
          firstDay = mp.data.ends_on as string;
          const [fy, fm, fd] = firstDay.split('-').map(Number);
          trial = { end: Math.floor(Date.UTC(fy, fm - 1, fd, 18, 0, 0) / 1000), days: Math.round((Date.UTC(fy, fm - 1, fd) - Date.parse(today + 'T00:00:00Z')) / 864e5) };
        }
        const d = disc.data as { kind: string; pct: number | null; amount_cents: number | null; ends_on: string | null; months: number | null } | null;
        if (d && (!d.ends_on || d.ends_on >= today)) {
          // member discount: lasts the number of monthly payments Kwan set, or until his end date, or until he removes it
          const payments = d.months ?? (d.ends_on ? paymentsUntil(firstDay, d.ends_on) : null);
          memberDiscount = { pct: d.kind === 'pct' ? d.pct : null, amount_cents: d.kind === 'amt' ? d.amount_cents : null, payments };
        }
      }
      if (chalId) {
        const [ch, entry, price] = await Promise.all([
          admin.from('challenges').select('title').eq('id', chalId).maybeSingle(),
          admin.from('challenge_entries').select('user_id').eq('challenge_id', chalId).eq('user_id', uid).maybeSingle(),
          admin.rpc('challenge_price', { p_challenge: chalId, p_user: uid }),
        ]);
        if (!ch.data) return json({ error: 'That challenge no longer exists.' }, 400);
        if (entry.data) return json({ error: 'You already joined this challenge.' }, 400);
        challenge = { id: chalId, title: String(ch.data.title || 'Challenge'), cents: Number(price.data) };
      }
      const rows = trials.data || [];
      user = { id: uid, email: data.user.email || '', signed: signed.data === true, hadTrial: rows.length > 0, onTrial: rows.some((r: { ends_on: string }) => r.ends_on >= today) };
      const code = String(body.promo || '').trim();
      if (code && !chalId) {
        const { data: pr } = await admin.rpc('check_promo', { p_code: code });
        if (!pr?.ok) return json({ error: pr?.error || 'That code isn\'t valid.' }, 400);
        const { data: used } = await admin.from('promo_redemptions').select('user_id').eq('promo_id', pr.id).eq('user_id', uid).maybeSingle();
        if (used) return json({ error: 'You already used that code.' }, 400);
        promo = pr as Promo;
      }
    }

    const prices: Record<string, number> = settings.prices || {};
    const out = buildSession({ plan, prices, rules: settings.rules || {}, siteUrl: Deno.env.get('SITE_URL') || 'https://bettermefitness.app', user, guest: user ? null : body.guest, legal: settings.legal, promo, memberDiscount, challenge, trial });
    if ('error' in out) return json({ error: out.error }, 400);

    const stripe = new Stripe(Deno.env.get('STRIPE_KEY')!, { httpClient: Stripe.createFetchHttpClient() });
    const params = out.params as Stripe.Checkout.SessionCreateParams;
    if (out.coupon) {
      const c = await stripe.coupons.create(out.coupon as Stripe.CouponCreateParams);
      params.discounts = [{ coupon: c.id }];
      delete params.allow_promotion_codes;   // Stripe refuses discounts and allow_promotion_codes together, even when it is false
    }
    const session = await stripe.checkout.sessions.create(params);
    return json({ url: session.url });
  } catch (e) {
    console.error('create-checkout', e);
    return json({ error: 'Checkout could not start. Please try again.' }, 500);
  }
});
