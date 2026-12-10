-- Security hardening (review Dec 8). APPLIED Dec 8 via connector with Matt's approval. Safe to re-run.
revoke execute on function public.coach_apply_membership(uuid, date, boolean) from public, anon;
revoke execute on function public.payment_due() from public, anon;
revoke execute on function public.my_payment_due() from public, anon;
revoke execute on function public.cancel_class_note(uuid, text) from public, anon;
grant execute on function public.coach_apply_membership(uuid, date, boolean) to authenticated, service_role;
grant execute on function public.payment_due() to authenticated, service_role;
grant execute on function public.my_payment_due() to authenticated, service_role;
grant execute on function public.cancel_class_note(uuid, text) to authenticated, service_role;
revoke execute on function public.sync_profile_email() from public, anon, authenticated;
revoke all on public.plans from anon, authenticated;            -- plans change only through functions
grant select on public.plans to authenticated;
revoke all on public.signatures from anon, authenticated;       -- a signed waiver can't be edited
grant select, insert on public.signatures to authenticated;
update storage.buckets set file_size_limit = 5242880, allowed_mime_types = array['image/jpeg','image/png','image/webp'] where id = 'challenge-photos';
alter table public.guest_waivers add column if not exists waiver_emailed_at timestamptz;
alter table public.guest_waivers add column if not exists waiver_email_count int not null default 0;
create or replace function public.guest_waiver_email_claim(p_id uuid) returns json
language plpgsql security definer set search_path = public as $$
declare g guest_waivers;
begin
  select * into g from guest_waivers where id = p_id and (host_id = auth.uid() or public.is_coach()) for update;
  if not found then perform fail('Guest not found.'); end if;
  if g.signed_at is not null then perform fail('That guest already signed.'); end if;
  if g.waiver_emailed_at is not null and g.waiver_emailed_at > now() - interval '5 minutes' then
    perform fail('The waiver was just emailed. Give it a few minutes.'); end if;
  if g.waiver_email_count >= 5 then perform fail('The waiver was already emailed 5 times. Use Sign now on your phone instead.'); end if;
  update guest_waivers set waiver_emailed_at = now(), waiver_email_count = waiver_email_count + 1 where id = g.id;
  return json_build_object('token', g.token, 'email', g.guest_email, 'guest_name', g.guest_name);
end $$;
revoke execute on function public.guest_waiver_email_claim(uuid) from public, anon;
grant  execute on function public.guest_waiver_email_claim(uuid) to authenticated;
