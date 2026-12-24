-- Undo patch 044 (removes campaigns, their history and the unsubscribe list).
select cron.unschedule('betterme-campaigns');
drop function if exists public.campaign_claim(int), public.campaign_result(uuid, boolean, text, int), public.campaign_page(text), public.campaign_hit(text, boolean), public.campaign_unsub(text),
  public.campaign_counts(), public.campaign_list(), public.campaign_save(uuid, text, text, text, jsonb), public.campaign_go(uuid, text, text, text, jsonb, timestamptz), public.campaign_remove(uuid),
  public.campaign_start_due(), public.campaign_put(uuid, text, text, text, jsonb, text, timestamptz), public.campaign_people(text);
drop table if exists public.campaign_sends, public.campaigns, public.email_prefs;
