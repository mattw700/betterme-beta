-- BetterMe Fitness patch 006: Vagaro import saved to the database.
-- NOT YET APPLIED. Run in the Supabase SQL editor only after Matt approves.
--
-- What it does
--  * Imported clients (name, email, phone only; no money, no cards) are stored in a new table, imported_members.
--  * Importing creates NO sign-in accounts and sends NO emails.
--  * Coach Kwan and the webmaster can import and see them in Members. Nobody else can read the table.
--  * When a person first signs in with that email, their new profile picks up the imported name/phone
--    (only where blank), is marked imported = 'vagaro', and the waiting row is removed.
--  * Duplicates are skipped by email (trimmed, lower case); emails that already have an account are skipped.
-- Rollback: patch_006_rollback.sql

create table if not exists public.imported_members (
  email text primary key check (email = lower(btrim(email)) and char_length(email) between 3 and 254),
  name text not null default '' check (char_length(name) <= 120),
  phone text not null default '' check (char_length(phone) <= 30),
  imported_by uuid references public.profiles (id) on delete set null,
  created_at timestamptz not null default now()
);
alter table public.imported_members enable row level security;
revoke all on public.imported_members from anon, authenticated;

-- Import a list. p_rows = [{"name":"...","email":"...","phone":"..."}]. Returns how many were newly added.
create or replace function public.import_members(p_rows jsonb) returns int
language plpgsql security definer set search_path = public as $$
declare r jsonb; n int := 0; v_email text; v_name text; v_phone text; got int;
begin
  if not public.is_staff() then raise exception 'not allowed'; end if;
  if p_rows is null or jsonb_typeof(p_rows) <> 'array' then raise exception 'bad list'; end if;
  if jsonb_array_length(p_rows) > 3000 then raise exception 'too many rows (3000 at a time)'; end if;
  for r in select * from jsonb_array_elements(p_rows) loop
    v_email := lower(btrim(coalesce(r ->> 'email', '')));
    v_name := left(btrim(coalesce(r ->> 'name', '')), 120);
    v_phone := left(btrim(coalesce(r ->> 'phone', '')), 30);
    if v_email !~ '^[^@\s]+@[^@\s]+\.[^@\s]+$' or char_length(v_email) > 254 or v_name = '' then continue; end if;
    if exists (select 1 from profiles p where lower(btrim(p.email)) = v_email) then continue; end if;
    insert into imported_members (email, name, phone, imported_by) values (v_email, v_name, v_phone, auth.uid())
      on conflict (email) do nothing;
    get diagnostics got = row_count; n := n + got;
  end loop;
  return n;
end $$;

-- Imported clients who have not signed in yet.
create or replace function public.list_imported_members() returns table (email text, name text, phone text, created_at timestamptz)
language plpgsql stable security definer set search_path = public as $$
begin
  if not public.is_staff() then raise exception 'not allowed'; end if;
  return query select m.email, m.name, m.phone, m.created_at from imported_members m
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
declare m imported_members;
begin
  select * into m from imported_members where email = lower(btrim(new.email));
  if found then
    update profiles set
      name = case when btrim(name) = '' then m.name else name end,
      phone = case when btrim(phone) = '' then m.phone else phone end,
      imported = coalesce(imported, 'vagaro')
    where id = new.id;
    delete from imported_members where email = m.email;
  end if;
  return null;
end $$;
drop trigger if exists on_profile_claim_imported on public.profiles;
create trigger on_profile_claim_imported after insert on public.profiles
  for each row execute function public.claim_imported_member();

revoke all on function public.import_members(jsonb), public.list_imported_members(), public.remove_imported_member(text), public.claim_imported_member() from public, anon;
grant execute on function public.import_members(jsonb), public.list_imported_members(), public.remove_imported_member(text) to authenticated;
