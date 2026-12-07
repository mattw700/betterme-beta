-- Rollback for patch_013: restore the patch_006 versions of the two functions, then drop the two columns.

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

alter table public.imported_members drop column if exists paid_through;
alter table public.imported_members drop column if exists due_now;
