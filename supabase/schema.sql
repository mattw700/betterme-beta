-- BetterMe Fitness: database setup for Supabase
-- Paste this whole file into Supabase > SQL Editor > New query, then Run. Run it once, on an empty project.
--
-- Roles: every new sign-up is a 'client'. Make Kwan the coach and yourself the webmaster afterwards:
--   update public.profiles set role = 'coach' where email = 'KWAN@EMAIL';
--   update public.profiles set role = 'admin' where email = 'YOUR@EMAIL';
--
-- Who sees what (enforced by row level security, not by the app):
--   client : their own profile, plan, bookings, purchases, signatures, alerts; the schedule, videos, challenges
--   coach  : everything
--   admin  : (webmaster) profiles, schedule, bookings, plans (no amounts), videos, links, locations, signatures.
--            NO purchases or money. Can add classes but not cancel them; Kwan is alerted for each class added.
-- Payments are written only by the Stripe webhook (service role), never by the browser.

create extension if not exists pgcrypto;

-- ---------- profiles ----------
create table public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  name text not null default '',
  email text not null default '',
  phone text not null default '' check (char_length(phone) <= 30),   -- optional, shown to Kwan only
  role text not null default 'client' check (role in ('client', 'coach', 'admin')),
  avatar text check (avatar is null or char_length(avatar) <= 120000),   -- optional profile photo (small square JPEG as a data URL); move to Storage later
  imported text,
  created_at timestamptz not null default now()
);

create or replace function public.my_role() returns text
language sql stable security definer set search_path = public as $$
  select coalesce((select role from public.profiles where id = auth.uid()), 'anon')
$$;
create or replace function public.is_coach() returns boolean language sql stable as $$ select public.my_role() = 'coach' $$;
create or replace function public.is_staff() returns boolean language sql stable as $$ select public.my_role() in ('coach', 'admin') $$;

-- new auth user -> profile row (name comes from sign-up metadata). Account holders are adults;
-- a parent or guardian signs up and signs the waiver for a child under 18.
create or replace function public.handle_new_user() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  insert into public.profiles (id, name, email)
  values (new.id, coalesce(new.raw_user_meta_data ->> 'name', ''), coalesce(new.email, ''));
  return new;
end $$;
create trigger on_auth_user_created after insert on auth.users
  for each row execute function public.handle_new_user();

-- ---------- settings ----------
-- Kwan's business rules and prices (coach only).
create table public.business_settings (
  id int primary key default 1 check (id = 1),
  rules jsonb not null default '{"cutoff":0,"credit":"vagaro","trialOnce":true,"founderOff":25,"ahead":14,"cap":10,"biz":"BetterMe Fitness","email":"","phone":""}',
  prices jsonb not null default '{"founder":9900,"trial":1999,"dropin":1000,"pack8":7000,"pack12":9500}',
  legal jsonb not null default '{"waiver":"1.0","terms":"1.0","privacy":"1.0"}',
  updated_at timestamptz not null default now()
);
insert into public.business_settings (id) values (1);
-- Social links (coach or webmaster).
create table public.site_settings (
  id int primary key default 1 check (id = 1),
  links jsonb not null default '{"ig":"https://www.instagram.com/betterme_fp","fb":"https://www.facebook.com/share/1JhGfXsvjD/","yt":"https://youtube.com/@mr_betterme"}',
  updated_at timestamptz not null default now()
);
insert into public.site_settings (id) values (1);

create or replace function public.rule(k text) returns jsonb
language sql stable security definer set search_path = public as $$
  select rules -> k from public.business_settings where id = 1
$$;

-- ---------- places and schedule ----------
create table public.locations (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  address text not null default '',
  lat double precision,
  lng double precision,
  is_main boolean not null default false
);
insert into public.locations (name, address, is_main) values ('BetterMe Fitness', '15691 FM 423, Suite 300, Frisco, TX 75033', true);

-- The regular weekly schedule. 0 = Sunday ... 6 = Saturday, times are Frisco local time.
create table public.class_templates (
  id uuid primary key default gen_random_uuid(),
  dow int not null check (dow between 0 and 6),
  start_time time not null,
  name text not null,
  cap int not null default 10 check (cap between 1 and 60),
  duration_min int not null default 60,
  active boolean not null default true
);

