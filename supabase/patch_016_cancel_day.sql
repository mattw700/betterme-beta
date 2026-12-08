-- BetterMe Fitness patch 016: Kwan can add a reason when cancelling a class, and cancel a whole day at once.
-- Members get ONE alert (and phone push) per cancelled day or class, and package classes go back.
-- cancel_class(uuid) keeps working exactly as before (now also refuses classes that already happened).

-- internal worker, not callable from the app
create or replace function public._cancel_class_core(p_class uuid, p_reason text) returns int
language plpgsql security definer set search_path = public as $$
declare c classes; b record; n int := 0; r text := nullif(left(trim(coalesce(p_reason, '')), 140), '');
begin
  select * into c from classes where id = p_class for update;
  if not found or c.cancelled_at is not null then return 0; end if;
  for b in select * from bookings where class_id = p_class loop
    if b.via = 'credit' and b.plan_row is not null then update plans set credits = credits + 1 where id = b.plan_row; end if;
    perform notify(b.user_id, 'coachcancel', 'Coach Kwan cancelled ' || c.name || ' on ' || to_char(c.starts_at at time zone 'America/Chicago', 'Dy, Mon FMDD at FMHH12:MI AM') || '. Your class was returned.' || coalesce(' ' || r, ''));
    n := n + 1;
  end loop;
  delete from bookings where class_id = p_class;
  update classes set cancelled_at = now() where id = p_class;
  return n;
end $$;
revoke all on function public._cancel_class_core(uuid, text) from public, anon, authenticated;

-- one class, with an optional reason (new)
create or replace function public.cancel_class_note(p_class uuid, p_reason text default null) returns int
language plpgsql security definer set search_path = public as $$
declare c classes;
begin
  if not is_coach() then perform fail('Only Coach Kwan can cancel classes.'); end if;
  select * into c from classes where id = p_class;
  if not found or c.cancelled_at is not null then perform fail('That class is already cancelled.'); end if;
  if c.starts_at < now() then perform fail('This class has already happened.'); end if;
  return _cancel_class_core(p_class, p_reason);
end $$;

-- every class still ahead on one day (Central time). Returns how many classes and how many people were told.
create or replace function public.cancel_day(p_day date, p_reason text default null) returns json
language plpgsql security definer set search_path = public as $$
declare c classes; u record; b record; nc int := 0; r text := nullif(left(trim(coalesce(p_reason, '')), 140), '');
begin
  if not is_coach() then perform fail('Only Coach Kwan can cancel classes.'); end if;
  if p_day is null then perform fail('Pick a day.'); end if;
  create temp table if not exists _cd (user_id uuid, line text) on commit drop;
  delete from _cd;
  for c in select * from classes where cancelled_at is null and starts_at > now() and (starts_at at time zone 'America/Chicago')::date = p_day order by starts_at for update loop
    insert into _cd select user_id, c.name || ' ' || to_char(c.starts_at at time zone 'America/Chicago', 'FMHH12:MI AM') from bookings where class_id = c.id;
    for b in select plan_row from bookings where class_id = c.id and via = 'credit' and plan_row is not null loop update plans set credits = credits + 1 where id = b.plan_row; end loop;
    delete from bookings where class_id = c.id;
    update classes set cancelled_at = now() where id = c.id;
    nc := nc + 1;
  end loop;
  if nc = 0 then perform fail('No classes left to cancel on that day.'); end if;
  for u in select user_id, string_agg(line, ', ') as l, count(*) as k from _cd group by user_id loop
    perform notify(u.user_id, 'coachcancel', 'Coach Kwan cancelled ' || case when u.k > 1 then 'your classes' else 'your class' end || ' on ' || to_char(p_day, 'Dy, Mon FMDD') || ': ' || u.l || '. ' || case when u.k > 1 then 'Your classes were returned.' else 'Your class was returned.' end || coalesce(' ' || r, ''));
  end loop;
  return json_build_object('classes', nc, 'people', (select count(distinct user_id) from _cd));
end $$;

grant execute on function public.cancel_class_note(uuid, text), public.cancel_day(date, text) to authenticated;
