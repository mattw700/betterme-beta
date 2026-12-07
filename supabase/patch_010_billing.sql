-- patch_010: coach-applied memberships with a paid-through date, "payment due" alerts, shared class credits, promo codes.
-- Run in Supabase > SQL Editor. Rollback: patch_010_rollback.sql. Does not touch purchases or Stripe data.
--
-- How it works
--  * Kwan applies a Founder Membership to a member with a "paid through" date (for Vagaro movers) or "payment due now".
--    The member can book up to the paid-through date (the existing plans.ends_on rule). After it, booking stops and the
--    member is "payment due" until a real payment (Stripe) creates a new membership row.
--  * A daily job tells Kwan (alert + push) and the member once when a membership lapses unpaid.
--  * A member can share their own package credits with a friend who has an account.
--  * Promo codes (percent or dollar off) live in a table only Kwan can change; checkout reads them server-side.

-- 1. plans: mark coach-applied rows
alter table public.plans add column if not exists billing text check (billing is null or billing = 'manual');
alter table public.plans add column if not exists due_notified boolean not null default false;

-- 2. Who is overdue (a coach-applied membership that lapsed with no active membership since)
create or replace function public.lapsed_manual() returns setof public.plans
language sql stable security definer set search_path = public as $$
  select p.* from plans p
  where p.billing = 'manual' and p.plan_id = 'founder'
    and p.ends_on < (now() at time zone 'America/Chicago')::date
    and not exists (select 1 from plans q where q.user_id = p.user_id and q.plan_id = 'founder'
                      and q.ends_on >= (now() at time zone 'America/Chicago')::date)
    and p.created_at = (select max(r.created_at) from plans r where r.user_id = p.user_id and r.plan_id = 'founder')
$$;
revoke all on function public.lapsed_manual() from public, anon, authenticated;

create or replace function public.payment_due() returns table (user_id uuid, name text, email text, phone text, due_on date)
language plpgsql stable security definer set search_path = public as $$
begin
  if not is_coach() then perform fail('Only Coach Kwan can see this.'); end if;
  return query select l.user_id, pr.name, pr.email, pr.phone, l.ends_on + 1 from lapsed_manual() l join profiles pr on pr.id = l.user_id order by l.ends_on;
end $$;
grant execute on function public.payment_due() to authenticated;

-- The member's own check: returns the date payment was due, or null.
create or replace function public.my_payment_due() returns date
language sql stable security definer set search_path = public as $$
  select ends_on + 1 from lapsed_manual() where user_id = auth.uid() limit 1
$$;
grant execute on function public.my_payment_due() to authenticated;

-- 3. Kwan applies a membership. p_due_now = true means "must pay before booking"; otherwise paid through p_paid_through.
create or replace function public.coach_apply_membership(p_user uuid, p_paid_through date, p_due_now boolean default false) returns json
language plpgsql security definer set search_path = public as $$
declare today date := (now() at time zone 'America/Chicago')::date; e date; who text;
begin
  if not is_coach() then perform fail('Only Coach Kwan can do that.'); end if;
  if not exists (select 1 from profiles where id = p_user and role = 'client') then perform fail('Pick a member.'); end if;
  if exists (select 1 from plans where user_id = p_user and plan_id = 'founder' and ends_on >= today and (billing is null or billing = 'manual') and not p_due_now) then
    perform fail('That member already has an active membership. End it first to change the date.');
  end if;
  if p_due_now then e := today - 1;
  else
    if p_paid_through is null or p_paid_through < today then perform fail('Pick a paid-through date of today or later.'); end if;
    if p_paid_through > today + 62 then perform fail('Paid-through date can be at most 2 months out.'); end if;
    e := p_paid_through;
  end if;
  update plans set ends_on = least(ends_on, today - 1), billing = null where user_id = p_user and plan_id = 'founder' and billing = 'manual' and ends_on >= today;
  insert into plans (user_id, plan_id, starts_on, ends_on, credits, granted_by, billing) values (p_user, 'founder', today, e, null, 'coach', 'manual');
  select name into who from profiles where id = p_user;
  perform notify(p_user, 'plan', case when p_due_now then 'Coach Kwan set up your Founder Membership. Pay in the Shop to start booking classes.'
                                      else 'Coach Kwan set up your Founder Membership. You can book classes through ' || to_char(e, 'FMMon FMDD') || '. Payment is due after that.' end);
  return json_build_object('ok', true, 'ends_on', e, 'due_now', p_due_now);
end $$;
grant execute on function public.coach_apply_membership(uuid, date, boolean) to authenticated;

