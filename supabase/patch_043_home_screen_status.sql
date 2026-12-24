-- Patch 043: let a signed-in member ask "have I ever opened the Home Screen app?"
-- Used by the "Get the BetterMe app" pop up shown to phone-browser members. Reads only the caller's own row.
create or replace function public.my_home_screen() returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from public.home_screen_opens where user_id = auth.uid());
$$;
revoke all on function public.my_home_screen() from public, anon;
grant execute on function public.my_home_screen() to authenticated;
