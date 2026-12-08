# BetterMe Fitness back end (Supabase + Stripe)

Built and tested ahead of time. Nothing here runs until the Supabase project and Stripe keys exist.

## 1. Database (one time)
1. Supabase > SQL Editor > New query: paste all of `schema.sql`, then Run.
2. Sign up in the app once as Kwan and once as yourself, then run:
   ```sql
   update public.profiles set role = 'coach' where email = 'KWAN@EMAIL';
   update public.profiles set role = 'admin' where email = 'YOUR@EMAIL';
   ```
3. Optional: Database > Extensions > enable `pg_cron`, then run the two `cron.schedule` lines at the bottom of `schema.sql`.

## 2. Stripe functions
Deploy from this folder with the Supabase CLI:
```
supabase functions deploy create-checkout
supabase functions deploy cancel-membership
supabase functions deploy stripe-webhook --no-verify-jwt
supabase secrets set STRIPE_KEY=rk_test_... STRIPE_WEBHOOK_SECRET=whsec_... SITE_URL=https://bettermefitness.app
```

**Restricted key permissions** (Stripe > Developers > API keys > Create restricted key), everything else None:
- Checkout Sessions: Write
- Customers: Write
- Products: Write, Prices: Write (checkout builds the price from Kwan's price list)
- Subscriptions: Write (so clients can cancel in the app)
- PaymentIntents: Read, Charges: Read (to show Apple Pay / Cash App Pay / Card in Kwan's alerts)

**Webhook endpoint** (Stripe > Developers > Webhooks > Add endpoint):
`https://<project>.supabase.co/functions/v1/stripe-webhook`, events:
`checkout.session.completed`, `checkout.session.async_payment_succeeded`, `invoice.paid`, `invoice.payment_failed`.
Copy its signing secret into `STRIPE_WEBHOOK_SECRET`.

**Payment methods** (Stripe > Settings > Payment methods): turn on Cards, Apple Pay and Cash App Pay.
Apple Pay on the web also needs the domain registered (Settings > Payment method domains > add bettermefitness.app).

## Going live
Swap `STRIPE_KEY` and `STRIPE_WEBHOOK_SECRET` for Kwan's live ones, and upgrade Supabase to Pro.

## Tests
- `schema.sql`: 57 checks against Postgres 16 with Supabase-style roles (roles, money privacy, booking rules, cutoff, refunds, renewals, challenge privacy).
- Function rules (`_shared/logic.ts`): 33 checks. The calls to Stripe itself are tested once test keys exist.
