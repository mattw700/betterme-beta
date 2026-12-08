-- Patch 020 part 2 (part 1 was already applied: table, policy, wants_notice, join_waitlist). Paste all of this in the SQL editor.
create or replace function public.leave_waitlist(p_class uuid) returns void
language plpgsql security definer set search_path = public as $$
begin
  if auth.uid() is null then perform fail('Please sign in.'); end if;
  delete from waitlist where class_id = p_class and user_id = auth.uid();
end $$;
revoke all on function public.leave_waitlist(uuid) from public, anon;
grant execute on function public.leave_waitlist(uuid) to authenticated;
-- 4. Fill open spots from the list, in order. Internal only (called by triggers).
create or replace function public.promote_waitlist(p_class uuid) returns void
language plpgsql security definer set search_path = public as $$
declare c classes; w record; n int; saved text; stamp text;
begin
  select * into c from classes where id = p_class for update;
  if not found or c.cancelled_at is not null or c.starts_at <= now() then return; end if;
  saved := coalesce(current_setting('request.jwt.claim.sub', true), '');
  stamp := to_char(c.starts_at at time zone 'America/Chicago', 'Dy, Mon FMDD FMHH12:MI AM');
  perform set_config('app.promoting', '1', true);
  loop
    select count(*) + count(guest_name) into n from bookings where class_id = p_class;
    exit when n >= c.cap;
    select * into w from waitlist where class_id = p_class order by created_at limit 1;
    exit when not found;
    delete from waitlist where class_id = p_class and user_id = w.user_id;
    perform set_config('request.jwt.claim.sub', w.user_id::text, true);
    begin
      perform book_class(p_class);
      perform notify(w.user_id, 'waitlist', 'A spot opened up. You''re booked into ' || c.name || ', ' || stamp || '. Cancel from Classes if you can''t make it.', json_build_object('class', c.id)::jsonb);
    exception when others then
      if sqlerrm not ilike '%already booked%' then
        perform notify(w.user_id, 'waitlist', 'A spot opened in ' || c.name || ', ' || stamp || ', but we couldn''t book you: ' || sqlerrm || ' You''re off the waitlist.', json_build_object('class', c.id)::jsonb);
      end if;
    end;
  end loop;
  perform set_config('request.jwt.claim.sub', saved, true);
  perform set_config('app.promoting', '', true);
end $$;
revoke all on function public.promote_waitlist(uuid) from public, anon, authenticated;

create or replace function public.waitlist_after_booking_removed() returns trigger
language plpgsql security definer set search_path = public as $$
begin perform promote_waitlist(old.class_id); return null; end $$;
create or replace function public.waitlist_after_guest_removed() returns trigger
language plpgsql security definer set search_path = public as $$
begin perform promote_waitlist(new.class_id); return null; end $$;
create or replace function public.waitlist_after_cap_raised() returns trigger
language plpgsql security definer set search_path = public as $$
begin perform promote_waitlist(new.id); return null; end $$;
create or replace function public.waitlist_after_booked() returns trigger
language plpgsql security definer set search_path = public as $$
begin delete from waitlist where class_id = new.class_id and user_id = new.user_id; return null; end $$;
revoke all on function public.waitlist_after_booking_removed(), public.waitlist_after_guest_removed(), public.waitlist_after_cap_raised(), public.waitlist_after_booked() from public, anon, authenticated;

create trigger waitlist_booking_removed after delete on public.bookings for each row execute function public.waitlist_after_booking_removed();
create trigger waitlist_guest_removed after update of guest_name on public.bookings for each row
  when (old.guest_name is not null and new.guest_name is null) execute function public.waitlist_after_guest_removed();
create trigger waitlist_cap_raised after update of cap on public.classes for each row
  when (new.cap > old.cap) execute function public.waitlist_after_cap_raised();
create trigger waitlist_booked after insert on public.bookings for each row execute function public.waitlist_after_booked();

-- 5. Kwan cancels a class: tell the waitlist and clear it first (so nobody is promoted into a cancelled class).
create or replace function public.cancel_class(p_class uuid) returns int
language plpgsql security definer set search_path = public as $$
declare c classes; b record; n int := 0;
begin
  if not is_coach() then perform fail('Only Coach Kwan can cancel classes.'); end if;
  select * into c from classes where id = p_class for update;
  if not found or c.cancelled_at is not null then perform fail('That class is already cancelled.'); end if;
  for b in select * from waitlist where class_id = p_class loop
    perform notify(b.user_id, 'coachcancel', 'Coach Kwan cancelled ' || c.name || ' on ' || to_char(c.starts_at at time zone 'America/Chicago', 'Dy, Mon FMDD at FMHH12:MI AM') || '. You''re off the waitlist.');
  end loop;
  delete from waitlist where class_id = p_class;
  for b in select * from bookings where class_id = p_class loop
    if b.via = 'credit' and b.plan_row is not null then update plans set credits = credits + 1 where id = b.plan_row; end if;
    perform notify(b.user_id, 'coachcancel', 'Coach Kwan cancelled ' || c.name || ' on ' || to_char(c.starts_at at time zone 'America/Chicago', 'Dy, Mon FMDD at FMHH12:MI AM') || '. Your class was returned.');
    n := n + 1;
  end loop;
  delete from bookings where class_id = p_class;
  update classes set cancelled_at = now() where id = p_class;
  return n;
end $$;
