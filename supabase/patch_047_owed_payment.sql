-- patch_047: an owed membership payment can no longer be skipped by setting a later first-charge date.
-- A hand-set Founder plan (no recurring payment) counts as OWED when its last day has passed (or it was set as "payment due now"
-- and that day is over), nothing was paid for it, and it is the member's latest Founder plan. To set a new date on such a member
-- Kwan must say why: 'paid_elsewhere' (already paid another way) or 'free_month' (giving the month free). The choice is saved in
-- owed_resolutions (coach-only). "Payment due now" never needs a choice. The same rule applies to members who have not signed in yet
-- (set_imported_membership). First plans, and moving members over from Vagaro, work as before.
-- New argument p_resolution, so the old 3-argument coach_apply_membership and 4-argument set_imported_membership are dropped first.
-- Rollback: patch_047_rollback.sql

create table if not exists public.owed_resolutions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references public.profiles (id) on delete cascade,
  email text,                                   -- set for a member who has not signed in yet
  resolution text not null check (resolution in ('paid_elsewhere', 'free_month')),
  owed_since date,                              -- the last day they had been paid through
  new_date date,                                -- the first-charge date Kwan set afterwards
  decided_by uuid references public.profiles (id),
  created_at timestamptz not null default now()
);
alter table public.owed_resolutions enable row level security;
drop policy if exists owed_resolutions_coach on public.owed_resolutions;
create policy owed_resolutions_coach on public.owed_resolutions for select using (public.is_coach());

drop function if exists public.coach_apply_membership(uuid, date, boolean);
create or replace function public.coach_apply_membership(p_user uuid, p_paid_through date, p_due_now boolean default false, p_resolution text default null) returns json
language plpgsql security definer set search_path = public as $$
declare today date := (now() at time zone 'America/Chicago')::date; e date; who text; pid uuid; last plans; owed boolean := false;
begin
  if not is_coach() then perform fail('Only Coach Kwan can do that.'); end if;
  if not exists (select 1 from profiles where id = p_user and role = 'client') then perform fail('Pick a member.'); end if;
  if p_resolution is not null and p_resolution not in ('paid_elsewhere', 'free_month') then perform fail('Pick how the owed payment was settled.'); end if;
  if exists (select 1 from plans where user_id = p_user and plan_id = 'founder' and ends_on >= today and stripe_subscription_id is not null) then
    perform fail('That member pays by recurring payment through Stripe already. Cancel it in Stripe first to change the date.');
  end if;
  if p_due_now then e := today - 1;
  else
    if p_paid_through is null or p_paid_through < today then perform fail('Pick a date of today or later.'); end if;
    if p_paid_through > today + 62 then perform fail('The date can be at most 2 months out.'); end if;
    e := p_paid_through;
    -- owed? the member's latest Founder plan was set by hand, ended before today, and nothing was paid for it since
    select * into last from plans where user_id = p_user and plan_id = 'founder' order by created_at desc limit 1;
    if found and last.billing = 'manual' and last.stripe_subscription_id is null and last.ends_on < today
       and not (last.ends_on = last.starts_on - 1 and (last.created_at at time zone 'America/Chicago')::date = today)   -- "payment due now" set today: Kwan may still correct it
       and not exists (select 1 from purchases where user_id = p_user and plan_id = 'founder' and amount_cents > 0 and created_at >= last.created_at)
       and not exists (select 1 from owed_resolutions where user_id = p_user and owed_since = last.ends_on) then
      owed := true;
      if p_resolution is null then
        perform fail('Their last membership payment is still owed. Choose "Already paid me another way" or "Give this month free", or leave Payment due now.');
      end if;
      insert into owed_resolutions (user_id, resolution, owed_since, new_date, decided_by) values (p_user, p_resolution, last.ends_on, e, coach_id());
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
  return json_build_object('ok', true, 'ends_on', e, 'due_now', p_due_now, 'owed_resolved', owed);
end $$;
revoke execute on function public.coach_apply_membership(uuid, date, boolean, text) from public, anon;
grant execute on function public.coach_apply_membership(uuid, date, boolean, text) to authenticated, service_role;

-- same rule for a member who has not signed in yet: a date that has passed, or "due when they sign in", is owed until Kwan says otherwise
drop function if exists public.set_imported_membership(text, text, date);
create or replace function public.set_imported_membership(p_email text, p_kind text, p_through date default null, p_resolution text default null) returns void
language plpgsql security definer set search_path = public as $$
declare v_t date := (now() at time zone 'America/Chicago')::date; v_e text := lower(btrim(coalesce(p_email, ''))); m imported_members;
begin
  if not public.is_coach() then raise exception 'not allowed'; end if;
  if p_kind not in ('through', 'due', 'none') then raise exception 'bad kind'; end if;
  if p_resolution is not null and p_resolution not in ('paid_elsewhere', 'free_month') then raise exception 'bad choice'; end if;
  if p_kind = 'through' and (p_through is null or p_through < v_t or p_through > v_t + 62) then raise exception 'pick a date from today to 2 months out'; end if;
  select * into m from imported_members where email = v_e;
  if not found then raise exception 'member not found'; end if;
  if p_kind = 'through' and m.founder and (m.due_now or (m.paid_through is not null and m.paid_through < v_t)) then
    if p_resolution is null then raise exception 'Their last membership payment is still owed. Choose "Already paid me another way" or "Give this month free", or leave Payment due now.'; end if;
    insert into owed_resolutions (email, resolution, owed_since, new_date, decided_by) values (v_e, p_resolution, m.paid_through, p_through, public.coach_id());
  end if;
  update imported_members set
    founder = (p_kind <> 'none'),
    paid_through = case when p_kind = 'through' then p_through end,
    due_now = (p_kind = 'due')
  where email = v_e;
end $$;
revoke all on function public.set_imported_membership(text, text, date, text) from public, anon;
grant execute on function public.set_imported_membership(text, text, date, text) to authenticated;
