-- BetterMe Fitness patch 012: announcements box on members' Home (promo images, ads, news).
-- NOT YET APPLIED. Run in the Supabase SQL editor only after Matt approves.
--
-- Rules
--  * Coach Kwan adds, edits, hides and deletes announcements. Members see the visible ones that are in their date window.
--  * The webmaster (admin) can read everything but never write. No financial data here.
--  * Pictures live in their own public Storage bucket "announcements": only Kwan can upload or remove,
--    JPEG/PNG/WebP only, 1 MB max each (the app also shrinks pictures before upload).
--  * Text limits are enforced here too: title 32, line 80, button label 18 characters; links must start with https://.

create table if not exists public.announcements (
  id uuid primary key default gen_random_uuid(),
  title text not null check (char_length(btrim(title)) between 1 and 32),
  body text not null default '' check (char_length(body) <= 80),
  image_url text check (image_url is null or char_length(image_url) <= 500),
  link_url text check (link_url is null or (link_url ~* '^https://[^\s]+$' and char_length(link_url) <= 300)),
  link_label text not null default '' check (char_length(link_label) <= 18),
  starts_on date,
  ends_on date,
  hidden boolean not null default false,
  created_at timestamptz not null default now(),
  check (starts_on is null or ends_on is null or ends_on >= starts_on)
);
create index if not exists announcements_by_date on public.announcements (created_at desc);

alter table public.announcements enable row level security;
revoke all on public.announcements from anon;
grant select, insert, update, delete on public.announcements to authenticated;

drop policy if exists ann_read on public.announcements;
create policy ann_read on public.announcements for select to authenticated using (public.is_staff() or not hidden);
drop policy if exists ann_coach on public.announcements;
create policy ann_coach on public.announcements for all to authenticated using (public.is_coach()) with check (public.is_coach());

-- Picture bucket: public read (links work in the app), Kwan-only writes, small images only.
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('announcements', 'announcements', true, 1048576, array['image/jpeg', 'image/png', 'image/webp'])
on conflict (id) do nothing;
drop policy if exists ann_img_write on storage.objects;
create policy ann_img_write on storage.objects for all to authenticated
  using (bucket_id = 'announcements' and public.is_coach()) with check (bucket_id = 'announcements' and public.is_coach());
