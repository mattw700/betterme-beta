-- Let members save their own profile photo to their account (RLS profiles_self_update already limits it to their own row).
grant update (avatar) on public.profiles to authenticated;
