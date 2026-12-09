-- BetterMe Fitness patch 027: class reminder goes out 12 hours before class (was 2 hours).
-- Same job (betterme-reminders, every 15 min), same dedupe table, same "Class reminder" switch.
-- Members who booked inside the 12-hour window are skipped (they just got the booking confirmation).
-- No cron change needed: the default hours value changes from 2 to 12.
create or replace function public.send_class_reminders(p_hours numeric default 12) returns int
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
      perform notify(r.user_id, 'remind',
        case when (r.starts_at at time zone 'America/Chicago')::date = (now() at time zone 'America/Chicago')::date then 'Today: ' else 'Tomorrow: ' end
        || r.name || ' at ' || to_char(r.starts_at at time zone 'America/Chicago', 'FMHH12:MI AM')
        || coalesce(' at ' || r.loc, '') || coalesce(', meet at ' || nullif(r.note, ''), '') || '. See you there!', json_build_object('class', r.cid)::jsonb);
      n := n + 1;
    end if;
  end loop;
  return n;
end $$;

-- Also run in patch 027 (applied Dec 9): select cron.unschedule('betterme-day-before');
