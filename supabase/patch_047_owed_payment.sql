-- patch_047: a membership payment that was never collected can't be skipped by accident.
--  * Kwan sets a later first charge date over an unpaid one: he must say 'paid_elsewhere' or 'free_month'. Without that it is refused.
--  * Kwan removes a membership with a payment due: he must say 'paid_elsewhere', 'forgiven' or 'owed'.
--  * 'owed' stays on the member (owed_payments), not on the membership. Their next membership can only start as payment due
--    until he settles it. A real Founder payment (first charge, renewal or one-time) clears it by itself.
--  * First memberships, earlier or unchanged dates and "Payment due now" work as before. Nothing here holds an amount.
--  * The old versions of the three functions stay and pass no answer, so an app that has not updated yet is refused, never let through.
-- Rollback: patch_047_rollback.sql
create table public.owed_payments (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references public.profiles (id) on delete cascade,
  email text references public.imported_members (email) on update cascade on delete cascade,   -- instead of user_id, before their first sign-in
  owed_date date not null,
  status text not null check (status in ('owed', 'paid', 'paid_elsewhere', 'free_month', 'forgiven')),
  new_date date,   -- the later first charge date he set, if any
  created_at timestamptz not null default now(),
  settled_at timestamptz
);
create index owed_payments_user on public.owed_payments (user_id);
create index owed_payments_email on public.owed_payments (email);
alter table public.owed_payments enable row level security;
create policy owed_payments_coach on public.owed_payments for select to authenticated using (public.is_coach());
-- the charge date of an unpaid membership that was removed before that date came
alter table public.plans add column ended_due date;
alter table public.imported_members add column ended_due date;

-- a real Founder payment (not a card setup, which saves zero) made after this membership was set
create or replace function public.paid_since(p plans) returns boolean language sql stable security definer set search_path = public as $$
  select exists (select 1 from purchases b where b.user_id = p.user_id and b.plan_id = 'founder' and b.amount_cents > 0 and b.created_at >= p.created_at) $$;

-- the date a member owes for on their latest Founder Membership, or null
create or replace function public.founder_owed(p_user uuid) returns date language sql stable security definer set search_path = public as $$
  select case when l.pay_failed or (l.billing = 'manual' and l.stripe_subscription_id is null and l.ends_on < (now() at time zone 'America/Chicago')::date and not paid_since(l)) then l.ends_on end
  from (select * from plans where user_id = p_user and plan_id = 'founder' order by created_at desc limit 1) q, lateral (select (q::plans).*) l $$;

-- settle what is already saved for them, or save this one
create or replace function public.settle_owed(p_user uuid, p_email text, p_date date, p_status text, p_new date) returns void
language plpgsql security definer set search_path = public as $$
begin
  if exists (select 1 from owed_payments where (user_id = p_user or email = p_email) and status = 'owed') then
    if p_status <> 'owed' then update owed_payments set status = p_status, new_date = p_new, settled_at = now() where (user_id = p_user or email = p_email) and status = 'owed'; end if;
  else
    insert into owed_payments (user_id, email, owed_date, status, new_date, settled_at) values (p_user, p_email, p_date, p_status, p_new, case when p_status <> 'owed' then now() end);
  end if;
end $$;

-- for the app: who owes, and whether it is a saved debt (saved) or a membership with a payment due
create or replace function public.owed_members() returns table (user_id uuid, email text, owed_date date, saved boolean)
language plpgsql stable security definer set search_path = public as $$
begin
  if not is_coach() then perform fail('Only Coach Kwan can do that.'); end if;
  return query
    select o.user_id, o.email, o.owed_date, true from owed_payments o where o.status = 'owed'
    union all select p.id, null::text, founder_owed(p.id), false from profiles p where p.role = 'client' and founder_owed(p.id) is not null
    union all select null::uuid, m.email, coalesce(m.paid_through, (now() at time zone 'America/Chicago')::date), false from imported_members m
      where m.due_now or m.paid_through < (now() at time zone 'America/Chicago')::date;
end $$;

-- Kwan settles a saved debt from the note on the member's profile
create or replace function public.coach_settle_owed(p_user uuid, p_email text, p_status text) returns void
language plpgsql security definer set search_path = public as $$
begin
  if not is_coach() then perform fail('Only Coach Kwan can do that.'); end if;
  if p_status is null or p_status not in ('paid_elsewhere', 'forgiven') then perform fail('Say what happened with the payment.'); end if;
  update owed_payments set status = p_status, settled_at = now() where (user_id = p_user or email = lower(btrim(p_email))) and status = 'owed';
end $$;

