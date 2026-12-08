-- patch_016: no-shows. Kwan marks who missed a class; at his limit (Business settings > "Pause a client's booking")
-- new bookings are paused until he clears the no-shows or 30 days pass. No money changes hands and no credits are refunded.
-- The limit itself lives in business_settings.rules ->> 'noshow' (0 or missing = off), so existing rules need no change.
-- Enforcement is a trigger on bookings, so book_class() and its other patches are untouched.

alter table public.bookings add column if not exists no_show_at timestamptz;

create or replace function public.coach_mark_no_show(p_class uuid, p_user uuid, p_flag boolean) returns void
language plpgsql security definer set search_path = public as $$
declare c classes; n int;
begin
  if not is_coach() then perform fail('Only Coach Kwan can mark no-shows.'); end if;
  select * into c from classes where id = p_class;
  if not found then perform fail('That class is gone.'); end if;
  if c.starts_at > now() then perform fail('You can mark no-shows once the class has started.'); end if;
  update bookings set no_show_at = case when p_flag then now() else null end
    where class_id = p_class and user_id = p_user and (no_show_at is null) = p_flag;
  get diagnostics n = row_count;
  if n > 0 and p_flag then
    perform notify(p_user, 'noshow', 'You missed ' || c.name || ' on ' || to_char(c.starts_at at time zone 'America/Chicago', 'Dy, Mon FMDD') || '. The class was used.', json_build_object('class', c.id)::jsonb);
  end if;
end $$;

create or replace function public.coach_clear_no_shows(p_user uuid) returns void
language plpgsql security definer set search_path = public as $$
begin
  if not is_coach() then perform fail('Only Coach Kwan can clear no-shows.'); end if;
  update bookings set no_show_at = null where user_id = p_user and no_show_at is not null;
end $$;

revoke all on function public.coach_mark_no_show(uuid, uuid, boolean), public.coach_clear_no_shows(uuid) from public, anon;
grant execute on function public.coach_mark_no_show(uuid, uuid, boolean), public.coach_clear_no_shows(uuid) to authenticated;

create or replace function public.guard_no_show_limit() returns trigger
language plpgsql security definer set search_path = public as $$
declare lim int := coalesce(nullif(rule('noshow') #>> '{}', '')::int, 0);
begin
  if lim > 0 and (select count(*) from bookings where user_id = new.user_id and no_show_at > now() - interval '30 days') >= lim then
    perform fail('Booking is paused after missed classes. Please message Coach Kwan to book again.');
  end if;
  return new;
end $$;

drop trigger if exists bookings_no_show_guard on public.bookings;
create trigger bookings_no_show_guard before insert on public.bookings for each row execute function public.guard_no_show_limit();
