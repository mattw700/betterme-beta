-- Undo patch 045: every alert is sent to the phone again, whatever the two switches say.
create or replace function public.push_on_notice() returns trigger
language plpgsql security definer set search_path to 'public', 'extensions' as $function$
declare sec text;
begin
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
