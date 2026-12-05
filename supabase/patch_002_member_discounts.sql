-- Coach discount on a member's monthly (Founder) membership. APPLIED to Supabase Dec 5 2026 with Matt's approval.
-- One row per member. Coach reads and writes; the member reads their own; the webmaster (admin) sees nothing.
create table public.member_discounts (
  user_id uuid primary key references public.profiles (id) on delete cascade,
  kind text not null check (kind in ('pct', 'amt')),
  pct int check (pct between 1 and 100),
  amount_cents int check (amount_cents > 0),
  ends_on date,                                   -- last day a monthly payment gets the discount; null = no end date
  months int check (months is null or months between 1 and 24),
  note text check (note is null or char_length(note) <= 300),
  set_by uuid references public.profiles (id) default auth.uid(),
  created_at timestamptz not null default now(),
  check ((kind = 'pct' and pct is not null and amount_cents is null) or (kind = 'amt' and amount_cents is not null and pct is null))
);
alter table public.member_discounts enable row level security;
create policy member_discounts_read on public.member_discounts for select to authenticated using (user_id = auth.uid() or public.is_coach());
create policy member_discounts_insert on public.member_discounts for insert to authenticated with check (public.is_coach());
create policy member_discounts_update on public.member_discounts for update to authenticated using (public.is_coach()) with check (public.is_coach());
create policy member_discounts_delete on public.member_discounts for delete to authenticated using (public.is_coach());
