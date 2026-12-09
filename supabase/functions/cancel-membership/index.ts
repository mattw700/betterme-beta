// Cancels the signed-in client's Founder Membership at the end of the month they paid for.
// Secrets: STRIPE_KEY.
import Stripe from 'npm:stripe@17';
import { createClient } from 'npm:@supabase/supabase-js@2';
import { cors } from '../_shared/logic.ts';

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { ...cors, 'Content-Type': 'application/json' } });

Deno.serve(async (req) => {
  if (req.method === 'OPTIONS') return new Response('ok', { headers: cors });
  try {
    const admin = createClient(Deno.env.get('SUPABASE_URL')!, Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!, { auth: { persistSession: false } });
    const token = (req.headers.get('Authorization') || '').replace(/^Bearer\s+/i, '');
    const { data } = await admin.auth.getUser(token);
    if (!data?.user) return json({ error: 'Please sign in again.' }, 401);
    const uid = data.user.id;
    const { data: plan } = await admin.from('plans').select('id, ends_on, stripe_subscription_id').eq('user_id', uid).not('stripe_subscription_id', 'is', null).order('created_at', { ascending: false }).limit(1).maybeSingle();
    if (!plan) return json({ error: 'No monthly membership to cancel.' }, 400);
    const stripe = new Stripe(Deno.env.get('STRIPE_KEY')!, { httpClient: Stripe.createFetchHttpClient() });
    await stripe.subscriptions.update(plan.stripe_subscription_id, { cancel_at_period_end: true });
    await admin.from('plans').update({ cancelled_at: new Date().toISOString() }).eq('id', plan.id); // stops the renewal reminder
    const [{ data: me }, { data: coach }] = await Promise.all([
      admin.from('profiles').select('name').eq('id', uid).single(),
      admin.from('profiles').select('id').eq('role', 'coach').order('created_at').limit(1).maybeSingle(),
    ]);
    if (coach) await admin.from('notices').insert({ to_user: coach.id, kind: 'account', body: (me?.name || 'A member') + ' cancelled their Founder Membership. It ends ' + plan.ends_on + '.' });
    return json({ ok: true, endsOn: plan.ends_on });
  } catch (e) {
    console.error('cancel-membership', e);
    return json({ error: 'Could not cancel right now. Please try again or contact Coach Kwan.' }, 500);
  }
});
