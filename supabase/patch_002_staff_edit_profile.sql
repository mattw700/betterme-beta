-- Patch 002: lets the webmaster and coach fix a client's name or phone.
-- Needs approval before it is run. Emails are NOT changed here: a login email can only be changed by
-- the person themselves (confirmed by email) or with a server-side key, so that stays out of the app.
create or replace function public.staff_edit_profile(p_user uuid, p_name text, p_phone text)
returns void language plpgsql security definer set search_path = public as $$
begin
  if not is_staff() then raise exception 'Only staff can do that.'; end if;
  if coalesce(btrim(p_name), '') = '' then raise exception 'Enter a name.'; end if;
  update profiles set name = btrim(p_name), phone = nullif(btrim(coalesce(p_phone, '')), '') where id = p_user and role = 'client';
end $$;
revoke all on function public.staff_edit_profile(uuid, text, text) from public, anon;
grant execute on function public.staff_edit_profile(uuid, text, text) to authenticated;
