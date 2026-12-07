-- BetterMe Fitness patch 007: add several classes at once, and let Kwan turn comments off per challenge.
-- Rollback: patch_007_rollback.sql

-- 1. Challenges get a "comments off" switch. Off: nobody can post, and members see no comments (Kwan still sees them to moderate).
alter table public.challenges add column if not exists comments_off boolean not null default false;

create or replace function public.challenge_comments(p_challenge uuid)
returns table (id uuid, user_id uuid, name text, is_coach boolean, body text, created_at timestamptz, likes int, liked boolean)
language sql stable security definer set search_path = public as $$
  select m.id, m.user_id, coalesce(nullif(btrim(p.name), ''), 'A member'), (p.role = 'coach'), m.body, m.created_at,
         (select count(*)::int from challenge_comment_likes l where l.comment_id = m.id),
         exists (select 1 from challenge_comment_likes l where l.comment_id = m.id and l.user_id = auth.uid())
  from challenge_comments m join profiles p on p.id = m.user_id
  where m.challenge_id = p_challenge and public.can_see_challenge_social(p_challenge)
    and (public.is_coach() or not exists (select 1 from challenges c where c.id = p_challenge and c.comments_off))
  order by m.created_at desc
  limit 200
$$;

create or replace function public.post_challenge_comment(p_challenge uuid, p_body text) returns uuid
language plpgsql security definer set search_path = public as $$
declare t text := btrim(coalesce(p_body, '')); new_id uuid;
begin
  if auth.uid() is null then perform fail('Please sign in.'); end if;
  if my_role() not in ('client', 'coach') then perform fail('Only members and Coach Kwan can comment.'); end if;
  if not can_see_challenge_social(p_challenge) then perform fail('That challenge isn''t available.'); end if;
  if exists (select 1 from challenges where id = p_challenge and comments_off) then perform fail('Comments are turned off for this challenge.'); end if;
  if t = '' then perform fail('Write a comment first.'); end if;
  if char_length(t) > 300 then perform fail('Comments can be up to 300 characters.'); end if;
  if (select count(*) from challenge_comments where user_id = auth.uid() and created_at > now() - interval '1 minute') >= 5 then
    perform fail('Slow down a little. Try again in a minute.');
  end if;
  insert into challenge_comments (challenge_id, user_id, body) values (p_challenge, auth.uid(), t) returning id into new_id;
  return new_id;
end $$;

-- 2. Add many classes in one go (any set of days across several weeks). Kwan gets one alert when the webmaster adds them.
create or replace function public.add_classes(p_name text, p_starts timestamptz[], p_cap int, p_location uuid default null, p_note text default null)
returns int language plpgsql security definer set search_path = public as $$
declare s timestamptz; n int := coalesce(array_length(p_starts, 1), 0); loc text;
begin
  if not is_staff() then perform fail('Only Coach Kwan or the webmaster can add classes.'); end if;
  if coalesce(trim(p_name), '') = '' then perform fail('Give the class a name.'); end if;
  if n = 0 then perform fail('Pick at least one day.'); end if;
  if n > 100 then perform fail('That is too many classes at once.'); end if;
  if p_cap is null or p_cap < 1 or p_cap > 60 then perform fail('Spots must be 1 to 60.'); end if;
  foreach s in array p_starts loop
    if s < now() then perform fail('Pick a time in the future.'); end if;
    insert into classes (starts_at, name, cap, location_id, note, created_by)
    values (s, trim(p_name), p_cap, coalesce(p_location, (select id from locations where is_main limit 1)), nullif(left(trim(p_note), 120), ''), auth.uid());
  end loop;
  if my_role() = 'admin' then
    select name into loc from locations where id = coalesce(p_location, (select id from locations where is_main limit 1));
    perform notify(coach_id(), 'class', 'Your webmaster added ' || trim(p_name) || ' at ' || coalesce(loc, 'the studio') || ', ' ||
      to_char((select min(x) from unnest(p_starts) x) at time zone 'America/Chicago', 'Dy, Mon FMDD at FMHH12:MI AM') || case when n > 1 then ', ' || n || ' classes in all.' else '.' end || ' Only you can cancel it.');
  end if;
  return n;
end $$;
revoke execute on function public.add_classes(text, timestamptz[], int, uuid, text) from public, anon;
grant execute on function public.add_classes(text, timestamptz[], int, uuid, text) to authenticated;
