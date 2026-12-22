// Receives Stripe's payment events and gives the client their plan.
// Deploy with --no-verify-jwt (Stripe doesn't send a Supabase token; the Stripe signature is checked instead).
// Secrets: STRIPE_KEY, STRIPE_WEBHOOK_SECRET (from the webhook endpoint Kwan creates in Stripe).
import Stripe from 'npm:stripe@17';
import { createClient } from 'npm:@supabase/supabase-js@2';
import { sendVagaroNotice } from '../_shared/vagaro_notice.ts';
import { sendPaymentEmails } from '../_shared/payment_notice.ts';
import { PLAN_NAMES, dayInChicago, decide, methodName, periodEnd } from '../_shared/logic.ts';

const stripe = new Stripe(Deno.env.get('STRIPE_KEY')!, { httpClient: Stripe.createFetchHttpClient() });
const crypto = Stripe.createSubtleCryptoProvider();

Deno.serve(async (req) => {
  const sig = req.headers.get('Stripe-Signature');
  const raw = await req.text();
  let event: Stripe.Event;
  try {
    event = await stripe.webhooks.constructEventAsync(raw, sig!, Deno.env.get('STRIPE_WEBHOOK_SECRET')!, undefined, crypto);
  } catch (_e) {
    return new Response('Bad signature', { status: 400 });
  }
  const admin = createClient(Deno.env.get('SUPABASE_URL')!, Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!, { auth: { persistSession: false } });
  // Looks up the member and emails Kwan + the member about a saved payment (never throws).
  const notify = async (userId: string | null | undefined, plan: string, cents: number, kind: 'new' | 'renewal' | 'challenge', firstChargeOn: string | null = null) => {
    try {
      if (!userId) return;
      const { data: pr } = await admin.from('profiles').select('name,email').eq('id', userId).maybeSingle();
      await sendPaymentEmails({ memberName: pr?.name ?? '', memberEmail: pr?.email ?? '', plan, cents, kind, firstChargeOn });
    } catch (e) { console.error('payment email lookup', e); }
  };
  const act = decide(event as unknown as { type: string; data: { object: unknown } });
  try {
    if (act.kind === 'grant') {
      let uid = act.userId;
      if (!uid && act.guest?.email) {
        // Guest checkout: use their existing account if the email has one, otherwise invite them to set a password.
        const { data: found } = await admin.from('profiles').select('id').eq('email', act.guest.email).maybeSingle();
        uid = found?.id ?? null;
        if (!uid) {
          const { data: inv, error } = await admin.auth.admin.inviteUserByEmail(act.guest.email, { data: { name: act.guest.name }, redirectTo: Deno.env.get('SITE_URL') });
          if (error || !inv?.user) throw error || new Error('invite failed');
          uid = inv.user.id;
        }
        if (act.guest.sign_name) {
          await admin.from('signatures').insert([
            { user_id: uid, doc: 'waiver', version: act.guest.waiver_v, signed_name: act.guest.sign_name, guardian: act.guest.guardian === '1', user_agent: 'guest checkout' },
            { user_id: uid, doc: 'terms', version: act.guest.terms_v, user_agent: 'guest checkout' },
          ]);
        }
      }
      if (!uid) throw new Error('no user for session ' + act.sessionId);
      let method = 'Card', ends: string | null = null, firstCharge: string | null = null;
      if (act.paymentIntent) {
        const pi = await stripe.paymentIntents.retrieve(act.paymentIntent, { expand: ['latest_charge'] });
        method = methodName((pi.latest_charge as Stripe.Charge | null)?.payment_method_details as never);
      }
      if (act.subscription) {
        const sub = await stripe.subscriptions.retrieve(act.subscription);
        const pe = periodEnd(sub as never);
        if (pe) ends = dayInChicago(pe);
        // card saved with nothing charged yet: the first charge is when the trial or the first billing period ends
        if (act.amount === 0 && (sub.trial_end || pe)) firstCharge = dayInChicago((sub.trial_end || pe)!);
      }
      const { data, error } = await admin.rpc('grant_plan', { p_user: uid, p_plan: act.plan, p_method: method, p_amount_cents: act.amount, p_ref: act.sessionId, p_ends_on: ends, p_sub: act.subscription });
      if (error) throw error;
      // remember which promo code / discount this purchase used (the purchase row exists now; a failure here must not undo the plan)
      if (act.promoId || act.discount > 0) {
        const rp = await admin.rpc('record_promo_use', { p_ref: act.sessionId, p_user: uid, p_promo: act.promoId, p_code: act.promoCode, p_discount: act.discount });
        if (rp.error) console.error('record_promo_use', rp.error);
      }
      // Vagaro member just set up recurring payments: email Kwan to cancel their Vagaro billing (the in-app alert is saved by grant_plan)
      const g = data as { vagaro_cancel?: boolean; name?: string; email?: string } | null;
      if (g?.vagaro_cancel) await sendVagaroNotice(g.name ?? '', g.email ?? '', firstCharge);
      if (!(data as { duplicate?: boolean } | null)?.duplicate) await notify(uid, PLAN_NAMES[act.plan] ?? act.plan, act.amount, 'new', firstCharge);
    } else if (act.kind === 'challenge') {
      let method = 'Card';
      if (act.paymentIntent) {
        const pi = await stripe.paymentIntents.retrieve(act.paymentIntent, { expand: ['latest_charge'] });
        method = methodName((pi.latest_charge as Stripe.Charge | null)?.payment_method_details as never);
      }
      const { data: en, error } = await admin.rpc('enroll_paid', { p_challenge: act.challengeId, p_user: act.userId, p_cents: act.amount, p_method: method, p_ref: act.sessionId });
      if (error) throw error;
      if (!(en as { repeat?: boolean } | null)?.repeat) {
        const { data: ch } = await admin.from('challenges').select('title').eq('id', act.challengeId).maybeSingle();
        await notify(act.userId, 'Challenge: ' + (ch?.title ?? 'entry'), act.amount, 'challenge');
      }
    } else if (act.kind === 'renew') {
      const ends = act.periodEnd ? dayInChicago(act.periodEnd) : null;
      if (ends) {
        const { data: rn, error } = await admin.rpc('renew_membership', { p_sub: act.subscription, p_ends_on: ends, p_ref: act.invoiceId, p_amount_cents: act.amount });
        if (error) throw error;
        const r = rn as { ok?: boolean; duplicate?: boolean } | null;
        if (r?.ok && !r.duplicate) {
          const { data: pl } = await admin.from('plans').select('user_id').eq('stripe_subscription_id', act.subscription).order('created_at', { ascending: false }).limit(1).maybeSingle();
          await notify(pl?.user_id, PLAN_NAMES.founder, act.amount, 'renewal');
        }
      }
    } else if (act.kind === 'refund') {
      // Kwan refunded a payment in Stripe: find the purchase (stored under the Checkout session id, or the invoice id for renewals) and mark it
      const refs: string[] = [];
      if (act.invoice) refs.push(act.invoice);
      if (act.paymentIntent) {
        const l = await stripe.checkout.sessions.list({ payment_intent: act.paymentIntent, limit: 1 });
        if (l.data[0]) refs.push(l.data[0].id);
      }
      if (act.invoice && refs.length < 2) {
        const inv = await stripe.invoices.retrieve(act.invoice) as unknown as { subscription?: string | { id: string } | null; parent?: { subscription_details?: { subscription?: string } } };
        const sid = typeof inv.subscription === 'string' ? inv.subscription : inv.subscription?.id ?? inv.parent?.subscription_details?.subscription;
        if (sid) { const l = await stripe.checkout.sessions.list({ subscription: sid, limit: 1 }); if (l.data[0]) refs.push(l.data[0].id); }
      }
      if (refs.length) {
        const { error } = await admin.rpc('record_refund', { p_refs: refs, p_refunded_cents: act.refunded });
        if (error) throw error;
      }
    } else if (act.kind === 'failed') {
      const { error } = await admin.rpc('stripe_payment_failed', { p_sub: act.subscription });
      if (error) throw error;
    }
    return new Response(JSON.stringify({ received: true, action: act.kind }), { headers: { 'Content-Type': 'application/json' } });
  } catch (e) {
    console.error('stripe-webhook', event.type, e);
    // A 500 makes Stripe retry later; grant_plan ignores repeats, so retries are safe.
    return new Response('Error', { status: 500 });
  }
});
