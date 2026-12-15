-- Rollback for patch_036: restore claim_imported_member from patch_035_prompt_from.sql and link_pending_to_account
-- from patch_022_duplicates.sql, then:
drop function if exists public.imported_gift_list(), public.add_imported_gift(text, text, text), public.remove_imported_gift(uuid);
drop table if exists public.imported_gifts;
