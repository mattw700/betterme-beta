-- BetterMe Fitness: phone notifications (Web Push). Run once. Nothing here changes existing tables.
-- Before running: the webhook secret must exist in Vault (step 1 below is done for you by the setup script).

create extension if not exists pg_net with schema extensions;

-- One row per phone/browser that turned notifications on.
create table if not exists public.push_subscriptions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  endpoint text not null unique,
  p256dh text not null,
  auth text not null,
  agent text,
  created_at timestamptz not null default now()
);
create index if not exists push_subscriptions_user_idx on public.push_subscriptions (user_id);
alter table public.push_subscriptions enable row level security;
drop policy if exists push_subs_read on public.push_subscriptions;
create policy push_subs_read on public.push_subscriptions for select to authenticated using (user_id = auth.uid());
revoke all on public.push_subscriptions from anon, authenticated;
grant select on public.push_subscriptions to authenticated;

-- The app saves/removes its own phone through these two functions only.
create or replace function public.save_push_sub(p_endpoint text, p_p256dh text, p_auth text, p_agent text default null)
returns void language plpgsql security definer set search_path = public as $$
begin
  if auth.uid() is null then raise exception 'not signed in'; end if;
  insert into public.push_subscriptions (user_id, endpoint, p256dh, auth, agent)
  values (auth.uid(), p_endpoint, p_p256dh, p_auth, p_agent)
  on conflict (endpoint) do update set user_id = auth.uid(), p256dh = excluded.p256dh, auth = excluded.auth, agent = excluded.agent;
end $$;
create or replace function public.drop_push_sub(p_endpoint text)
returns void language sql security definer set search_path = public as $$
  delete from public.push_subscriptions where endpoint = p_endpoint and user_id = auth.uid()
$$;
revoke all on function public.save_push_sub(text, text, text, text), public.drop_push_sub(text) from public, anon;
grant execute on function public.save_push_sub(text, text, text, text), public.drop_push_sub(text) to authenticated;

-- Every new alert (booking, cancellation, class change, message from Kwan...) also goes to the person's phones.
-- If sending fails for any reason the alert itself is still saved.
create or replace function public.push_on_notice() returns trigger
language plpgsql security definer set search_path = public, extensions as $$
declare sec text;
begin
  select decrypted_secret into sec from vault.decrypted_secrets where name = 'push_webhook_secret' limit 1;
  if sec is null then return new; end if;
  perform net.http_post(
    url := 'https://bxgukawnchpgbauiofmc.supabase.co/functions/v1/send-push',
    headers := jsonb_build_object('Content-Type', 'application/json', 'x-push-secret', sec),
    body := jsonb_build_object('id', new.id, 'to_user', new.to_user, 'kind', new.kind, 'body', new.body)
  );
  return new;
exception when others then
  return new;
end $$;
drop trigger if exists notices_push on public.notices;
create trigger notices_push after insert on public.notices for each row execute function public.push_on_notice();
