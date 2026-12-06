-- Undo patch 004. Deletes every saved challenge comment and like. The app then falls back to empty comment lists.
drop function if exists public.delete_challenge_comment(uuid);
drop function if exists public.toggle_comment_like(uuid);
drop function if exists public.post_challenge_comment(uuid, text);
drop function if exists public.challenge_comments(uuid);
drop function if exists public.can_see_challenge_social(uuid);
drop table if exists public.challenge_comment_likes;
drop table if exists public.challenge_comments;
