-- BetterMe Fitness patch 011: guest waivers by email + guest leads for Coach Kwan.
-- Apply in the Supabase SQL editor. Rollback: patch_011_guest_waivers_rollback.sql
--
-- Rules
--  * A Founder member adds a guest with name + email. The guest gets a link with a private token.
--  * The guest signs on a public page (no login): typed name, phone (required), waiver tick. Saved with time, version, device.
--  * Guests may attend before signing (flag only). Roster shows signed / pending.
--  * Coach Kwan sees every guest as a lead (name, email, phone, class, who invited them) and can mark follow-up status.
--    The webmaster (admin) sees nothing here. Hosts see only status for their own guests.
--  * Tables have RLS on and no policies. All access goes through the functions below.
--  * The only functions anonymous visitors can run are guest_waiver_get and guest_waiver_sign, and both need the private token.

create table if not exists public.guest_waivers (
  id uuid primary key default gen_random_uuid(),
  token text not null unique default replace(gen_random_uuid()::text || gen_random_uuid()::text, '-', ''),
  class_id uuid not null references public.classes (id) on delete cascade,
  host_id uuid not null references public.profiles (id) on delete cascade,
  guest_name text not null check (char_length(guest_name) between 1 and 40),
  guest_email text not null check (guest_email ~* '^[^@\s]+@[^@\s]+\.[^@\s]+$' and char_length(guest_email) <= 120),
  guest_phone text check (guest_phone is null or char_length(guest_phone) between 7 and 20),
  contact_ok boolean not null default false,   -- guest ticked "OK to contact me about classes"
  waiver_version text,
  signed_name text,
  user_agent text,
  signed_at timestamptz,
  lead_status text not null default 'new' check (lead_status in ('new', 'contacted', 'joined', 'not_interested')),
  lead_note text check (lead_note is null or char_length(lead_note) <= 500),
  created_at timestamptz not null default now()
);
create index if not exists guest_waivers_class_idx on public.guest_waivers (class_id);
create index if not exists guest_waivers_host_idx on public.guest_waivers (host_id);
alter table public.guest_waivers enable row level security;
revoke all on public.guest_waivers from anon, authenticated;

-- Member adds a guest. Same pass rules as add_guest; also creates the waiver request. Returns the token so the app can email / copy the link.
create or replace function public.add_guest_with_waiver(p_class uuid, p_name text, p_email text) returns json
language plpgsql security definer set search_path = public as $$
declare t text; g guest_waivers; em text := lower(trim(coalesce(p_email, '')));
begin
  if auth.uid() is null then perform fail('Please sign in.'); end if;
  if em !~* '^[^@\s]+@[^@\s]+\.[^@\s]+$' or char_length(em) > 120 then perform fail('Enter your guest''s email so we can send the waiver.'); end if;
  perform add_guest(p_class, p_name);
  insert into guest_waivers (class_id, host_id, guest_name, guest_email)
    values (p_class, auth.uid(), regexp_replace(trim(p_name), '\s+', ' ', 'g'), em) returning * into g;
  return json_build_object('ok', true, 'token', g.token);
end $$;

-- Removing a guest removes an unsigned request. A signed one stays as a lead.
create or replace function public.remove_guest_with_waiver(p_class uuid) returns json
language plpgsql security definer set search_path = public as $$
begin
  perform remove_guest(p_class);
  delete from guest_waivers where class_id = p_class and host_id = auth.uid() and signed_at is null;
  return json_build_object('ok', true);
end $$;

-- Public: what the signing page shows. Needs the token.
create or replace function public.guest_waiver_get(p_token text) returns json
language plpgsql stable security definer set search_path = public as $$
declare g guest_waivers; c classes; host text;
begin
  select * into g from guest_waivers where token = p_token;
  if not found then perform fail('This waiver link isn''t valid. Ask your host to resend it.'); end if;
  select * into c from classes where id = g.class_id;
  select split_part(name, ' ', 1) into host from profiles where id = g.host_id;
  return json_build_object('guest_name', g.guest_name, 'email', g.guest_email, 'host', host, 'class_name', c.name, 'starts_at', c.starts_at,
    'signed', g.signed_at is not null, 'signed_at', g.signed_at, 'version', (select legal ->> 'waiver' from business_settings where id = 1));
end $$;

