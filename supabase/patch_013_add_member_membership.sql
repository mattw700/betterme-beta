-- patch_013: Add member can start a membership (paid through a date, or payment due now).
-- Run in Supabase > SQL Editor. Rollback: patch_013_rollback.sql. No drops; replaces two functions from patch_006.
--
-- A member added by Kwan has no account yet, so the choice waits on their imported row. When they first sign in
-- with that email, their Founder Membership is created exactly like coach_apply_membership does:
--   * paid through a date  -> they can book until that date, then payment is due (billing = 'manual')
--   * payment due now      -> they can't book until they pay
-- A Vagaro import with the old "Founder" yes/no still works as before.

alter table public.imported_members add column if not exists paid_through date;
alter table public.imported_members add column if not exists due_now boolean not null default false;

create or replace function public.import_members(p_rows jsonb) returns int
language plpgsql security definer set search_path = public as $$
declare r jsonb; n int := 0; v_email text; v_name text; v_phone text; v_gender text; v_since date; v_d text; got int;
  v_through date; v_due boolean; v_t date := (now() at time zone 'America/Chicago')::date;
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
    v_d := btrim(coalesce(r ->> 'through', ''));
    v_through := case when v_d ~ '^\d{4}-\d{2}-\d{2}$' and v_d::date between v_t and v_t + 62 then v_d::date end;
    v_due := coalesce((r ->> 'due')::boolean, false);
    if v_email !~ '^[^@\s]+@[^@\s]+\.[^@\s]+$' or char_length(v_email) > 254 or v_name = '' then continue; end if;
    if exists (select 1 from profiles p where lower(btrim(p.email)) = v_email) then continue; end if;
    insert into imported_members (email, name, phone, gender, member_since, founder, paid_through, due_now, imported_by)
      values (v_email, v_name, v_phone, v_gender, v_since, coalesce((r ->> 'founder')::boolean, false), v_through, v_due and v_through is null, auth.uid())
      on conflict (email) do nothing;
    get diagnostics got = row_count; n := n + got;
  end loop;
  return n;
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
      imported = coalesce(imported, 'vagaro')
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
