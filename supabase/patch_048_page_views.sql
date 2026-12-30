-- Patch 048: simple first-party analytics (page views). No IP addresses, no user agent strings stored.
create table if not exists public.page_views(
  id bigserial primary key,
  at timestamptz not null default now(),
  visitor text not null,              -- random id kept in the browser, not tied to a person
  page text not null check (page in ('home','app')),   -- home = public homepage, app = signed-in app
  standalone boolean not null default false,           -- opened from the Home Screen app
  device text not null check (device in ('phone','tablet','desktop')),
  ref text,                           -- referring site host only, e.g. instagram.com
  user_id uuid                        -- filled only when the viewer is signed in
);
create index if not exists page_views_at_idx on public.page_views(at);
alter table public.page_views enable row level security;   -- no policies: nobody can read it from the app

create or replace function public.track_view(p_visitor text,p_page text,p_standalone boolean,p_device text,p_ref text)
returns void language plpgsql security definer set search_path=public as $$
begin
  if p_visitor is null or length(p_visitor)>40 or p_page not in ('home','app') or p_device not in ('phone','tablet','desktop') then return; end if;
  insert into page_views(visitor,page,standalone,device,ref,user_id)
  values (p_visitor,p_page,coalesce(p_standalone,false),p_device,left(p_ref,60),auth.uid());
end $$;
revoke all on function public.track_view(text,text,boolean,text,text) from public;
grant execute on function public.track_view(text,text,boolean,text,text) to anon, authenticated;
