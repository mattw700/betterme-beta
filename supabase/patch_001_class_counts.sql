-- Patch 001: let clients see how full each class is, without seeing who is booked.
-- Needs approval before it is run (it adds one function to the database).
-- Counts include guests (a guest takes one spot), and only upcoming, uncancelled classes.
create or replace function public.class_counts()
returns table (class_id uuid, booked int)
language sql stable security definer set search_path = public as $$
  select c.id, (count(b.id) + count(b.guest_name))::int
  from classes c left join bookings b on b.class_id = c.id
  where c.cancelled_at is null and c.starts_at >= now() - interval '1 day'
  group by c.id
$$;
revoke all on function public.class_counts() from public, anon;
grant execute on function public.class_counts() to authenticated;
