-- Undo patch_017. Restores grant_plan / claim_imported_member from patch_013 and schema.sql by re-running those definitions.
-- Easiest: re-run the grant_plan block from schema.sql and the claim_imported_member block from patch_013, then:
alter table public.profiles drop column if exists vagaro_cancel_sent;
alter table public.profiles drop column if exists imported_at;
