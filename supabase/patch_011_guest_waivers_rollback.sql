-- Rollback for patch 011. Deletes all guest waiver records and leads.
drop function if exists public.guest_lead_update(uuid, text, text), public.guest_leads(), public.guest_waiver_link(uuid), public.guest_waiver_status(uuid),
  public.guest_waiver_sign(text, text, text, boolean, text), public.guest_waiver_get(text), public.remove_guest_with_waiver(uuid), public.add_guest_with_waiver(uuid, text, text);
drop table if exists public.guest_waivers;
