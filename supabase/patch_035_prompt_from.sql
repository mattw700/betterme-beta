-- patch_035: a member Kwan set up before they signed in is asked to set up payment from their first sign-in,
-- even when the first charge date is days away. Everyone else keeps the 5 days before the first charge date.
-- Adds plans.prompt_from (a date; null = 5 days before the plan ends) and makes the sign-in claim function set it.
-- Replaces claim_imported_member (patch_033 version) with one extra column. No drops.
-- Rollback: patch_035_rollback.sql
alter table public.plans add column if not exists prompt_from date;

create or replace function public.claim_imported_member() returns trigger
language plpgsql security definer set search_path = public as $$
declare m imported_members; t date; since date; renew date;
begin
  select * into m from imported_members where email = lower(btrim(new.email));
  if found then
    update profiles set
      name = case when btrim(name) = '' then m.name else name end,
      phone = case when btrim(phone) = '' then m.phone else phone end,
      gender = case when gender = '' then m.gender else gender end,
      member_since = coalesce(member_since, m.member_since),
      imported = coalesce(imported, case when m.source = 'added' then 'added' else 'vagaro' end),
      imported_at = coalesce(imported_at, m.created_at)
    where id = new.id;
    t := (now() at time zone 'America/Chicago')::date;
    if m.paid_through is not null or m.due_now then
      insert into plans (user_id, plan_id, starts_on, ends_on, credits, granted_by, billing, prompt_from)
      values (new.id, 'founder', t, case when m.due_now then t - 1 else greatest(m.paid_through, t) end, null, 'coach', 'manual', t);
    elsif m.founder then
      since := coalesce(m.member_since, t);
      renew := since + 30 * greatest(1, ceil((t - since) / 30.0)::int);
      insert into plans (user_id, plan_id, starts_on, ends_on, granted_by)
      values (new.id, 'founder', renew - 30, renew, 'vagaro-import');
    end if;
    if m.disc_kind is not null then
      insert into member_discounts (user_id, kind, pct, amount_cents, ends_on, months, note)
      values (new.id, m.disc_kind, m.disc_pct, m.disc_amount_cents, null, m.disc_months, m.disc_note)
      on conflict (user_id) do nothing;
    end if;
    delete from imported_members where email = m.email;
  end if;
  return null;
end $$;