create table public.classes (
  id uuid primary key default gen_random_uuid(),
  starts_at timestamptz not null,
  duration_min int not null default 60,
  name text not null,
  cap int not null check (cap between 1 and 60),
  location_id uuid references public.locations (id),
  template_id uuid references public.class_templates (id),
  slot timestamptz,                  -- the weekly slot a regular class was made for; stays put if the class is moved
  note text check (char_length(note) <= 120),  -- meeting point, e.g. "North pavilion"
  created_by uuid references public.profiles (id),
  cancelled_at timestamptz,
  created_at timestamptz not null default now(),
  unique (template_id, slot)
);
create index classes_starts_idx on public.classes (starts_at);
create or replace function public.class_day(c public.classes) returns date
language sql stable as $$ select (c.starts_at at time zone 'America/Chicago')::date $$;

-- ---------- plans, purchases, bookings ----------
create table public.plans (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  plan_id text not null check (plan_id in ('founder', 'trial', 'dropin', 'pack8', 'pack12')),
  starts_on date not null,
  ends_on date not null,
  credits int check (credits is null or credits >= 0),
  stripe_subscription_id text,
  granted_by text not null default 'purchase',
  created_at timestamptz not null default now()
);
create index plans_user_idx on public.plans (user_id, ends_on);

-- Record of everything Kwan gives at no charge (classes or plans). Kept apart from purchases so sales totals stay clean.
create table public.plan_gifts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  plan_id text not null,
  given_by uuid references public.profiles (id),
  note text check (note is null or char_length(note) <= 300),   -- Kwan's reason, for future reference
  created_at timestamptz not null default now()
);

create table public.purchases (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id),
  plan_id text not null,
  amount_cents int not null,
  method text not null default 'Card',
  stripe_ref text unique,
  created_at timestamptz not null default now()
);

create table public.bookings (
  id uuid primary key default gen_random_uuid(),
  class_id uuid not null references public.classes (id) on delete cascade,
  user_id uuid not null references public.profiles (id) on delete cascade,
  plan_row uuid references public.plans (id),
  via text not null check (via in ('member', 'credit')),
  guest_name text check (guest_name is null or char_length(guest_name) between 1 and 40),   -- Founder guest pass: the guest takes one spot
  created_at timestamptz not null default now(),
  unique (class_id, user_id)
);

-- ---------- waiver and terms signatures (never edited or deleted) ----------
create table public.signatures (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  doc text not null check (doc in ('waiver', 'terms', 'privacy')),
  version text not null,
  signed_name text,
  guardian boolean not null default false,
  user_agent text,
  signed_at timestamptz not null default now()
);
create index signatures_user_idx on public.signatures (user_id, doc);

create or replace function public.has_signed(uid uuid) returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from signatures s, business_settings b where b.id = 1 and s.user_id = uid and s.doc = 'waiver' and s.version = b.legal ->> 'waiver')
     and exists (select 1 from signatures s, business_settings b where b.id = 1 and s.user_id = uid and s.doc = 'terms' and s.version = b.legal ->> 'terms')
$$;

-- ---------- alerts ----------
create table public.notices (
  id uuid primary key default gen_random_uuid(),
  to_user uuid not null references public.profiles (id) on delete cascade,
  kind text not null,
  body text not null,
  meta jsonb not null default '{}',
  read boolean not null default false,
  created_at timestamptz not null default now()
);
create index notices_to_idx on public.notices (to_user, created_at desc);
create or replace function public.coach_id() returns uuid
language sql stable security definer set search_path = public as $$
  select id from public.profiles where role = 'coach' order by created_at limit 1
$$;
create or replace function public.notify(p_to uuid, p_kind text, p_body text, p_meta jsonb default '{}')
returns void language sql security definer set search_path = public as $$
  insert into public.notices (to_user, kind, body, meta) select p_to, p_kind, p_body, p_meta where p_to is not null
$$;
-- Read alerts are kept 30 days, unread ones 90 (same as the beta). Schedule daily with pg_cron, see the bottom.
create or replace function public.prune_notices() returns void language sql security definer set search_path = public as $$
  delete from public.notices where created_at < now() - interval '90 days' or (read and created_at < now() - interval '30 days')
$$;

-- ---------- videos and challenges ----------
create table public.videos (
  id uuid primary key default gen_random_uuid(),
  title text not null,
  category text not null default 'Strength',
  minutes int not null check (minutes between 1 and 180),
  url text not null check (url ~ '^https://(www\.|m\.)?(youtube\.com|youtu\.be)/'),
  sort_order int not null default 0,  -- Kwan's order in Workouts: lowest first
  created_at timestamptz not null default now()
);

