-- patch_016 part 2 (run AFTER the send-weekly-summary edge function is deployed and tested): email every Monday 7 AM Central
-- (13:00 UTC in winter; 12:00 UTC in summer if you want to keep 7 AM then, change the hour on 2027-03-14 and 2027-11-07).
-- Uses the same secret as phone notifications (Vault "push_webhook_secret").
select cron.schedule('betterme-weekly-summary', '0 13 * * 1', $job$
  select net.http_post(
    url := 'https://bxgukawnchpgbauiofmc.supabase.co/functions/v1/send-weekly-summary',
    headers := jsonb_build_object('Content-Type', 'application/json',
      'x-push-secret', (select decrypted_secret from vault.decrypted_secrets where name = 'push_webhook_secret' limit 1)),
    body := '{}'::jsonb) $job$);
