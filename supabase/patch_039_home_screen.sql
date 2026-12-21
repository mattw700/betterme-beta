-- Patch 039: remember who opens the app from their Home Screen (installed app).
-- A member's own app calls note_home_screen() when it is running in standalone mode.
-- Coach and webmaster read the result with member_home_screen(). No money data.
create table if not exists public.home_screen_opens (
  user_id uuid primary key references public.profiles (id) on delete cascade,
  first_at timestamptz not null default now(),
  last_at timestamptz not null default now()
);
alter table public.home_screen_opens enable row level security;   -- no policies: only the functions below touch it

create or replace function public.note_home_screen() returns void
language plpgsql security definer set search_path = public as $$
begin
  if auth.uid() is null then return; end if;
  insert into public.home_screen_opens (user_id) values (auth.uid())
  on conflict (user_id) do update set last_at = now();
end $$;
revoke all on function public.note_home_screen() from public, anon;
grant execute on function public.note_home_screen() to authenticated;

create or replace function public.member_home_screen() returns table (user_id uuid, first_at timestamptz, last_at timestamptz)
language plpgsql stable security definer set search_path = public as $$
begin
  if not public.is_staff() then raise exception 'not allowed'; end if;
  return query select h.user_id, h.first_at, h.last_at from public.home_screen_opens h;
end $$;
revoke all on function public.member_home_screen() from public, anon;
grant execute on function public.member_home_screen() to authenticated;