create table public.challenges (
  id uuid primary key default gen_random_uuid(),
  title text not null,
  type text not null check (type in ('weight', 'run', 'classes', 'steps', 'custom')),
  description text not null default '',
  starts_on date not null,
  ends_on date not null check (ends_on >= starts_on),
  goal numeric not null check (goal > 0),
  unit text not null default '',
  prize text not null default '',
  private boolean not null default false,
  photo_url text,                    -- public link to the picture in the challenge-photos bucket
  entry_fee_cents int not null default 0 check (entry_fee_cents = 0 or entry_fee_cents between 100 and 50000),  -- 0 = free
  created_at timestamptz not null default now()
);
-- Challenge pictures live in a public Storage bucket: anyone signed in can see them, only Kwan can upload or remove.
do $$ begin
  if to_regclass('storage.buckets') is not null then
    insert into storage.buckets (id, name, public) values ('challenge-photos', 'challenge-photos', true) on conflict (id) do nothing;
    drop policy if exists chphoto_write on storage.objects;
    create policy chphoto_write on storage.objects for all to authenticated
      using (bucket_id = 'challenge-photos' and public.is_coach()) with check (bucket_id = 'challenge-photos' and public.is_coach());
  end if;
end $$;

-- Entry fees paid. Written only by the Stripe webhook (service role); money stays out of the webmaster's reach.
create table public.challenge_payments (
  challenge_id uuid not null references public.challenges (id) on delete cascade,
  user_id uuid not null references public.profiles (id) on delete cascade,
  amount_cents int not null check (amount_cents > 0),
  method text,
  stripe_ref text unique,
  paid_at timestamptz not null default now(),
  primary key (challenge_id, user_id)
);
create table public.challenge_entries (
  challenge_id uuid not null references public.challenges (id) on delete cascade,
  user_id uuid not null references public.profiles (id) on delete cascade,
  joined_at timestamptz not null default now(),
  primary key (challenge_id, user_id)
);
-- Raw logs (including body weight) are visible only to the member who logged them.
create table public.challenge_logs (
  id uuid primary key default gen_random_uuid(),
  challenge_id uuid not null,
  user_id uuid not null,
  value numeric not null check (value > 0),
  logged_at timestamptz not null default now(),
  foreign key (challenge_id, user_id) references public.challenge_entries (challenge_id, user_id) on delete cascade
);

-- Leaderboard: results only. Weight shows as percent lost, never pounds.
create or replace function public.leaderboard(p_challenge uuid)
returns table (user_id uuid, name text, value numeric)
language sql stable security definer set search_path = public as $$
  with ch as (select * from challenges where id = p_challenge),
  ok as (select 1 from ch where not ch.private or public.is_coach()
         or exists (select 1 from challenge_entries e where e.challenge_id = p_challenge and e.user_id = auth.uid()))
  select e.user_id, p.name,
    case ch.type
      when 'weight' then coalesce(round(((select l.value from challenge_logs l where l.challenge_id = ch.id and l.user_id = e.user_id order by logged_at asc limit 1)
                                - (select l.value from challenge_logs l where l.challenge_id = ch.id and l.user_id = e.user_id order by logged_at desc limit 1))
                                / nullif((select l.value from challenge_logs l where l.challenge_id = ch.id and l.user_id = e.user_id order by logged_at asc limit 1), 0) * 100, 1), 0)
      when 'classes' then (select count(*) from bookings b join classes c on c.id = b.class_id
                           where b.user_id = e.user_id and c.cancelled_at is null and c.starts_at < now()
                             and public.class_day(c) between ch.starts_on and ch.ends_on)
      else coalesce((select sum(l.value) from challenge_logs l where l.challenge_id = ch.id and l.user_id = e.user_id), 0)
    end
  from ch join challenge_entries e on e.challenge_id = ch.id join profiles p on p.id = e.user_id
  where exists (select 1 from ok)
  order by 3 desc
$$;

-- ---------- row level security ----------
alter table public.profiles enable row level security;
alter table public.business_settings enable row level security;
alter table public.site_settings enable row level security;
alter table public.locations enable row level security;
alter table public.class_templates enable row level security;
alter table public.classes enable row level security;
alter table public.plans enable row level security;
alter table public.purchases enable row level security;
alter table public.plan_gifts enable row level security;
alter table public.bookings enable row level security;
alter table public.signatures enable row level security;
alter table public.notices enable row level security;
alter table public.videos enable row level security;
alter table public.challenges enable row level security;
alter table public.challenge_entries enable row level security;
alter table public.challenge_payments enable row level security;
alter table public.challenge_logs enable row level security;

-- profiles: you see yourself; staff see everyone. Clients may edit only their own name and phone.
create policy profiles_read on public.profiles for select to authenticated using (id = auth.uid() or public.is_staff());
create policy profiles_self_update on public.profiles for update to authenticated using (id = auth.uid()) with check (id = auth.uid());
revoke update on public.profiles from authenticated;
grant update (name, phone) on public.profiles to authenticated;

