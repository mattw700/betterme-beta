-- Rollback for patch_033: restore the patch_019 claim_imported_member from supabase/patch_019_vagaro_cancel.sql first, then:
drop function if exists public.imported_membership_details();
drop function if exists public.set_imported_discount(text, text, numeric, int, text);
alter table public.imported_members drop column if exists disc_kind, drop column if exists disc_pct, drop column if exists disc_amount_cents, drop column if exists disc_months, drop column if exists disc_note;
