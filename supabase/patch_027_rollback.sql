-- Restores the 2-hour reminder (patch_003 wording).
create or replace function public.send_class_reminders(p_hours numeric default 2) returns int
language plpgsql security definer set search_path = public as $$
declare r record; n int := 0; got int;
begin
  for r in
    select c.id as cid, c.name, c.starts_at, c.note, b.user_id, l.name as loc
    from classes c join bookings b on b.class_id = c.id left join locations l on l.id = c.location_id
    where c.cancelled_at is null and c.starts_at > now()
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
-- Re-enable the evening-before job (switched off in patch 027):
select cron.schedule('betterme-day-before', '5 * * * *', 'select public.send_day_before_reminders()');
