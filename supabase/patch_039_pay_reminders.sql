create or replace function public.send_pay_reminders() returns integer
language plpgsql security definer set search_path to 'public' as $$
declare r record; n int := 0; t date := (now() at time zone 'America/Chicago')::date;
begin
  for r in
    -- hand-set Founder memberships ending by Jan 1 2027 with no card saved yet
    select pl.user_id as id from plans pl
    where pl.plan_id = 'founder' and pl.billing = 'manual' and pl.stripe_subscription_id is null
      and not exists (select 1 from plans s where s.user_id = pl.user_id and s.plan_id = 'founder' and s.stripe_subscription_id is not null)
      and not exists (select 1 from notices x where x.to_user = pl.user_id and x.kind = 'payremind'
                      and (x.created_at at time zone 'America/Chicago')::date = t)
    group by pl.user_id
    having max(pl.ends_on) between t and date '2027-01-01'
       and (t = date '2026-12-22' or max(pl.ends_on) - t <= 5)
  loop
    perform notify(r.id, 'payremind', 'Set up your Founder payment to keep booking. Tap Set up on Home, or use the link in your email.');
    n := n + 1;
  end loop;
  return n;
end $$;
revoke all on function public.send_pay_reminders() from public, anon, authenticated;
select cron.schedule('betterme-pay-reminders', '30 12 * * *', 'select public.send_pay_reminders()');
