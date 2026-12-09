// Starts a Stripe Checkout for a plan. Called by the app with the signed-in client's token,
// or without one for guest checkout (the guest signs the waiver in the app first).
// Secrets (Supabase > Edge Functions > Secrets): STRIPE_KEY (Kwan's restricted key), SITE_URL.
import Stripe from 'npm:stripe@17';
import { createClient } from 'npm:@supabase/supabase-js@2';
import { buildSession, cors } from '../_shared/logic.ts';

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { ...cors, 'Content-Type': 'application/json' } });

Deno.serve(async (req) => {
  if (req.method === 'OPTIONS') return new Response('ok', { headers: cors });
  if (req.method !== 'POST') return json({ error: 'Use POST.' }, 405);
  try {
    const url = Deno.env.get('SUPABASE_URL')!;
    const admin = createClient(url, Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!, { auth: { persistSession: false } });
    const body = await req.json().catch(() => ({}));
    const plan = String(body.plan || '');

    const { data: settings, error: se } = await admin.from('business_settings').select('prices, rules, legal').eq('id', 1).single();
    if (se || !settings) return json({ error: 'Prices are not set up yet.' }, 500);

    let user = null;
    const token = (req.headers.get('Authorization') || '').replace(/^Bearer\s+/i, '');
    if (token && token !== Deno.env.get('SUPABASE_ANON_KEY')) {
      const { data } = await admin.auth.getUser(token);
      if (!data?.user) return json({ error: 'Please sign in again.' }, 401);
      const uid = data.user.id;
      const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Chicago' }).format(new Date());
      const [signed, trials, disc, subs] = await Promise.all([
        admin.rpc('has_signed', { uid }),
        admin.from('plans').select('ends_on').eq('user_id', uid).eq('plan_id', 'trial'),
        admin.from('member_discounts').select('ends_on').eq('user_id', uid),
        admin.from('plans').select('ends_on').eq('user_id', uid).not('stripe_subscription_id', 'is', null).gte('ends_on', today),
      ]);
      if (plan === 'founder') {
        // A discounted member must not be charged the full monthly price, and Checkout can't end a discount, so Kwan starts those by hand.
        if ((disc.data || []).some((d: { ends_on: string | null }) => !d.ends_on || d.ends_on >= today)) return json({ error: 'Please contact Coach Kwan to start your membership.' }, 400);
        if ((subs.data || []).length) return json({ error: 'You already have a monthly membership.' }, 400);
      }
      const rows = trials.data || [];
      user = { id: uid, email: data.user.email || '', signed: signed.data === true, hadTrial: rows.length > 0, onTrial: rows.some((r: { ends_on: string }) => r.ends_on >= today) };
    }

    const prices: Record<string, number> = settings.prices || {};
    const out = buildSession({ plan, prices, rules: settings.rules || {}, siteUrl: Deno.env.get('SITE_URL') || 'https://bettermefitness.app', user, guest: user ? null : body.guest, legal: settings.legal });
    if ('error' in out) return json({ error: out.error }, 400);

    const stripe = new Stripe(Deno.env.get('STRIPE_KEY')!, { httpClient: Stripe.createFetchHttpClient() });
    const session = await stripe.checkout.sessions.create(out.params as Stripe.Checkout.SessionCreateParams);
    return json({ url: session.url });
  } catch (e) {
    console.error('create-checkout', e);
    return json({ error: 'Checkout could not start. Please try again.' }, 500);
  }
});
