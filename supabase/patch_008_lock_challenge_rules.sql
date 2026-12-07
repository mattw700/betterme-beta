-- BetterMe Fitness patch 008: a posted challenge's rules can't be changed (stops changing the rules midway).
-- Kwan can still: rename it, change its photo, turn comments on/off, extend the end date, end it early (End now), delete it.
-- Locked after posting: type, "how it works", start date, goal, unit, entry fee, prize, private leaderboard.
-- Enforced in the database, so it holds even if the app is bypassed. Edits made with no signed-in user (SQL editor / dashboard) are not blocked.
-- Rollback: patch_008_rollback.sql

create or replace function public.lock_challenge_rules() returns trigger
language plpgsql set search_path = public as $$
declare today_chi date := (now() at time zone 'America/Chicago')::date;
begin
  if auth.uid() is null then return new; end if;
  if new.type is distinct from old.type or new.description is distinct from old.description
     or new.goal is distinct from old.goal or new.unit is distinct from old.unit
     or new.prize is distinct from old.prize or new.private is distinct from old.private
     or new.entry_fee_cents is distinct from old.entry_fee_cents then
    perform fail('The rules are locked once a challenge is posted. You can change the name, extend the end date, or end it early.');
  end if;
  if new.ends_on < old.ends_on and new.ends_on >= today_chi then
    perform fail('You can extend a challenge or end it early, but not shorten it to a later date.');
  end if;
  if new.ends_on > old.ends_on and old.ends_on < today_chi then
    perform fail('This challenge has ended and can''t be reopened.');
  end if;
  if new.starts_on is distinct from old.starts_on
     and not (new.ends_on < today_chi and new.starts_on = least(old.starts_on, new.ends_on)) then
    perform fail('The start date is locked once a challenge is posted.');
  end if;
  return new;
end $$;
revoke execute on function public.lock_challenge_rules() from public, anon, authenticated;

drop trigger if exists challenges_lock_rules on public.challenges;
create trigger challenges_lock_rules before update on public.challenges
  for each row execute function public.lock_challenge_rules();
