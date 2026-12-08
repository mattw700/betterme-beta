-- patch_019 (OPTIONAL, not needed for Reports to work): remember which promo code and how much discount a purchase used,
-- so Reports and the CSV can show it. Reports already reads these columns if they exist.
-- Still to do when Stripe checkout goes live: create-checkout / stripe-webhook write them (a later change, with approval).
-- Rollback: patch_019_rollback.sql. No data is changed.
alter table public.purchases add column if not exists promo_code text;
alter table public.purchases add column if not exists discount_cents int;
