-- Patch 020: waitlist for full classes.
-- A member can join the waitlist of a full class. When a spot opens (someone cancels, a guest is removed,
-- Kwan raises the spots, or a plan is ended), the first person on the list is booked automatically using the
-- normal booking rules (credits, shared credits, waiver, payment due) and told by alert + push.
-- If they can't be booked (no classes left, payment due, ...) they are told why and the next person is tried.
-- No drop statements. Undo with patch_020_rollback.sql.

-- 1. The list. Members see only their own rows; Kwan sees everyone.
create table if not exists public.waitlist (
  class_id uuid not null references public.classes (id) on delete cascade,
  user_id uuid not null references public.profiles (id) on delete cascade,
  created_at timestamptz not null default now(),
  primary key (class_id, user_id)
);
alter table public.waitlist enable row level security;
revoke all on public.waitlist from anon, authenticated;
grant select on public.waitlist to authenticated;
create policy waitlist_read on public.waitlist for select to authenticated
  using (user_id = auth.uid() or public.is_coach());

-- 2. Confirmation alert is skipped while a waitlist promotion books someone (they get the waitlist alert instead).
create or replace function public.wants_notice(p_user uuid, p_key text) returns boolean
language sql stable security definer set search_path = public as $$
  select case when p_key = 'confirm' and coalesce(current_setting('app.promoting', true), '') = '1' then false
    else coalesce((select case p_key when 'remind' then remind when 'confirm' then confirm else true end from notice_prefs where user_id = p_user), true) end
$$;

-- 3. Join / leave.
create or replace function public.join_waitlist(p_class uuid) returns json
language plpgsql security definer set search_path = public as $$
declare c classes; n int; pos int;
begin
  if auth.uid() is null then perform fail('Please sign in.'); end if;
  select * into c from classes where id = p_class for update;
  if not found or c.cancelled_at is not null then perform fail('That class is no longer on the schedule.'); end if;
  if c.starts_at <= now() then perform fail('That class has already started.'); end if;
  if not has_signed(auth.uid()) then perform fail('Please sign the waiver and terms first.'); end if;
  if exists (select 1 from bookings where class_id = p_class and user_id = auth.uid()) then perform fail('You''re already booked.'); end if;
  select count(*) + count(guest_name) into n from bookings where class_id = p_class;
  if n < c.cap then perform fail('A spot is open. Tap Book.'); end if;
  if (select count(*) from waitlist where class_id = p_class) >= 15 then perform fail('The waitlist for that class is full.'); end if;
  insert into waitlist (class_id, user_id) values (p_class, auth.uid()) on conflict do nothing;
  select count(*) into pos from waitlist where class_id = p_class and created_at <= (select created_at from waitlist where class_id = p_class and user_id = auth.uid());
  return json_build_object('ok', true, 'position', pos);
end $$;
create or replace function public.leave_waitlist(p_class uuid) returns void
language plpgsql security definer set search_path = public as $$
begin
  if auth.uid() is null then perform fail('Please sign in.'); end if;
  delete from waitlist where class_id = p_class and user_id = auth.uid();
end $$;
revoke all on function public.join_waitlist(uuid), public.leave_waitlist(uuid) from public, anon;
grant execute on function public.join_waitlist(uuid), public.leave_waitlist(uuid) to authenticated;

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
