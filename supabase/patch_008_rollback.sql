-- Removes the temporary super user completely.
delete from auth.users where email = 'super@bettermefitness.app';   -- cascades to the profile row
alter table public.profiles drop column if exists super_user;
