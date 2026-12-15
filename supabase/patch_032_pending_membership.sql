-- patch_032: Coach can give (or remove) a Founder Membership for a member who has NOT signed in yet.
-- No drops. Adds two coach-only functions. The claim trigger (patch_022) already turns these fields into a plan
-- the first time they sign in with that email, so no trigger change is needed.
-- Rollback: patch_032_rollback.sql

create or replace function public.imported_memberships() returns table (email text, paid_through date, due_now boolean)
language plpgsql stable security definer set search_path = public as $$
begin
  if not public.is_coach() then raise exception 'not allowed'; end if;
  return query select m.email, m.paid_through, m.due_now from imported_members m where m.paid_through is not null or m.due_now;
end $$;

-- p_kind: 'through' (paid through p_through), 'due' (payment due now), 'none' (no membership)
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

revoke all on function public.imported_memberships(), public.set_imported_membership(text, text, date) from public, anon;
grant execute on function public.imported_memberships(), public.set_imported_membership(text, text, date) to authenticated;
