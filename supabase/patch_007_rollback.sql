-- Undo patch 007. Restores the patch 004 versions of the two comment functions.
drop function if exists public.add_classes(text, timestamptz[], int, uuid, text);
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
alter table public.challenges drop column if exists comments_off;
