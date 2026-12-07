-- BetterMe Fitness patch 006: Vagaro import saved to the database.
-- NOT YET APPLIED. Run in the Supabase SQL editor only after Matt approves.
--
-- What it does
--  * Imported clients (name, email, phone, gender, customer-since date, Founder yes/no; no money, no cards) are stored in a new table, imported_members.
--  * Importing creates NO sign-in accounts and sends NO emails.
--  * Coach Kwan and the webmaster can import and see them in Members. Nobody else can read the table.
--  * When a person first signs in with that email, their new profile picks up the imported name/phone/gender
--    (only where blank), Member Since, is marked imported = 'vagaro', and the waiting row is removed.
--  * Founder: if the Vagaro membership column says they were a member, they get a Founder plan the moment they first
--    sign in. Their renewal date is Member Since + 30 days (rolled forward in 30-day steps if that is already past);
--    granted_by 'vagaro-import'; Kwan can edit it. No Stripe charge is made.
--  * Profiles get two new columns: gender (the member can set it) and member_since (set by import only).
--  * Duplicates are skipped by email (trimmed, lower case); emails that already have an account are skipped.
-- Rollback: patch_006_rollback.sql

alter table public.profiles add column if not exists gender text not null default '' check (gender in ('', 'female', 'male', 'nonbinary'));
alter table public.profiles add column if not exists member_since date;
grant update (gender) on public.profiles to authenticated;

create table if not exists public.imported_members (
  email text primary key check (email = lower(btrim(email)) and char_length(email) between 3 and 254),
  name text not null default '' check (char_length(name) <= 120),
  phone text not null default '' check (char_length(phone) <= 30),
  gender text not null default '' check (gender in ('', 'female', 'male', 'nonbinary')),
  member_since date,
  founder boolean not null default false,
  imported_by uuid references public.profiles (id) on delete set null,
  created_at timestamptz not null default now()
);
alter table public.imported_members enable row level security;
revoke all on public.imported_members from anon, authenticated;

-- Import a list. p_rows = [{"name":"...","email":"...","phone":"..."}]. Returns how many were newly added.
create or replace function public.import_members(p_rows jsonb) returns int
language plpgsql security definer set search_path = public as $$
declare r jsonb; n int := 0; v_email text; v_name text; v_phone text; v_gender text; v_since date; v_d text; got int;
begin
  if not public.is_staff() then raise exception 'not allowed'; end if;
  if p_rows is null or jsonb_typeof(p_rows) <> 'array' then raise exception 'bad list'; end if;
  if jsonb_array_length(p_rows) > 3000 then raise exception 'too many rows (3000 at a time)'; end if;
  for r in select * from jsonb_array_elements(p_rows) loop
    v_email := lower(btrim(coalesce(r ->> 'email', '')));
    v_name := left(btrim(coalesce(r ->> 'name', '')), 120);
    v_phone := left(btrim(coalesce(r ->> 'phone', '')), 30);
    v_gender := lower(btrim(coalesce(r ->> 'gender', '')));
    if v_gender not in ('female', 'male') then v_gender := case when v_gender = '' then '' else 'nonbinary' end; end if;
    v_d := btrim(coalesce(r ->> 'since', ''));
    v_since := case when v_d ~ '^\d{4}-\d{2}-\d{2}$' and v_d::date between date '1990-01-01' and current_date + 1 then v_d::date end;
    if v_email !~ '^[^@\s]+@[^@\s]+\.[^@\s]+$' or char_length(v_email) > 254 or v_name = '' then continue; end if;
    if exists (select 1 from profiles p where lower(btrim(p.email)) = v_email) then continue; end if;
    insert into imported_members (email, name, phone, gender, member_since, founder, imported_by)
      values (v_email, v_name, v_phone, v_gender, v_since, coalesce((r ->> 'founder')::boolean, false), auth.uid())
      on conflict (email) do nothing;
    get diagnostics got = row_count; n := n + got;
  end loop;
  return n;
end $$;

-- Imported clients who have not signed in yet.
create or replace function public.list_imported_members() returns table (email text, name text, phone text, gender text, member_since date, founder boolean, created_at timestamptz)
language plpgsql stable security definer set search_path = public as $$
begin
  if not public.is_staff() then raise exception 'not allowed'; end if;
  return query select m.email, m.name, m.phone, m.gender, m.member_since, m.founder, m.created_at from imported_members m
    where not exists (select 1 from profiles p where lower(btrim(p.email)) = m.email)
    order by lower(m.name);
end $$;

-- Remove one imported client (a mistake or a request).
create or replace function public.remove_imported_member(p_email text) returns void
language plpgsql security definer set search_path = public as $$
begin
  if not public.is_staff() then raise exception 'not allowed'; end if;
  delete from imported_members where email = lower(btrim(p_email));
end $$;

-- When someone's account is created, attach the imported details.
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
      imported = coalesce(imported, 'vagaro')
    where id = new.id;
    if m.founder then
      -- renewal date = Member Since + 30 days, rolled forward in 30-day steps to the next one that is not in the past
      t := (now() at time zone 'America/Chicago')::date;
      since := coalesce(m.member_since, t);
      renew := since + 30 * greatest(1, ceil((t - since) / 30.0)::int);
      insert into plans (user_id, plan_id, starts_on, ends_on, granted_by)
      values (new.id, 'founder', renew - 30, renew, 'vagaro-import');
    end if;
    delete from imported_members where email = m.email;
  end if;
  return null;
end $$;
drop trigger if exists on_profile_claim_imported on public.profiles;
create trigger on_profile_claim_imported after insert on public.profiles
  for each row execute function public.claim_imported_member();

revoke all on function public.import_members(jsonb), public.list_imported_members(), public.remove_imported_member(text), public.claim_imported_member() from public, anon;
grant execute on function public.import_members(jsonb), public.list_imported_members(), public.remove_imported_member(text) to authenticated;

-- Welcome emails: one row per address, written only by the send-welcome edge function (service role).
create table if not exists public.welcome_log (
  email text primary key check (email = lower(btrim(email))),
  sent_at timestamptz not null default now(),
  sent_by uuid references public.profiles (id) on delete set null
);
alter table public.welcome_log enable row level security;
revoke all on public.welcome_log from anon, authenticated;

create or replace function public.welcome_status() returns table (email text, sent_at timestamptz)
language plpgsql stable security definer set search_path = public as $$
begin
  if not public.is_staff() then raise exception 'not allowed'; end if;
  return query select w.email, w.sent_at from welcome_log w;
end $$;
revoke all on function public.welcome_status() from public, anon;
grant execute on function public.welcome_status() to authenticated;

-- Delete every imported client who has never signed in (for testing: clear the list, then import the file again).
-- Never touches anyone with an account (Kwan, the webmaster, the super user, any member): those rows are in
-- profiles, not here, and imported rows whose email already has an account are left alone.
create or replace function public.clear_imported_members() returns int
language plpgsql security definer set search_path = public as $$
declare n int;
begin
  if not public.is_staff() then raise exception 'not allowed'; end if;
  delete from imported_members m where not exists (select 1 from profiles p where lower(btrim(p.email)) = m.email);
  get diagnostics n = row_count;
  delete from welcome_log w where not exists (select 1 from profiles p where lower(btrim(p.email)) = w.email);
  return n;
end $$;
revoke all on function public.clear_imported_members() from public, anon;
grant execute on function public.clear_imported_members() to authenticated;
