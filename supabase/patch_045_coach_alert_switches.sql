-- patch_045: Kwan's "New booking" and "Cancellation" switches (Profile > Your alerts) now stop the phone alert.
-- The app saves them in business_settings.rules as alertBook / alertCancel (false = off, missing = on), next to weeklyEmail.
-- The alert itself is still saved and still shows in the Alerts tab. Nobody else's alerts change.
-- Only the "if new.kind in ..." lines are new, the rest is the function as it runs today.
create or replace function public.push_on_notice() returns trigger
language plpgsql security definer set search_path to 'public', 'extensions' as $function$
declare sec text;
begin
  if new.kind in ('book', 'cancel') and new.to_user = coach_id() and exists (
    select 1 from business_settings where id = 1 and rules ->> (case new.kind when 'book' then 'alertBook' else 'alertCancel' end) = 'false'
  ) then return new; end if;
  select decrypted_secret into sec from vault.decrypted_secrets where name = 'push_webhook_secret' limit 1;
  if sec is null then return new; end if;
  perform net.http_post(
    url := 'https://bxgukawnchpgbauiofmc.supabase.co/functions/v1/send-push',
    headers := jsonb_build_object('Content-Type', 'application/json', 'x-push-secret', sec),
    body := jsonb_build_object('id', new.id, 'to_user', new.to_user, 'kind', new.kind, 'body', new.body)
  );
  return new;
exception when others then
  return new;
end $function$;
