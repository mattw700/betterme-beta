-- patch_032: promo codes can last a number of monthly payments; checkout records which code/discount a purchase used.
-- Also: record_refund (webhook) marks refunds on the purchase and alerts Kwan.
-- Run in Supabase > SQL Editor. Rollback: patch_032_rollback.sql. Safe to re-run.
--  * promos.months: for percent/dollar codes on the monthly Founder Membership, how many monthly payments get the discount
--    (1 = first payment only, up to 24). One-time purchases (packages, drop-in, trial) just use it once.
--  * purchases.promo_code / discount_cents: shown in Reports (same columns as the optional patch_023; skipped if already there).
--  * coach_save_promo has a new version with a months argument (the old one stays, nothing else changes).
--  * check_promo also returns months. record_promo_use is called by the Stripe webhook only (service role).

alter table public.promos add column if not exists months int not null default 1;
do $$ begin
  alter table public.promos add constraint promos_months_check check (months between 1 and 24);
exception when duplicate_object then null; end $$;
alter table public.purchases add column if not exists promo_code text;
alter table public.purchases add column if not exists discount_cents int;
-- refunds Kwan makes in Stripe (total refunded on the payment, in cents); filled in by the Stripe webhook
alter table public.purchases add column if not exists refunded_cents int not null default 0;

create or replace function public.coach_save_promo(p_id uuid, p_code text, p_percent int, p_amount_cents int, p_credits int, p_expires date, p_max_uses int, p_active boolean, p_months int) returns uuid
language plpgsql security definer set search_path = public as $$
declare rid uuid;
begin
  if not is_coach() then perform fail('Only Coach Kwan can do that.'); end if;
  if coalesce(p_months, 1) not between 1 and 24 then perform fail('Monthly payments: 1 to 24.'); end if;
  rid := public.coach_save_promo(p_id, p_code, p_percent, p_amount_cents, p_credits, p_expires, p_max_uses, p_active);
  update promos set months = coalesce(p_months, 1) where id = rid;
  return rid;
end $$;
revoke all on function public.coach_save_promo(uuid, text, int, int, int, date, int, boolean, int) from public, anon;
grant execute on function public.coach_save_promo(uuid, text, int, int, int, date, int, boolean, int) to authenticated;

create or replace function public.check_promo(p_code text) returns json
language plpgsql security definer set search_path = public as $$
declare p promos;
begin
  select * into p from promos where code = upper(trim(coalesce(p_code, '')));
  if not found or not p.active then return json_build_object('ok', false, 'error', 'That code isn''t valid.'); end if;
  if p.expires_on is not null and p.expires_on < (now() at time zone 'America/Chicago')::date then return json_build_object('ok', false, 'error', 'That code has expired.'); end if;
  if p.max_uses is not null and p.uses >= p.max_uses then return json_build_object('ok', false, 'error', 'That code has been used up.'); end if;
  return json_build_object('ok', true, 'id', p.id, 'code', p.code, 'percent_off', p.percent_off, 'amount_off_cents', p.amount_off_cents, 'credits_off', p.credits_off, 'months', p.months);
end $$;

-- Stripe webhook, after a purchase: remember the code and discount on the purchase row, and count the use (once per member).
create or replace function public.record_promo_use(p_ref text, p_user uuid, p_promo uuid, p_code text, p_discount int) returns void
language plpgsql security definer set search_path = public as $$
begin
  update purchases set promo_code = nullif(p_code, ''), discount_cents = nullif(p_discount, 0) where stripe_ref = p_ref;
  if p_promo is not null and p_user is not null then
    insert into promo_redemptions (promo_id, user_id) values (p_promo, p_user) on conflict do nothing;
    if found then update promos set uses = uses + 1 where id = p_promo; end if;
  end if;
end $$;
revoke all on function public.record_promo_use(text, uuid, uuid, text, int) from public, anon, authenticated;
grant execute on function public.record_promo_use(text, uuid, uuid, text, int) to service_role;

-- Stripe webhook, when a payment is refunded in Stripe: show it on the purchase and tell Kwan. p_refs = the Stripe ids this payment may be stored under.
-- Credits and plans are NOT taken back automatically; Kwan ends a plan from Members if he wants to.
create or replace function public.record_refund(p_refs text[], p_refunded_cents int) returns json
language plpgsql security definer set search_path = public as $$
declare pu purchases; who text; nm text;
begin
  select * into pu from purchases where stripe_ref = any(p_refs) order by created_at desc limit 1;
  if not found then return json_build_object('ok', false, 'reason', 'no purchase for that payment'); end if;
  if coalesce(p_refunded_cents, 0) <= pu.refunded_cents then return json_build_object('ok', true, 'duplicate', true); end if;
  update purchases set refunded_cents = p_refunded_cents where id = pu.id;
  select name into who from profiles where id = pu.user_id;
  nm := case pu.plan_id when 'founder' then 'Founder Membership' when 'trial' then '5 Day Intro Trial' when 'dropin' then 'Drop-in Class' when 'pack8' then '8 Class Package' when 'pack12' then '12 Class Package' else 'purchase' end;
  perform notify(coach_id(), 'sale', coalesce(nullif(btrim(who), ''), 'A member') || ' was refunded $' || to_char((p_refunded_cents - pu.refunded_cents) / 100.0, 'FM999990.00') || ' (' || nm || '). Their classes and plan are unchanged.');
  return json_build_object('ok', true);
end $$;
revoke all on function public.record_refund(text[], int) from public, anon, authenticated;
grant execute on function public.record_refund(text[], int) to service_role;
