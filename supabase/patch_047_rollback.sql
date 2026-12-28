-- Undo patch 047: put back the versions from patches 037, 032 and 010 and the live link_pending_to_account. Saved debts are removed with the table.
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
create or replace function public.coach_end_plan(p_user uuid, p_cancel_future boolean default false) returns int
language plpgsql security definer set search_path = public as $$
declare t date := (now() at time zone 'America/Chicago')::date; b record; n int := 0; names text := '';
begin
  if not is_coach() then perform fail('Only Coach Kwan can do that.'); end if;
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
  delete from imported_members where email = m.email;
end $$;
drop trigger owed_paid_t on public.purchases; drop trigger a_owed_claim_t on public.profiles; drop trigger owed_merge_t on public.merge_log;
drop function public.owed_paid(), public.owed_claim(), public.owed_merge(), public.owed_members(), public.coach_settle_owed(uuid, text, text), public.settle_owed(uuid, text, date, text, date);
drop function public.coach_apply_membership(uuid, date, boolean, text), public.set_imported_membership(text, text, date, text), public.coach_end_plan(uuid, boolean, text);
drop function public.founder_owed(uuid), public.paid_since(plans);
drop table public.owed_payments; alter table public.plans drop column ended_due; alter table public.imported_members drop column ended_due;
