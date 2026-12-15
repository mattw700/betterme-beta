-- Undo patch_032. The purchases columns are left in place (they only hold history).
drop function if exists public.record_refund(text[], int);
drop function if exists public.record_promo_use(text, uuid, uuid, text, int);
drop function if exists public.coach_save_promo(uuid, text, int, int, int, date, int, boolean, int);
alter table public.promos drop constraint if exists promos_months_check;
alter table public.promos drop column if exists months;
-- check_promo: re-run its definition from patch_010 to drop the extra fields (harmless if left).
