// One-time payment for one month of Founder Membership, from a private link. The page bettermefitness.app/pay/month/ posts the token.
// Starts a one-time Stripe Checkout (never a subscription) and saves the payment to purchases once Stripe says it is paid.
// Body: {t} starts or resumes checkout, {t, check: true} only reports whether it is paid. No sign-in: verify_jwt off.
// {t, charge: code} charges the card saved on the member's membership instead (webmaster only, separate private code). Once either is paid, nothing more can be charged.
// Secrets already set: STRIPE_KEY, SITE_URL, RESEND_API_KEY.
import Stripe from 'npm:stripe@17';
import { createClient } from 'npm:@supabase/supabase-js@2';
import { cors } from '../_shared/logic.ts';
import { sendPaymentEmails } from '../_shared/payment_notice.ts';
import { findLink, mayCharge, sortSessions } from '../_shared/monthlink.ts';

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
    const account = await admin.auth.admin.getUserById(link.user);
    const email = account.data?.user?.email;
    if (!email) return json({ state: 'error' }, 500);

    const stripe = new Stripe(Deno.env.get('STRIPE_KEY')!, { httpClient: Stripe.createFetchHttpClient() });
    const list = await stripe.checkout.sessions.list({ customer_details: { email }, limit: 100 });
    const past = sortSessions(list.data as never, link.key);
    // the membership's customer and saved card; a charge made to that card for this same month also counts as paid
    const plan = await admin.from('plans').select('stripe_subscription_id').eq('user_id', link.user).not('stripe_subscription_id', 'is', null).order('created_at', { ascending: false }).limit(1).maybeSingle();
    if (plan.error) return json({ state: 'error' }, 500);
    const sub = plan.data ? await stripe.subscriptions.retrieve(plan.data.stripe_subscription_id, { expand: ['customer'] }) : null;
    const customer = sub?.customer as Stripe.Customer | undefined;
    const tried = customer ? (await stripe.paymentIntents.list({ customer: customer.id, limit: 100 })).data.filter((p) => p.metadata?.month_link === link.key) : [];
    const charged = tried.find((p) => p.status === 'succeeded');
    const save = async (ref: string, cents: number) => {
      const { data, error } = await admin.from('purchases').upsert({ user_id: link.user, plan_id: 'founder', amount_cents: cents, method: 'Card', stripe_ref: ref }, { onConflict: 'stripe_ref', ignoreDuplicates: true }).select('id');
      if (error) return console.error('month-link purchase', error);
      if (!data?.length) return;   // saved before: the emails already went out
      const { data: pr } = await admin.from('profiles').select('name').eq('id', link.user).maybeSingle();
      await sendPaymentEmails({ memberName: pr?.name ?? '', memberEmail: email, plan: link.name, cents, kind: 'new' });   // Kwan and the member; never throws
    };
    if (past.paid || charged) {
      if (past.paid) await save(past.paid.id, past.paid.amount_total ?? 0); else await save(charged!.id, charged!.amount_received);
      return json({ state: 'paid' });
    }
    if (tried.some((p) => p.status === 'processing')) return json({ state: 'unpaid' });
    if (body.check === true) return json({ state: 'unpaid' });
    if (today > link.until) return json({ state: 'expired' });
    if (body.charge !== undefined) {
      if (!await mayCharge(link, String(body.charge))) return json({ state: 'bad' });
      const ref = (v: string | { id: string } | null | undefined) => typeof v === 'string' ? v : v?.id;
      const card = ref(sub?.default_payment_method) ?? ref(customer?.invoice_settings?.default_payment_method);
      if (!customer || !card) return json({ state: 'nocard' });
      const kind = (await stripe.paymentMethods.retrieve(card)).type;   // a card saved through Link is type 'link', not 'card'
      if (past.open) await stripe.checkout.sessions.expire(past.open.id);   // throws if they are paying right now, and then nothing is charged here
      try {
        const pi = await stripe.paymentIntents.create({ amount: link.cents, currency: 'usd', customer: customer.id, payment_method: card, payment_method_types: [kind], off_session: true, confirm: true,
          description: 'BetterMe Fitness \u00b7 ' + link.name, metadata: { month_link: link.key } }, { idempotencyKey: 'charge-' + link.key + '-' + kind });
        if (pi.status !== 'succeeded') return json({ state: 'failed', why: pi.status });
        await save(pi.id, pi.amount_received);
        return json({ state: 'paid', now: true });
      } catch (e) {
        const x = e as { type?: string; code?: string; decline_code?: string; message?: string };
        console.error('month-link charge', x.type, x.code, x.decline_code, x.message);
        return json({ state: 'failed', why: x.decline_code || x.code || x.type || 'error', detail: x.message });
      }
    }
    if (past.open) return json({ url: past.open.url });

    const page = (Deno.env.get('SITE_URL') || 'https://bettermefitness.app').replace(/\/$/, '') + '/pay/month/';
    const meta = { month_link: link.key };   // no "plan" here, so stripe-webhook leaves this payment alone
    const session = await stripe.checkout.sessions.create({
      mode: 'payment', customer_email: email, metadata: meta, payment_intent_data: { metadata: meta }, payment_method_types: ['card'],
      line_items: [{ quantity: 1, price_data: { currency: 'usd', unit_amount: link.cents, product_data: { name: 'BetterMe Fitness \u00b7 ' + link.name } } }],
      success_url: page + '?s=done#t=' + token, cancel_url: page + '?s=cancelled#t=' + token,
    }, { idempotencyKey: 'month-' + link.key + '-' + past.count + '-' + link.cents });
    return json({ url: session.url });
  } catch (e) {
    console.error('month-link', e);
    return json({ state: 'error' }, 500);
  }
});
