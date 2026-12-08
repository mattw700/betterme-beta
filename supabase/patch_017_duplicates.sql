-- patch_017: duplicate accounts and email mix-ups.
-- Run in Supabase > SQL Editor. Rollback: patch_017_rollback.sql. No drop statements.
--
--  1. merge_members(from, to): coach only. Moves everything from a duplicate ACCOUNT onto the one you keep
--     (bookings, plans, credits, challenges, comments, waiver signatures, notices, reminders, push devices, shared
--     credits, discounts, purchases), fills blank profile fields, then deletes the duplicate login. Refuses staff accounts
--     and refuses if both are the same person row. Writes a line to merge_log.
--  2. link_pending_to_account(email, to): coach/webmaster. A member Kwan added by one email, who signed up with another:
--     copies the waiting details (name, phone, gender, since, Founder / paid-through) onto the real account, removes the waiting row.
--  3. change_imported_email(old, new): coach/webmaster. Fix a typo in a waiting member's email.
--  4. Changing a login email to one that Kwan had added/imported now picks up the waiting membership (same as a first sign-in).

create table if not exists public.merge_log (
  id bigserial primary key,
  at timestamptz not null default now(),
  by_user uuid,
  kept_id uuid,
  removed_id uuid,
  removed_name text,
  removed_email text,
  moved jsonb
);
alter table public.merge_log enable row level security;
revoke all on public.merge_log from anon, authenticated;

create or replace function public.merge_members(p_from uuid, p_to uuid) returns jsonb
language plpgsql security definer set search_path = public as $$
declare f profiles; t profiles; mv jsonb := '{}'::jsonb; n int;
begin
  if public.my_role() <> 'coach' then raise exception 'only the coach can merge accounts'; end if;
  if p_from is null or p_to is null or p_from = p_to then raise exception 'pick two different accounts'; end if;
  select * into f from profiles where id = p_from;
  select * into t from profiles where id = p_to;
  if f.id is null or t.id is null then raise exception 'account not found'; end if;
  if f.role <> 'client' or t.role <> 'client' or coalesce(f.super_user, false) or coalesce(t.super_user, false) then
    raise exception 'staff accounts cannot be merged'; end if;

  -- bookings: if both are booked into the same class keep one
  delete from bookings b where b.user_id = p_from and exists (select 1 from bookings x where x.class_id = b.class_id and x.user_id = p_to);
  update bookings set user_id = p_to where user_id = p_from; get diagnostics n = row_count; mv := mv || jsonb_build_object('bookings', n);
  update plans set user_id = p_to where user_id = p_from; get diagnostics n = row_count; mv := mv || jsonb_build_object('plans', n);
  update plan_gifts set user_id = p_to where user_id = p_from;
  update purchases set user_id = p_to where user_id = p_from;
  update signatures set user_id = p_to where user_id = p_from; get diagnostics n = row_count; mv := mv || jsonb_build_object('signatures', n);
  update notices set to_user = p_to where to_user = p_from;
  update guest_waivers set host_id = p_to where host_id = p_from;
  update push_subscriptions set user_id = p_to where user_id = p_from;

  delete from challenge_entries e where e.user_id = p_from and exists (select 1 from challenge_entries x where x.challenge_id = e.challenge_id and x.user_id = p_to);
  update challenge_entries set user_id = p_to where user_id = p_from;
  delete from challenge_payments e where e.user_id = p_from and exists (select 1 from challenge_payments x where x.challenge_id = e.challenge_id and x.user_id = p_to);
  update challenge_payments set user_id = p_to where user_id = p_from;
  update challenge_comments set user_id = p_to where user_id = p_from;
  delete from challenge_comment_likes e where e.user_id = p_from and exists (select 1 from challenge_comment_likes x where x.comment_id = e.comment_id and x.user_id = p_to);
  update challenge_comment_likes set user_id = p_to where user_id = p_from;
  delete from class_reminders e where e.user_id = p_from and exists (select 1 from class_reminders x where x.class_id = e.class_id and x.user_id = p_to);
  update class_reminders set user_id = p_to where user_id = p_from;
  delete from promo_redemptions e where e.user_id = p_from and exists (select 1 from promo_redemptions x where x.promo_id = e.promo_id and x.user_id = p_to);
  update promo_redemptions set user_id = p_to where user_id = p_from;

  -- one row per person: keep the kept account's
  delete from member_discounts where user_id = p_from and exists (select 1 from member_discounts where user_id = p_to);
  update member_discounts set user_id = p_to where user_id = p_from;
  delete from notice_prefs where user_id = p_from and exists (select 1 from notice_prefs where user_id = p_to);
  update notice_prefs set user_id = p_to where user_id = p_from;

  -- shared credits: drop anything that would point at themselves or repeat
  delete from credit_shares where (owner_id = p_from and friend_id = p_to) or (owner_id = p_to and friend_id = p_from);
  delete from credit_shares s where s.owner_id = p_from and exists (select 1 from credit_shares x where x.owner_id = p_to and x.friend_id = s.friend_id);
  delete from credit_shares s where s.friend_id = p_from and exists (select 1 from credit_shares x where x.friend_id = p_to and x.owner_id = s.owner_id);
  update credit_shares set owner_id = p_to where owner_id = p_from;
  update credit_shares set friend_id = p_to where friend_id = p_from;

  update profiles set
    name = case when btrim(name) = '' then f.name else name end,
    phone = case when btrim(phone) = '' then f.phone else phone end,
    gender = case when gender = '' then f.gender else gender end,
    avatar = coalesce(avatar, f.avatar),
    imported = coalesce(imported, f.imported),
    member_since = least(coalesce(member_since, f.member_since), coalesce(f.member_since, member_since))
  where id = p_to;

  insert into merge_log (by_user, kept_id, removed_id, removed_name, removed_email, moved)
    values (auth.uid(), p_to, p_from, f.name, f.email, mv);
  -- removing the login removes the duplicate profile (anything left on it cascades away)
  delete from auth.users where id = p_from;
  return mv;
