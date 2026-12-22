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

export type Promo = { id: string; code: string; percent_off: number | null; amount_off_cents: number | null; credits_off: number | null; months: number | null };
export type MemberDiscount = { pct: number | null; amount_cents: number | null; payments: number | null };   // payments null = until Kwan removes it
export type CheckoutInput = {
  plan: string;
  prices: Record<string, number>;          // cents, from business_settings.prices
  rules: { trialOnce?: boolean };
  siteUrl: string;                          // e.g. https://bettermefitness.app
  user?: { id: string; email: string; signed: boolean; hadTrial: boolean; onTrial: boolean } | null;
  guest?: { name?: string; email?: string; signName?: string; agreed?: boolean; guardian?: boolean } | null;
  legal: { waiver: string; terms: string };
  promo?: Promo | null;
  memberDiscount?: MemberDiscount | null;
  trial?: FirstCharge | null;   // hold the first charge until this date. Founder plan only.
  challenge?: { id: string; title: string; cents: number } | null;   // plan 'chal:<id>': cents already includes the Founder discount
};
export type Coupon = { percent_off?: number; amount_off?: number; currency?: string; duration: 'once' | 'repeating' | 'forever'; duration_in_months?: number };

const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

// Number of monthly payments (starting today) that fall on or before the last discounted day.
export function paymentsUntil(today: string, endsOn: string): number {
  const [ty, tm, td] = today.split('-').map(Number), [ey, em, ed] = endsOn.split('-').map(Number);
  const k = (ey - ty) * 12 + (em - tm) - (ed < td ? 1 : 0);
  return Math.max(1, k + 1);
}

// When to take the first payment for a coach-set membership: noon Frisco time on its last day, however late they set up.
// A billing anchor has no 2-day minimum (a Stripe trial does). Anchors only reach one billing period, so a far date stays a trial.
export type FirstCharge = { end: number; days: number; anchor?: boolean };
export function firstCharge(today: string, endsOn: string, now = Date.now()): FirstCharge | null {
  const [y, m, d] = endsOn.split('-').map(Number);
  const at = Date.UTC(y, m - 1, d, 18);
  if (at < now + 3600_000) return null;   // that moment has passed: they pay now
  const days = Math.round((Date.UTC(y, m - 1, d) - Date.parse(today + 'T00:00:00Z')) / 864e5);
  return { end: Math.floor(at / 1000), days, anchor: days <= 27 };
}

