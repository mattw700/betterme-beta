select cron.unschedule('betterme-guest-followup');
drop function if exists public.guest_optout(text), public.guest_followup_claim(int), public.guest_nudge_claim(int), public.guest_followup_release(uuid, boolean);
alter table public.guest_waivers drop column if exists followup_sent_at, drop column if exists opted_out_at, drop column if exists nudge_sent_at;