create or replace function public.coach_apply_membership(p_user uuid, p_paid_through date, p_due_now boolean, p_resolution text) returns json
language plpgsql security definer set search_path = public as $$
declare today date := (now() at time zone 'America/Chicago')::date; e date; who text; pid uuid; owes date; last plans;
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
    select owed_date into owes from owed_payments where user_id = p_user and status = 'owed' order by created_at limit 1;
    if owes is null then
      select * into last from plans where user_id = p_user and plan_id = 'founder' order by created_at desc limit 1;
      if last.pay_failed or (last.billing = 'manual' and last.stripe_subscription_id is null and e > last.ends_on and not paid_since(last)) then owes := last.ends_on;
      elsif last.ended_due >= today and e > last.ended_due then owes := last.ended_due;   -- removed before its charge date, then added again past it
      end if;
    end if;
    if owes is not null then
      if p_resolution is null or p_resolution not in ('paid_elsewhere', 'free_month') then perform fail('That would skip a payment that is still owed. Choose Already paid me another way or Give this month free, or use Payment due now.'); end if;
      perform settle_owed(p_user, null, owes, p_resolution, e);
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
declare v_t date := (now() at time zone 'America/Chicago')::date; v_e text := lower(btrim(coalesce(p_email, ''))); m imported_members; owes date; debt date;
begin
  if not public.is_coach() then raise exception 'not allowed'; end if;
  if p_kind not in ('through', 'due', 'none') then raise exception 'bad kind'; end if;
  if p_kind = 'through' and (p_through is null or p_through < v_t or p_through > v_t + 62) then raise exception 'pick a date from today to 2 months out'; end if;
  select * into m from imported_members where email = v_e;
  if not found then raise exception 'member not found'; end if;
  select owed_date into debt from owed_payments where email = v_e and status = 'owed' order by created_at limit 1;
  if p_kind = 'through' then
    owes := coalesce(debt, case when m.due_now then v_t when p_through > m.paid_through then m.paid_through when m.ended_due >= v_t and p_through > m.ended_due then m.ended_due end);
    if owes is not null then
      if p_resolution is null or p_resolution not in ('paid_elsewhere', 'free_month') then raise exception 'That would skip a payment that is still owed. Choose Already paid me another way or Give this month free, or use Payment due now.'; end if;
      perform settle_owed(null, v_e, owes, p_resolution, p_through);
    end if;
  elsif p_kind = 'none' and (m.due_now or m.paid_through < v_t) then
    if p_resolution is null or p_resolution not in ('paid_elsewhere', 'forgiven', 'owed') then raise exception 'They still owe a payment. Say what happened with it first.'; end if;
    perform settle_owed(null, v_e, coalesce(m.paid_through, v_t), p_resolution, null);
  end if;
  update imported_members set
    ended_due = case when p_kind = 'none' and paid_through >= v_t then paid_through when p_kind = 'none' and m.paid_through is null then ended_due end,
    founder = (p_kind <> 'none'),
    paid_through = case when p_kind = 'through' then p_through end,
    due_now = (p_kind = 'due')
  where email = v_e;
  if not found then raise exception 'member not found'; end if;
end $$;
create or replace function public.set_imported_membership(p_email text, p_kind text, p_through date default null) returns void
language sql security definer set search_path = public as $$ select set_imported_membership(p_email, p_kind, p_through, null::text) $$;

create or replace function public.coach_end_plan(p_user uuid, p_cancel_future boolean, p_owed text) returns int
language plpgsql security definer set search_path = public as $$
declare t date := (now() at time zone 'America/Chicago')::date; b record; n int := 0; names text := ''; owes date := founder_owed(p_user);
begin
  if not is_coach() then perform fail('Only Coach Kwan can do that.'); end if;
  if owes is not null then
    if p_owed is null or p_owed not in ('paid_elsewhere', 'forgiven', 'owed') then perform fail('They still owe a payment. Say what happened with it first.'); end if;
    perform settle_owed(p_user, null, owes, p_owed, null);
    update plans set pay_failed = false where user_id = p_user and pay_failed;
  end if;
  update plans set ended_due = ends_on where user_id = p_user and plan_id = 'founder' and billing = 'manual' and stripe_subscription_id is null and ends_on >= t and not paid_since(plans);
  update plans set ends_on = t - 1, billing = null where user_id = p_user and ends_on >= t;
  update plans set billing = null where user_id = p_user and billing = 'manual';
  if p_cancel_future then
    for b in select bk.id, bk.via, bk.plan_row, c.name, c.starts_at from bookings bk join classes c on c.id = bk.class_id
             where bk.user_id = p_user and c.starts_at > now() order by c.starts_at loop
      delete from bookings where id = b.id;
      if b.via = 'credit' and b.plan_row is not null then update plans set credits = credits + 1 where id = b.plan_row; end if;
      names := names || case when n > 0 then ', ' else '' end || b.name || ' ' || to_char(b.starts_at at time zone 'America/Chicago', 'FMMon FMDD FMHH12:MI AM');
      n := n + 1;
    end loop;
    if n > 0 then perform notify(p_user, 'classmove', 'Coach Kwan cancelled your upcoming ' || case when n = 1 then 'class' else 'classes' end || ' because your plan ended: ' || names || '.'); end if;
  end if;
  return n;
