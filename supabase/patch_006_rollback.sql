-- Undo patch 006. Imported clients waiting in the table are lost (re-import from the Vagaro file).
drop trigger if exists on_profile_claim_imported on public.profiles;
drop function if exists public.claim_imported_member();
drop function if exists public.import_members(jsonb);
drop function if exists public.list_imported_members();
drop function if exists public.remove_imported_member(text);
drop table if exists public.imported_members;
