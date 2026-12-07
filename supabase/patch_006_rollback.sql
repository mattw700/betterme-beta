-- Undo patch 006. Imported clients waiting in the table are lost (re-import from the Vagaro file).
drop trigger if exists on_profile_claim_imported on public.profiles;
drop function if exists public.claim_imported_member();
drop function if exists public.import_members(jsonb);
drop function if exists public.list_imported_members();
drop function if exists public.remove_imported_member(text);
drop table if exists public.imported_members;
drop function if exists public.welcome_status();
drop function if exists public.clear_imported_members();
drop table if exists public.welcome_log;
-- Only if you also want the new profile columns gone (this deletes any genders members have set):
-- alter table public.profiles drop column if exists gender;
-- alter table public.profiles drop column if exists member_since;
