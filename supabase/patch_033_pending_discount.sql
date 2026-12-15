-- patch_033: a member who has not signed in yet can also have a first charge date and a discount waiting for them.
-- The first charge date is the "paid through" date from patch_032 (they book until then; the Stripe subscription starts billing then).
-- When they first sign in with that email, the discount becomes a normal member discount (Coach Kwan can Change or Remove it).
-- Replaces claim_imported_member (patch_019 version) with one extra step. Adds one table column group and two coach-only functions.
-- Rollback: patch_033_rollback.sql

alter table public.imported_members add column if not exists disc_kind text check (disc_kind in ('pct', 'amt'));
alter table public.imported_members add column if not exists disc_pct int check (disc_pct between 1 and 99);
alter table public.imported_members add column if not exists disc_amount_cents int check (disc_amount_cents > 0);
alter table public.imported_members add column if not exists disc_months int check (disc_months between 1 and 24);
alter table public.imported_members add column if not exists disc_note text check (disc_note is null or char_length(disc_note) <= 300);

-- Coach only: everything a waiting member has been given.
create or replace function public.imported_membership_details() returns table (email text, paid_through date, due_now boolean, disc_kind text, disc_pct int, disc_amount_cents int, disc_months int, disc_note text)
language plpgsql stable security definer set search_path = public as $$
begin
  if not public.is_coach() then raise exception 'not allowed'; end if;
  return query select m.email, m.paid_through, m.due_now, m.disc_kind, m.disc_pct, m.disc_amount_cents, m.disc_months, m.disc_note
    from imported_members m where m.paid_through is not null or m.due_now or m.disc_kind is not null;
end $$;

-- p_kind: 'none' | 'pct' | 'amt'. p_val is percent (1-99) or dollars. p_months null = until Kwan removes it.
create or replace function public.set_imported_discount(p_email text, p_kind text, p_val numeric default null, p_months int default null, p_note text default null) returns void
language plpgsql security definer set search_path = public as $$
declare v_e text := lower(btrim(coalesce(p_email, '')));
begin
  if not public.is_coach() then raise exception 'not allowed'; end if;
  if p_kind not in ('none', 'pct', 'amt') then raise exception 'bad kind'; end if;
  if p_kind = 'pct' and (p_val is null or p_val < 1 or p_val > 99 or p_val <> trunc(p_val)) then raise exception 'percent must be a whole number from 1 to 99'; end if;
  if p_kind = 'amt' and (p_val is null or p_val <= 0 or p_val > 5000) then raise exception 'enter a dollar amount'; end if;
  if p_months is not null and (p_months < 1 or p_months > 24) then raise exception 'months must be 1 to 24'; end if;
  update imported_members set
    disc_kind = case when p_kind = 'none' then null else p_kind end,
    disc_pct = case when p_kind = 'pct' then p_val::int end,
    disc_amount_cents = case when p_kind = 'amt' then round(p_val * 100)::int end,
    disc_months = case when p_kind = 'none' then null else p_months end,
    disc_note = case when p_kind = 'none' then null else nullif(left(btrim(coalesce(p_note, '')), 300), '') end
  where email = v_e;
  if not found then raise exception 'member not found'; end if;
end $$;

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
    if m.disc_kind is not null then
      insert into member_discounts (user_id, kind, pct, amount_cents, ends_on, months, note)
      values (new.id, m.disc_kind, m.disc_pct, m.disc_amount_cents, null, m.disc_months, m.disc_note)
      on conflict (user_id) do nothing;
    end if;
    delete from imported_members where email = m.email;
  end if;
  return null;
end $$;

revoke all on function public.imported_membership_details(), public.set_imported_discount(text, text, numeric, int, text) from public, anon;
grant execute on function public.imported_membership_details(), public.set_imported_discount(text, text, numeric, int, text) to authenticated;
