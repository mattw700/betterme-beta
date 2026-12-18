-- Rolls patch_038 back: removes the request table and functions. grant_plan, redeem_credit_code, claim_imported_member
-- and link_pending_to_account go back to their patch_019 / patch_010 / patch_036 text (re-run those function blocks).
drop function if exists public.coach_request_plan(uuid, text, text);
drop function if exists public.coach_cancel_request(uuid);
drop table if exists public.plan_requests;
