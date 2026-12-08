drop trigger if exists bookings_no_show_guard on public.bookings;
drop function if exists public.guard_no_show_limit();
drop function if exists public.coach_mark_no_show(uuid, uuid, boolean);
drop function if exists public.coach_clear_no_shows(uuid);
alter table public.bookings drop column if exists no_show_at;
