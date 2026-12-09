-- Daily 07:30 UTC (1:30 AM Central): calls the clean-challenge-photos edge function. Deploy the function FIRST.
-- Uses the existing vault secret push_webhook_secret. Rollback: select cron.unschedule('betterme-clean-photos');
select cron.schedule('betterme-clean-photos', '30 7 * * *', $job$
  select net.http_post(
    url := 'https://bxgukawnchpgbauiofmc.supabase.co/functions/v1/clean-challenge-photos',
    headers := jsonb_build_object('Content-Type', 'application/json', 'x-push-secret', (select decrypted_secret from vault.decrypted_secrets where name = 'push_webhook_secret' limit 1)),
    body := '{}'::jsonb)
$job$);
