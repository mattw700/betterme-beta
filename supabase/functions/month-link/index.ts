// One-time payment for one month of Founder Membership, from a private link. The page bettermefitness.app/pay/month/ posts the token.
// Starts a one-time Stripe Checkout (never a subscription) and saves the payment to purchases once Stripe says it is paid.
// Body: {t} starts or resumes checkout, {t, check: true} only reports whether it is paid. No sign-in: verify_jwt off.
// Secrets already set: STRIPE_KEY, SITE_URL.
import Stripe from 'npm:stripe@17';
import { createClient } from 'npm:@supabase/supabase-js@2';
import { cors } from '../_shared/logic.ts';
import { findLink, monthCents, sortSessions, type Discount } from '../_shared/monthlink.ts';

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { ...cors, 'Content-Type': 'application/json' } });

Deno.serve(async (req) => {
  if (req.method === 'OPTIONS') return new Response('ok', { headers: cors });
  if (req.method !== 'POST') return json({ state: 'bad' }, 405);
  try {
    const body = await req.json().catch(() => ({}));
    const token = String(body.t || '');
    const link = await findLink(token);
    if (!link) return json({ state: 'bad' });
    const admin = createClient(Deno.env.get('SUPABASE_URL')!, Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!, { auth: { persistSession: false } });
    const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Chicago' }).format(new Date());
    const [settings, account, disc] = await Promise.all([
      admin.from('business_settings').select('prices').eq('id', 1).single(),
      admin.auth.admin.getUserById(link.user),
      admin.from('member_discounts').select('kind, pct, amount_cents, ends_on').eq('user_id', link.user).maybeSingle(),
    ]);
    const email = account.data?.user?.email;
    if (settings.error || disc.error || !email) return json({ state: 'error' }, 500);

    const stripe = new Stripe(Deno.env.get('STRIPE_KEY')!, { httpClient: Stripe.createFetchHttpClient() });
    const list = await stripe.checkout.sessions.list({ customer_details: { email }, limit: 100 });
    const past = sortSessions(list.data as never, link.key);
    if (past.paid) {
      const { error } = await admin.from('purchases').upsert({ user_id: link.user, plan_id: 'founder', amount_cents: past.paid.amount_total ?? 0, method: 'Card', stripe_ref: past.paid.id }, { onConflict: 'stripe_ref', ignoreDuplicates: true });
      if (error) console.error('month-link purchase', error);
      return json({ state: 'paid' });
    }
    if (body.check === true) return json({ state: 'unpaid' });
    if (today > link.until) return json({ state: 'expired' });
    if (past.open) return json({ url: past.open.url });

    const cents = monthCents((settings.data.prices || {}).founder, disc.data as Discount, today);
    if (cents === null) return json({ state: 'error' }, 500);
    const page = (Deno.env.get('SITE_URL') || 'https://bettermefitness.app').replace(/\/$/, '') + '/pay/month/';
    const meta = { month_link: link.key };   // no "plan" here, so stripe-webhook leaves this payment alone
    const session = await stripe.checkout.sessions.create({
      mode: 'payment', customer_email: email, metadata: meta, payment_intent_data: { metadata: meta }, payment_method_types: ['card'],
      line_items: [{ quantity: 1, price_data: { currency: 'usd', unit_amount: cents, product_data: { name: 'BetterMe Fitness \u00b7 ' + link.name } } }],
      success_url: page + '?s=done#t=' + token, cancel_url: page + '?s=cancelled#t=' + token,
    }, { idempotencyKey: 'month-' + link.key + '-' + past.count + '-' + cents });
    return json({ url: session.url });
  } catch (e) {
    console.error('month-link', e);
    return json({ state: 'error' }, 500);
  }
});