create policy bs_read on public.business_settings for select to authenticated using (true);
create policy bs_coach on public.business_settings for update to authenticated using (public.is_coach()) with check (public.is_coach());
create policy ss_read on public.site_settings for select to anon, authenticated using (true);
create policy ss_staff on public.site_settings for update to authenticated using (public.is_staff()) with check (public.is_staff());

create policy loc_read on public.locations for select to authenticated using (true);
create policy loc_staff_ins on public.locations for insert to authenticated with check (public.is_staff());
create policy loc_staff_upd on public.locations for update to authenticated using (public.is_staff()) with check (public.is_staff());

create policy tpl_read on public.class_templates for select to authenticated using (true);
create policy tpl_coach on public.class_templates for all to authenticated using (public.is_coach()) with check (public.is_coach());

-- classes: everyone signed in can see them; adding, editing and cancelling go through add_class(), edit_class() and cancel_class().
create policy classes_read on public.classes for select to authenticated using (true);

create policy plans_read on public.plans for select to authenticated using (user_id = auth.uid() or public.is_staff());
create policy plan_gifts_read on public.plan_gifts for select to authenticated using (public.is_coach());
create policy purchases_read on public.purchases for select to authenticated using (user_id = auth.uid() or public.is_coach());
create policy bookings_read on public.bookings for select to authenticated using (user_id = auth.uid() or public.is_staff());

create policy sig_read on public.signatures for select to authenticated using (user_id = auth.uid() or public.is_staff());
create policy sig_insert on public.signatures for insert to authenticated with check (user_id = auth.uid());

create policy notices_read on public.notices for select to authenticated using (to_user = auth.uid());
create policy notices_mark on public.notices for update to authenticated using (to_user = auth.uid()) with check (to_user = auth.uid());
revoke update on public.notices from authenticated;
grant update (read) on public.notices to authenticated;

create policy videos_read on public.videos for select to authenticated using (true);
create policy videos_staff on public.videos for all to authenticated using (public.is_staff()) with check (public.is_staff());

create policy ch_read on public.challenges for select to authenticated using (true);
create policy ch_coach on public.challenges for all to authenticated using (public.is_coach()) with check (public.is_coach());
create policy che_read on public.challenge_entries for select to authenticated using (true);
-- Joining goes through join_challenge(), which checks the entry fee. There is no direct insert policy.
create policy chp_read on public.challenge_payments for select to authenticated using (user_id = auth.uid() or public.is_coach());
create policy che_leave on public.challenge_entries for delete to authenticated using (user_id = auth.uid());
create policy chl_own on public.challenge_logs for select to authenticated using (user_id = auth.uid());
create policy chl_add on public.challenge_logs for insert to authenticated with check (user_id = auth.uid());

-- ---------- actions (the only way bookings, classes and plans change) ----------
-- Fail with a message the app can show.
create or replace function public.fail(msg text) returns void language plpgsql as $$ begin raise exception using message = msg, errcode = 'P0001'; end $$;

-- Book a class for yourself.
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
  return json_build_object('ok', true, 'via', v);
end $$;