// Returns the Stripe Checkout Session parameters (and a coupon to create first, for monthly plans), or an error message to show the client.
export function buildSession(i: CheckoutInput): { params: Record<string, unknown>; coupon?: Coupon } | { error: string } {
  const ch = i.challenge || null;
  const name = ch ? 'Challenge entry: ' + ch.title : PLAN_NAMES[i.plan];
  if (!name) return { error: 'Unknown plan.' };
  let cents = ch ? Math.round(ch.cents) : Math.round(Number(i.prices?.[i.plan]));
  if (!(cents >= 100 && cents <= 500000)) return { error: ch ? 'That challenge has no entry fee.' : 'That plan has no price set.' };
  const meta: Record<string, string> = ch ? { plan: 'challenge', challenge_id: ch.id } : { plan: i.plan };
  let email: string;
  if (i.user) {
    if (!i.user.signed) return { error: 'Please sign the waiver and terms first.' };
    if (i.plan === 'trial' && i.user.onTrial) return { error: "You're already on the intro trial." };
    if (i.plan === 'trial' && i.rules?.trialOnce !== false && i.user.hadTrial) return { error: 'The intro trial is once per person.' };
    meta.user_id = i.user.id;
    email = i.user.email;
  } else {
    if (ch) return { error: 'Please sign in to join a challenge.' };
    const g = i.guest || {};
    const gname = String(g.name || '').trim(), gmail = String(g.email || '').trim().toLowerCase(), sname = String(g.signName || '').trim().replace(/\s+/g, ' ');
    if (!gname || !EMAIL.test(gmail)) return { error: 'Enter your name and a valid email.' };
    if (!g.agreed || sname.split(' ').length < 2) return { error: 'Please sign the waiver and agree to the terms.' };
    Object.assign(meta, { guest_email: gmail, guest_name: gname.slice(0, 200), sign_name: sname.slice(0, 200), guardian: g.guardian ? '1' : '0', waiver_v: i.legal.waiver, terms_v: i.legal.terms });
    email = gmail;
  }
  const monthly = i.plan === 'founder' && !ch;
  let coupon: Coupon | undefined;
  const d = i.memberDiscount;
  if (d && monthly) {
    if (i.promo) return { error: 'You already have a member discount, so a promo code can\'t be added.' };
    if (d.pct && d.pct >= 100) return { error: 'Please contact Coach Kwan to start your membership.' };
    if (d.pct) coupon = { percent_off: d.pct, duration: 'forever' };
    else if (d.amount_cents && cents - d.amount_cents >= 100) coupon = { amount_off: d.amount_cents, currency: 'usd', duration: 'forever' };
    else if (d.amount_cents) return { error: 'Please contact Coach Kwan to start your membership.' };
    if (coupon && d.payments) { coupon.duration = d.payments === 1 ? 'once' : 'repeating'; if (d.payments > 1) coupon.duration_in_months = d.payments; }
  } else if (i.promo && !ch) {
    const p = i.promo;
    if (p.credits_off) return { error: 'That code gives free classes. Enter it under Redeem on Home instead.' };
    const off = p.percent_off ? Math.round(cents * p.percent_off / 100) : Math.min(p.amount_off_cents || 0, cents);
    if (cents - off < 100) return { error: 'That code would bring the total below $1. Ask Coach Kwan.' };
    meta.promo_id = p.id; meta.promo_code = p.code;
    if (monthly) {
      const n = Math.max(1, Math.min(24, p.months || 1));
      coupon = p.percent_off ? { percent_off: p.percent_off, duration: n === 1 ? 'once' : 'repeating' } : { amount_off: off, currency: 'usd', duration: n === 1 ? 'once' : 'repeating' };
      if (n > 1) coupon.duration_in_months = n;
    } else cents -= off;
  }
  const trial = monthly && i.trial && (i.trial.anchor || i.trial.days > 0) ? i.trial : null;
  if (trial && coupon && coupon.duration !== 'forever') {
    // A Stripe coupon lasts for months from the day it is applied, and the free days before the first charge use some of them.
    coupon = { ...coupon, duration: 'repeating', duration_in_months: (coupon.duration === 'repeating' ? coupon.duration_in_months || 1 : 1) + Math.floor(trial.days / 30) };
  }
  const base = i.siteUrl.replace(/\/$/, '');
  const product = { name: 'BetterMe Fitness \u00b7 ' + name };
  const common = {
    customer_email: email,
    metadata: meta,
    success_url: base + '/?paid=' + (ch ? 'challenge' : i.plan),
    cancel_url: base + '/?checkout=cancelled',
    allow_promotion_codes: false,
  };
  if (monthly) {
    return { coupon, params: { ...common, mode: 'subscription', subscription_data: !trial ? { metadata: meta } : trial.anchor ? { metadata: meta, billing_cycle_anchor: trial.end, proration_behavior: 'none' } : { metadata: meta, trial_end: trial.end },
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
  | { kind: 'grant'; sessionId: string; mode: string; plan: string; userId: string | null; guest: Record<string, string> | null; amount: number; paymentIntent: string | null; subscription: string | null; promoId: string | null; promoCode: string | null; discount: number }
  | { kind: 'challenge'; sessionId: string; userId: string; challengeId: string; amount: number; paymentIntent: string | null }
  | { kind: 'renew'; invoiceId: string; subscription: string; amount: number; periodEnd: number | null }
  | { kind: 'failed'; subscription: string }
  | { kind: 'refund'; paymentIntent: string | null; invoice: string | null; refunded: number }
  | { kind: 'ignore'; why: string };

// deno-lint-ignore no-explicit-any
export function decide(event: { type: string; data: { object: any } }): Action {
  const o = event.data.object;
  if (event.type === 'checkout.session.completed' || event.type === 'checkout.session.async_payment_succeeded') {
    if (o.payment_status !== 'paid' && o.payment_status !== 'no_payment_required') return { kind: 'ignore', why: 'not paid yet' };
    const m = o.metadata || {};
    if (m.challenge_id && m.user_id) {
      const cpi = typeof o.payment_intent === 'string' ? o.payment_intent : o.payment_intent?.id ?? null;
      return { kind: 'challenge', sessionId: o.id, userId: m.user_id, challengeId: m.challenge_id, amount: o.amount_total ?? 0, paymentIntent: cpi };
    }
    if (!PLAN_NAMES[m.plan]) return { kind: 'ignore', why: 'not a BetterMe plan' };
    const guest = m.user_id ? null : { email: m.guest_email, name: m.guest_name, sign_name: m.sign_name, guardian: m.guardian, waiver_v: m.waiver_v, terms_v: m.terms_v };
    const pi = typeof o.payment_intent === 'string' ? o.payment_intent : o.payment_intent?.id ?? null;
    const sub = typeof o.subscription === 'string' ? o.subscription : o.subscription?.id ?? null;
    return { kind: 'grant', sessionId: o.id, mode: o.mode, plan: m.plan, userId: m.user_id || null, guest, amount: o.amount_total ?? 0, paymentIntent: pi, subscription: sub, promoId: m.promo_id || null, promoCode: m.promo_code || null, discount: o.total_details?.amount_discount ?? 0 };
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
  if (event.type === 'charge.refunded') {
    const pi = typeof o.payment_intent === 'string' ? o.payment_intent : o.payment_intent?.id ?? null;
    const inv = typeof o.invoice === 'string' ? o.invoice : o.invoice?.id ?? null;
    return { kind: 'refund', paymentIntent: pi, invoice: inv, refunded: o.amount_refunded ?? 0 };
  }
  return { kind: 'ignore', why: 'event not used' };
}
