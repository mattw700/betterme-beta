select cron.unschedule('betterme-guest-followup');
drop function if exists public.guest_optout(text), public.guest_followup_claim(int), public.guest_nudge_claim(int), public.guest_followup_release(uuid, boolean), public.guest_marketing_claim(uuid), public.guest_marketing_release(uuid);
-- guest_leads(): re-run its definition from patch_011_guest_waivers.sql to restore the old column list
alter table public.guest_waivers drop column if exists followup_sent_at, drop column if exists opted_out_at, drop column if exists nudge_sent_at, drop column if exists marketing_sent_at;
