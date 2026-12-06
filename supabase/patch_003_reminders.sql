-- BetterMe Fitness patch 003: booking confirmations and class reminders for members.
-- Needs push_setup.sql already applied (every new alert is also sent to the member's phone by the notices_push trigger).

-- 1. Each member's two switches (both default ON). The app writes them through set_notice_pref only.
create table if not exists public.notice_prefs (
  user_id uuid primary key references public.profiles (id) on delete cascade,
  remind boolean not null default true,
  confirm boolean not null default true
);
alter table public.notice_prefs enable row level security;
drop policy if exists notice_prefs_read on public.notice_prefs;
create policy notice_prefs_read on public.notice_prefs for select to authenticated using (user_id = auth.uid());
revoke all on public.notice_prefs from anon, authenticated;
grant select on public.notice_prefs to authenticated;

create or replace function public.set_notice_pref(p_key text, p_on boolean) returns void
language plpgsql security definer set search_path = public as $$
begin
  if auth.uid() is null then perform fail('Please sign in.'); end if;
  if p_key not in ('remind', 'confirm') then perform fail('Unknown setting.'); end if;
  insert into notice_prefs (user_id) values (auth.uid()) on conflict do nothing;
  if p_key = 'remind' then update notice_prefs set remind = coalesce(p_on, true) where user_id = auth.uid();
  else update notice_prefs set confirm = coalesce(p_on, true) where user_id = auth.uid(); end if;
end $$;

-- true unless the member switched that alert off
create or replace function public.wants_notice(p_user uuid, p_key text) returns boolean
language sql stable security definer set search_path = public as $$
  select coalesce((select case p_key when 'remind' then remind when 'confirm' then confirm else true end from notice_prefs where user_id = p_user), true)
$$;

-- 2. Remembers which reminders went out, so nobody gets the same one twice.
create table if not exists public.class_reminders (
  class_id uuid not null references public.classes (id) on delete cascade,
  user_id uuid not null references public.profiles (id) on delete cascade,
  sent_at timestamptz not null default now(),
  primary key (class_id, user_id)
);
alter table public.class_reminders enable row level security;
revoke all on public.class_reminders from anon, authenticated;

-- 3. The reminder job. p_hours is how far ahead (default 2). Runs every 15 minutes, so a member is reminded
-- between p_hours and p_hours minus 15 minutes before class. Skips cancelled classes, members who switched
-- reminders off, and members who booked inside the window (they just got a confirmation).
create or replace function public.send_class_reminders(p_hours numeric default 2) returns int
language plpgsql security definer set search_path = public as $$
declare r record; n int := 0; got int;
begin
  for r in
    select c.id as cid, c.name, c.starts_at, c.note, b.user_id, l.name as loc
    from classes c
    join bookings b on b.class_id = c.id
    left join locations l on l.id = c.location_id
    where c.cancelled_at is null
      and c.starts_at > now()
      and c.starts_at <= now() + make_interval(secs => (p_hours * 3600)::int)
      and b.created_at <= c.starts_at - make_interval(secs => (p_hours * 3600)::int)
      and wants_notice(b.user_id, 'remind')
      and not exists (select 1 from class_reminders x where x.class_id = c.id and x.user_id = b.user_id)
  loop
    insert into class_reminders (class_id, user_id) values (r.cid, r.user_id) on conflict do nothing;
    get diagnostics got = row_count;
    if got = 1 then
      perform notify(r.user_id, 'remind', r.name || ' starts at ' || to_char(r.starts_at at time zone 'America/Chicago', 'FMHH12:MI AM')
        || coalesce(' at ' || r.loc, '') || coalesce(', meet at ' || nullif(r.note, ''), '') || '. See you there!', json_build_object('class', r.cid)::jsonb);
      n := n + 1;
    end if;
  end loop;
  return n;
end $$;
revoke all on function public.send_class_reminders(numeric), public.wants_notice(uuid, text) from public, anon, authenticated;
grant execute on function public.send_class_reminders(numeric), public.wants_notice(uuid, text) to service_role;
revoke all on function public.set_notice_pref(text, boolean) from public, anon;
grant execute on function public.set_notice_pref(text, boolean) to authenticated;

-- 4. Booking and cancelling now also send the member a confirmation (same code as before plus one line each).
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
  if wants_notice(auth.uid(), 'confirm') then
    perform notify(auth.uid(), 'bookconf', 'You''re booked: ' || c.name || ', ' || to_char(c.starts_at at time zone 'America/Chicago', 'Dy, Mon FMDD FMHH12:MI AM') || '.', json_build_object('class', c.id)::jsonb);
  end if;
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
  if wants_notice(auth.uid(), 'confirm') then
    perform notify(auth.uid(), 'bookconf', 'Cancelled: ' || c.name || ', ' || to_char(c.starts_at at time zone 'America/Chicago', 'Dy, Mon FMDD FMHH12:MI AM') || '.', json_build_object('class', c.id)::jsonb);
  end if;
  return json_build_object('ok', true);
end $$;

-- 5. Schedule it (pg_cron runs in UTC; the job runs every 15 minutes all day, class times are handled in the function).
-- To change how far ahead: select cron.alter_job((select jobid from cron.job where jobname = 'betterme-reminders'), command := 'select public.send_class_reminders(3)');
select cron.schedule('betterme-reminders', '*/15 * * * *', 'select public.send_class_reminders()');
