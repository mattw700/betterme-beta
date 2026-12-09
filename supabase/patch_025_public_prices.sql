-- patch_025: let the public landing page read the shop prices Kwan sets.
-- Exposes ONLY prices (cents) and the Founder challenge discount percent. Nothing else from business_settings.
create or replace function public.public_prices()
returns jsonb
language sql
stable
security definer
set search_path = public
as $$
  select jsonb_build_object('prices', prices, 'founderOff', rules -> 'founderOff')
  from public.business_settings where id = 1
$$;
revoke all on function public.public_prices() from public;
grant execute on function public.public_prices() to anon, authenticated;
