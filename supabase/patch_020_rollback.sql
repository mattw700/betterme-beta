-- Undo patch 016 (waitlist). Waitlist rows are lost.
drop trigger if exists waitlist_booking_removed on public.bookings;
drop trigger if exists waitlist_guest_removed on public.bookings;
drop trigger if exists waitlist_booked on public.bookings;
drop trigger if exists waitlist_cap_raised on public.classes;
drop function if exists public.waitlist_after_booking_removed(), public.waitlist_after_guest_removed(), public.waitlist_after_cap_raised(), public.waitlist_after_booked();
drop function if exists public.promote_waitlist(uuid), public.join_waitlist(uuid), public.leave_waitlist(uuid);
drop table if exists public.waitlist;
create or replace function public.wants_notice(p_user uuid, p_key text) returns boolean
language sql stable security definer set search_path = public as $$
  select coalesce((select case p_key when 'remind' then remind when 'confirm' then confirm else true end from notice_prefs where user_id = p_user), true)
$$;
create or replace function public.cancel_class(p_class uuid) returns int
language plpgsql security definer set search_path = public as $$
declare c classes; b record; n int := 0;
begin
  if not is_coach() then perform fail('Only Coach Kwan can cancel classes.'); end if;
  select * into c from classes where id = p_class for update;
  if not found or c.cancelled_at is not null then perform fail('That class is already cancelled.'); end if;
  for b in select * from bookings where class_id = p_class loop
    if b.via = 'credit' and b.plan_row is not null then update plans set credits = credits + 1 where id = b.plan_row; end if;
    perform notify(b.user_id, 'coachcancel', 'Coach Kwan cancelled ' || c.name || ' on ' || to_char(c.starts_at at time zone 'America/Chicago', 'Dy, Mon FMDD at FMHH12:MI AM') || '. Your class was returned.');
    n := n + 1;
  end loop;
  delete from bookings where class_id = p_class;
  update classes set cancelled_at = now() where id = p_class;
  return n;
end $$;
