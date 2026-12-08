-- BetterMe Fitness patch 017: Kwan can add an optional reason when cancelling a class (members see it in the alert).
-- Package classes still go back. cancel_class(uuid) keeps working exactly as before.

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

grant execute on function public.cancel_class_note(uuid, text) to authenticated;
