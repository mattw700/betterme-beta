select cron.unschedule('betterme-day-before');
drop function if exists public.send_day_before_reminders();
drop table if exists public.class_day_reminders;
