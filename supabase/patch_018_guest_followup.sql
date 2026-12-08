-- BetterMe Fitness patch 018: automatic "thanks for coming" email, plus one 2-week nudge, to guests.
-- Apply in the Supabase SQL editor (no drop statements). Rollback: patch_018_rollback.sql
--
-- Rules
--  * A guest gets ONE thank-you email ever (per email address), and ONE nudge 14 days after the class if they still haven't joined, after they attended a class with a member.
--  * "Attended" = the guest was still on the member's booking when the class ended (class not cancelled).
--  * Only guests who signed the waiver (one email, no opt-in tick needed; every email has an unsubscribe link). Sent 2 hours after class ends,
--    only between 8 AM and 8 PM Central, and only within 3 days of the class (nothing old goes out later).
--  * Skipped if the email already belongs to a member, the lead is marked joined / not interested, or they opted out.
--  * Every email has an opt-out link (#/optout/<token>); it stops all future emails to that address.
--  * Sending is done by the send-guest-followup edge function, called hourly by pg_cron with the same secret as send-push.

alter table public.guest_waivers add column if not exists followup_sent_at timestamptz;
alter table public.guest_waivers add column if not exists opted_out_at timestamptz;
alter table public.guest_waivers add column if not exists nudge_sent_at timestamptz;
alter table public.guest_waivers add column if not exists marketing_sent_at timestamptz;   -- last time Kwan sent the email by hand

-- Public: guest taps the opt-out link. Needs the private token. Covers every row for that email.
create or replace function public.guest_optout(p_token text) returns json
language plpgsql security definer set search_path = public as $$
declare g guest_waivers;
begin
  select * into g from guest_waivers where token = p_token;
  if not found then perform fail('This link isn''t valid.'); end if;
  update guest_waivers set opted_out_at = coalesce(opted_out_at, now()) where lower(guest_email) = lower(g.guest_email);
  return json_build_object('ok', true);
end $$;
revoke execute on function public.guest_optout(text) from public;
grant execute on function public.guest_optout(text) to anon, authenticated;

-- Edge function only: pick up to p_max guests who are due and mark them sent in the same step (so a guest can never be picked twice).
create or replace function public.guest_followup_claim(p_max int default 20) returns table (id uuid, token text, guest_name text, guest_email text, class_name text)
language plpgsql security definer set search_path = public as $$
declare hr int := extract(hour from now() at time zone 'America/Chicago');
begin
  if hr < 8 or hr >= 20 then return; end if;
  return query
  with due as (
    select distinct on (lower(g.guest_email)) g.id, g.token, g.guest_name, g.guest_email, c.name as cname
    from guest_waivers g
    join classes c on c.id = g.class_id
    where g.signed_at is not null
      and g.opted_out_at is null and g.followup_sent_at is null
      and g.lead_status not in ('joined', 'not_interested')
      and c.cancelled_at is null
      and c.starts_at + make_interval(mins => c.duration_min + 120) <= now()
      and c.starts_at > now() - interval '3 days'
      and exists (select 1 from bookings b where b.class_id = g.class_id and b.user_id = g.host_id and b.guest_name is not null)
      and not exists (select 1 from profiles p where lower(p.email) = lower(g.guest_email))
      and not exists (select 1 from guest_waivers x where lower(x.guest_email) = lower(g.guest_email) and (x.followup_sent_at is not null or x.opted_out_at is not null))
    order by lower(g.guest_email), c.starts_at
    limit p_max)
  update guest_waivers w set followup_sent_at = now() from due where w.id = due.id
  returning w.id, w.token, w.guest_name, w.guest_email, due.cname;
end $$;

-- Edge function only: the 2-week nudge. Due 14 to 17 days after the class, only if the thank-you went out, they haven't joined
-- (no member account on that email, lead not Joined / Not interested), haven't opted out, and never got a nudge. Marked sent in the same step.
create or replace function public.guest_nudge_claim(p_max int default 20) returns table (id uuid, token text, guest_name text, guest_email text, class_name text)
language plpgsql security definer set search_path = public as $$
declare hr int := extract(hour from now() at time zone 'America/Chicago');
begin
  if hr < 8 or hr >= 20 then return; end if;
  return query
  with due as (
    select distinct on (lower(g.guest_email)) g.id, g.token, g.guest_name, g.guest_email, c.name as cname
    from guest_waivers g
    join classes c on c.id = g.class_id
    where g.signed_at is not null and g.followup_sent_at is not null and g.nudge_sent_at is null and g.opted_out_at is null
      and g.lead_status not in ('joined', 'not_interested')
      and c.starts_at + interval '14 days' <= now() and c.starts_at > now() - interval '17 days'
      and not exists (select 1 from profiles p where lower(p.email) = lower(g.guest_email))
      and not exists (select 1 from guest_waivers x where lower(x.guest_email) = lower(g.guest_email) and (x.nudge_sent_at is not null or x.opted_out_at is not null))
    order by lower(g.guest_email), c.starts_at
    limit p_max)
  update guest_waivers w set nudge_sent_at = now() from due where w.id = due.id
  returning w.id, w.token, w.guest_name, w.guest_email, due.cname;
end $$;

-- Edge function only: a send failed, put the guest back in line.
create or replace function public.guest_followup_release(p_id uuid, p_nudge boolean default false) returns void
language sql security definer set search_path = public as $$
  update guest_waivers set followup_sent_at = case when p_nudge then followup_sent_at else null end, nudge_sent_at = null where id = p_id $$;

revoke all on function public.guest_followup_claim(int), public.guest_nudge_claim(int), public.guest_followup_release(uuid, boolean) from public, anon, authenticated;
grant execute on function public.guest_followup_claim(int), public.guest_nudge_claim(int), public.guest_followup_release(uuid, boolean) to service_role;

-- Coach only: the guest list needs to know who got what, and who is already a member.
create or replace function public.guest_leads() returns json
language plpgsql stable security definer set search_path = public as $$
begin
  if not public.is_coach() then perform fail('Only Coach Kwan can see leads.'); end if;
  return (select coalesce(json_agg(r order by r.created_at desc), '[]'::json) from (
    select g.id, g.guest_name, g.guest_email, g.guest_phone, g.contact_ok, g.signed_at, g.lead_status, g.lead_note, g.created_at,
           p.name as host_name, c.name as class_name, c.starts_at,
           g.opted_out_at, g.followup_sent_at, g.nudge_sent_at, g.marketing_sent_at,
           exists (select 1 from profiles m where lower(m.email) = lower(g.guest_email)) as is_member
    from guest_waivers g join profiles p on p.id = g.host_id join classes c on c.id = g.class_id) r);
end $$;

-- Coach only (called by the app through the edge function, as Kwan): Kwan taps "Send marketing email" on a lead.
-- Refuses members, anyone who unsubscribed, and a second send within 7 days. Counts as the nudge so the automatic one never doubles it.
create or replace function public.guest_marketing_claim(p_id uuid) returns table (id uuid, token text, guest_name text, guest_email text)
language plpgsql security definer set search_path = public as $$
declare g guest_waivers;
begin
  if not public.is_coach() then perform fail('Only Coach Kwan can send these.'); end if;
  select * into g from guest_waivers where guest_waivers.id = p_id for update;
  if not found then perform fail('Guest not found.'); end if;
  if exists (select 1 from guest_waivers x where lower(x.guest_email) = lower(g.guest_email) and x.opted_out_at is not null) then perform fail('This guest unsubscribed.'); end if;
  if exists (select 1 from profiles m where lower(m.email) = lower(g.guest_email)) then perform fail('This guest is already a member.'); end if;
  if exists (select 1 from guest_waivers x where lower(x.guest_email) = lower(g.guest_email) and x.marketing_sent_at > now() - interval '7 days') then perform fail('You already emailed this guest in the last 7 days.'); end if;
  update guest_waivers w set marketing_sent_at = now(), nudge_sent_at = coalesce(w.nudge_sent_at, now()) where lower(w.guest_email) = lower(g.guest_email);
  return query select g.id, g.token, g.guest_name, g.guest_email;
end $$;
create or replace function public.guest_marketing_release(p_id uuid) returns void
language plpgsql security definer set search_path = public as $$
begin
  if not public.is_coach() then return; end if;
  update guest_waivers set marketing_sent_at = null where lower(guest_email) = (select lower(guest_email) from guest_waivers where id = p_id);
end $$;
revoke all on function public.guest_marketing_claim(uuid), public.guest_marketing_release(uuid) from public, anon;
grant execute on function public.guest_marketing_claim(uuid), public.guest_marketing_release(uuid) to authenticated;

-- Hourly at :20, calls the edge function (same pattern as push). Needs the vault secret push_webhook_secret, which already exists.
select cron.schedule('betterme-guest-followup', '20 * * * *', $job$
  select net.http_post(
    url := 'https://bxgukawnchpgbauiofmc.supabase.co/functions/v1/send-guest-followup',
    headers := jsonb_build_object('Content-Type', 'application/json', 'x-push-secret', (select decrypted_secret from vault.decrypted_secrets where name = 'push_webhook_secret' limit 1)),
    body := '{}'::jsonb)
$job$);
