-- Undo patch 047: put back the versions from patches 037 and 032. owed_resolutions is kept as a record.
create or replace function public.coach_apply_membership(p_user uuid, p_paid_through date, p_due_now boolean default false) returns json
language plpgsql security definer set search_path = public as $$
declare today date := (now() at time zone 'America/Chicago')::date; e date; who text; pid uuid;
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
create or replace function public.set_imported_membership(p_email text, p_kind text, p_through date default null) returns void
language plpgsql security definer set search_path = public as $$
declare v_t date := (now() at time zone 'America/Chicago')::date; v_e text := lower(btrim(coalesce(p_email, '')));
begin
  if not public.is_coach() then raise exception 'not allowed'; end if;
  if p_kind not in ('through', 'due', 'none') then raise exception 'bad kind'; end if;
  if p_kind = 'through' and (p_through is null or p_through < v_t or p_through > v_t + 62) then raise exception 'pick a date from today to 2 months out'; end if;
  update imported_members set
    founder = (p_kind <> 'none'),
    paid_through = case when p_kind = 'through' then p_through end,
    due_now = (p_kind = 'due')
  where email = v_e;
  if not found then raise exception 'member not found'; end if;
end $$;
drop function public.coach_apply_membership(uuid, date, boolean, text);
drop function public.set_imported_membership(text, text, date, text);
