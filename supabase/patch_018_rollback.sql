drop function if exists public.coach_mark_no_show(uuid, uuid, boolean);
alter table public.bookings drop column if exists no_show_at;
