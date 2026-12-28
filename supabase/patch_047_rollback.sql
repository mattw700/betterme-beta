-- Undo patch 047: restore the 3-argument coach_apply_membership (patch_037) and the 3-argument set_imported_membership (patch_032).
-- Run patch_037_payment_due_push.sql and patch_032_pending_membership.sql's set_imported_membership after the drops below.
drop function if exists public.coach_apply_membership(uuid, date, boolean, text);
drop function if exists public.set_imported_membership(text, text, date, text);
-- then re-run the coach_apply_membership block of patch_037 and the set_imported_membership block + grants of patch_032
-- (the grant line for coach_apply_membership(uuid, date, boolean) from patch_028 too).
-- owed_resolutions is kept (it is only a record); drop table public.owed_resolutions; to remove it.
