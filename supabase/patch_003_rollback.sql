-- Undo patch 003. Restores book_class and cancel_booking to their previous versions (no member confirmation).
select cron.unschedule('betterme-reminders');
drop function if exists public.send_class_reminders(numeric);
drop function if exists public.set_notice_pref(text, boolean);
drop function if exists public.wants_notice(uuid, text);
drop table if exists public.class_reminders;
drop table if exists public.notice_prefs;

create or replace function public.book_class(p_class uuid) returns json
language plpgsql security definer set search_path = public as $$
declare c classes; d date; pl plans; v text; n int; who text;
begin
  if auth.uid() is null then perform fail('Please sign in.'); end if;
  select * into c from classes where id = p_class for update;
  if not found or c.cancelled_at is not null then perform fail('That class is no longer on the schedule.'); end if;
  if c.starts_at <= now() then perform fail('That class has already started.'); end if;
  d := class_day(c);
  if d - (now() at time zone 'America/Chicago')::date >= (rule('ahead'))::text::int then perform fail('Classes open for booking ' || (rule('ahead') #>> '{}') || ' days ahead.'); end if;
  if not has_signed(auth.uid()) then perform fail('Please sign the waiver and terms first.'); end if;
  if exists (select 1 from bookings where class_id = p_class and user_id = auth.uid()) then perform fail('You''re already booked.'); end if;
  select count(*) + count(guest_name) into n from bookings where class_id = p_class;
  if n >= c.cap then perform fail('That class is full.'); end if;
  select * into pl from plans where user_id = auth.uid() and starts_on <= d and ends_on >= d
    -- an active Founder Membership covers weekdays; gifted or bought classes are a separate row and are used on weekends
    order by case when plan_id = 'founder' and extract(dow from d) between 1 and 5 then 0
                  when plan_id <> 'founder' and (plan_id = 'trial' or coalesce(credits, 0) > 0) then 1 else 2 end, created_at desc limit 1;
  if not found then perform fail('Get a membership or class package to book.'); end if;
  if pl.plan_id = 'founder' then
    if extract(dow from d) in (0, 6) then perform fail('Founder Membership covers Monday to Friday classes. Use a package for weekends.'); end if;
    v := 'member';
  elsif pl.plan_id = 'trial' then v := 'member';
  else
    if coalesce(pl.credits, 0) <= 0 then perform fail('No classes left on your package.'); end if;
    update plans set credits = credits - 1 where id = pl.id; v := 'credit';
  end if;
  insert into bookings (class_id, user_id, plan_row, via) values (p_class, auth.uid(), pl.id, v);
  select name into who from profiles where id = auth.uid();
  perform notify(coach_id(), 'book', who || ' booked ' || c.name || ', ' || to_char(c.starts_at at time zone 'America/Chicago', 'Dy, Mon FMDD FMHH12:MI AM') || '.', json_build_object('class', c.id)::jsonb);
  return json_build_object('ok', true, 'via', v);
end $$;

create or replace function public.cancel_booking(p_class uuid) returns json
language plpgsql security definer set search_path = public as $$
declare c classes; b bookings; who text; cut int;
begin
  select * into c from classes where id = p_class;
  select * into b from bookings where class_id = p_class and user_id = auth.uid();
  if not found then perform fail('You aren''t booked in that class.'); end if;
  cut := coalesce((rule('cutoff'))::text::int, 0);
  if c.starts_at - make_interval(hours => cut) <= now() then
    perform fail('Online cancelling closes ' || cut || ' hours before class. Message Coach Kwan if you can''t make it.');
  end if;
  delete from bookings where id = b.id;
  if b.via = 'credit' and b.plan_row is not null then update plans set credits = credits + 1 where id = b.plan_row; end if;
  select name into who from profiles where id = auth.uid();
  perform notify(coach_id(), 'cancel', who || ' cancelled ' || c.name || ', ' || to_char(c.starts_at at time zone 'America/Chicago', 'Dy, Mon FMDD FMHH12:MI AM') || '. 1 spot is open.', json_build_object('class', c.id)::jsonb);
  return json_build_object('ok', true);
end $$;
