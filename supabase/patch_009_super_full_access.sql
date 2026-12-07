-- patch_009: the TEMPORARY super user gets full access (coach powers, incl. sales/payments).
-- Only the account flagged profiles.super_user is affected; it is treated as 'coach' by every policy and function.
-- Undo with patch_009_rollback.sql (or remove the super user entirely with patch_008_rollback.sql).
create or replace function public.my_role() returns text
language sql stable security definer set search_path = public as $$
  select case
    when exists (select 1 from public.profiles where id = auth.uid() and super_user) then 'coach'
    else coalesce((select role from public.profiles where id = auth.uid()), 'anon')
  end
$$;
