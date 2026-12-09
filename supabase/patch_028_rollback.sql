grant execute on function public.coach_apply_membership(uuid, date, boolean), public.payment_due(), public.my_payment_due(), public.cancel_class_note(uuid, text) to anon;
grant execute on function public.sync_profile_email() to anon, authenticated;
grant insert, update, delete on public.plans to authenticated;
grant update, delete on public.signatures to authenticated;
update storage.buckets set file_size_limit = null, allowed_mime_types = null where id = 'challenge-photos';
alter table public.guest_waivers drop column if exists waiver_emailed_at;
alter table public.guest_waivers drop column if exists waiver_email_count;
select cron.unschedule('betterme-clean-photos');
