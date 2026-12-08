-- patch_019: tell Kwan to cancel Vagaro billing once an imported Vagaro member sets up recurring payment.
-- No drops, safe to re-run. Rollback: patch_019_rollback.sql.
--  * profiles.vagaro_cancel_sent: set once, so Kwan is told only one time per member.
--  * claim_imported_member: members Kwan typed in by hand (source 'added') are no longer marked as Vagaro.
--  * grant_plan: when a recurring plan (Stripe subscription) is bought by a Vagaro-imported member, it saves an
--    alert for Kwan (kind 'vagaro') and returns vagaro_cancel=true plus name/email so the Stripe webhook can email him.
--    The alert has no amounts, so nothing financial ever reaches the webmaster.

alter table public.profiles add column if not exists vagaro_cancel_sent timestamptz;
-- when the member was imported (the "Imported from Vagaro" label shows for 45 days after this)
alter table public.profiles add column if not exists imported_at timestamptz;

create or replace function public.claim_imported_member() returns trigger
language plpgsql security definer set search_path = public as $$
declare m imported_members; t date; since date; renew date;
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
      insert into plans (user_id, plan_id, starts_on, ends_on, credits, granted_by, billing)
      values (new.id, 'founder', t, case when m.due_now then t - 1 else greatest(m.paid_through, t) end, null, 'coach', 'manual');
    elsif m.founder then
      since := coalesce(m.member_since, t);
      renew := since + 30 * greatest(1, ceil((t - since) / 30.0)::int);
      insert into plans (user_id, plan_id, starts_on, ends_on, granted_by)
      values (new.id, 'founder', renew - 30, renew, 'vagaro-import');
    end if;
    delete from imported_members where email = m.email;
  end if;
  return null;
end $$;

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