end $$;
create or replace function public.coach_end_plan(p_user uuid, p_cancel_future boolean default false) returns int
language sql security definer set search_path = public as $$ select coach_end_plan(p_user, p_cancel_future, null::text) $$;

-- same as today plus the one owed_payments line
create or replace function public.link_pending_to_account(p_email text, p_to uuid) returns void
language plpgsql security definer set search_path = public as $$
declare m imported_members; t date; since date; renew date; acct profiles; g imported_gifts;
begin
  if not public.is_staff() then raise exception 'not allowed'; end if;
  select * into m from imported_members where email = lower(btrim(p_email));
  if not found then raise exception 'waiting member not found'; end if;
  select * into acct from profiles where id = p_to and role = 'client';
  if not found then raise exception 'account not found'; end if;
  update profiles set
    name = case when btrim(name) = '' then m.name else name end,
    phone = case when btrim(phone) = '' then m.phone else phone end,
    gender = case when gender = '' then m.gender else gender end,
    member_since = coalesce(member_since, m.member_since),
    imported = coalesce(imported, case when m.source = 'added' then 'added' else 'vagaro' end),
    imported_at = coalesce(imported_at, m.created_at)
  where id = p_to;
  t := (now() at time zone 'America/Chicago')::date;
  if not exists (select 1 from plans where user_id = p_to and ends_on >= t) then
    if m.paid_through is not null or m.due_now then
      insert into plans (user_id, plan_id, starts_on, ends_on, credits, granted_by, billing, prompt_from)
      values (p_to, 'founder', t, case when m.due_now then t - 1 else greatest(m.paid_through, t) end, null, 'coach', 'manual', t);
    elsif m.founder then
      since := coalesce(m.member_since, t);
      renew := since + 30 * greatest(1, ceil((t - since) / 30.0)::int);
      insert into plans (user_id, plan_id, starts_on, ends_on, granted_by) values (p_to, 'founder', renew - 30, renew, 'vagaro-import');
    end if;
  end if;
  if m.disc_kind is not null then
    insert into member_discounts (user_id, kind, pct, amount_cents, ends_on, months, note)
    values (p_to, m.disc_kind, m.disc_pct, m.disc_amount_cents, null, m.disc_months, m.disc_note)
    on conflict (user_id) do nothing;
  end if;
  for g in select * from imported_gifts where email = m.email order by created_at loop
    perform grant_plan(p_to, g.plan_id, 'Coach', 0, null, null, null, g.note);
  end loop;
  update owed_payments set user_id = p_to, email = null where email = m.email;
  delete from imported_members where email = m.email;
end $$;

-- a real Founder payment clears the debt, whichever way it came in
create or replace function public.owed_paid() returns trigger language plpgsql security definer set search_path = public as $$
begin update owed_payments set status = 'paid', settled_at = now() where user_id = new.user_id and status = 'owed'; return null; end $$;
create trigger owed_paid_t after insert on public.purchases for each row when (new.plan_id = 'founder' and new.amount_cents > 0) execute function public.owed_paid();

-- the debt follows them when they first sign in (this name sorts before the triggers that remove the waiting row) and when two accounts are merged
create or replace function public.owed_claim() returns trigger language plpgsql security definer set search_path = public as $$
begin update owed_payments set user_id = new.id, email = null where email = lower(btrim(new.email)); return null; end $$;
create trigger a_owed_claim_t after insert or update of email on public.profiles for each row execute function public.owed_claim();
create or replace function public.owed_merge() returns trigger language plpgsql security definer set search_path = public as $$
begin update owed_payments set user_id = new.kept_id where user_id = new.removed_id; return null; end $$;
create trigger owed_merge_t after insert on public.merge_log for each row execute function public.owed_merge();

revoke all on function public.coach_apply_membership(uuid, date, boolean, text), public.set_imported_membership(text, text, date, text), public.coach_end_plan(uuid, boolean, text), public.owed_members(), public.coach_settle_owed(uuid, text, text) from public, anon;
grant execute on function public.coach_apply_membership(uuid, date, boolean, text), public.set_imported_membership(text, text, date, text), public.coach_end_plan(uuid, boolean, text), public.owed_members(), public.coach_settle_owed(uuid, text, text) to authenticated, service_role;
revoke all on function public.paid_since(plans), public.founder_owed(uuid), public.settle_owed(uuid, text, date, text, date), public.owed_paid(), public.owed_claim(), public.owed_merge() from public, anon, authenticated;
