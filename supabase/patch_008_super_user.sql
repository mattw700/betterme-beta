-- patch_008: TEMPORARY super user (remove before launch with patch_008_rollback.sql)
-- Step 1 (Matt, dashboard): Authentication > Users > Add user > super@bettermefitness.app, set a password, tick Auto Confirm.
-- Step 2: run this file. The account is a webmaster-level profile (role admin, so no money tables) plus a flag the app uses
-- to show the "View as" switcher. Members cannot change the flag: profile updates are limited to name and phone.
alter table public.profiles add column if not exists super_user boolean not null default false;

update public.profiles set role = 'admin', super_user = true where email = 'super@bettermefitness.app';

-- must report 1 row
select id, email, role, super_user from public.profiles where super_user;