-- Ending a plan: clears the coach-applied flag. p_cancel_future = true also cancels the member's upcoming classes
-- (spots reopen, class credits go back on the plan row, the member is told). Kwan chooses in the app; the default keeps them.
drop function if exists public.coach_end_plan(uuid);
create or replace function public.coach_end_plan(p_user uuid, p_cancel_future boolean default false) returns int
language plpgsql security definer set search_path = public as $$
declare t date := (now() at time zone 'America/Chicago')::date; b record; n int := 0; names text := '';
begin
  if not is_coach() then perform fail('Only Coach Kwan can do that.'); end if;
  update plans set ends_on = t - 1, billing = null where user_id = p_user and ends_on >= t;
  update plans set billing = null where user_id = p_user and billing = 'manual';
  if p_cancel_future then
    for b in select bk.id, bk.via, bk.plan_row, c.name, c.starts_at from bookings bk join classes c on c.id = bk.class_id
             where bk.user_id = p_user and c.starts_at > now() order by c.starts_at loop
      delete from bookings where id = b.id;
      if b.via = 'credit' and b.plan_row is not null then update plans set credits = credits + 1 where id = b.plan_row; end if;
      names := names || case when n > 0 then ', ' else '' end || b.name || ' ' || to_char(b.starts_at at time zone 'America/Chicago', 'FMMon FMDD FMHH12:MI AM');
      n := n + 1;
    end loop;
    if n > 0 then perform notify(p_user, 'classmove', 'Coach Kwan cancelled your upcoming ' || case when n = 1 then 'class' else 'classes' end || ' because your plan ended: ' || names || '.'); end if;
  end if;
  return n;
end $$;
revoke all on function public.coach_end_plan(uuid, boolean) from public, anon;
grant execute on function public.coach_end_plan(uuid, boolean) to authenticated;

-- 4. Daily job: tell Kwan and the member once when a coach-applied membership lapses unpaid.
create or replace function public.flag_payment_due() returns int
language plpgsql security definer set search_path = public as $$
declare r record; n int := 0;
begin
  for r in select l.id, l.user_id, pr.name from lapsed_manual() l join profiles pr on pr.id = l.user_id where not l.due_notified loop
    update plans set due_notified = true where id = r.id;
    perform notify(coach_id(), 'due', r.name || ' needs to pay for their membership. They can''t book until they do. Follow up with them.', json_build_object('user', r.user_id)::jsonb);
    perform notify(r.user_id, 'due', 'Your membership payment is due. Open the Shop to pay and keep booking classes.');
    n := n + 1;
  end loop;
  return n;
end $$;
revoke all on function public.flag_payment_due() from public, anon, authenticated;
grant execute on function public.flag_payment_due() to service_role;

-- 5. Shared class credits: a member shares their OWN package credits with a friend who has an account.
--    The owner adds the friend by email and can stop sharing any time. The friend books normally (the waiver check
--    in book_class still applies, so they have signed the waiver) and each class uses one of the owner's credits.
create table if not exists public.credit_shares (
  owner_id uuid not null references public.profiles (id) on delete cascade,
  friend_id uuid not null references public.profiles (id) on delete cascade,
  created_at timestamptz not null default now(),
  primary key (owner_id, friend_id),
  check (owner_id <> friend_id)
);
alter table public.credit_shares enable row level security;
drop policy if exists credit_shares_read on public.credit_shares;
create policy credit_shares_read on public.credit_shares for select to authenticated using (owner_id = auth.uid() or friend_id = auth.uid() or public.is_coach());
revoke all on public.credit_shares from anon, authenticated;
grant select on public.credit_shares to authenticated;

create or replace function public.share_credits(p_email text) returns text
language plpgsql security definer set search_path = public as $$
declare f profiles; me_name text;
begin
  if auth.uid() is null then perform fail('Please sign in.'); end if;
  if not exists (select 1 from plans where user_id = auth.uid() and plan_id not in ('founder', 'trial') and coalesce(credits, 0) > 0
                   and ends_on >= (now() at time zone 'America/Chicago')::date) then
    perform fail('You need a class package with classes left to share.');
  end if;
  select * into f from profiles where lower(email) = lower(trim(coalesce(p_email, ''))) and role = 'client';
  if not found then perform fail('We don''t see an account for that email. Ask your friend to create an account first, then add them.'); end if;
  if f.id = auth.uid() then perform fail('That''s your own email.'); end if;
  if (select count(*) from credit_shares where owner_id = auth.uid()) >= 10 then perform fail('You can share with up to 10 people.'); end if;
  insert into credit_shares (owner_id, friend_id) values (auth.uid(), f.id) on conflict do nothing;
  select name into me_name from profiles where id = auth.uid();
  perform notify(f.id, 'share', me_name || ' shared their class credits with you. Book a class to use them.');
  return f.name;
