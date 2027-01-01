-- Patch 049: screen, tap, pop-up and guide tracking. No names, typed text, amounts or IP addresses.
create table if not exists public.app_events(
  id bigserial primary key,
  at timestamptz not null default now(),
  visitor text not null,              -- same random browser id as page_views
  kind text not null check (kind in ('screen','tap','popup','guide')),
  name text not null,                 -- e.g. classes, book, guide page name
  standalone boolean not null default false,
  device text not null check (device in ('phone','tablet','desktop')),
  role text                           -- member / coach / admin when signed in, otherwise empty
);
create index if not exists app_events_at_idx on public.app_events(at);
create index if not exists app_events_visitor_idx on public.app_events(visitor,at);
alter table public.app_events enable row level security;   -- no policies: nobody can read it from the app

create or replace function public.track_event(p_visitor text,p_kind text,p_name text,p_standalone boolean,p_device text)
returns void language plpgsql security definer set search_path=public as $$
begin
  if p_visitor is null or length(p_visitor)>40 or p_name is null or p_name !~ '^[A-Za-z0-9_:#./-]{1,60}$'
     or p_kind not in ('screen','tap','popup','guide') or p_device not in ('phone','tablet','desktop') then return; end if;
  if (select count(*) from app_events where visitor=p_visitor and at>now()-interval '1 minute')>=120 then return; end if;
  insert into app_events(visitor,kind,name,standalone,device,role)
  values (p_visitor,p_kind,p_name,coalesce(p_standalone,false),p_device,(select role from profiles where id=auth.uid()));
end $$;
revoke all on function public.track_event(text,text,text,boolean,text) from public;
grant execute on function public.track_event(text,text,text,boolean,text) to anon, authenticated;
