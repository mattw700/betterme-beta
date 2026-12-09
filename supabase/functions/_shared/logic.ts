// Pure rules shared by the Stripe functions. No network calls here, so it can be tested on its own.

export const PLAN_NAMES: Record<string, string> = {
  founder: 'Founder Membership',
  trial: '5 Day Intro Trial',
  dropin: 'Drop-in Class',
  pack8: '8 Class Package',
  pack12: '12 Class Package',
};

export const cors = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type',
  'Access-Control-Allow-Methods': 'POST, OPTIONS',
};

export type CheckoutInput = {
  plan: string;
  prices: Record<string, number>;          // cents, from business_settings.prices
  rules: { trialOnce?: boolean };
  siteUrl: string;                          // e.g. https://bettermefitness.app
  user?: { id: string; email: string; signed: boolean; hadTrial: boolean; onTrial: boolean } | null;
  guest?: { name?: string; email?: string; signName?: string; agreed?: boolean; guardian?: boolean } | null;
  legal: { waiver: string; terms: string };
};

const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

// Returns the Stripe Checkout Session parameters, or an error message to show the client.
export function buildSession(i: CheckoutInput): { params: Record<string, unknown> } | { error: string } {
  const name = PLAN_NAMES[i.plan];
  if (!name) return { error: 'Unknown plan.' };
  const cents = Math.round(Number(i.prices?.[i.plan]));
  if (!(cents >= 100 && cents <= 500000)) return { error: 'That plan has no price set.' };
  const meta: Record<string, string> = { plan: i.plan };
  let email: string;
  if (i.user) {
    if (!i.user.signed) return { error: 'Please sign the waiver and terms first.' };
    if (i.plan === 'trial' && i.user.onTrial) return { error: "You're already on the intro trial." };
    if (i.plan === 'trial' && i.rules?.trialOnce !== false && i.user.hadTrial) return { error: 'The intro trial is once per person.' };
    meta.user_id = i.user.id;
    email = i.user.email;
  } else {
    const g = i.guest || {};
    const gname = String(g.name || '').trim(), gmail = String(g.email || '').trim().toLowerCase(), sname = String(g.signName || '').trim().replace(/\s+/g, ' ');
    if (!gname || !EMAIL.test(gmail)) return { error: 'Enter your name and a valid email.' };
    if (!g.agreed || sname.split(' ').length < 2) return { error: 'Please sign the waiver and agree to the terms.' };
    Object.assign(meta, { guest_email: gmail, guest_name: gname.slice(0, 200), sign_name: sname.slice(0, 200), guardian: g.guardian ? '1' : '0', waiver_v: i.legal.waiver, terms_v: i.legal.terms });
    email = gmail;
  }
  const base = i.siteUrl.replace(/\/$/, '');
  const product = { name: 'BetterMe Fitness · ' + name };
  const common = {
    customer_email: email,
    metadata: meta,
    success_url: base + '/?paid=' + i.plan,
    cancel_url: base + '/?checkout=cancelled',
    allow_promotion_codes: false,
  };
  if (i.plan === 'founder') {
    return { params: { ...common, mode: 'subscription', subscription_data: { metadata: meta },
      line_items: [{ quantity: 1, price_data: { currency: 'usd', unit_amount: cents, recurring: { interval: 'month' }, product_data: product } }] } };
  }
  return { params: { ...common, mode: 'payment', payment_intent_data: { metadata: meta },
    line_items: [{ quantity: 1, price_data: { currency: 'usd', unit_amount: cents, product_data: product } }] } };
}

// How the client paid, in words Kwan's alerts use.
export function methodName(details: { type?: string; card?: { wallet?: { type?: string } | null } | null } | null | undefined): string {
  if (!details) return 'Card';
  if (details.type === 'cashapp') return 'Cash App Pay';
  const w = details.card?.wallet?.type;
  if (w === 'apple_pay') return 'Apple Pay';
  if (w === 'google_pay') return 'Google Pay';
  if (details.type === 'link') return 'Link';
  return 'Card';
}

// Unix seconds -> YYYY-MM-DD in Frisco time.
export function dayInChicago(unix: number): string {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Chicago', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date(unix * 1000));
}

// Subscription period end works on both older and newer Stripe API versions.
export function periodEnd(sub: { current_period_end?: number; items?: { data?: { current_period_end?: number }[] } }): number | null {
  return sub.current_period_end ?? sub.items?.data?.[0]?.current_period_end ?? null;
}

// Subscription id on an invoice, older and newer API versions.
export function invoiceSubscription(inv: { subscription?: string | { id: string } | null; parent?: { subscription_details?: { subscription?: string | { id: string } } } | null }): string | null {
  const s = inv.subscription ?? inv.parent?.subscription_details?.subscription ?? null;
  return typeof s === 'string' ? s : s?.id ?? null;
}

// What the webhook should do with an event.
export type Action =
  | { kind: 'grant'; sessionId: string; mode: string; plan: string; userId: string | null; guest: Record<string, string> | null; amount: number; paymentIntent: string | null; subscription: string | null }
  | { kind: 'renew'; invoiceId: string; subscription: string; amount: number; periodEnd: number | null }
  | { kind: 'failed'; subscription: string }
  | { kind: 'ignore'; why: string };

// deno-lint-ignore no-explicit-any
export function decide(event: { type: string; data: { object: any } }): Action {
  const o = event.data.object;
  if (event.type === 'checkout.session.completed' || event.type === 'checkout.session.async_payment_succeeded') {
    if (o.payment_status !== 'paid' && o.payment_status !== 'no_payment_required') return { kind: 'ignore', why: 'not paid yet' };
    const m = o.metadata || {};
    if (!PLAN_NAMES[m.plan]) return { kind: 'ignore', why: 'not a BetterMe plan' };
    const guest = m.user_id ? null : { email: m.guest_email, name: m.guest_name, sign_name: m.sign_name, guardian: m.guardian, waiver_v: m.waiver_v, terms_v: m.terms_v };
    const pi = typeof o.payment_intent === 'string' ? o.payment_intent : o.payment_intent?.id ?? null;
    const sub = typeof o.subscription === 'string' ? o.subscription : o.subscription?.id ?? null;
    return { kind: 'grant', sessionId: o.id, mode: o.mode, plan: m.plan, userId: m.user_id || null, guest, amount: o.amount_total ?? 0, paymentIntent: pi, subscription: sub };
  }
  if (event.type === 'invoice.paid' || event.type === 'invoice.payment_succeeded') {
    if (o.billing_reason !== 'subscription_cycle') return { kind: 'ignore', why: 'first invoice is handled by checkout' };
    const sub = invoiceSubscription(o);
    if (!sub) return { kind: 'ignore', why: 'no subscription' };
    const end = o.lines?.data?.[0]?.period?.end ?? null;
    return { kind: 'renew', invoiceId: o.id, subscription: sub, amount: o.amount_paid ?? 0, periodEnd: end };
  }
  if (event.type === 'invoice.payment_failed') {
    if (o.billing_reason !== 'subscription_cycle') return { kind: 'ignore', why: 'first invoice is handled by checkout' };
    const sub = invoiceSubscription(o);
    return sub ? { kind: 'failed', subscription: sub } : { kind: 'ignore', why: 'no subscription' };
  }
  return { kind: 'ignore', why: 'event not used' };
}
