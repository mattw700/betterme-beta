-- Rollback for patch_010_billing.sql. Run the cron.unschedule line only if you scheduled the job.
-- select cron.unschedule('betterme-payment-due');
-- Warning: drops promo codes and credit shares. Coach-applied membership rows stay (they are normal plan rows).
drop function if exists public.flag_payment_due();
drop function if exists public.payment_due();
drop function if exists public.my_payment_due();
drop function if exists public.coach_apply_membership(uuid, date, boolean);
drop function if exists public.share_credits(text);
drop function if exists public.unshare_credits(uuid);
drop function if exists public.my_credit_shares();
drop function if exists public.coach_save_promo(uuid, text, int, int, int, date, int, boolean);
drop function if exists public.redeem_credit_code(text);
drop function if exists public.coach_delete_promo(uuid);
drop function if exists public.check_promo(text);
drop function if exists public.redeem_promo(uuid);
-- book_class and coach_end_plan back to their previous versions (patch_003 / schema.sql)
create or replace function public.book_class(p_class uuid) returns json
language plpgsql security definer set search_path = public as $$
declare c classes; d date; pl plans; v text; n int; who text;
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
  if not found then perform fail('Get a membership or class package to book.'); end if;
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

drop function if exists public.coach_end_plan(uuid, boolean);
create or replace function public.coach_end_plan(p_user uuid) returns void
language plpgsql security definer set search_path = public as $$
begin
  if not is_coach() then perform fail('Only Coach Kwan can do that.'); end if;
  update plans set ends_on = (now() at time zone 'America/Chicago')::date - 1 where user_id = p_user and ends_on >= (now() at time zone 'America/Chicago')::date;
end $$;

drop function if exists public.lapsed_manual();
drop table if exists public.credit_shares;
drop table if exists public.promo_redemptions;
drop table if exists public.promos;
alter table public.plans drop column if exists billing;
alter table public.plans drop column if exists due_notified;
