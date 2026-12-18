-- patch_038: every time a membership, class package, drop-in or trial lands on a member's account, the member is told
-- (app notice + push; the email is sent by send-push v11 from the same notice). Free and gifted items are never called
-- out as free: "X was applied to your account." Items that need payment use a payment request (below): the member is
-- prompted to pay in the Shop, and cannot book until they do (no plan = no booking, same rule as before).
--  * plan_requests: one row per "pay for this" request Kwan makes (cleared automatically when the member buys that plan).
--  * coach_request_plan / coach_cancel_request: Kwan's two coach-only calls.
--  * grant_plan (patch_019 version) now tells the member and clears the matching request.
--  * redeem_credit_code (patch_010 version) tells the member the classes were applied.
--  * claim_imported_member + link_pending_to_account (patch_036 versions) tell the member about the Founder membership
--    that was waiting for them. Their gifts already go through grant_plan, so they are covered.
-- No drops. Rollback: patch_038_rollback.sql
create table if not exists public.plan_requests (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles(id) on delete cascade,
  plan_id text not null check (plan_id in ('trial', 'dropin', 'pack8', 'pack12')),
  note text check (note is null or char_length(note) <= 300),
  created_at timestamptz not null default now(),
  cleared_at timestamptz
);
create index if not exists plan_requests_user_idx on public.plan_requests (user_id) where cleared_at is null;
alter table public.plan_requests enable row level security;
revoke all on public.plan_requests from anon, authenticated;
grant select on public.plan_requests to authenticated;
create policy plan_requests_read on public.plan_requests for select to authenticated using (user_id = auth.uid() or public.is_staff());

-- Kwan asks a member to pay for a trial, drop-in or package before it is applied. One open request per plan type.
create or replace function public.coach_request_plan(p_user uuid, p_plan text, p_note text default null) returns json
language plpgsql security definer set search_path = public as $$
declare pname text;
begin
  if not is_coach() then perform fail('Only Coach Kwan can do that.'); end if;
  if p_plan not in ('trial', 'dropin', 'pack8', 'pack12') then perform fail('Pick a trial, drop-in or package.'); end if;
  if not exists (select 1 from profiles where id = p_user and role = 'client') then perform fail('Pick a member.'); end if;
  if p_plan = 'trial' and exists (select 1 from plans where user_id = p_user and plan_id = 'trial') then perform fail('They already used their intro trial.'); end if;
  update plan_requests set cleared_at = now() where user_id = p_user and plan_id = p_plan and cleared_at is null;
  insert into plan_requests (user_id, plan_id, note) values (p_user, p_plan, nullif(left(btrim(coalesce(p_note, '')), 300), ''));
  pname := case p_plan when 'trial' then '5 Day Intro Trial' when 'dropin' then 'Drop-in Class' when 'pack8' then '8 Class Package' else '12 Class Package' end;
  perform notify(p_user, 'dueplan', 'Your ' || pname || ' is ready. Open the Shop and pay to start booking classes.');
  return json_build_object('ok', true);
end $$;
revoke all on function public.coach_request_plan(uuid, text, text) from public, anon;
grant execute on function public.coach_request_plan(uuid, text, text) to authenticated;

create or replace function public.coach_cancel_request(p_id uuid) returns void
language plpgsql security definer set search_path = public as $$
begin
  if not is_coach() then perform fail('Only Coach Kwan can do that.'); end if;
  update plan_requests set cleared_at = now() where id = p_id and cleared_at is null;
end $$;
revoke all on function public.coach_cancel_request(uuid) from public, anon;
grant execute on function public.coach_cancel_request(uuid) to authenticated;

-- grant_plan (patch_019) + member notice + clears requests
create or replace function public.grant_plan(p_user uuid, p_plan text, p_method text, p_amount_cents int, p_ref text default null, p_ends_on date default null, p_sub text default null, p_note text default null)
returns json language plpgsql security definer set search_path = public as $$
declare today date := (now() at time zone 'America/Chicago')::date; e date; cr int; carry plans; ce jsonb; pname text; who text; row_plan text := p_plan;
  pr profiles; tell boolean := false;
