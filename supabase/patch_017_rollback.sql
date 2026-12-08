drop trigger if exists on_profile_email_claim_imported on public.profiles;
drop function if exists public.change_imported_email(text, text);
drop function if exists public.link_pending_to_account(text, uuid);
drop function if exists public.merge_members(uuid, uuid);
-- merge_log is kept (it is an audit record): drop table public.merge_log; to remove it too.
