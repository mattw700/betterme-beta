-- patch_019: ClassPass riders (people who book on ClassPass, not in our app) appear on the class roster automatically.
-- ClassPass emails the studio on every booking and cancellation. Those emails are forwarded to an inbound address and read by the
-- edge function classpass-inbound, which calls classpass_apply below. Nothing is typed in by hand.
-- Does NOT touch bookings, book_class or any existing table. One function is replaced: class_counts (adds riders to the total).
-- Needs Matt's "approved" before it is run. No drop lines (the connector blocks them); rollback is patch_019_rollback.sql.

create table if not exists public.classpass_riders (
  id uuid primary key default gen_random_uuid(),
  reservation_id text not null unique,          -- ClassPass's own booking id: the same email can never add a rider twice
  class_id uuid not null references public.classes (id) on delete cascade,
  name text not null,
  email text,
  user_id uuid references public.profiles (id) on delete set null,   -- set when the rider's email (or a unique name) matches a member
  created_at timestamptz not null default now(),
  cancelled_at timestamptz
);
create index if not exists classpass_riders_class_idx on public.classpass_riders (class_id) where cancelled_at is null;

-- every ClassPass email the function receives, with what happened to it (the "needs a look" list is status = 'review')
create table if not exists public.classpass_inbox (
  id uuid primary key default gen_random_uuid(),
  message_id text not null unique,               -- one per delivered email: a re-sent webhook is a no-op
  kind text not null check (kind in ('booking', 'cancel', 'roster', 'other')),
  status text not null check (status in ('applied', 'review', 'ignored', 'dismissed')),
  reason text,
  reservation_id text,
  class_name text,
  location text,
  local_start timestamp,                         -- class start as ClassPass wrote it (Central time, no zone)
  rider_name text,
  rider_email text,
  class_id uuid references public.classes (id) on delete set null,
  auth_results text,
  created_at timestamptz not null default now()
);
create index if not exists classpass_inbox_review_idx on public.classpass_inbox (created_at desc) where status = 'review';

alter table public.classpass_riders enable row level security;
alter table public.classpass_inbox enable row level security;
revoke all on public.classpass_riders, public.classpass_inbox from public, anon, authenticated;

-- match a rider to a member: by email first, else by an exact name that only one member has
create or replace function public.classpass_member(p_email text, p_name text) returns uuid
language sql stable security definer set search_path = public as $$
  select coalesce(
    (select id from profiles where nullif(trim(p_email), '') is not null and lower(email) = lower(trim(p_email)) limit 1),
    (select min(id::text)::uuid from profiles where nullif(trim(p_name), '') is not null and lower(name) = lower(trim(p_name)) having count(*) = 1)
  )
$$;
revoke all on function public.classpass_member(text, text) from public, anon, authenticated;

-- the function calls this (service role only). Returns what it did: applied | review | ignored | duplicate.
create or replace function public.classpass_apply(
  p_message text, p_kind text, p_reservation text, p_class_name text, p_location text,
  p_local_start timestamp, p_name text, p_email text, p_auth text default null
) returns text
language plpgsql security definer set search_path = public as $$
declare n int; cid uuid; ci int; r classpass_riders; st text; why text; uid uuid; coach uuid;
begin
  if p_message is null or p_kind not in ('booking', 'cancel', 'roster', 'other') then raise exception 'bad input'; end if;
  if exists (select 1 from classpass_inbox where message_id = p_message) then return 'duplicate'; end if;

  if p_kind in ('roster', 'other') then
    insert into classpass_inbox (message_id, kind, status, reason, auth_results) values (p_message, p_kind, 'ignored', 'not a booking or cancellation', p_auth);
    return 'ignored';
  end if;

  if p_kind = 'cancel' then
    update classpass_riders set cancelled_at = now() where reservation_id = p_reservation and cancelled_at is null returning class_id into cid;
    get diagnostics n = row_count;
    insert into classpass_inbox (message_id, kind, status, reason, reservation_id, class_name, location, local_start, rider_name, rider_email, class_id, auth_results)
      values (p_message, 'cancel', case when n > 0 then 'applied' else 'ignored' end, case when n > 0 then null else 'no active rider with that reservation' end,
              p_reservation, p_class_name, p_location, p_local_start, p_name, p_email, cid, p_auth);
    return case when n > 0 then 'applied' else 'ignored' end;
  end if;

  -- booking
  if nullif(trim(p_reservation), '') is null or p_local_start is null or nullif(trim(p_name), '') is null then
    st := 'review'; why := 'could not read the reservation id, time or name';
  else
    select count(*) into ci from classes where cancelled_at is null and date_trunc('minute', starts_at) = date_trunc('minute', p_local_start at time zone 'America/Chicago');
    if ci = 0 then st := 'review'; why := 'no class on the schedule at that time';
    elsif ci = 1 then select id into cid from classes where cancelled_at is null and date_trunc('minute', starts_at) = date_trunc('minute', p_local_start at time zone 'America/Chicago');
    else
      select count(*) into n from classes where cancelled_at is null and date_trunc('minute', starts_at) = date_trunc('minute', p_local_start at time zone 'America/Chicago') and lower(name) = lower(trim(coalesce(p_class_name, '')));
      if n = 1 then select id into cid from classes where cancelled_at is null and date_trunc('minute', starts_at) = date_trunc('minute', p_local_start at time zone 'America/Chicago') and lower(name) = lower(trim(p_class_name));
      else st := 'review'; why := 'two classes at that time and the name did not pick one'; end if;
    end if;
  end if;

  if st is null then
    select * into r from classpass_riders where reservation_id = p_reservation;
    if found then
      if r.cancelled_at is not null then update classpass_riders set cancelled_at = null, class_id = cid where id = r.id; st := 'applied';
      else st := 'ignored'; why := 'that reservation is already on the roster'; end if;
    else
      uid := classpass_member(p_email, p_name);
      insert into classpass_riders (reservation_id, class_id, name, email, user_id) values (p_reservation, cid, trim(p_name), nullif(lower(trim(p_email)), ''), uid);
      st := 'applied';
    end if;
  end if;

  insert into classpass_inbox (message_id, kind, status, reason, reservation_id, class_name, location, local_start, rider_name, rider_email, class_id, auth_results)
    values (p_message, 'booking', st, why, p_reservation, p_class_name, p_location, p_local_start, p_name, p_email, cid, p_auth);

  if st = 'review' then   -- tell Kwan so a rider is never lost silently
    coach := coach_id();
    perform notify(coach, 'classpass', 'A ClassPass booking needs a look: ' || coalesce(nullif(trim(p_name), ''), 'unknown rider') || ', ' || coalesce(nullif(trim(p_class_name), ''), 'a class') || '. Open Today to place it.', '{}'::jsonb);
  end if;
  return st;
