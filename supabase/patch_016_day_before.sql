-- BetterMe Fitness patch 016: "tomorrow" reminder the evening before class.
-- Adds to patch_003 (2-hour reminder stays). No drops, no changes to existing tables.
-- Both reminders obey the member's existing "Class reminder" switch.

create table if not exists public.class_day_reminders (
  class_id uuid not null references public.classes (id) on delete cascade,
  user_id uuid not null references public.profiles (id) on delete cascade,
  sent_at timestamptz not null default now(),
  primary key (class_id, user_id)
);
alter table public.class_day_reminders enable row level security;
revoke all on public.class_day_reminders from anon, authenticated;

-- Runs every hour. From 6 PM Central onward it reminds each booked member (once) about classes that start
-- tomorrow (Central time). Skips cancelled classes, members with reminders off, and bookings made after
-- 6 PM today (they just got a confirmation). If the job misses an hour, the next run catches up.
create or replace function public.send_day_before_reminders() returns int
language plpgsql security definer set search_path = public as $$
declare r record; n int := 0; got int;
  nowc timestamp := now() at time zone 'America/Chicago';
  cutoff timestamptz;
begin
  if extract(hour from nowc) < 18 then return 0; end if;
  cutoff := (date_trunc('day', nowc) + interval '18 hours') at time zone 'America/Chicago';
  for r in
    select c.id as cid, c.name, c.starts_at, c.note, b.user_id, l.name as loc
    from classes c
    join bookings b on b.class_id = c.id
    left join locations l on l.id = c.location_id
    where c.cancelled_at is null
      and c.starts_at > now()
      and (c.starts_at at time zone 'America/Chicago')::date = nowc::date + 1
      and b.created_at < cutoff
      and wants_notice(b.user_id, 'remind')
      and not exists (select 1 from class_day_reminders x where x.class_id = c.id and x.user_id = b.user_id)
  loop
    insert into class_day_reminders (class_id, user_id) values (r.cid, r.user_id) on conflict do nothing;
    get diagnostics got = row_count;
    if got = 1 then
      perform notify(r.user_id, 'remind', 'Tomorrow: ' || r.name || ' at ' || to_char(r.starts_at at time zone 'America/Chicago', 'FMHH12:MI AM')
        || coalesce(' at ' || r.loc, '') || coalesce(', meet at ' || nullif(r.note, ''), '') || '. See you there!', json_build_object('class', r.cid)::jsonb);
      n := n + 1;
    end if;
  end loop;
  return n;
end $$;
revoke all on function public.send_day_before_reminders() from public, anon, authenticated;
grant execute on function public.send_day_before_reminders() to service_role;

select cron.schedule('betterme-day-before', '5 * * * *', 'select public.send_day_before_reminders()');
