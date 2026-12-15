-- Rollback for patch_035: restore claim_imported_member from patch_033_pending_discount.sql, then:
alter table public.plans drop column if exists prompt_from;
