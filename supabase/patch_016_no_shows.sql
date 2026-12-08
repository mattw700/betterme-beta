-- patch_016: no-shows. Kwan marks who missed a class, for his records. No fee, no credit refund: a booked package class stays used.
-- (Cancelling is already closed inside Kwan's cancel window by the cutoff rule, so nothing else changes.)

alter table public.bookings add column if not exists no_show_at timestamptz;

create or replace function public.coach_mark_no_show(p_class uuid, p_user uuid, p_flag boolean) returns void
language plpgsql security definer set search_path = public as $$
declare c classes; n int;
begin
  if not is_coach() then perform fail('Only Coach Kwan can mark no-shows.'); end if;
  select * into c from classes where id = p_class;
  if not found then perform fail('That class is gone.'); end if;
  if c.starts_at > now() then perform fail('You can mark no-shows once the class has started.'); end if;
  update bookings set no_show_at = case when p_flag then now() else null end
    where class_id = p_class and user_id = p_user and (no_show_at is null) = p_flag;
  get diagnostics n = row_count;
  if n > 0 and p_flag then
    perform notify(p_user, 'noshow', 'You missed ' || c.name || ' on ' || to_char(c.starts_at at time zone 'America/Chicago', 'Dy, Mon FMDD') || '. The class was used.', json_build_object('class', c.id)::jsonb);
  end if;
end $$;

revoke all on function public.coach_mark_no_show(uuid, uuid, boolean) from public, anon;
grant execute on function public.coach_mark_no_show(uuid, uuid, boolean) to authenticated;
