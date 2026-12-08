-- Last login per account, for coach and webmaster only (members cannot call it).
-- Reads auth.users.last_sign_in_at (updated each time a sign-in code is verified).
create or replace function public.member_last_logins() returns table (user_id uuid, last_sign_in_at timestamptz)
language plpgsql stable security definer set search_path = public as $$
begin
  if not public.is_staff() then raise exception 'not allowed'; end if;
  return query select u.id, u.last_sign_in_at from auth.users u;
end $$;
revoke all on function public.member_last_logins() from public, anon;
grant execute on function public.member_last_logins() to authenticated;
