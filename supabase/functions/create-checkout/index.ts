// Starts a Stripe Checkout for a plan. Called by the app with the signed-in client's token,
// or without one by the public web page for a visitor with no account (body.guest.email). Deploy with --no-verify-jwt:
// signed-in callers are checked here with auth.getUser, and a visitor needs no token. Never plans 'chal:...' for visitors.
// Secrets (Supabase > Edge Functions > Secrets): STRIPE_KEY (Kwan's restricted key), SITE_URL.
import Stripe from 'npm:stripe@17';
import { createClient } from 'npm:@supabase/supabase-js@2';
import { buildSession, cors, paymentsUntil, firstCharge, type FirstCharge, type MemberDiscount, type Promo } from '../_shared/logic.ts';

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

    let user = null, trial: FirstCharge | null = null, memberDiscount: MemberDiscount | null = null, challenge = null, promo: Promo | null = null;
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
        // Imported Vagaro members check out like everyone else; Kwan has already applied their discount (member_discounts).
        if ((subs.data || []).length) return json({ error: 'You already have a monthly membership.' }, 400);
        // Coach set a first charge date (a member moving over from Vagaro): nothing is charged until then.
        let firstDay = today;
        const mp = await admin.from('plans').select('ends_on').eq('user_id', uid).eq('plan_id', 'founder').eq('billing', 'manual').is('stripe_subscription_id', null).gte('ends_on', today).order('ends_on', { ascending: false }).limit(1).maybeSingle();
        if (mp.data?.ends_on) {
          trial = firstCharge(today, mp.data.ends_on as string);
          if (trial) firstDay = mp.data.ends_on as string;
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

    if (!user) {
      // A visitor with no sign-in. If that email already belongs to a member (or one Kwan imported from Vagaro), they sign in and buy
      // as themselves so their plan, discount and trial history apply. Only a brand new email gets an account made after payment.
      const ge = String(body.guest?.email || '').trim().toLowerCase();
      if (/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(ge) && ge.length <= 120) {
        const like = ge.replace(/[\\%_]/g, '\\$&');
        const [pf, im] = await Promise.all([admin.from('profiles').select('id').ilike('email', like).limit(1), admin.from('imported_members').select('email').ilike('email', like).limit(1)]);
        if (pf.data?.length || im.data?.length) return json({ error: 'You already have a BetterMe account. Sign in to buy.', signin: true }, 409);
        const code = String(body.promo || '').trim();
        if (code && !chalId) {
          const { data: pr } = await admin.rpc('check_promo', { p_code: code });
          if (!pr?.ok) return json({ error: pr?.error || 'That code isn\'t valid.' }, 400);
          if (pr.credits_off) return json({ error: 'That code gives free classes. Create your account in the app first, then enter it under Redeem on Home.' }, 400);
          promo = pr as Promo;
        }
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
