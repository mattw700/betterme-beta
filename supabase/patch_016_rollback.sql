-- Undo patch 016: restore lapsed_manual and renew_membership, remove the failed-payment function and column.
create or replace function public.lapsed_manual() returns setof public.plans
language sql stable security definer set search_path = public as $$
  select p.* from plans p
  where p.billing = 'manual' and p.plan_id = 'founder'
    and p.ends_on < (now() at time zone 'America/Chicago')::date
    and not exists (select 1 from plans q where q.user_id = p.user_id and q.plan_id = 'founder'
                      and q.ends_on >= (now() at time zone 'America/Chicago')::date)
    and p.created_at = (select max(r.created_at) from plans r where r.user_id = p.user_id and r.plan_id = 'founder')
$$;
revoke all on function public.lapsed_manual() from public, anon, authenticated;
create or replace function public.renew_membership(p_sub text, p_ends_on date, p_ref text, p_amount_cents int)
returns json language plpgsql security definer set search_path = public as $$
declare pl plans;
begin
  select * into pl from plans where stripe_subscription_id = p_sub order by created_at desc limit 1;
  if not found then return json_build_object('ok', false, 'reason', 'no plan for subscription'); end if;
  insert into purchases (user_id, plan_id, amount_cents, method, stripe_ref) values (pl.user_id, 'founder', p_amount_cents, 'Renewal', p_ref)
  on conflict (stripe_ref) do nothing;
  if not found then return json_build_object('ok', true, 'duplicate', true); end if;
  update plans set ends_on = greatest(ends_on, p_ends_on) where id = pl.id;
  return json_build_object('ok', true);
end $$;
revoke execute on function public.renew_membership(text, date, text, int) from public, anon, authenticated;
grant execute on function public.renew_membership(text, date, text, int) to service_role;
-- (functions/columns below only exist after patch 016)
-- To remove: alter table public.plans drop column pay_failed; and the function stripe_payment_failed(text).
