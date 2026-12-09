-- patch_026: member check-in, "Check in for class" push 5 min before class, and a recap alert to Kwan after class.
-- Additive only. No drops, no changes to existing rows. Rollback: patch_026_rollback.sql
-- Check-in opens 15 minutes before class and closes 90 minutes after it starts. No location is used. Push goes out 5 minutes before class.

alter table public.bookings add column if not exists checked_in_at timestamptz;

create or replace function public.member_check_in(p_class uuid) returns timestamptz
language plpgsql security definer set search_path = public as $$
declare c classes; t timestamptz;
begin
  if auth.uid() is null then perform fail('Please sign in.'); end if;
  select * into c from classes where id = p_class;
  if not found or c.cancelled_at is not null then perform fail('That class is not available.'); end if;
  if now() < c.starts_at - interval '15 minutes' then perform fail('Check-in opens 15 minutes before class.'); end if;
  if now() > c.starts_at + interval '90 minutes' then perform fail('Check-in for this class has closed.'); end if;
  update bookings set checked_in_at = coalesce(checked_in_at, now())
    where class_id = p_class and user_id = auth.uid() returning checked_in_at into t;
  if t is null then perform fail('You are not booked in this class.'); end if;
  return t;
end $$;
revoke all on function public.member_check_in(uuid) from public, anon;
grant execute on function public.member_check_in(uuid) to authenticated;

-- Remembers who already got the check-in push, so nobody gets it twice.
create table if not exists public.class_checkin_prompts (
  class_id uuid not null references public.classes (id) on delete cascade,
  user_id uuid not null references public.profiles (id) on delete cascade,
  sent_at timestamptz not null default now(),
  primary key (class_id, user_id)
);
alter table public.class_checkin_prompts enable row level security;
revoke all on public.class_checkin_prompts from anon, authenticated;

-- Runs every minute. Pushes "Check in for class" about 5 minutes before class (to booked members of a class
-- that starts within the next 5 minutes), once each; a missed minute is caught up on the next run until class starts. Skips cancelled classes, members already checked in,
-- and members who switched "Class reminder" off.
create or replace function public.send_checkin_prompts() returns int
language plpgsql security definer set search_path = public as $$
declare r record; n int := 0; got int;
begin
  for r in
    select c.id as cid, c.name, c.starts_at, b.user_id
    from classes c join bookings b on b.class_id = c.id
    where c.cancelled_at is null
      and c.starts_at <= now() + interval '5 minutes'
      and c.starts_at > now()
      and c.starts_at > timestamptz '2026-12-10 12:00:00+00'   -- only classes after the app update goes live
      and b.checked_in_at is null
      and wants_notice(b.user_id, 'remind')
      and not exists (select 1 from class_checkin_prompts x where x.class_id = c.id and x.user_id = b.user_id)
  loop
    insert into class_checkin_prompts (class_id, user_id) values (r.cid, r.user_id) on conflict do nothing;
    get diagnostics got = row_count;
    if got = 1 then
      perform notify(r.user_id, 'checkin', r.name || ' starts at ' || to_char(r.starts_at at time zone 'America/Chicago', 'FMHH12:MI AM') || '. Tap to check in.', json_build_object('class', r.cid)::jsonb);
      n := n + 1;
    end if;
  end loop;
  return n;
end $$;
revoke all on function public.send_checkin_prompts() from public, anon, authenticated;
grant execute on function public.send_checkin_prompts() to service_role;

select cron.schedule('betterme-checkin-prompts', '* * * * *', 'select public.send_checkin_prompts()');

-- Coach recap: about an hour after class starts, Kwan gets one alert + push saying who checked in.
-- "Boot Camp: all 14 checked in." or "Boot Camp: 11 of 14 checked in. Missing: Sam R., Dana K." (long lists are cut with "+N more").
-- Sent once per class, only for classes with at least one booking. Guests (+1) are not counted.
create table if not exists public.class_recaps (
  class_id uuid primary key references public.classes (id) on delete cascade,
  sent_at timestamptz not null default now()
);
alter table public.class_recaps enable row level security;
revoke all on public.class_recaps from anon, authenticated;

create or replace function public.send_checkin_recaps() returns int
language plpgsql security definer set search_path = public as $$
declare c record; n int := 0; got int; tot int; ins int; miss text[]; msg text; coach uuid := coach_id();
begin
  if coach is null then return 0; end if;
  for c in
    select id, name from classes
    where cancelled_at is null and starts_at <= now() - interval '60 minutes' and starts_at > now() - interval '6 hours'
      and starts_at > timestamptz '2026-12-10 12:00:00+00'   -- only classes after the app update goes live
      and not exists (select 1 from class_recaps x where x.class_id = classes.id)
  loop
    select count(*), count(b.checked_in_at), coalesce(array_agg(split_part(p.name, ' ', 1) || coalesce(' ' || left(nullif(split_part(p.name, ' ', 2), ''), 1) || '.', '') order by p.name) filter (where b.checked_in_at is null), '{}')
      into tot, ins, miss
      from bookings b join profiles p on p.id = b.user_id where b.class_id = c.id;
    if tot = 0 then continue; end if;
    insert into class_recaps (class_id) values (c.id) on conflict do nothing;
    get diagnostics got = row_count;
    if got = 1 then
      if ins = tot then msg := c.name || ': all ' || tot || ' checked in.';
      else msg := c.name || ': ' || ins || ' of ' || tot || ' checked in. Missing: ' || array_to_string(miss[1:4], ', ') || case when array_length(miss, 1) > 4 then ' +' || (array_length(miss, 1) - 4) || ' more' else '' end || '.';
      end if;
      perform notify(coach, 'checkinrecap', msg, json_build_object('class', c.id)::jsonb);
      n := n + 1;
    end if;
  end loop;
  return n;
end $$;
revoke all on function public.send_checkin_recaps() from public, anon, authenticated;
grant execute on function public.send_checkin_recaps() to service_role;

select cron.schedule('betterme-checkin-recaps', '*/5 * * * *', 'select public.send_checkin_recaps()');