-- Cancel your own booking (no late fee; closes at Kwan's cutoff).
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
  return json_build_object('ok', true);
end $$;

-- Founder guest pass: 1 free guest per calendar month. The pass is worked out from the bookings themselves,
-- so cancelling the class or removing the guest gives it back.
create or replace function public.add_guest(p_class uuid, p_name text) returns json
language plpgsql security definer set search_path = public as $$
declare c classes; b bookings; nm text := regexp_replace(trim(coalesce(p_name, '')), '\s+', ' ', 'g'); mth date; who text; n int;
begin
  if auth.uid() is null then perform fail('Please sign in.'); end if;
  if nm = '' then perform fail('Enter your guest''s name.'); end if;
  if char_length(nm) > 40 then perform fail('That name is too long.'); end if;
  select * into c from classes where id = p_class for update;
  if not found or c.cancelled_at is not null then perform fail('That class is no longer on the schedule.'); end if;
  if c.starts_at <= now() then perform fail('That class has already started.'); end if;
  select * into b from bookings where class_id = p_class and user_id = auth.uid();
  if not found then perform fail('Book the class first.'); end if;
  if not exists (select 1 from plans where user_id = auth.uid() and plan_id = 'founder' and starts_on <= class_day(c) and ends_on >= class_day(c)) then
    perform fail('Guest passes are a Founder Membership perk.');
  end if;
  mth := date_trunc('month', class_day(c))::date;
  if exists (select 1 from bookings k join classes x on x.id = k.class_id
             where k.user_id = auth.uid() and k.guest_name is not null and x.cancelled_at is null and date_trunc('month', class_day(x))::date = mth) then
    perform fail('You''ve already used your guest pass for ' || to_char(mth, 'FMMonth') || '.');
  end if;
  select count(*) + count(guest_name) into n from bookings where class_id = p_class;
  if n >= c.cap then perform fail('That class is full.'); end if;
  update bookings set guest_name = nm where id = b.id;
  select name into who from profiles where id = auth.uid();
  perform notify(coach_id(), 'book', who || ' is bringing a guest, ' || nm || ', to ' || c.name || ', ' || to_char(c.starts_at at time zone 'America/Chicago', 'Dy, Mon FMDD FMHH12:MI AM') || '.', json_build_object('class', c.id)::jsonb);
  return json_build_object('ok', true);
end $$;

create or replace function public.remove_guest(p_class uuid) returns json
language plpgsql security definer set search_path = public as $$
declare c classes; cut int;
begin
  select * into c from classes where id = p_class;
  cut := coalesce((rule('cutoff'))::text::int, 0);
  if not found or c.starts_at - make_interval(hours => cut) <= now() then perform fail('Online changes are closed for that class. Message Coach Kwan.'); end if;
  update bookings set guest_name = null where class_id = p_class and user_id = auth.uid() and guest_name is not null;
  if not found then perform fail('There is no guest on that booking.'); end if;
  return json_build_object('ok', true);
end $$;

-- Add a class (coach or webmaster). Kwan is alerted when the webmaster adds one.
create or replace function public.add_class(p_name text, p_starts timestamptz, p_cap int, p_location uuid default null, p_weeks int default 1, p_note text default null)
returns int language plpgsql security definer set search_path = public as $$
declare i int; loc text;
begin
  if not is_staff() then perform fail('Only Coach Kwan or the webmaster can add classes.'); end if;
  if coalesce(trim(p_name), '') = '' then perform fail('Give the class a name.'); end if;
  if p_starts < now() then perform fail('Pick a time in the future.'); end if;
  if p_weeks not between 1 and 12 then perform fail('Repeat for 1 to 12 weeks.'); end if;
  for i in 0 .. p_weeks - 1 loop
    insert into classes (starts_at, name, cap, location_id, note, created_by)
    values (p_starts + make_interval(weeks => i), trim(p_name), p_cap, coalesce(p_location, (select id from locations where is_main limit 1)), nullif(left(trim(p_note), 120), ''), auth.uid());
  end loop;
  if my_role() = 'admin' then
    select name into loc from locations where id = coalesce(p_location, (select id from locations where is_main limit 1));
    perform notify(coach_id(), 'class', 'Your webmaster added ' || trim(p_name) || ' at ' || coalesce(loc, 'the studio') || ', ' ||
      to_char(p_starts at time zone 'America/Chicago', 'Dy, Mon FMDD at FMHH12:MI AM') || case when p_weeks > 1 then ', weekly for ' || p_weeks || ' weeks.' else '.' end || ' Only you can cancel it.');
  end if;
  return p_weeks;
end $$;

-- Edit a class (coach only; the webmaster can add classes but not change or cancel them). Booked clients
-- are alerted if the day, time or place changes. Spots can't go below the number already booked.
create or replace function public.edit_class(p_class uuid, p_name text, p_starts timestamptz, p_cap int, p_location uuid, p_note text default null)
returns int language plpgsql security definer set search_path = public as $$
declare c classes; b record; n int := 0; booked int; loc text; moved boolean; was text; nowtxt text;
begin
  if not is_coach() then perform fail('Only Coach Kwan can edit classes.'); end if;
  select * into c from classes where id = p_class for update;
  if not found or c.cancelled_at is not null then perform fail('That class was cancelled.'); end if;
  if c.starts_at < now() then perform fail('This class has already happened.'); end if;
  if coalesce(trim(p_name), '') = '' then perform fail('Give the class a name.'); end if;
  if p_starts < now() then perform fail('Pick a time in the future.'); end if;
  select count(*) + count(guest_name) into booked from bookings where class_id = p_class;
  if p_cap < greatest(booked, 1) or p_cap > 60 then perform fail(booked || ' clients are booked. Spots can''t go below that.'); end if;
  p_location := coalesce(p_location, c.location_id, (select id from locations where is_main limit 1));
  moved := c.starts_at <> p_starts or c.location_id is distinct from p_location;
  was := to_char(c.starts_at at time zone 'America/Chicago', 'Dy, Mon FMDD at FMHH12:MI AM');
  update classes set name = trim(p_name), starts_at = p_starts, cap = p_cap, location_id = p_location, note = nullif(left(trim(p_note), 120), '') where id = p_class;
  select name into loc from locations where id = p_location;
  nowtxt := to_char(p_starts at time zone 'America/Chicago', 'Dy, Mon FMDD at FMHH12:MI AM');
  if moved then
    for b in select user_id from bookings where class_id = p_class loop
      perform notify(b.user_id, 'classmove', trim(p_name) || ' (was ' || was || ') is now ' || nowtxt || ' at ' || coalesce(loc, 'the studio') || '. You''re still booked.');
      n := n + 1;
    end loop;
  end if;
  return n;
end $$;

-- Cancel a class (coach only). Booked clients are told and package classes go back.
create or replace function public.cancel_class(p_class uuid) returns int
language plpgsql security definer set search_path = public as $$
declare c classes; b record; n int := 0;
begin
  if not is_coach() then perform fail('Only Coach Kwan can cancel classes.'); end if;
  select * into c from classes where id = p_class for update;
  if not found or c.cancelled_at is not null then perform fail('That class is already cancelled.'); end if;
  for b in select * from bookings where class_id = p_class loop
    if b.via = 'credit' and b.plan_row is not null then update plans set credits = credits + 1 where id = b.plan_row; end if;
    perform notify(b.user_id, 'coachcancel', 'Coach Kwan cancelled ' || c.name || ' on ' || to_char(c.starts_at at time zone 'America/Chicago', 'Dy, Mon FMDD at FMHH12:MI AM') || '. Your class was returned.');
    n := n + 1;
  end loop;
  delete from bookings where class_id = p_class;
  update classes set cancelled_at = now() where id = p_class;
  return n;
end $$;

-- Join a challenge. Free ones enroll right away. If there is an entry fee, the member must have paid
-- (the Stripe webhook records the payment) before this will enroll them; leaving and rejoining is free.
create or replace function public.join_challenge(p_challenge uuid) returns json
language plpgsql security definer set search_path = public as $$
declare c challenges;
begin
  if my_role() <> 'client' then perform fail('Only clients join challenges.'); end if;
  select * into c from challenges where id = p_challenge;
  if not found then perform fail('That challenge no longer exists.'); end if;
  if c.ends_on < (now() at time zone 'America/Chicago')::date then perform fail('That challenge has ended.'); end if;
  if c.entry_fee_cents > 0 and not exists (select 1 from challenge_payments where challenge_id = p_challenge and user_id = auth.uid()) then
    perform fail('This challenge has an entry fee. Pay it first and you will be enrolled.');
  end if;
  insert into challenge_entries (challenge_id, user_id) values (p_challenge, auth.uid()) on conflict do nothing;
  perform notify(coach_id(), 'chal', (select name from profiles where id = auth.uid()) || ' joined ' || c.title || '.');
  return json_build_object('ok', true);
end $$;

-- What a member owes for a challenge entry: active Founder Members get the founderOff percent discount.
create or replace function public.challenge_price(p_challenge uuid, p_user uuid) returns int
language sql stable security definer set search_path = public as $$
  select case when exists (select 1 from plans where user_id = p_user and plan_id = 'founder' and ends_on >= (now() at time zone 'America/Chicago')::date)
    then round(c.entry_fee_cents * (100 - least(100, greatest(0, coalesce((rule('founderOff'))::text::numeric, 0)))) / 100.0)::int
    else c.entry_fee_cents end
  from challenges c where c.id = p_challenge $$;
revoke execute on function public.challenge_price(uuid, uuid) from public, anon, authenticated;

-- Called by the Stripe webhook after an entry fee is paid: records the payment and enrolls the member.
-- Idempotent by stripe_ref, so a repeated webhook does nothing.
create or replace function public.enroll_paid(p_challenge uuid, p_user uuid, p_cents int, p_method text, p_ref text) returns json
language plpgsql security definer set search_path = public as $$
declare c challenges; nm text;
begin
  select * into c from challenges where id = p_challenge;
  if not found then perform fail('That challenge no longer exists.'); end if;
  if exists (select 1 from challenge_payments where stripe_ref = p_ref) then return json_build_object('ok', true, 'repeat', true); end if;
  if p_cents < challenge_price(p_challenge, p_user) then perform fail('That payment is less than the entry fee.'); end if;
  insert into challenge_payments (challenge_id, user_id, amount_cents, method, stripe_ref) values (p_challenge, p_user, p_cents, p_method, p_ref)
    on conflict (challenge_id, user_id) do nothing;
  insert into challenge_entries (challenge_id, user_id) values (p_challenge, p_user) on conflict do nothing;
  select name into nm from profiles where id = p_user;
  perform notify(coach_id(), 'chal', coalesce(nm, 'A member') || ' paid $' || to_char(p_cents / 100.0, 'FM999990.00') || ' (' || coalesce(p_method, 'Card') || ') and joined ' || c.title || '.');
  return json_build_object('ok', true);
end $$;

-- Fill in the regular weekly classes for the booking window (skips ones already made or cancelled).
create or replace function public.ensure_schedule() returns int
language plpgsql security definer set search_path = public as $$
declare d date; t class_templates; n int := 0; today date := (now() at time zone 'America/Chicago')::date; days int := greatest(14, coalesce((rule('ahead'))::text::int, 14));
begin
  for i in 0 .. days - 1 loop
    d := today + i;
    for t in select * from class_templates where active and dow = extract(dow from d) loop
      insert into classes (starts_at, slot, duration_min, name, cap, location_id, template_id)
      values ((d + t.start_time) at time zone 'America/Chicago', (d + t.start_time) at time zone 'America/Chicago', t.duration_min, t.name, t.cap, (select id from locations where is_main limit 1), t.id)
      on conflict (template_id, slot) do nothing;
      if found then n := n + 1; end if;
    end loop;
  end loop;
  return n;
end $$;

-- Give a plan. Called by the Stripe webhook (with the payment) or by Kwan (free, no payment).
-- p_ref makes it safe to run twice for the same payment: the second call does nothing.
create or replace function public.grant_plan(p_user uuid, p_plan text, p_method text, p_amount_cents int, p_ref text default null, p_ends_on date default null, p_sub text default null, p_note text default null)
returns json language plpgsql security definer set search_path = public as $$
declare today date := (now() at time zone 'America/Chicago')::date; e date; cr int; carry plans; ce jsonb; pname text; who text; row_plan text := p_plan;
begin
  if p_plan not in ('founder', 'trial', 'dropin', 'pack8', 'pack12') then perform fail('Unknown plan.'); end if;
  if p_ref is not null then
    insert into purchases (user_id, plan_id, amount_cents, method, stripe_ref) values (p_user, p_plan, p_amount_cents, p_method, p_ref)
    on conflict (stripe_ref) do nothing;
    if not found then return json_build_object('ok', true, 'duplicate', true); end if;
  end if;
  if p_plan = 'founder' then e := coalesce(p_ends_on, today + 30);
  elsif p_plan = 'trial' then e := today + 4;
  else
    cr := case p_plan when 'dropin' then 1 when 'pack8' then 8 else 12 end;
    ce := rule('credit');
    e := case when ce #>> '{}' = 'never' then date '9999-12-31'
              when ce #>> '{}' = 'vagaro' then case p_plan when 'pack8' then (date_trunc('month', today) + interval '1 month - 1 day')::date
                                                               else (today + interval '1 month - 1 day')::date end
              else today + (ce #>> '{}')::int - 1 end;
    select * into carry from plans where user_id = p_user and credits > 0 and ends_on >= today order by created_at desc limit 1;
    if found then
      cr := cr + carry.credits; e := greatest(e, carry.ends_on); update plans set credits = 0 where id = carry.id;
      if p_plan = 'dropin' then row_plan := carry.plan_id; end if;   -- a single class tops up the plan they have, so its name doesn't change
    end if;
  end if;
  if p_ref is null then insert into plan_gifts (user_id, plan_id, given_by, note) values (p_user, p_plan, coach_id(), nullif(left(trim(coalesce(p_note, '')), 300), '')); end if;
  insert into plans (user_id, plan_id, starts_on, ends_on, credits, stripe_subscription_id, granted_by)
  values (p_user, row_plan, today, e, cr, p_sub, case when p_ref is null then 'coach' else 'purchase' end);
  pname := case p_plan when 'founder' then 'Founder Membership' when 'trial' then '5 Day Intro Trial' when 'dropin' then 'Drop-in Class' when 'pack8' then '8 Class Package' else '12 Class Package' end;
  select name into who from profiles where id = p_user;
  perform notify(coach_id(), 'sale', who || ' bought ' || pname || case when p_ref is null then ', added by coach.' else ' (' || to_char(p_amount_cents / 100.0, 'FM$999,990.00') || ', ' || p_method || ').' end);
  return json_build_object('ok', true, 'ends_on', e, 'credits', cr);
end $$;
revoke execute on function public.grant_plan(uuid, text, text, int, text, date, text, text) from public, anon, authenticated;
revoke execute on function public.enroll_paid(uuid, uuid, int, text, text) from public, anon, authenticated;

-- Monthly renewal paid (from the Stripe webhook): extend the membership to the new period end.
create or replace function public.renew_membership(p_sub text, p_ends_on date, p_ref text, p_amount_cents int)
returns json language plpgsql security definer set search_path = public as $$
declare pl plans;
begin
  select * into pl from plans where stripe_subscription_id = p_sub order by created_at desc limit 1;
  if not found then return json_build_object('ok', false, 'reason', 'no plan for subscription'); end if;
  insert into purchases (user_id, plan_id, amount_cents, method, stripe_ref) values (pl.user_id, 'founder', p_amount_cents, 'Renewal', p_ref)
  on conflict (stripe_ref) do nothing;
  if not found then return json_build_object('ok', true, 'duplicate', true); end if;
  update plans set ends_on = greatest(ends_on, p_ends_on) where id = pl.id;
  return json_build_object('ok', true);
end $$;
revoke execute on function public.renew_membership(text, date, text, int) from public, anon, authenticated;

-- Kwan's free plan changes (no payment): give a plan, add one class, or end a plan today.
create or replace function public.coach_give_plan(p_user uuid, p_plan text, p_note text default null) returns json
language plpgsql security definer set search_path = public as $$
begin
  if not is_coach() then perform fail('Only Coach Kwan can do that.'); end if;
  return grant_plan(p_user, p_plan, 'Coach', 0, null, null, null, p_note);
end $$;
create or replace function public.coach_add_credit(p_user uuid) returns void
language plpgsql security definer set search_path = public as $$
begin
  if not is_coach() then perform fail('Only Coach Kwan can do that.'); end if;
  update plans set credits = credits + 1 where id = (select id from plans where user_id = p_user and credits is not null and ends_on >= current_date order by created_at desc limit 1);
end $$;
create or replace function public.coach_end_plan(p_user uuid) returns void
language plpgsql security definer set search_path = public as $$
begin
  if not is_coach() then perform fail('Only Coach Kwan can do that.'); end if;
  update plans set ends_on = (now() at time zone 'America/Chicago')::date - 1 where user_id = p_user and ends_on >= (now() at time zone 'America/Chicago')::date;
end $$;

-- Staff can correct a client's name (email changes go through Supabase Auth so the login changes too).
create or replace function public.staff_rename(p_user uuid, p_name text) returns void
language plpgsql security definer set search_path = public as $$
begin
  if not is_staff() then perform fail('Not allowed.'); end if;
  if coalesce(trim(p_name), '') = '' then perform fail('Enter a name.'); end if;
  update profiles set name = trim(p_name) where id = p_user and role = 'client';
end $$;

-- Kwan's message to clients.
create or replace function public.coach_message(p_users uuid[], p_title text, p_body text) returns int
language plpgsql security definer set search_path = public as $$
declare u uuid; n int := 0;
begin
  if not is_coach() then perform fail('Only Coach Kwan can send messages.'); end if;
  foreach u in array p_users loop perform notify(u, 'msg', p_title || ': ' || p_body); n := n + 1; end loop;
  return n;
end $$;

-- Lock down: the browser may only call the actions meant for it.
revoke execute on all functions in schema public from public, anon, authenticated;
grant execute on function public.join_challenge(uuid), public.book_class(uuid), public.cancel_booking(uuid), public.add_guest(uuid, text), public.remove_guest(uuid), public.add_class(text, timestamptz, int, uuid, int, text),
  public.edit_class(uuid, text, timestamptz, int, uuid, text), public.cancel_class(uuid), public.ensure_schedule(), public.coach_give_plan(uuid, text, text), public.coach_add_credit(uuid),
  public.coach_end_plan(uuid), public.staff_rename(uuid, text), public.coach_message(uuid[], text, text), public.leaderboard(uuid),
  public.has_signed(uuid), public.my_role(), public.is_coach(), public.is_staff(), public.rule(text), public.class_day(public.classes)
  to authenticated;
grant execute on function public.enroll_paid(uuid, uuid, int, text, text) to service_role;
grant execute on function public.grant_plan(uuid, text, text, int, text, date, text, text), public.renew_membership(text, date, text, int), public.prune_notices(), public.ensure_schedule() to service_role;

-- Optional, after setup: Database > Extensions > enable pg_cron, then run:
--   select cron.schedule('betterme-schedule', '5 6 * * *', 'select public.ensure_schedule()');
--   select cron.schedule('betterme-prune',    '15 6 * * *', 'select public.prune_notices()');
