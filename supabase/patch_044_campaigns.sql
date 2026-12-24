-- BetterMe Fitness patch 044: Campaigns (branded email, public web page, or both; now or scheduled).
-- NOT YET APPLIED. Needs Matt's approval. Adds new tables and functions only; nothing existing is changed.
-- Rollback: patch_044_rollback.sql
--
-- Rules
--  * Only Coach Kwan can write, send or see campaigns. The webmaster has no access.
--  * Emails go to members (accounts plus imported members who haven't signed in yet), once per address per campaign.
--  * Anyone who unsubscribed is skipped, including guests who opted out before joining. Class, payment and sign-in emails are not affected.
--  * Web pages are public once published: title, words and pictures only. No member data.
--  * Sending is done by the send-campaign edge function, called by the app right away and by pg_cron every minute when something is due.

create table if not exists public.campaigns (
  id uuid primary key,
  slug text not null unique,    -- first 8 characters of the id; used in the public link
  subject text not null default '' check (char_length(subject) <= 90),
  aud text not null default 'all' check (aud in ('all', 'active', 'none', 'founder')),
  pub text not null default 'email' check (pub in ('email', 'web', 'both')),
  blocks jsonb not null default '[]' check (jsonb_typeof(blocks) = 'array' and jsonb_array_length(blocks) <= 30 and octet_length(blocks::text) <= 60000),
  status text not null default 'draft' check (status in ('draft', 'sched', 'sending', 'sent')),
  send_at timestamptz,          -- when it is due
  sent_at timestamptz,          -- when it went out / the page went live
  views int not null default 0,
  joins int not null default 0,
  removed_at timestamptz,       -- Kwan removed it: page is offline, unsent emails stop
  created_at timestamptz not null default now()
);

create table if not exists public.campaign_sends (
  id uuid primary key default gen_random_uuid(),
  campaign_id uuid not null references public.campaigns (id),
  email text not null,
  name text not null default '',
  status text not null default 'queued' check (status in ('queued', 'sent', 'failed')),
  tries int not null default 0,
  next_at timestamptz not null default now(),   -- not before this time (also the lock while an email is being sent)
  error text,
  sent_at timestamptz,
  unique (campaign_id, email)
);
create index if not exists campaign_sends_due on public.campaign_sends (next_at) where status = 'queued';

create table if not exists public.email_prefs (
  email text primary key,       -- lower case
  token text not null unique default replace(gen_random_uuid()::text || gen_random_uuid()::text, '-', ''),
  unsubscribed_at timestamptz
);

-- No direct access for anyone; everything goes through the functions below.
alter table public.campaigns enable row level security;
alter table public.campaign_sends enable row level security;
alter table public.email_prefs enable row level security;
revoke all on public.campaigns, public.campaign_sends, public.email_prefs from anon, authenticated;

-- ---------- internal ----------
create or replace function public.campaign_people(p_aud text) returns table (email text, name text)
language sql stable security definer set search_path = public as $$
  with t as (select (now() at time zone 'America/Chicago')::date as d),
  ppl as (
    select lower(btrim(p.email)) as email, p.name,
      exists (select 1 from plans x, t where x.user_id = p.id and (x.ends_on is null or x.ends_on >= t.d)) as active,
      exists (select 1 from plans x, t where x.user_id = p.id and x.plan_id = 'founder' and (x.ends_on is null or x.ends_on >= t.d)) as founder
    from profiles p where p.role = 'client'
    union all
    select lower(btrim(i.email)), i.name, coalesce(i.founder, false), coalesce(i.founder, false)
    from imported_members i where not exists (select 1 from profiles p where lower(btrim(p.email)) = lower(btrim(i.email)))
  )
  select distinct on (ppl.email) ppl.email, coalesce(ppl.name, '') from ppl
  where ppl.email ~ '^[^@\s]+@[^@\s]+\.[^@\s]+$'
    and case p_aud when 'all' then true when 'active' then ppl.active when 'none' then not ppl.active when 'founder' then ppl.founder else false end
    and not exists (select 1 from email_prefs e where e.email = ppl.email and e.unsubscribed_at is not null)
    and not exists (select 1 from guest_waivers g where lower(btrim(g.guest_email)) = ppl.email and g.opted_out_at is not null)
  order by ppl.email
$$;

create or replace function public.campaign_put(p_id uuid, p_subject text, p_aud text, p_pub text, p_blocks jsonb, p_status text, p_at timestamptz) returns void
language plpgsql security definer set search_path = public as $$
declare c campaigns;
begin
  select * into c from campaigns where id = p_id for update;
  if found and (c.removed_at is not null or c.status not in ('draft', 'sched')) then perform fail('This campaign already went out.'); end if;
  insert into campaigns (id, slug, subject, aud, pub, blocks, status, send_at)
  values (p_id, left(p_id::text, 8), left(btrim(coalesce(p_subject, '')), 90), p_aud, p_pub, coalesce(p_blocks, '[]'::jsonb), p_status, p_at)
  on conflict (id) do update set subject = excluded.subject, aud = excluded.aud, pub = excluded.pub, blocks = excluded.blocks, status = excluded.status, send_at = excluded.send_at;
end $$;

-- Publishes whatever is due: web pages go live, recipients are queued once. Also closes campaigns that are finished.
create or replace function public.campaign_start_due() returns void
language plpgsql security definer set search_path = public as $$
declare c campaigns;
begin
  for c in select * from campaigns where status = 'sched' and removed_at is null and send_at <= now() for update skip locked loop
    if c.pub <> 'web' then
      insert into campaign_sends (campaign_id, email, name) select c.id, p.email, p.name from campaign_people(c.aud) p on conflict do nothing;
      insert into email_prefs (email) select s.email from campaign_sends s where s.campaign_id = c.id on conflict do nothing;
    end if;
    update campaigns set status = 'sending', sent_at = now() where id = c.id;
  end loop;
  update campaign_sends s set status = 'failed', error = coalesce(s.error, 'Could not be sent in 2 days') from campaigns k
    where k.id = s.campaign_id and s.status = 'queued' and k.sent_at < now() - interval '2 days';
  update campaign_sends s set status = 'failed', error = 'Unsubscribed' from email_prefs e
    where e.email = s.email and e.unsubscribed_at is not null and s.status = 'queued';
  update campaigns k set status = 'sent' where k.status = 'sending'
    and not exists (select 1 from campaign_sends s where s.campaign_id = k.id and s.status = 'queued');
end $$;

revoke all on function public.campaign_people(text), public.campaign_put(uuid, text, text, text, jsonb, text, timestamptz), public.campaign_start_due() from public, anon, authenticated;
grant execute on function public.campaign_start_due() to service_role;

-- ---------- Coach Kwan ----------
create or replace function public.campaign_counts() returns json
language plpgsql stable security definer set search_path = public as $$
begin
  if not public.is_coach() then perform fail('Only Coach Kwan can see campaigns.'); end if;
  return (select json_object_agg(a, (select count(*) from campaign_people(a))) from unnest(array['all', 'active', 'none', 'founder']) a);
end $$;

create or replace function public.campaign_list() returns json
language plpgsql stable security definer set search_path = public as $$
begin
  if not public.is_coach() then perform fail('Only Coach Kwan can see campaigns.'); end if;
  return (select coalesce(json_agg(r order by r.created_at desc), '[]'::json) from (
    select c.id, c.slug, c.subject, c.aud, c.pub, c.blocks, c.status, c.send_at, c.sent_at, c.views, c.joins, c.created_at,
      (select count(*) from campaign_sends s where s.campaign_id = c.id) as total,
      (select count(*) from campaign_sends s where s.campaign_id = c.id and s.status = 'sent') as sent,
      (select count(*) from campaign_sends s where s.campaign_id = c.id and s.status = 'failed') as failed
    from campaigns c where c.removed_at is null order by c.created_at desc limit 100) r);
end $$;

create or replace function public.campaign_save(p_id uuid, p_subject text, p_aud text, p_pub text, p_blocks jsonb) returns text
language plpgsql security definer set search_path = public as $$
begin
  if not public.is_coach() then perform fail('Only Coach Kwan can do that.'); end if;
  perform campaign_put(p_id, p_subject, p_aud, p_pub, p_blocks, 'draft', null);
  return (select slug from campaigns where id = p_id);
end $$;

-- p_at null = right now.
create or replace function public.campaign_go(p_id uuid, p_subject text, p_aud text, p_pub text, p_blocks jsonb, p_at timestamptz default null) returns text
language plpgsql security definer set search_path = public as $$
begin
  if not public.is_coach() then perform fail('Only Coach Kwan can do that.'); end if;
  if btrim(coalesce(p_subject, '')) = '' then perform fail('Add a subject line.'); end if;
  if coalesce(jsonb_array_length(p_blocks), 0) = 0 then perform fail('Add some words or a picture.'); end if;
  if p_at is not null and p_at <= now() then perform fail('Pick a date and time in the future.'); end if;
  if p_at > now() + interval '1 year' then perform fail('Pick a date within a year.'); end if;
  perform campaign_put(p_id, p_subject, p_aud, p_pub, p_blocks, 'sched', coalesce(p_at, now()));
  if p_at is null then perform campaign_start_due(); end if;
  return (select slug from campaigns where id = p_id);
end $$;

create or replace function public.campaign_remove(p_id uuid) returns void
language plpgsql security definer set search_path = public as $$
begin
  if not public.is_coach() then perform fail('Only Coach Kwan can do that.'); end if;
  update campaigns set removed_at = now() where id = p_id and removed_at is null;
end $$;

revoke all on function public.campaign_counts(), public.campaign_list(), public.campaign_save(uuid, text, text, text, jsonb), public.campaign_go(uuid, text, text, text, jsonb, timestamptz), public.campaign_remove(uuid) from public, anon;
grant execute on function public.campaign_counts(), public.campaign_list(), public.campaign_save(uuid, text, text, text, jsonb), public.campaign_go(uuid, text, text, text, jsonb, timestamptz), public.campaign_remove(uuid) to authenticated;

-- ---------- public web page ----------
-- No slug = the permanent link: the newest published page.
create or replace function public.campaign_page(p_slug text default null) returns json
language sql stable security definer set search_path = public as $$
  select json_build_object('slug', c.slug, 'subject', c.subject, 'blocks', c.blocks) from campaigns c
  where c.pub <> 'email' and c.status in ('sending', 'sent') and c.removed_at is null and (p_slug is null or c.slug = p_slug)
  order by c.sent_at desc limit 1
$$;
create or replace function public.campaign_hit(p_slug text, p_join boolean default false) returns void
language sql security definer set search_path = public as $$
  update campaigns set views = views + case when p_join then 0 else 1 end, joins = joins + case when p_join then 1 else 0 end
  where slug = p_slug and pub <> 'email' and status in ('sending', 'sent') and removed_at is null
$$;
create or replace function public.campaign_unsub(p_token text) returns boolean
language plpgsql security definer set search_path = public as $$
begin
  update email_prefs set unsubscribed_at = coalesce(unsubscribed_at, now()) where token = p_token;
  return found;
end $$;
revoke all on function public.campaign_page(text), public.campaign_hit(text, boolean), public.campaign_unsub(text) from public;
grant execute on function public.campaign_page(text), public.campaign_hit(text, boolean), public.campaign_unsub(text) to anon, authenticated, service_role;

-- ---------- edge function only ----------
-- Hands out emails to send. next_at moves 10 minutes ahead, so nobody else picks the same one; if the sender dies it comes back
-- (the email service ignores the repeat because each email carries its own key).
create or replace function public.campaign_claim(p_max int default 40) returns table (id uuid, email text, name text, token text, slug text, subject text, pub text, blocks jsonb)
language plpgsql security definer set search_path = public as $$
begin
  return query
  with due as (
    select s.id from campaign_sends s join campaigns c on c.id = s.campaign_id
    where s.status = 'queued' and s.next_at <= now() and c.status = 'sending' and c.removed_at is null
    order by s.next_at limit p_max for update of s skip locked),
  got as (update campaign_sends s set next_at = now() + interval '10 minutes', tries = s.tries + 1 from due where s.id = due.id returning s.*)
  select g.id, g.email, g.name, e.token, c.slug, c.subject, c.pub, c.blocks
  from got g join campaigns c on c.id = g.campaign_id join email_prefs e on e.email = g.email
  where e.unsubscribed_at is null;
end $$;
-- p_wait: minutes until another try (0 = give up).
create or replace function public.campaign_result(p_id uuid, p_ok boolean, p_error text default null, p_wait int default 0) returns void
language sql security definer set search_path = public as $$
  update campaign_sends set status = case when p_ok then 'sent' when p_wait > 0 then 'queued' else 'failed' end,
    sent_at = case when p_ok then now() end, error = case when p_ok then null else left(p_error, 200) end,
    next_at = now() + make_interval(mins => greatest(p_wait, 0))
  where id = p_id and status = 'queued'
$$;
revoke all on function public.campaign_claim(int), public.campaign_result(uuid, boolean, text, int) from public, anon, authenticated;
grant execute on function public.campaign_claim(int), public.campaign_result(uuid, boolean, text, int) to service_role;

-- Every minute: publish what is due, and wake the sender only when emails are waiting. Uses the existing vault secret push_webhook_secret.
select cron.schedule('betterme-campaigns', '* * * * *', $job$
  select public.campaign_start_due();
  select net.http_post(
    url := 'https://bxgukawnchpgbauiofmc.supabase.co/functions/v1/send-campaign',
    headers := jsonb_build_object('Content-Type', 'application/json', 'x-push-secret', (select decrypted_secret from vault.decrypted_secrets where name = 'push_webhook_secret' limit 1)),
    body := '{}'::jsonb)
  where exists (select 1 from public.campaign_sends s join public.campaigns c on c.id = s.campaign_id
    where s.status = 'queued' and s.next_at <= now() and c.status = 'sending' and c.removed_at is null);
$job$);
