-- patch_031: three new alert switches (Check-in reminder, Low on classes, Membership renewal) and the two new alerts.
-- Additive: new columns/tables/functions only. No drop statements. Rollback: patch_031_rollback.sql
-- Also needs: redeploy send-push (new titles) and cancel-membership (marks cancelled plans).

-- 1. Switches (all default ON). "Check-in reminder" splits the 5-minute push off the "Class reminder" switch.
alter table public.notice_prefs add column if not exists checkin boolean not null default true;
alter table public.notice_prefs add column if not exists low boolean not null default true;
alter table public.notice_prefs add column if not exists renew boolean not null default true;
-- Members who already turned Class reminder off keep the check-in push off too (same behaviour as today).
update public.notice_prefs set checkin = false where remind = false;

create or replace function public.set_notice_pref(p_key text, p_on boolean) returns void
language plpgsql security definer set search_path = public as $$
declare v boolean := coalesce(p_on, true);
begin
  if auth.uid() is null then perform fail('Please sign in.'); end if;
  if p_key not in ('remind', 'confirm', 'checkin', 'low', 'renew') then perform fail('Unknown setting.'); end if;
  insert into notice_prefs (user_id) values (auth.uid()) on conflict do nothing;
  update notice_prefs set
    remind  = case when p_key = 'remind'  then v else remind  end,
    confirm = case when p_key = 'confirm' then v else confirm end,
    checkin = case when p_key = 'checkin' then v else checkin end,
    low     = case when p_key = 'low'     then v else low     end,
    renew   = case when p_key = 'renew'   then v else renew   end
  where user_id = auth.uid();
end $$;

-- Same as patch 020 (keeps the waitlist rule) plus the new keys.
create or replace function public.wants_notice(p_user uuid, p_key text) returns boolean
language sql stable security definer set search_path = public as $$
  select case when p_key = 'confirm' and coalesce(current_setting('app.promoting', true), '') = '1' then false
    else coalesce((select case p_key when 'remind' then remind when 'confirm' then confirm when 'checkin' then checkin
                                     when 'low' then low when 'renew' then renew else true end
                   from notice_prefs where user_id = p_user), true) end
$$;

-- 2. Check-in push now obeys its own switch (rest of the function is unchanged from patch 026).
create or replace function public.send_checkin_prompts() returns int
language plpgsql security definer set search_path = public as $$
declare r record; n int := 0; got int;
begin
  for r in
    select c.id as cid, c.name, c.starts_at, b.user_id
    from classes c join bookings b on b.class_id = c.id
    where c.cancelled_at is null
      and c.starts_at <= now() + interval '5 minutes'
      and c.starts_at > now()
      and c.starts_at > timestamptz '2026-12-10 12:00:00+00'
      and b.checked_in_at is null
      and wants_notice(b.user_id, 'checkin')
      and not exists (select 1 from class_checkin_prompts x where x.class_id = c.id and x.user_id = b.user_id)
  loop
    insert into class_checkin_prompts (class_id, user_id) values (r.cid, r.user_id) on conflict do nothing;
    get diagnostics got = row_count;
    if got = 1 then
      perform notify(r.user_id, 'checkin', r.name || ' starts at ' || to_char(r.starts_at at time zone 'America/Chicago', 'FMHH12:MI AM') || '. Tap to check in.', json_build_object('class', r.cid)::jsonb);
      n := n + 1;
    end if;
  end loop;
  return n;
end $$;

-- 3. Low on classes: the moment a package drops to exactly 1 class left (a booking used one). Not on refunds or admin edits that raise it.
create or replace function public.plans_low_classes() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if new.credits = 1 and old.credits > 1 and new.ends_on >= (now() at time zone 'America/Chicago')::date
     and wants_notice(new.user_id, 'low') then
    perform notify(new.user_id, 'low', 'You have 1 class left on your package. Open the Shop to get more.');
  end if;
  return new;
end $$;
drop trigger if exists plans_low_classes_t on public.plans;
create trigger plans_low_classes_t after update of credits on public.plans for each row execute function public.plans_low_classes();

-- 4. Membership renewal: 3 days before a monthly membership renews, once per renewal.
-- Covers Stripe subscriptions and coach-applied (manual) memberships; skips ones the member cancelled, and ones already renewed.
alter table public.plans add column if not exists cancelled_at timestamptz;
create table if not exists public.renewal_reminders (
  plan_id uuid not null references public.plans (id) on delete cascade,
  ends_on date not null,
  sent_at timestamptz not null default now(),
  primary key (plan_id, ends_on)
);
alter table public.renewal_reminders enable row level security;
revoke all on public.renewal_reminders from anon, authenticated;

create or replace function public.send_renewal_reminders() returns int
language plpgsql security definer set search_path = public as $$
declare r record; n int := 0; got int; t date := (now() at time zone 'America/Chicago')::date; d date;
begin
  for r in
    select p.id, p.user_id, p.ends_on, p.billing from plans p
    where p.plan_id = 'founder' and p.cancelled_at is null
      and (p.stripe_subscription_id is not null or p.billing = 'manual')
      and p.ends_on between t and t + 3
      and not exists (select 1 from plans q where q.user_id = p.user_id and q.plan_id = 'founder' and q.ends_on > p.ends_on)
      and not exists (select 1 from renewal_reminders x where x.plan_id = p.id and x.ends_on = p.ends_on)
  loop
    insert into renewal_reminders (plan_id, ends_on) values (r.id, r.ends_on) on conflict do nothing;
    get diagnostics got = row_count;
    if got = 1 and wants_notice(r.user_id, 'renew') then
      if r.billing = 'manual' then
        d := r.ends_on + 1;
        perform notify(r.user_id, 'renew', 'Your membership renews ' || to_char(d, 'FMDy, FMMon FMDD') || '. Open the Shop to pay and keep booking classes.');
      else
        perform notify(r.user_id, 'renew', 'Your membership renews ' || to_char(r.ends_on, 'FMDy, FMMon FMDD') || '. Your card on file will be charged.');
      end if;
      n := n + 1;
    end if;
  end loop;
  return n;
end $$;
revoke all on function public.send_renewal_reminders() from public, anon, authenticated;
grant execute on function public.send_renewal_reminders() to service_role;

-- Daily at 9 AM Central (15:00 UTC; 14:00 UTC would be 9 AM in summer time, so this is 9 or 10 AM).
select cron.schedule('betterme-renewal-reminders', '0 15 * * *', 'select public.send_renewal_reminders()');
