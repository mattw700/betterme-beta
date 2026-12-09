-- Rollback for patch_030 (weekly summary). Also run the unschedule line if the cron job was added.
-- select cron.unschedule('betterme-weekly-summary');
drop function if exists public.coach_weekly_summary(date);
drop function if exists public.weekly_summary_core(date);
