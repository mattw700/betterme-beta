-- Rollback for patch_032. Memberships already saved on waiting members stay as they are.
drop function if exists public.imported_memberships();
drop function if exists public.set_imported_membership(text, text, date);
