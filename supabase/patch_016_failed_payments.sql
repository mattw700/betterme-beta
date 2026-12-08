-- patch_016: failed Stripe renewals. Tells the member and Kwan right away, and treats the member as "payment due"
-- once the paid period ends, the same as a coach-applied membership that lapsed.
-- Run in Supabase > SQL Editor. Rollback: patch_016_rollback.sql. Needs patch_010. No drop statements.
--
-- Why bookings are safe: book_class only lets a member book a day inside their plan window (starts_on..ends_on),
-- so a membership can never have bookings past its paid-through date. A lapse or a failed renewal therefore never
-- strands future classes. It only stops NEW bookings after the date. A member who cancels on purpose
-- (cancel_at_period_end) is not flagged, because Stripe sends no payment_failed event for that.

alter table public.plans add column if not exists pay_failed boolean not null default false;

-- 1. Who counts as overdue: coach-applied OR a Stripe renewal that failed, and lapsed with no newer active membership.
create or replace function public.lapsed_manual() returns setof public.plans
language sql stable security definer set search_path = public as $$
  select p.* from plans p
  where (p.billing = 'manual' or p.pay_failed) and p.plan_id = 'founder'
    and p.ends_on < (now() at time zone 'America/Chicago')::date
    and not exists (select 1 from plans q where q.user_id = p.user_id and q.plan_id = 'founder'
                      and q.ends_on >= (now() at time zone 'America/Chicago')::date)
    and p.created_at = (select max(r.created_at) from plans r where r.user_id = p.user_id and r.plan_id = 'founder')
$$;
revoke all on function public.lapsed_manual() from public, anon, authenticated;

-- 2. Stripe says a renewal charge failed (called by the stripe-webhook function with the service key).
--    Told once per failure run: Stripe retries several times, and we only message on the first.
create or replace function public.stripe_payment_failed(p_sub text) returns json
language plpgsql security definer set search_path = public as $$
declare pl plans; who text;
begin
  select * into pl from plans where stripe_subscription_id = p_sub order by created_at desc limit 1;
  if not found then return json_build_object('ok', false, 'reason', 'no plan for subscription'); end if;
  if pl.pay_failed then return json_build_object('ok', true, 'duplicate', true); end if;
  update plans set pay_failed = true where id = pl.id;
  select name into who from profiles where id = pl.user_id;
  perform notify(pl.user_id, 'due', 'Your membership payment didn''t go through. Please update your card' ||
    case when pl.ends_on >= (now() at time zone 'America/Chicago')::date
         then '. You can still book classes through ' || to_char(pl.ends_on, 'FMMon FMDD') || '.' else ' to keep booking classes.' end);
  perform notify(coach_id(), 'due', who || '''s membership payment failed. Stripe will retry. Their booked classes stay on the schedule.', json_build_object('user', pl.user_id)::jsonb);
  return json_build_object('ok', true);
end $$;
revoke execute on function public.stripe_payment_failed(text) from public, anon, authenticated;
grant execute on function public.stripe_payment_failed(text) to service_role;

-- 3. A successful renewal clears the flag (same as patch 010/schema, plus the reset).
create or replace function public.renew_membership(p_sub text, p_ends_on date, p_ref text, p_amount_cents int)
returns json language plpgsql security definer set search_path = public as $$
declare pl plans;
begin
  select * into pl from plans where stripe_subscription_id = p_sub order by created_at desc limit 1;
  if not found then return json_build_object('ok', false, 'reason', 'no plan for subscription'); end if;
  insert into purchases (user_id, plan_id, amount_cents, method, stripe_ref) values (pl.user_id, 'founder', p_amount_cents, 'Renewal', p_ref)
  on conflict (stripe_ref) do nothing;
  if not found then return json_build_object('ok', true, 'duplicate', true); end if;
  update plans set ends_on = greatest(ends_on, p_ends_on), pay_failed = false, due_notified = false where id = pl.id;
  return json_build_object('ok', true);
end $$;
revoke execute on function public.renew_membership(text, date, text, int) from public, anon, authenticated;
grant execute on function public.renew_membership(text, date, text, int) to service_role;
