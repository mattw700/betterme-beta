-- patch_036: Coach can give a 5 Day Intro Trial, Drop-in Class or class package at no charge to a member who has NOT
-- signed in yet (Imported / Added, waiting). The gift waits on the member row and turns into the real plan the first time
-- they sign in with that email, exactly like Kwan's gifts to signed-in members (same grant_plan, so the gift history
-- and Kwan's "added by coach" notice work the same). A trial's 5 days and a package's expiry start at first sign-in.
-- No drops. Adds 1 table and 3 coach-only functions; replaces claim_imported_member (patch_035 version) and
-- link_pending_to_account (patch_022 version) with one extra step each. change_imported_email / delete need no change
-- (the table follows the email and goes away with the waiting member).
-- Rollback: patch_036_rollback.sql

create table if not exists public.imported_gifts (
  id uuid primary key default gen_random_uuid(),
  email text not null references public.imported_members(email) on update cascade on delete cascade,
  plan_id text not null check (plan_id in ('trial', 'dropin', 'pack8', 'pack12')),
  note text check (note is null or char_length(note) <= 300),
  created_at timestamptz not null default now()
);
create index if not exists imported_gifts_email_idx on public.imported_gifts (email);
alter table public.imported_gifts enable row level security;
revoke all on public.imported_gifts from anon, authenticated;

-- Coach only: what is waiting for each member who has not signed in.
create or replace function public.imported_gift_list() returns table (id uuid, email text, plan_id text, note text, created_at timestamptz)
language plpgsql stable security definer set search_path = public as $$
begin
  if not public.is_coach() then raise exception 'not allowed'; end if;
  return query select g.id, g.email, g.plan_id, g.note, g.created_at from imported_gifts g order by g.created_at;
end $$;

create or replace function public.add_imported_gift(p_email text, p_plan text, p_note text default null) returns void
language plpgsql security definer set search_path = public as $$
declare v_e text := lower(btrim(coalesce(p_email, '')));
begin
  if not public.is_coach() then raise exception 'not allowed'; end if;
  if p_plan not in ('trial', 'dropin', 'pack8', 'pack12') then raise exception 'pick a trial, drop-in or package'; end if;
  if not exists (select 1 from imported_members where email = v_e) then raise exception 'member not found'; end if;
  if (select count(*) from imported_gifts where email = v_e) >= 10 then raise exception 'that is plenty waiting already (10 at most)'; end if;
  insert into imported_gifts (email, plan_id, note) values (v_e, p_plan, nullif(left(btrim(coalesce(p_note, '')), 300), ''));
end $$;

create or replace function public.remove_imported_gift(p_id uuid) returns void
language plpgsql security definer set search_path = public as $$
begin
  if not public.is_coach() then raise exception 'not allowed'; end if;
  delete from imported_gifts where id = p_id;
end $$;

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
    elsif m.founder then
      since := coalesce(m.member_since, t);
      renew := since + 30 * greatest(1, ceil((t - since) / 30.0)::int);
      insert into plans (user_id, plan_id, starts_on, ends_on, granted_by)
      values (new.id, 'founder', renew - 30, renew, 'vagaro-import');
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
    elsif m.founder then
      since := coalesce(m.member_since, t);
      renew := since + 30 * greatest(1, ceil((t - since) / 30.0)::int);
      insert into plans (user_id, plan_id, starts_on, ends_on, granted_by) values (p_to, 'founder', renew - 30, renew, 'vagaro-import');
    end if;
  end if;
  for g in select * from imported_gifts where email = m.email order by created_at loop
    perform grant_plan(p_to, g.plan_id, 'Coach', 0, null, null, null, g.note);
  end loop;
  delete from imported_members where email = m.email;
end $$;

revoke all on function public.imported_gift_list(), public.add_imported_gift(text, text, text), public.remove_imported_gift(uuid) from public, anon;
grant execute on function public.imported_gift_list(), public.add_imported_gift(text, text, text), public.remove_imported_gift(uuid) to authenticated;
