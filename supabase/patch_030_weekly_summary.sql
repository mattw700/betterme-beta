-- patch_030: weekly summary for Coach Kwan (attendance, new members, week ahead, sales).
-- Run in Supabase > SQL Editor. Rollback: patch_030_rollback.sql. Adds functions only: no tables, no changes to existing data.
--
--  * weekly_summary_core(p_start)  Builds the numbers for the Mon-Sun week that starts on p_start (Chicago time),
--                                  plus the week after it. Locked to the server (service role): nobody on the web can call it.
--  * coach_weekly_summary(p_start) What the app's Today card calls. Coach Kwan only. The webmaster gets an error, so
--                                  sales figures never reach the webmaster. Default week = the last finished Mon-Sun.
--  * The Monday email is sent by the send-weekly-summary edge function, started by the cron line shown separately.
-- "Booked" means signed up for the class. The app does not track who actually showed up.

create or replace function public.weekly_summary_core(p_start date) returns json
language plpgsql stable security definer set search_path = public as $$
declare
  s date := p_start; e date := p_start + 6; ns date := p_start + 7; ne date := p_start + 13; ps date := p_start - 7;
  held int; booked int; tcap int; empty_n int; new_n int; clients int; pbooked int; pcap int;
  best json; newm json; due json; sales json; nxt json; slots json; lapsed json;
begin
  select count(*) into held from classes cl where class_day(cl) between s and e and cl.cancelled_at is null and cl.starts_at <= now();
  select coalesce(sum(n), 0), coalesce(sum(cl.cap), 0), count(*) filter (where n = 0)
    into booked, tcap, empty_n
    from (select c.cap, (select count(*) + count(b.guest_name) from bookings b where b.class_id = c.id) as n
            from classes c where class_day(c) between s and e and c.cancelled_at is null and c.starts_at <= now()) cl;
  select coalesce(sum(n), 0), coalesce(sum(cl.cap), 0) into pbooked, pcap
    from (select c.cap, (select count(*) + count(b.guest_name) from bookings b where b.class_id = c.id) as n
            from classes c where class_day(c) between ps and s - 1 and c.cancelled_at is null) cl;
  select row_to_json(x) into best from (
    select c.name, to_char(c.starts_at at time zone 'America/Chicago', 'Dy FMHH12:MI AM') as at,
           (select count(*) + count(b.guest_name) from bookings b where b.class_id = c.id)::int as booked, c.cap
      from classes c where class_day(c) between s and e and c.cancelled_at is null and c.starts_at <= now()
      order by 3 desc, c.starts_at limit 1) x;
  -- best and weakest class times over the last 4 weeks (same weekday and time, at least 2 classes)
  with sl as (
    select to_char(x.starts_at at time zone 'America/Chicago', 'Dy FMHH12:MI AM') as label, round(avg(x.n), 1) as avg, count(*)::int as classes
      from (select c.starts_at, (select count(*) + count(b.guest_name) from bookings b where b.class_id = c.id) as n
              from classes c where class_day(c) between s - 21 and e and c.cancelled_at is null and c.starts_at <= now()) x
     group by 1 having count(*) >= 2)
  select json_build_object(
    'best', (select coalesce(json_agg(r), '[]'::json) from (select label, avg from sl order by avg desc, label limit 3) r),
    'weakest', (select row_to_json(w) from (select label, avg from sl order by avg, label limit 1) w)) into slots;
  select count(*) into clients from profiles where role = 'client';
  select count(*), coalesce(json_agg(nm order by ts), '[]'::json) into new_n, newm from (
    select case when name = '' then email else name end as nm, created_at as ts from profiles
     where role = 'client' and (created_at at time zone 'America/Chicago')::date between s and e limit 20) q;
  select coalesce(json_agg(json_build_object('name', name, 'since', due_on) order by due_on), '[]'::json) into due
    from (select pr.name, l.ends_on + 1 as due_on from lapsed_manual() l join profiles pr on pr.id = l.user_id) d;
  -- members who booked before but not in the last 3 weeks
  select json_build_object('count', count(*), 'names', coalesce(json_agg(nm order by last_on) filter (where rn <= 8), '[]'::json)) into lapsed
    from (select case when pr.name = '' then pr.email else pr.name end as nm, m.last_on, row_number() over (order by m.last_on) as rn
            from profiles pr
            join (select b.user_id, max(class_day(c)) as last_on from bookings b join classes c on c.id = b.class_id group by b.user_id) m on m.user_id = pr.id
           where pr.role = 'client' and m.last_on < e - 20) q;
  select json_build_object('count', count(*), 'cents', coalesce(sum(amount_cents), 0)) into sales
    from purchases where (created_at at time zone 'America/Chicago')::date between s and e;
  select json_build_object('classes', count(*), 'booked', coalesce(sum(n), 0), 'open', coalesce(sum(greatest(cap - n, 0)), 0),
         'empty', coalesce(json_agg(json_build_object('name', name, 'at', at) order by ts) filter (where n = 0), '[]'::json)) into nxt
    from (select c.name, c.cap, c.starts_at as ts, to_char(c.starts_at at time zone 'America/Chicago', 'Dy FMHH12:MI AM') as at,
                 (select count(*) + count(b.guest_name) from bookings b where b.class_id = c.id)::int as n
            from classes c where class_day(c) between ns and ne and c.cancelled_at is null) z;
  return json_build_object('start', s, 'end', e, 'next_start', ns, 'next_end', ne,
    'held', held, 'booked', booked, 'capacity', tcap, 'prev_booked', pbooked,
    'fill_pct', case when tcap > 0 then round(100.0 * booked / tcap) else 0 end,
    'prev_fill_pct', case when pcap > 0 then round(100.0 * pbooked / pcap) else null end,
    'avg', case when held > 0 then round(booked::numeric / held, 1) else 0 end,
    'empty_classes', empty_n, 'busiest', best, 'slots', slots,
    'new_members', new_n, 'new_names', newm, 'clients', clients, 'payment_due', due,
    'lapsed', lapsed, 'sales', sales, 'next', nxt);
end $$;
revoke all on function public.weekly_summary_core(date) from public, anon, authenticated;
grant execute on function public.weekly_summary_core(date) to service_role;

create or replace function public.coach_weekly_summary(p_start date default null) returns json
language plpgsql stable security definer set search_path = public as $$
declare mon date := coalesce(p_start, ((now() at time zone 'America/Chicago')::date - 7 - (extract(isodow from (now() at time zone 'America/Chicago')::date)::int - 1)));
begin
  if not is_coach() then perform fail('Only Coach Kwan can see this.'); end if;
  if extract(isodow from mon) <> 1 then perform fail('A week starts on Monday.'); end if;
  return weekly_summary_core(mon);
end $$;
revoke all on function public.coach_weekly_summary(date) from public, anon;
grant execute on function public.coach_weekly_summary(date) to authenticated;
