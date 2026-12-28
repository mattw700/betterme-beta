-- patch_047: a membership payment that was never collected can't be skipped by setting a later first charge date.
--  * If the member's latest Founder Membership was set by hand (or its recurring payment failed) and the new date is later than
--    the date already set, Kwan must say why: 'paid_elsewhere' or 'free_month'. The choice is kept in owed_resolutions.
--  * A first membership, an earlier or unchanged date, and "Payment due now" need no choice. Same rule before first sign-in.
--  * The old versions stay and call the new ones with no choice, so an app that has not updated yet is refused too.
-- Rollback: patch_047_rollback.sql
create table public.owed_resolutions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references public.profiles (id) on delete cascade,
  email text,   -- instead of user_id, for a member who has not signed in yet
  resolution text not null check (resolution in ('paid_elsewhere', 'free_month')),
  old_date date,
  new_date date not null,
  created_at timestamptz not null default now()
);
alter table public.owed_resolutions enable row level security;
create policy owed_resolutions_coach on public.owed_resolutions for select to authenticated using (public.is_coach());

create or replace function public.coach_apply_membership(p_user uuid, p_paid_through date, p_due_now boolean, p_resolution text) returns json
language plpgsql security definer set search_path = public as $$
declare today date := (now() at time zone 'America/Chicago')::date; e date; who text; pid uuid; last plans;
begin
  if not is_coach() then perform fail('Only Coach Kwan can do that.'); end if;
  if not exists (select 1 from profiles where id = p_user and role = 'client') then perform fail('Pick a member.'); end if;
  if exists (select 1 from plans where user_id = p_user and plan_id = 'founder' and ends_on >= today and stripe_subscription_id is not null) then
    perform fail('That member pays by recurring payment through Stripe already. Cancel it in Stripe first to change the date.');
  end if;
  if p_due_now then e := today - 1;
  else
    if p_paid_through is null or p_paid_through < today then perform fail('Pick a date of today or later.'); end if;
    if p_paid_through > today + 62 then perform fail('The date can be at most 2 months out.'); end if;
    e := p_paid_through;
    select * into last from plans where user_id = p_user and plan_id = 'founder' order by created_at desc limit 1;
    if found and ((last.billing = 'manual' and last.stripe_subscription_id is null) or last.pay_failed) and e > last.ends_on then
      if p_resolution is null or p_resolution not in ('paid_elsewhere', 'free_month') then
        perform fail('That would skip a payment that is still owed. Choose Already paid me another way or Give this month free, or use Payment due now.');
      end if;
      insert into owed_resolutions (user_id, resolution, old_date, new_date) values (p_user, p_resolution, last.ends_on, e);
    end if;
  end if;
  update plans set ends_on = least(ends_on, today - 1), billing = null where user_id = p_user and plan_id = 'founder' and ends_on >= today and stripe_subscription_id is null;
  insert into plans (user_id, plan_id, starts_on, ends_on, credits, granted_by, billing, due_notified)
  values (p_user, 'founder', today, e, null, 'coach', 'manual', p_due_now) returning id into pid;
  if not p_due_now and e <= today + 3 then insert into renewal_reminders (plan_id, ends_on) values (pid, e) on conflict do nothing; end if;
  select name into who from profiles where id = p_user;
  if p_due_now then
    perform notify(p_user, 'due', 'Your Founder Membership payment is due today. Open the app and tap Setup payment to keep booking classes.');
  else
    perform notify(p_user, 'plan', 'Coach Kwan set your first membership charge for ' || to_char(e, 'FMMon FMDD') || '. You can book classes through that date. Setup payment for membership in the app to keep booking after it.');
  end if;
  return json_build_object('ok', true, 'ends_on', e, 'due_now', p_due_now);
end $$;

create or replace function public.coach_apply_membership(p_user uuid, p_paid_through date, p_due_now boolean default false) returns json
language sql security definer set search_path = public as $$ select coach_apply_membership(p_user, p_paid_through, p_due_now, null::text) $$;

create or replace function public.set_imported_membership(p_email text, p_kind text, p_through date, p_resolution text) returns void
language plpgsql security definer set search_path = public as $$
declare v_t date := (now() at time zone 'America/Chicago')::date; v_e text := lower(btrim(coalesce(p_email, ''))); m imported_members;
begin
  if not public.is_coach() then raise exception 'not allowed'; end if;
  if p_kind not in ('through', 'due', 'none') then raise exception 'bad kind'; end if;
  if p_kind = 'through' and (p_through is null or p_through < v_t or p_through > v_t + 62) then raise exception 'pick a date from today to 2 months out'; end if;
  select * into m from imported_members where email = v_e;
  if p_kind = 'through' and m.founder and (m.due_now or p_through > m.paid_through) then
    if p_resolution is null or p_resolution not in ('paid_elsewhere', 'free_month') then
      raise exception 'That would skip a payment that is still owed. Choose Already paid me another way or Give this month free, or use Payment due now.';
    end if;
    insert into owed_resolutions (email, resolution, old_date, new_date) values (v_e, p_resolution, m.paid_through, p_through);
  end if;
  update imported_members set
    founder = (p_kind <> 'none'),
    paid_through = case when p_kind = 'through' then p_through end,
    due_now = (p_kind = 'due')
  where email = v_e;
  if not found then raise exception 'member not found'; end if;
end $$;

create or replace function public.set_imported_membership(p_email text, p_kind text, p_through date default null) returns void
language sql security definer set search_path = public as $$ select set_imported_membership(p_email, p_kind, p_through, null::text) $$;

revoke all on function public.coach_apply_membership(uuid, date, boolean, text), public.set_imported_membership(text, text, date, text) from public, anon;
grant execute on function public.coach_apply_membership(uuid, date, boolean, text), public.set_imported_membership(text, text, date, text) to authenticated, service_role;