end $$;
create or replace function public.unshare_credits(p_friend uuid) returns void
language plpgsql security definer set search_path = public as $$
begin
  if auth.uid() is null then perform fail('Please sign in.'); end if;
  delete from credit_shares where owner_id = auth.uid() and friend_id = p_friend;
end $$;
-- Who I share with (dir 'out') and who shares with me (dir 'in', with the owner's classes left)
create or replace function public.my_credit_shares() returns table (dir text, other_id uuid, other_name text, other_email text, credits int)
language sql stable security definer set search_path = public as $$
  select 'out', s.friend_id, p.name, p.email, null::int from credit_shares s join profiles p on p.id = s.friend_id where s.owner_id = auth.uid()
  union all
  select 'in', s.owner_id, p.name, p.email,
    (select coalesce(sum(pl.credits), 0)::int from plans pl where pl.user_id = s.owner_id and pl.plan_id not in ('founder', 'trial') and pl.ends_on >= (now() at time zone 'America/Chicago')::date)
  from credit_shares s join profiles p on p.id = s.owner_id where s.friend_id = auth.uid()
$$;
revoke all on function public.share_credits(text), public.unshare_credits(uuid), public.my_credit_shares() from public, anon;
grant execute on function public.share_credits(text), public.unshare_credits(uuid), public.my_credit_shares() to authenticated;

-- book_class: same as patch_003 plus (a) draw from a friend's shared credits when you have none, (b) a clear "payment due" message.
create or replace function public.book_class(p_class uuid) returns json
language plpgsql security definer set search_path = public as $$
declare c classes; d date; pl plans; v text; n int; who text; own uuid; have boolean;
begin
  if auth.uid() is null then perform fail('Please sign in.'); end if;
  select * into c from classes where id = p_class for update;
  if not found or c.cancelled_at is not null then perform fail('That class is no longer on the schedule.'); end if;
  if c.starts_at <= now() then perform fail('That class has already started.'); end if;
  d := class_day(c);
  if d - (now() at time zone 'America/Chicago')::date >= (rule('ahead'))::text::int then perform fail('Classes open for booking ' || (rule('ahead') #>> '{}') || ' days ahead.'); end if;
  if not has_signed(auth.uid()) then perform fail('Please sign the waiver and terms first.'); end if;
  if exists (select 1 from bookings where class_id = p_class and user_id = auth.uid()) then perform fail('You''re already booked.'); end if;
  select count(*) + count(guest_name) into n from bookings where class_id = p_class;
  if n >= c.cap then perform fail('That class is full.'); end if;
  select * into pl from plans where user_id = auth.uid() and starts_on <= d and ends_on >= d
    -- an active Founder Membership covers weekdays; gifted or bought classes are a separate row and are used on weekends
    order by case when plan_id = 'founder' and extract(dow from d) between 1 and 5 then 0
                  when plan_id <> 'founder' and (plan_id = 'trial' or coalesce(credits, 0) > 0) then 1 else 2 end, created_at desc limit 1;
  have := found;
  if not have or (pl.plan_id not in ('founder', 'trial') and coalesce(pl.credits, 0) <= 0) then
    select p.* into pl from plans p join credit_shares s on s.owner_id = p.user_id
      where s.friend_id = auth.uid() and p.plan_id not in ('founder', 'trial') and coalesce(p.credits, 0) > 0 and p.starts_on <= d and p.ends_on >= d
      order by p.ends_on, p.created_at limit 1 for update of p;
    if found then
      own := pl.user_id;
      update plans set credits = credits - 1 where id = pl.id;
      insert into bookings (class_id, user_id, plan_row, via) values (p_class, auth.uid(), pl.id, 'credit');
      select name into who from profiles where id = auth.uid();
      perform notify(coach_id(), 'book', who || ' booked ' || c.name || ', ' || to_char(c.starts_at at time zone 'America/Chicago', 'Dy, Mon FMDD FMHH12:MI AM') || ' (shared credits).', json_build_object('class', c.id)::jsonb);
      perform notify(own, 'share', who || ' booked ' || c.name || ' with your shared credits. ' || (pl.credits - 1) || ' left.');
      if wants_notice(auth.uid(), 'confirm') then
        perform notify(auth.uid(), 'bookconf', 'You''re booked: ' || c.name || ', ' || to_char(c.starts_at at time zone 'America/Chicago', 'Dy, Mon FMDD FMHH12:MI AM') || '.', json_build_object('class', c.id)::jsonb);
      end if;
      return json_build_object('ok', true, 'via', 'credit');
    end if;
  end if;
  if not have then
    if my_payment_due() is not null then perform fail('Your membership payment is due. Open the Shop to pay, then you can book again.'); end if;
    perform fail('Get a membership or class package to book.');
  end if;
  if pl.plan_id = 'founder' then
    if extract(dow from d) in (0, 6) then perform fail('Founder Membership covers Monday to Friday classes. Use a package for weekends.'); end if;
    v := 'member';
  elsif pl.plan_id = 'trial' then v := 'member';
  else
    if coalesce(pl.credits, 0) <= 0 then perform fail('No classes left on your package.'); end if;
    update plans set credits = credits - 1 where id = pl.id; v := 'credit';
  end if;
  insert into bookings (class_id, user_id, plan_row, via) values (p_class, auth.uid(), pl.id, v);
  select name into who from profiles where id = auth.uid();
  perform notify(coach_id(), 'book', who || ' booked ' || c.name || ', ' || to_char(c.starts_at at time zone 'America/Chicago', 'Dy, Mon FMDD FMHH12:MI AM') || '.', json_build_object('class', c.id)::jsonb);
  if wants_notice(auth.uid(), 'confirm') then
    perform notify(auth.uid(), 'bookconf', 'You''re booked: ' || c.name || ', ' || to_char(c.starts_at at time zone 'America/Chicago', 'Dy, Mon FMDD FMHH12:MI AM') || '.', json_build_object('class', c.id)::jsonb);
  end if;
  return json_build_object('ok', true, 'via', v);
end $$;

-- 6. Promo codes. Only Kwan reads or changes them; checkout (an edge function with the service key) applies them.
create table if not exists public.promos (
  id uuid primary key default gen_random_uuid(),
  code text not null unique check (code = upper(code) and code ~ '^[A-Z0-9]{3,20}$'),
  percent_off int check (percent_off between 1 and 100),
  amount_off_cents int check (amount_off_cents > 0),
  credits_off int check (credits_off between 1 and 50),     -- free class credits instead of a price discount
  expires_on date,
  max_uses int check (max_uses is null or max_uses > 0),
  uses int not null default 0,
  active boolean not null default true,
  created_at timestamptz not null default now(),
  check (num_nonnulls(percent_off, amount_off_cents, credits_off) = 1)
);
create table if not exists public.promo_redemptions (
  promo_id uuid not null references public.promos (id) on delete cascade,
  user_id uuid not null references public.profiles (id) on delete cascade,
  created_at timestamptz not null default now(),
  primary key (promo_id, user_id)
);
alter table public.promo_redemptions enable row level security;
revoke all on public.promo_redemptions from anon, authenticated;
alter table public.promos enable row level security;
drop policy if exists promos_coach on public.promos;
create policy promos_coach on public.promos for select to authenticated using (public.is_coach());
revoke all on public.promos from anon, authenticated;
grant select on public.promos to authenticated;

create or replace function public.coach_save_promo(p_id uuid, p_code text, p_percent int, p_amount_cents int, p_credits int, p_expires date, p_max_uses int, p_active boolean) returns uuid
language plpgsql security definer set search_path = public as $$
declare k text := upper(trim(coalesce(p_code, ''))); rid uuid;
begin
  if not is_coach() then perform fail('Only Coach Kwan can do that.'); end if;
  if k !~ '^[A-Z0-9]{3,20}$' then perform fail('Codes are 3 to 20 letters or numbers.'); end if;
  if num_nonnulls(p_percent, p_amount_cents, p_credits) <> 1 then perform fail('Choose one: percent off, dollars off, or free classes.'); end if;
  if p_credits is not null and p_credits not between 1 and 50 then perform fail('Free classes: 1 to 50.'); end if;
  if p_percent is not null and p_percent not between 1 and 100 then perform fail('Percent off is 1 to 100.'); end if;
  if p_amount_cents is not null and p_amount_cents <= 0 then perform fail('Enter a dollar amount over $0.'); end if;
  if p_id is null then
    insert into promos (code, percent_off, amount_off_cents, credits_off, expires_on, max_uses, active) values (k, p_percent, p_amount_cents, p_credits, p_expires, p_max_uses, coalesce(p_active, true)) returning id into rid;
  else
    update promos set code = k, percent_off = p_percent, amount_off_cents = p_amount_cents, credits_off = p_credits, expires_on = p_expires, max_uses = p_max_uses, active = coalesce(p_active, true) where id = p_id returning id into rid;
    if rid is null then perform fail('That code no longer exists.'); end if;
  end if;
  return rid;
exception when unique_violation then perform fail('That code already exists.'); return null;
end $$;
-- Delete a promo; one that was already used is switched off instead so history stays.
create or replace function public.coach_delete_promo(p_id uuid) returns text
language plpgsql security definer set search_path = public as $$
declare u int;
begin
  if not is_coach() then perform fail('Only Coach Kwan can do that.'); end if;
  select uses into u from promos where id = p_id;
  if not found then return 'gone'; end if;
  if u > 0 then update promos set active = false where id = p_id; return 'deactivated'; end if;
  delete from promos where id = p_id; return 'deleted';
end $$;
revoke all on function public.coach_save_promo(uuid, text, int, int, int, date, int, boolean), public.coach_delete_promo(uuid) from public, anon;
grant execute on function public.coach_save_promo(uuid, text, int, int, int, date, int, boolean), public.coach_delete_promo(uuid) to authenticated;

-- Used by the checkout function (service role): validates a code and returns its discount, or an error message.
create or replace function public.check_promo(p_code text) returns json
language plpgsql security definer set search_path = public as $$
declare p promos;
begin
  select * into p from promos where code = upper(trim(coalesce(p_code, '')));
  if not found or not p.active then return json_build_object('ok', false, 'error', 'That code isn''t valid.'); end if;
  if p.expires_on is not null and p.expires_on < (now() at time zone 'America/Chicago')::date then return json_build_object('ok', false, 'error', 'That code has expired.'); end if;
  if p.max_uses is not null and p.uses >= p.max_uses then return json_build_object('ok', false, 'error', 'That code has been used up.'); end if;
  return json_build_object('ok', true, 'id', p.id, 'percent_off', p.percent_off, 'amount_off_cents', p.amount_off_cents, 'credits_off', p.credits_off);
end $$;
create or replace function public.redeem_promo(p_id uuid) returns void
language sql security definer set search_path = public as $$ update promos set uses = uses + 1 where id = p_id $$;
revoke all on function public.check_promo(text), public.redeem_promo(uuid) from public, anon, authenticated;
grant execute on function public.check_promo(text), public.redeem_promo(uuid) to service_role;

-- A member types a code that gives free class credits (percent / dollar codes are applied at checkout instead).
-- Credits go on the member's current class package, or on a new one valid for the usual credit period. One use per member.
create or replace function public.redeem_credit_code(p_code text) returns json
language plpgsql security definer set search_path = public as $$
declare p promos; today date := (now() at time zone 'America/Chicago')::date; e date; ce jsonb; carry plans; who text;
begin
  if auth.uid() is null then perform fail('Please sign in.'); end if;
  select * into p from promos where code = upper(trim(coalesce(p_code, ''))) for update;
  if not found or not p.active then perform fail('That code isn''t valid.'); end if;
  if p.credits_off is null then perform fail('That code is applied at checkout when you buy.'); end if;
  if p.expires_on is not null and p.expires_on < today then perform fail('That code has expired.'); end if;
  if p.max_uses is not null and p.uses >= p.max_uses then perform fail('That code has been used up.'); end if;
  insert into promo_redemptions (promo_id, user_id) values (p.id, auth.uid()) on conflict do nothing;
  if not found then perform fail('You already used that code.'); end if;
  update promos set uses = uses + 1 where id = p.id;
  select * into carry from plans where user_id = auth.uid() and plan_id not in ('founder', 'trial') and credits > 0 and ends_on >= today order by created_at desc limit 1;
  if found then
    update plans set credits = credits + p.credits_off where id = carry.id;
  else
    ce := rule('credit');
    e := case when ce #>> '{}' = 'never' then date '9999-12-31'
              when ce #>> '{}' = 'vagaro' then (today + interval '1 month - 1 day')::date
              else today + (ce #>> '{}')::int - 1 end;
    insert into plans (user_id, plan_id, starts_on, ends_on, credits, granted_by) values (auth.uid(), 'dropin', today, e, p.credits_off, 'promo');
  end if;
  select name into who from profiles where id = auth.uid();
  perform notify(coach_id(), 'sale', who || ' redeemed promo ' || p.code || ' (' || p.credits_off || ' free classes).');
  return json_build_object('ok', true, 'credits', p.credits_off);
end $$;
revoke all on function public.redeem_credit_code(text) from public, anon;
grant execute on function public.redeem_credit_code(text) to authenticated;

-- 7. Schedule the daily payment-due check (08:00 Central in winter). Run separately, once:
--   select cron.schedule('betterme-payment-due', '0 14 * * *', 'select public.flag_payment_due()');
