-- patch_014: tell "Added by Kwan" apart from "Imported from Vagaro" in Members.
-- Run in Supabase > SQL Editor. Rollback: patch_014_rollback.sql. No drops.
--
-- Both kinds live in imported_members. New column `source`: 'vagaro' (default) or 'added' (Add a member form).
-- Existing rows: the Add form always saved either a paid-through date or "payment due now" when a membership was
-- chosen, so rows with either are marked 'added'. Older manual adds with no membership can't be told apart from
-- Vagaro rows; those can be re-added or left as they are.

alter table public.imported_members add column if not exists source text not null default 'vagaro';
update public.imported_members set source = 'added' where source = 'vagaro' and (paid_through is not null or due_now);

create or replace function public.import_members(p_rows jsonb) returns int
language plpgsql security definer set search_path = public as $$
declare r jsonb; n int := 0; v_email text; v_name text; v_phone text; v_gender text; v_since date; v_d text; got int;
  v_through date; v_due boolean; v_src text; v_t date := (now() at time zone 'America/Chicago')::date;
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
    v_src := case when lower(btrim(coalesce(r ->> 'source', ''))) = 'added' then 'added' else 'vagaro' end;
    v_due := coalesce((r ->> 'due')::boolean, false);
    if v_email !~ '^[^@\s]+@[^@\s]+\.[^@\s]+$' or char_length(v_email) > 254 or v_name = '' then continue; end if;
    if exists (select 1 from profiles p where lower(btrim(p.email)) = v_email) then continue; end if;
    insert into imported_members (email, name, phone, gender, member_since, founder, paid_through, due_now, source, imported_by)
      values (v_email, v_name, v_phone, v_gender, v_since, coalesce((r ->> 'founder')::boolean, false), v_through, v_due and v_through is null, v_src, auth.uid())
      on conflict (email) do nothing;
    get diagnostics got = row_count; n := n + got;
  end loop;
  return n;
end $$;

create or replace function public.imported_member_sources() returns table (email text, source text)
language plpgsql stable security definer set search_path = public as $$
begin
  if not public.is_staff() then raise exception 'not allowed'; end if;
  return query select m.email, m.source from imported_members m;
end $$;
revoke all on function public.imported_member_sources() from public, anon;
grant execute on function public.imported_member_sources() to authenticated;