begin
  if p_plan not in ('founder', 'trial', 'dropin', 'pack8', 'pack12') then perform fail('Unknown plan.'); end if;
  if p_ref is not null then
    insert into purchases (user_id, plan_id, amount_cents, method, stripe_ref) values (p_user, p_plan, p_amount_cents, p_method, p_ref)
    on conflict (stripe_ref) do nothing;
    if not found then return json_build_object('ok', true, 'duplicate', true); end if;
  end if;
  if p_plan = 'founder' then e := coalesce(p_ends_on, today + 30);
  elsif p_plan = 'trial' then e := today + 4;
  else
    cr := case p_plan when 'dropin' then 1 when 'pack8' then 8 else 12 end;
    ce := rule('credit');
    e := case when ce #>> '{}' = 'never' then date '9999-12-31'
              when ce #>> '{}' = 'vagaro' then (today + interval '1 month - 1 day')::date
              else today + (ce #>> '{}')::int - 1 end;
    select * into carry from plans where user_id = p_user and credits > 0 and ends_on >= today order by created_at desc limit 1;
    if found then
      cr := cr + carry.credits; e := greatest(e, carry.ends_on); update plans set credits = 0 where id = carry.id;
      if p_plan = 'dropin' then row_plan := carry.plan_id; end if;
    end if;
  end if;
  if p_ref is null then insert into plan_gifts (user_id, plan_id, given_by, note) values (p_user, p_plan, coach_id(), nullif(left(trim(coalesce(p_note, '')), 300), '')); end if;
  insert into plans (user_id, plan_id, starts_on, ends_on, credits, stripe_subscription_id, granted_by)
  values (p_user, row_plan, today, e, cr, p_sub, case when p_ref is null then 'coach' else 'purchase' end);
  pname := case p_plan when 'founder' then 'Founder Membership' when 'trial' then '5 Day Intro Trial' when 'dropin' then 'Drop-in Class' when 'pack8' then '8 Class Package' else '12 Class Package' end;
  select * into pr from profiles where id = p_user;
  who := pr.name;
  update plan_requests set cleared_at = now() where user_id = p_user and plan_id = p_plan and cleared_at is null;
  -- the member is always told what was applied. No mention of gifts or prices. Purchases use kind 'planbuy' (app + push only: Stripe already emails the receipt).
  perform notify(p_user, case when p_ref is null then 'plan' else 'planbuy' end, pname || ' was applied to your account.');
  perform notify(coach_id(), 'sale', who || ' bought ' || pname || case when p_ref is null then ', added by coach.' else ' (' || to_char(p_amount_cents / 100.0, 'FM$999,990.00') || ', ' || p_method || ').' end);
  -- recurring payment set up by a member who came over from Vagaro: tell Kwan to cancel their Vagaro billing (once)
  if p_sub is not null and p_ref is not null and pr.imported = 'vagaro' and pr.vagaro_cancel_sent is null then
    update profiles set vagaro_cancel_sent = now() where id = p_user;
    perform notify(coach_id(), 'vagaro', coalesce(nullif(btrim(who), ''), pr.email) || ' has entered payment information and set up recurring payments. Cancel their Vagaro billing.', jsonb_build_object('user', p_user));
    tell := true;
  end if;
  return json_build_object('ok', true, 'ends_on', e, 'credits', cr, 'vagaro_cancel', tell, 'name', who, 'email', pr.email);
end $$;

revoke execute on function public.grant_plan(uuid, text, text, int, text, date, text, text) from public, anon, authenticated;

-- redeem_credit_code (patch_010) + member notice
create or replace function public.redeem_credit_code(p_code text) returns json
language plpgsql security definer set search_path = public as $$
declare p promos; today date := (now() at time zone 'America/Chicago')::date; e date; ce jsonb; carry plans; who text;
begin
  if auth.uid() is null then perform fail('Please sign in.'); end if;
  select * into p from promos where code = upper(trim(coalesce(p_code, ''))) for update;
  if not found or not p.active then perform fail('That code isn''t valid.'); end if;
  if p.credits_off is null then perform fail('That code is applied at checkout when you buy.'); end if;
  if p.expires_on is not null and p.expires_on < today then perform fail('That code has expired.'); end if;
  if p.max_uses is not null and p.uses >= p.max_uses then perform fail('That code has been used up.'); end if;
  insert into promo_redemptions (promo_id, user_id) values (p.id, auth.uid()) on conflict do nothing;
  if not found then perform fail('You already used that code.'); end if;
  update promos set uses = uses + 1 where id = p.id;
  select * into carry from plans where user_id = auth.uid() and plan_id not in ('founder', 'trial') and credits > 0 and ends_on >= today order by created_at desc limit 1;
  if found then
    update plans set credits = credits + p.credits_off where id = carry.id;
  else
    ce := rule('credit');
    e := case when ce #>> '{}' = 'never' then date '9999-12-31'
              when ce #>> '{}' = 'vagaro' then (today + interval '1 month - 1 day')::date
              else today + (ce #>> '{}')::int - 1 end;
    insert into plans (user_id, plan_id, starts_on, ends_on, credits, granted_by) values (auth.uid(), 'dropin', today, e, p.credits_off, 'promo');
  end if;
  select name into who from profiles where id = auth.uid();
  perform notify(auth.uid(), 'plan', p.credits_off || case when p.credits_off = 1 then ' class was' else ' classes were' end || ' applied to your account.');
  perform notify(coach_id(), 'sale', who || ' redeemed promo ' || p.code || ' (' || p.credits_off || ' free classes).');
  return json_build_object('ok', true, 'credits', p.credits_off);
end $$;

-- claim_imported_member (patch_036) + member notice
create or replace function public.claim_imported_member() returns trigger
language plpgsql security definer set search_path = public as $$
declare m imported_members; t date; since date; renew date; g imported_gifts;
begin
  select * into m from imported_members where email = lower(btrim(new.email));
  if found then
    update profiles set
      name = case when btrim(name) = '' then m.name else name end,
      phone = case when btrim(phone) = '' then m.phone else phone end,
      gender = case when gender = '' then m.gender else gender end,
      member_since = coalesce(member_since, m.member_since),
      imported = coalesce(imported, case when m.source = 'added' then 'added' else 'vagaro' end),
      imported_at = coalesce(imported_at, m.created_at)
    where id = new.id;
    t := (now() at time zone 'America/Chicago')::date;
    if m.paid_through is not null or m.due_now then
      insert into plans (user_id, plan_id, starts_on, ends_on, credits, granted_by, billing, prompt_from)
      values (new.id, 'founder', t, case when m.due_now then t - 1 else greatest(m.paid_through, t) end, null, 'coach', 'manual', t);
      if m.due_now then perform notify(new.id, 'due', 'Your Founder Membership is set up. Open the app and tap Setup payment to keep booking classes.'); else perform notify(new.id, 'plan', 'Founder Membership was applied to your account.'); end if;
    elsif m.founder then
      since := coalesce(m.member_since, t);
      renew := since + 30 * greatest(1, ceil((t - since) / 30.0)::int);
      insert into plans (user_id, plan_id, starts_on, ends_on, granted_by)
      values (new.id, 'founder', renew - 30, renew, 'vagaro-import');
      perform notify(new.id, 'plan', 'Founder Membership was applied to your account.');
    end if;
    if m.disc_kind is not null then
      insert into member_discounts (user_id, kind, pct, amount_cents, ends_on, months, note)
      values (new.id, m.disc_kind, m.disc_pct, m.disc_amount_cents, null, m.disc_months, m.disc_note)
      on conflict (user_id) do nothing;
    end if;
    for g in select * from imported_gifts where email = m.email order by created_at loop
      perform grant_plan(new.id, g.plan_id, 'Coach', 0, null, null, null, g.note);
    end loop;
    delete from imported_members where email = m.email;
  end if;
  return null;
end $$;

-- link_pending_to_account (patch_036) + member notice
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
    imported = coalesce(imported, 'vagaro')
  where id = p_to;
  t := (now() at time zone 'America/Chicago')::date;
  if not exists (select 1 from plans where user_id = p_to and ends_on >= t) then
    if m.paid_through is not null or m.due_now then
      insert into plans (user_id, plan_id, starts_on, ends_on, credits, granted_by, billing)
      values (p_to, 'founder', t, case when m.due_now then t - 1 else greatest(m.paid_through, t) end, null, 'coach', 'manual');
      if m.due_now then perform notify(p_to, 'due', 'Your Founder Membership is set up. Open the app and tap Setup payment to keep booking classes.'); else perform notify(p_to, 'plan', 'Founder Membership was applied to your account.'); end if;
    elsif m.founder then
      since := coalesce(m.member_since, t);
      renew := since + 30 * greatest(1, ceil((t - since) / 30.0)::int);
      insert into plans (user_id, plan_id, starts_on, ends_on, granted_by) values (p_to, 'founder', renew - 30, renew, 'vagaro-import');
      perform notify(p_to, 'plan', 'Founder Membership was applied to your account.');
    end if;
  end if;
  for g in select * from imported_gifts where email = m.email order by created_at loop
    perform grant_plan(p_to, g.plan_id, 'Coach', 0, null, null, null, g.note);
  end loop;
  delete from imported_members where email = m.email;
end $$;