end $$;

create or replace function public.link_pending_to_account(p_email text, p_to uuid) returns void
language plpgsql security definer set search_path = public as $$
declare m imported_members; t date; since date; renew date; acct profiles;
begin
  if not public.is_staff() then raise exception 'not allowed'; end if;
  select * into m from imported_members where email = lower(btrim(p_email));
  if not found then raise exception 'waiting member not found'; end if;
  select * into acct from profiles where id = p_to and role = 'client';
  if not found then raise exception 'account not found'; end if;
  update profiles set
    name = case when btrim(name) = '' then m.name else name end,
    phone = case when btrim(phone) = '' then m.phone else phone end,
    gender = case when gender = '' then m.gender else gender end,
    member_since = coalesce(member_since, m.member_since),
    imported = coalesce(imported, 'vagaro')
  where id = p_to;
  t := (now() at time zone 'America/Chicago')::date;
  if not exists (select 1 from plans where user_id = p_to and ends_on >= t) then
    if m.paid_through is not null or m.due_now then
      insert into plans (user_id, plan_id, starts_on, ends_on, credits, granted_by, billing)
      values (p_to, 'founder', t, case when m.due_now then t - 1 else greatest(m.paid_through, t) end, null, 'coach', 'manual');
    elsif m.founder then
      since := coalesce(m.member_since, t);
      renew := since + 30 * greatest(1, ceil((t - since) / 30.0)::int);
      insert into plans (user_id, plan_id, starts_on, ends_on, granted_by) values (p_to, 'founder', renew - 30, renew, 'vagaro-import');
    end if;
  end if;
  delete from imported_members where email = m.email;
end $$;

create or replace function public.change_imported_email(p_old text, p_new text) returns void
language plpgsql security definer set search_path = public as $$
declare v_old text := lower(btrim(coalesce(p_old, ''))); v_new text := lower(btrim(coalesce(p_new, '')));
begin
  if not public.is_staff() then raise exception 'not allowed'; end if;
  if v_new !~ '^[^@\s]+@[^@\s]+\.[^@\s]+$' or char_length(v_new) > 254 then raise exception 'that email does not look right'; end if;
  if exists (select 1 from profiles where lower(btrim(email)) = v_new) or exists (select 1 from imported_members where email = v_new) then
    raise exception 'that email already belongs to someone in Members'; end if;
  update imported_members set email = v_new where email = v_old;
  if not found then raise exception 'waiting member not found'; end if;
  delete from welcome_log where email = v_old;
end $$;

-- A member who changes their login email to one Kwan had added/imported gets that membership, like a first sign-in.
drop trigger if exists on_profile_email_claim_imported on public.profiles;
create trigger on_profile_email_claim_imported after update of email on public.profiles
  for each row when (old.email is distinct from new.email) execute function public.claim_imported_member();

revoke all on function public.merge_members(uuid, uuid), public.link_pending_to_account(text, uuid), public.change_imported_email(text, text) from public, anon;
grant execute on function public.merge_members(uuid, uuid), public.link_pending_to_account(text, uuid), public.change_imported_email(text, text) to authenticated;
