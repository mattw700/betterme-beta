-- patch_050: the key that unlocks the coach guide inside the app.
-- Only the coach and the webmaster can read it. Nobody can change it from the app.
create table public.guide_key (
  id int primary key default 1 check (id = 1),
  k text not null default replace(gen_random_uuid()::text || gen_random_uuid()::text, '-', '')
);
alter table public.guide_key enable row level security;
revoke all on public.guide_key from anon, authenticated;
grant select on public.guide_key to authenticated;
create policy guide_key_staff on public.guide_key for select to authenticated using (public.is_staff());
insert into public.guide_key default values;
