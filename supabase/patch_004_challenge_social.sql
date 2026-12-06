-- BetterMe Fitness patch 004: challenge comments and likes saved to the database.
-- NOT YET APPLIED. Run in the Supabase SQL editor only after Matt approves.
--
-- Rules
--  * Members and Coach Kwan can comment and like. The webmaster (admin) can read comments but never write.
--  * A comment can be deleted by its author or by Coach Kwan.
--  * Private challenges: only people who joined, and Kwan, see or write comments. Others see none.
--  * All reads and writes go through the functions below. The tables have no direct access for anyone signed in or anonymous.
--  * The only personal detail that leaves the database is the commenter's display name (plus their account id,
--    which the leaderboard already shows). No email, phone or photo.

-- 1. Tables (empty, RLS on, no policies = no direct reads or writes)
create table if not exists public.challenge_comments (
  id uuid primary key default gen_random_uuid(),
  challenge_id uuid not null references public.challenges (id) on delete cascade,
  user_id uuid not null references public.profiles (id) on delete cascade,
  body text not null check (char_length(body) between 1 and 300),
  created_at timestamptz not null default now()
);
create index if not exists challenge_comments_by_challenge on public.challenge_comments (challenge_id, created_at desc);
create index if not exists challenge_comments_by_user on public.challenge_comments (user_id, created_at desc);

create table if not exists public.challenge_comment_likes (
  comment_id uuid not null references public.challenge_comments (id) on delete cascade,
  user_id uuid not null references public.profiles (id) on delete cascade,
  created_at timestamptz not null default now(),
  primary key (comment_id, user_id)
);

alter table public.challenge_comments enable row level security;
alter table public.challenge_comment_likes enable row level security;
revoke all on public.challenge_comments from anon, authenticated;
revoke all on public.challenge_comment_likes from anon, authenticated;

-- 2. Who may see a challenge's comments: everyone signed in, except private challenges (joined members and Kwan only)
create or replace function public.can_see_challenge_social(p_challenge uuid) returns boolean
language sql stable security definer set search_path = public as $$
  select auth.uid() is not null and exists (
    select 1 from challenges c where c.id = p_challenge
      and (not c.private or public.is_coach()
           or exists (select 1 from challenge_entries e where e.challenge_id = c.id and e.user_id = auth.uid())))
$$;

-- 3. Read: newest first, up to 200 per challenge. Name only, never email, phone or photo.
create or replace function public.challenge_comments(p_challenge uuid)
returns table (id uuid, user_id uuid, name text, is_coach boolean, body text, created_at timestamptz, likes int, liked boolean)
language sql stable security definer set search_path = public as $$
  select m.id, m.user_id, coalesce(nullif(btrim(p.name), ''), 'A member'), (p.role = 'coach'), m.body, m.created_at,
         (select count(*)::int from challenge_comment_likes l where l.comment_id = m.id),
         exists (select 1 from challenge_comment_likes l where l.comment_id = m.id and l.user_id = auth.uid())
  from challenge_comments m join profiles p on p.id = m.user_id
  where m.challenge_id = p_challenge and public.can_see_challenge_social(p_challenge)
  order by m.created_at desc
  limit 200
$$;

-- 4. Post a comment (members and Kwan; the webmaster is view-only). Max 5 a minute.
create or replace function public.post_challenge_comment(p_challenge uuid, p_body text) returns uuid
language plpgsql security definer set search_path = public as $$
declare t text := btrim(coalesce(p_body, '')); new_id uuid;
begin
  if auth.uid() is null then perform fail('Please sign in.'); end if;
  if my_role() not in ('client', 'coach') then perform fail('Only members and Coach Kwan can comment.'); end if;
  if not can_see_challenge_social(p_challenge) then perform fail('That challenge isn''t available.'); end if;
  if t = '' then perform fail('Write a comment first.'); end if;
  if char_length(t) > 300 then perform fail('Comments can be up to 300 characters.'); end if;
  if (select count(*) from challenge_comments where user_id = auth.uid() and created_at > now() - interval '1 minute') >= 5 then
    perform fail('Slow down a little. Try again in a minute.');
  end if;
  insert into challenge_comments (challenge_id, user_id, body) values (p_challenge, auth.uid(), t) returning id into new_id;
  return new_id;
end $$;

-- 5. Like or unlike (toggle). Returns the new state and count.
create or replace function public.toggle_comment_like(p_comment uuid) returns json
language plpgsql security definer set search_path = public as $$
declare ch uuid; now_liked boolean; n int;
begin
  if auth.uid() is null then perform fail('Please sign in.'); end if;
  if my_role() not in ('client', 'coach') then perform fail('Only members and Coach Kwan can like comments.'); end if;
  select challenge_id into ch from challenge_comments where id = p_comment;
  if not found or not can_see_challenge_social(ch) then perform fail('That comment is gone.'); end if;
  if exists (select 1 from challenge_comment_likes where comment_id = p_comment and user_id = auth.uid()) then
    delete from challenge_comment_likes where comment_id = p_comment and user_id = auth.uid(); now_liked := false;
  else
    insert into challenge_comment_likes (comment_id, user_id) values (p_comment, auth.uid()) on conflict do nothing; now_liked := true;
  end if;
  select count(*)::int into n from challenge_comment_likes where comment_id = p_comment;
  return json_build_object('liked', now_liked, 'likes', n);
end $$;

-- 6. Delete: the author, or Coach Kwan
create or replace function public.delete_challenge_comment(p_comment uuid) returns void
language plpgsql security definer set search_path = public as $$
begin
  if auth.uid() is null then perform fail('Please sign in.'); end if;
  delete from challenge_comments where id = p_comment and (user_id = auth.uid() or is_coach());
  if not found then perform fail('You can only delete your own comments.'); end if;
end $$;

-- 7. Lock down: only signed-in users may call the four public functions; the helper is internal.
revoke execute on function public.can_see_challenge_social(uuid) from public, anon, authenticated;
revoke execute on function public.challenge_comments(uuid) from public, anon;
revoke execute on function public.post_challenge_comment(uuid, text) from public, anon;
revoke execute on function public.toggle_comment_like(uuid) from public, anon;
revoke execute on function public.delete_challenge_comment(uuid) from public, anon;
grant execute on function public.challenge_comments(uuid), public.post_challenge_comment(uuid, text),
  public.toggle_comment_like(uuid), public.delete_challenge_comment(uuid) to authenticated;
