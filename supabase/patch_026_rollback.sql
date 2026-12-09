select cron.unschedule('betterme-checkin-prompts');
drop function if exists public.send_checkin_prompts();
drop table if exists public.class_checkin_prompts;
drop function if exists public.member_check_in(uuid);
alter table public.bookings drop column if exists checked_in_at;
select cron.unschedule('betterme-checkin-recaps');
drop function if exists public.send_checkin_recaps();
drop table if exists public.class_recaps;
