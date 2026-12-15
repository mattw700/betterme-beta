-- patch_034: Coach can set a first charge date on a member who already has a Founder membership that is not on Stripe
-- (for example one brought over from Vagaro). The old coach_apply_membership refused with "already has an active membership".
-- Now it ends the old Founder row yesterday and starts the new one today, with no gap. A member with a recurring
-- Stripe subscription is still refused (cancel it in Stripe first).
-- Only coach_apply_membership is replaced; same name and arguments, so the grants from patch_028 stay.
-- Rollback: patch_034_rollback.sql
create or replace function public.coach_apply_membership(p_user uuid, p_paid_through date, p_due_now boolean default false) returns json
language plpgsql security definer set search_path = public as $$
declare today date := (now() at time zone 'America/Chicago')::date; e date; who text;
begin
  if not is_coach() then perform fail('Only Coach Kwan can do that.'); end if;
  if not exists (select 1 from profiles where id = p_user and role = 'client') then perform fail('Pick a member.'); end if;
  if exists (select 1 from plans where user_id = p_user and plan_id = 'founder' and ends_on >= today and stripe_subscription_id is not null) then
    perform fail('That member pays by recurring payment through Stripe already. Cancel it in Stripe first to change the date.');
  end if;
  if p_due_now then e := today - 1;
  else
    if p_paid_through is null or p_paid_through < today then perform fail('Pick a date of today or later.'); end if;
    if p_paid_through > today + 62 then perform fail('The date can be at most 2 months out.'); end if;
    e := p_paid_through;
  end if;
  update plans set ends_on = least(ends_on, today - 1), billing = null where user_id = p_user and plan_id = 'founder' and ends_on >= today and stripe_subscription_id is null;
  insert into plans (user_id, plan_id, starts_on, ends_on, credits, granted_by, billing) values (p_user, 'founder', today, e, null, 'coach', 'manual');
  select name into who from profiles where id = p_user;
  perform notify(p_user, 'plan', case when p_due_now then 'Coach Kwan set up your Founder Membership. Setup payment for membership in the Shop to keep booking classes.'
                                      else 'Coach Kwan set your first membership charge for ' || to_char(e, 'FMMon FMDD') || '. You can book classes through that date. Setup payment for membership in the app to keep booking after it.' end);
  return json_build_object('ok', true, 'ends_on', e, 'due_now', p_due_now);
end $$;
