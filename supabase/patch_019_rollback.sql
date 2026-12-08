-- rollback for patch_019 (ClassPass riders)
drop function if exists public.classpass_dismiss(uuid);
drop function if exists public.classpass_assign(uuid, uuid);
drop function if exists public.classpass_review_list();
drop function if exists public.classpass_riders_list();
drop function if exists public.classpass_apply(text, text, text, text, text, timestamp, text, text, text);
drop function if exists public.classpass_member(text, text);
drop table if exists public.classpass_inbox;
drop table if exists public.classpass_riders;
-- put class_counts back to patch_001
create or replace function public.class_counts()
returns table (class_id uuid, booked int)
language sql stable security definer set search_path = public as $$
  select c.id, (count(b.id) + count(b.guest_name))::int
  from classes c left join bookings b on b.class_id = c.id
  where c.cancelled_at is null and c.starts_at >= now() - interval '1 day'
  group by c.id
$$;
