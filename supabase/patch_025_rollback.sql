-- rollback for patch_025 (landing page then shows "See prices in the app")
-- (nothing else depends on it)
revoke execute on function public.public_prices() from anon, authenticated;