-- Public: guest signs. Phone required.
create or replace function public.guest_waiver_sign(p_token text, p_name text, p_phone text, p_contact_ok boolean default false, p_agent text default null) returns json
language plpgsql security definer set search_path = public as $$
declare g guest_waivers; nm text := regexp_replace(trim(coalesce(p_name, '')), '\s+', ' ', 'g'); ph text := regexp_replace(coalesce(p_phone, ''), '[^0-9+]', '', 'g'); who text; cn text;
begin
  select * into g from guest_waivers where token = p_token for update;
  if not found then perform fail('This waiver link isn''t valid. Ask your host to resend it.'); end if;
  if g.signed_at is not null then return json_build_object('ok', true, 'already', true); end if;
  if char_length(nm) < 2 or char_length(nm) > 60 then perform fail('Type your full name to sign.'); end if;
  if char_length(ph) < 7 or char_length(ph) > 20 then perform fail('Enter a phone number so Coach Kwan can reach you.'); end if;
  update guest_waivers set signed_name = nm, guest_phone = ph, contact_ok = coalesce(p_contact_ok, false), signed_at = now(), user_agent = left(p_agent, 300),
    waiver_version = (select legal ->> 'waiver' from business_settings where id = 1) where id = g.id;
  select name into who from profiles where id = g.host_id;
  select name into cn from classes where id = g.class_id;
  perform notify(coach_id(), 'book', g.guest_name || ' (guest of ' || who || ') signed the waiver for ' || cn || '. New lead.', json_build_object('class', g.class_id)::jsonb);
  perform notify(g.host_id, 'book', g.guest_name || ' signed the waiver.', json_build_object('class', g.class_id)::jsonb);
  return json_build_object('ok', true);
end $$;

-- Host or coach: signed/pending for a class (host sees own guests only; no phone).
create or replace function public.guest_waiver_status(p_class uuid) returns json
language sql stable security definer set search_path = public as $$
  select coalesce(json_agg(json_build_object('id', id, 'guest_name', guest_name, 'host_id', host_id, 'signed', signed_at is not null, 'signed_at', signed_at)), '[]'::json)
  from guest_waivers where class_id = p_class and (host_id = auth.uid() or public.is_coach())
$$;

-- Host or coach: new link for resending (host's own guest only).
create or replace function public.guest_waiver_link(p_id uuid) returns json
language plpgsql stable security definer set search_path = public as $$
declare g guest_waivers;
begin
  select * into g from guest_waivers where id = p_id and (host_id = auth.uid() or public.is_coach());
  if not found then perform fail('Guest not found.'); end if;
  return json_build_object('token', g.token, 'email', g.guest_email, 'guest_name', g.guest_name);
end $$;

-- Coach only: leads list.
create or replace function public.guest_leads() returns json
language plpgsql stable security definer set search_path = public as $$
begin
  if not public.is_coach() then perform fail('Only Coach Kwan can see leads.'); end if;
  return (select coalesce(json_agg(r order by r.created_at desc), '[]'::json) from (
    select g.id, g.guest_name, g.guest_email, g.guest_phone, g.contact_ok, g.signed_at, g.lead_status, g.lead_note, g.created_at,
           p.name as host_name, c.name as class_name, c.starts_at
    from guest_waivers g join profiles p on p.id = g.host_id join classes c on c.id = g.class_id) r);
end $$;

create or replace function public.guest_lead_update(p_id uuid, p_status text, p_note text) returns json
language plpgsql security definer set search_path = public as $$
begin
  if not public.is_coach() then perform fail('Only Coach Kwan can update leads.'); end if;
  update guest_waivers set lead_status = p_status, lead_note = left(p_note, 500) where id = p_id;
  return json_build_object('ok', true);
end $$;

revoke execute on function public.add_guest_with_waiver(uuid, text, text), public.remove_guest_with_waiver(uuid), public.guest_waiver_get(text),
  public.guest_waiver_sign(text, text, text, boolean, text), public.guest_waiver_status(uuid), public.guest_waiver_link(uuid),
  public.guest_leads(), public.guest_lead_update(uuid, text, text) from public, anon;
grant execute on function public.guest_waiver_get(text), public.guest_waiver_sign(text, text, text, boolean, text) to anon, authenticated;
grant execute on function public.add_guest_with_waiver(uuid, text, text), public.remove_guest_with_waiver(uuid), public.guest_waiver_status(uuid),
  public.guest_waiver_link(uuid), public.guest_leads(), public.guest_lead_update(uuid, text, text) to authenticated;
