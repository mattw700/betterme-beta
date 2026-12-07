-- patch_015: lets the sign-in screen ask "was this email added/imported by Kwan?" before it sends a first code.
-- Returns only true/false (no names). Read-only; no table access is opened to anon.
create or replace function public.is_imported_member(p_email text) returns boolean
language sql security definer stable set search_path = public as $$
  select exists (select 1 from public.imported_members where lower(btrim(email)) = lower(btrim(p_email)));
$$;
revoke all on function public.is_imported_member(text) from public;
grant execute on function public.is_imported_member(text) to anon, authenticated;
