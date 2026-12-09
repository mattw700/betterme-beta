-- Undo patch_031. Restores the 2-key wants_notice/set_notice_pref and puts check-in back on the Class reminder switch.
select cron.unschedule('betterme-renewal-reminders');
drop trigger if exists plans_low_classes_t on public.plans;
drop function if exists public.plans_low_classes();
drop function if exists public.send_renewal_reminders();
drop table if exists public.renewal_reminders;
alter table public.plans drop column if exists cancelled_at;
create or replace function public.wants_notice(p_user uuid, p_key text) returns boolean
language sql stable security definer set search_path = public as $$
  select case when p_key = 'confirm' and coalesce(current_setting('app.promoting', true), '') = '1' then false
    else coalesce((select case p_key when 'remind' then remind when 'confirm' then confirm else true end from notice_prefs where user_id = p_user), true) end
$$;
create or replace function public.set_notice_pref(p_key text, p_on boolean) returns void
language plpgsql security definer set search_path = public as $$
begin
  if auth.uid() is null then perform fail('Please sign in.'); end if;
  if p_key not in ('remind', 'confirm') then perform fail('Unknown setting.'); end if;
  insert into notice_prefs (user_id) values (auth.uid()) on conflict do nothing;
  if p_key = 'remind' then update notice_prefs set remind = coalesce(p_on, true) where user_id = auth.uid();
  else update notice_prefs set confirm = coalesce(p_on, true) where user_id = auth.uid(); end if;
end $$;
-- Then re-run send_checkin_prompts from patch_026 (it uses wants_notice(..., 'remind')).
-- The three columns on notice_prefs are harmless and left in place.