end $$;
revoke all on function public.classpass_apply(text, text, text, text, text, timestamp, text, text, text) from public, anon, authenticated;
grant execute on function public.classpass_apply(text, text, text, text, text, timestamp, text, text, text) to service_role;

-- coach reads: riders on upcoming classes, and the review list
create or replace function public.classpass_riders_list() returns table (id uuid, class_id uuid, name text, email text, user_id uuid, also_booked boolean)
language sql stable security definer set search_path = public as $$
  select r.id, r.class_id, r.name, r.email, r.user_id,
         (r.user_id is not null and exists (select 1 from bookings b where b.class_id = r.class_id and b.user_id = r.user_id)) as also_booked
  from classpass_riders r join classes c on c.id = r.class_id
  where is_coach() and r.cancelled_at is null and c.cancelled_at is null and c.starts_at >= now() - interval '1 day'
  order by r.created_at
$$;
create or replace function public.classpass_review_list() returns table (id uuid, reason text, class_name text, local_start timestamp, rider_name text, rider_email text, created_at timestamptz)
language sql stable security definer set search_path = public as $$
  select i.id, i.reason, i.class_name, i.local_start, i.rider_name, i.rider_email, i.created_at
  from classpass_inbox i
  where is_coach() and i.kind = 'booking' and i.status = 'review' and i.created_at > now() - interval '30 days'
  order by i.created_at desc
$$;
revoke all on function public.classpass_riders_list(), public.classpass_review_list() from public, anon;
grant execute on function public.classpass_riders_list(), public.classpass_review_list() to authenticated;

-- coach: put a "needs a look" booking on a class (the one exception that is not automatic), or dismiss it
create or replace function public.classpass_assign(p_inbox uuid, p_class uuid) returns void
language plpgsql security definer set search_path = public as $$
declare i classpass_inbox;
begin
  if not is_coach() then perform fail('Only Coach Kwan can place ClassPass bookings.'); end if;
  select * into i from classpass_inbox where id = p_inbox and kind = 'booking' and status = 'review' for update;
  if not found then perform fail('That booking was already handled.'); end if;
  if nullif(trim(i.reservation_id), '') is null or nullif(trim(i.rider_name), '') is null then perform fail('That email has no reservation id or name to place. Dismiss it.'); end if;
  if not exists (select 1 from classes where id = p_class and cancelled_at is null) then perform fail('That class is not on the schedule.'); end if;
  insert into classpass_riders (reservation_id, class_id, name, email, user_id)
    values (i.reservation_id, p_class, trim(i.rider_name), nullif(lower(trim(i.rider_email)), ''), classpass_member(i.rider_email, i.rider_name))
    on conflict (reservation_id) do update set class_id = excluded.class_id, cancelled_at = null;
  update classpass_inbox set status = 'applied', class_id = p_class, reason = 'placed by the coach' where id = p_inbox;
end $$;
create or replace function public.classpass_dismiss(p_inbox uuid) returns void
language plpgsql security definer set search_path = public as $$
begin
  if not is_coach() then perform fail('Only Coach Kwan can dismiss these.'); end if;
  update classpass_inbox set status = 'dismissed' where id = p_inbox and status = 'review';
end $$;
revoke all on function public.classpass_assign(uuid, uuid), public.classpass_dismiss(uuid) from public, anon;
grant execute on function public.classpass_assign(uuid, uuid), public.classpass_dismiss(uuid) to authenticated;

-- class totals now include ClassPass riders. A rider who is also booked in the app counts once.
create or replace function public.class_counts()
returns table (class_id uuid, booked int)
language sql stable security definer set search_path = public as $$
  select c.id,
    ((select count(b.id) + count(b.guest_name) from bookings b where b.class_id = c.id)
     + (select count(*) from classpass_riders r where r.class_id = c.id and r.cancelled_at is null
          and not exists (select 1 from bookings b2 where b2.class_id = c.id and b2.user_id = r.user_id)))::int
  from classes c
  where c.cancelled_at is null and c.starts_at >= now() - interval '1 day'
$$;
revoke all on function public.class_counts() from public, anon;
grant execute on function public.class_counts() to authenticated;
