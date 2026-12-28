-- Tries patch 047 on an empty local Postgres with stand-ins for the tables it uses.
-- From the repo root: psql -q -v ON_ERROR_STOP=1 -f tests/patch_047_scenarios.sql   (never on the real database)
do $$ declare r text; begin foreach r in array array['anon','authenticated','service_role'] loop if not exists (select 1 from pg_roles where rolname = r) then execute 'create role ' || r; end if; end loop; end $$;
create table profiles (id uuid primary key, role text, name text default '', email text default '', phone text default '', gender text default '', member_since date, imported text, imported_at timestamptz);
create table plans (id uuid primary key default gen_random_uuid(), user_id uuid, plan_id text, starts_on date, ends_on date, credits int, stripe_subscription_id text, granted_by text, billing text, due_notified boolean default false, pay_failed boolean default false, prompt_from date, created_at timestamptz default clock_timestamp());
create table purchases (id uuid default gen_random_uuid(), user_id uuid, plan_id text, amount_cents int, created_at timestamptz default clock_timestamp());
create table merge_log (kept_id uuid, removed_id uuid); create table classes (id uuid, name text, starts_at timestamptz); create table bookings (id uuid, user_id uuid, class_id uuid, via text, plan_row uuid);
create table member_discounts (user_id uuid primary key, kind text, pct int, amount_cents int, ends_on date, months int, note text);
create table renewal_reminders (plan_id uuid primary key, ends_on date);
create table imported_members (email text primary key, name text default '', phone text default '', gender text default '', member_since date, source text default 'vagaro', created_at timestamptz default now(), disc_kind text, disc_pct int, disc_amount_cents int, disc_months int, disc_note text, founder boolean default false, paid_through date, due_now boolean default false);
create table imported_gifts (email text, plan_id text, note text, created_at timestamptz);
create function is_staff() returns boolean language sql as $$ select true $$;
create function is_coach() returns boolean language sql as $$ select true $$;
create function fail(msg text) returns void language plpgsql as $$ begin raise exception '%', msg; end $$;
create function notify(uuid, text, text) returns void language sql as $$ select $$;
create function d(n int) returns date language sql as $$ select (now() at time zone 'America/Chicago')::date + n $$;
create function m() returns uuid language sql as $$ select '00000000-0000-4000-8000-000000000002'::uuid $$;
create function m2() returns uuid language sql as $$ select '00000000-0000-4000-8000-000000000003'::uuid $$;
insert into profiles (id, role, name, email) values (m(), 'client', 'A', 'm@x.com'), (m2(), 'client', 'B', 'm2@x.com');
create function claim_imported_member() returns trigger language plpgsql as $$ begin delete from imported_members where email = new.email; return null; end $$;
create trigger on_profile_claim_imported after insert on profiles for each row execute function claim_imported_member();
\i supabase/patch_047_owed_payment.sql
-- setup: SQL that prepares the member; act: the call; want: ok / refused; debts: every owed_payments status afterwards
create function try(what text, setup text, act text, want text, debts text default '') returns text language plpgsql as $$
declare got text := 'ok'; st text; was text; now_ text;
begin
  delete from plans; delete from purchases; delete from owed_payments; delete from imported_members; delete from profiles where email = 'a@x.com'; insert into imported_members (email) values ('a@x.com');
  if setup <> '' then execute setup; end if;
  select string_agg(p::text, ';' order by id) into was from plans p;
  begin execute act; exception when others then got := case when sqlerrm like '%still owe%' then 'refused' else sqlerrm end; end;
  select string_agg(p::text, ';' order by id) into now_ from plans p;
  select coalesce(string_agg(status, ',' order by created_at), '') into st from owed_payments;
  if got = 'refused' and was is distinct from now_ then got := 'refused but changed'; end if;
  return case when got = want and st = debts then 'PASS ' else 'FAIL (' || got || ', ' || st || ') ' end || what;
end $$;
create function hand(n int) returns void language sql as $$ insert into plans (user_id, plan_id, starts_on, ends_on, granted_by, billing) values (m(), 'founder', d(-30), d(n), 'coach', 'manual') $$;
\t on
\pset format unaligned
select try('first membership', '', 'select coach_apply_membership(m(), d(30), false, null)', 'ok');
select try('Vagaro row not set by hand', $$insert into plans (user_id, plan_id, starts_on, ends_on) values (m(), 'founder', d(-30), d(5))$$, 'select coach_apply_membership(m(), d(30), false, null)', 'ok');
select try('owed, later date, no choice', 'select hand(-1)', 'select coach_apply_membership(m(), d(30), false, null)', 'refused');
select try('owed, from an app not updated yet', 'select hand(-1)', 'select coach_apply_membership(p_user => m(), p_paid_through => d(30), p_due_now => false)', 'refused');
select try('owed, made-up choice', 'select hand(-1)', $$select coach_apply_membership(m(), d(30), false, 'x')$$, 'refused');
select try('owed, paid another way', 'select hand(-1)', $$select coach_apply_membership(m(), d(30), false, 'paid_elsewhere')$$, 'ok', 'paid_elsewhere');
select try('owed, free month', 'select hand(-1)', $$select coach_apply_membership(m(), d(30), false, 'free_month')$$, 'ok', 'free_month');
select try('owed, payment due now', 'select hand(-1)', 'select coach_apply_membership(m(), null, true, null)', 'ok');
select try('due now, then a later date the same day', 'select hand(-1); select coach_apply_membership(m(), null, true, null)', 'select coach_apply_membership(m(), d(30), false, null)', 'refused');
select try('pushed later before it is due', 'select hand(2)', 'select coach_apply_membership(m(), d(30), false, null)', 'refused');
select try('moved earlier', 'select hand(20)', 'select coach_apply_membership(m(), d(10), false, null)', 'ok');
select try('same date again', 'select hand(20)', 'select coach_apply_membership(m(), d(20), false, null)', 'ok');
select try('settled once, owed again next month', $$select hand(-1); select coach_apply_membership(m(), d(1), false, 'free_month')$$, 'select coach_apply_membership(m(), d(30), false, null)', 'refused', 'free_month');
select try('recurring payment failed', $$insert into plans (user_id, plan_id, starts_on, ends_on, stripe_subscription_id, pay_failed) values (m(), 'founder', d(-30), d(-1), 's', true)$$, 'select coach_apply_membership(m(), d(30), false, null)', 'refused');
select try('recurring plan ended normally', $$insert into plans (user_id, plan_id, starts_on, ends_on, stripe_subscription_id) values (m(), 'founder', d(-30), d(-1), 's')$$, 'select coach_apply_membership(m(), d(30), false, null)', 'ok');
select try('not signed in: first date', 'update imported_members set founder = true', $$select set_imported_membership('a@x.com', 'through', d(30), null)$$, 'ok');
select try('not signed in: date passed', 'update imported_members set founder = true, paid_through = d(-1)', $$select set_imported_membership('a@x.com', 'through', d(30))$$, 'refused');
select try('not signed in: due now to a date', 'update imported_members set founder = true, due_now = true', $$select set_imported_membership('a@x.com', 'through', d(30), null)$$, 'refused');
select try('not signed in: with a choice', 'update imported_members set founder = true, due_now = true', $$select set_imported_membership('A@x.com', 'through', d(30), 'paid_elsewhere')$$, 'ok', 'paid_elsewhere');
select try('not signed in: remove', 'update imported_members set founder = true, due_now = true', $$select set_imported_membership('a@x.com', 'none')$$, 'refused');
select try('remove while due, no answer', 'select hand(-1)', 'select coach_end_plan(m())', 'refused');
select try('remove while due, made-up answer', 'select hand(-1)', $$select coach_end_plan(m(), false, 'free')$$, 'refused');
select try('remove while due, still owed', 'select hand(-1)', $$select coach_end_plan(m(), false, 'owed')$$, 'ok', 'owed');
select try('remove while due, forgiven', 'select hand(-1)', $$select coach_end_plan(m(), false, 'forgiven')$$, 'ok', 'forgiven');
select try('forgiven, then a new membership', $$select hand(-1); select coach_end_plan(m(), false, 'forgiven')$$, 'select coach_apply_membership(m(), d(30))', 'ok', 'forgiven');
select try('remove and add again: date refused', $$select hand(-1); select coach_end_plan(m(), false, 'owed')$$, 'select coach_apply_membership(m(), d(30))', 'refused', 'owed');
select try('remove and add again: even an early date refused', $$select hand(-1); select coach_end_plan(m(), false, 'owed')$$, 'select coach_apply_membership(m(), d(0))', 'refused', 'owed');
select try('remove and add again: payment due now, still owed', $$select hand(-1); select coach_end_plan(m(), false, 'owed')$$, 'select coach_apply_membership(m(), null, true)', 'ok', 'owed');
select try('then a date, settled once', $$select hand(-1); select coach_end_plan(m(), false, 'owed'); select coach_apply_membership(m(), null, true)$$, $$select coach_apply_membership(m(), d(30), false, 'free_month')$$, 'ok', 'free_month');
select try('removed twice keeps one debt', $$select hand(-1); select coach_end_plan(m(), false, 'owed'); select coach_apply_membership(m(), null, true)$$, $$select coach_end_plan(m(), false, 'owed')$$, 'ok', 'owed');
select try('a payment clears it', $$select hand(-1); select coach_end_plan(m(), false, 'owed'); insert into purchases (user_id, plan_id, amount_cents) values (m(), 'founder', 1)$$, 'select coach_apply_membership(m(), d(30))', 'ok', 'paid');
select try('a card setup or a class pack does not', $$select hand(-1); select coach_end_plan(m(), false, 'owed'); insert into purchases (user_id, plan_id, amount_cents) values (m(), 'founder', 0), (m(), 'pack8', 5)$$, 'select coach_apply_membership(m(), d(30))', 'refused', 'owed');
select try('paid with a one-time charge, not linked to the plan: not flagged', $$select hand(-1); insert into purchases (user_id, plan_id, amount_cents) values (m(), 'founder', 1)$$, 'select coach_end_plan(m())', 'ok');
select try('nothing due: remove asks nothing', 'select hand(9)', 'select coach_end_plan(m())', 'ok');
select try('removed before the date, added again past it', 'select hand(9); select coach_end_plan(m())', 'select coach_apply_membership(m(), d(30))', 'refused');
select try('removed before the date, added again with the same date', 'select hand(9); select coach_end_plan(m())', 'select coach_apply_membership(m(), d(9))', 'ok');
select try('comes back long after leaving with nothing owed', 'select hand(9); select coach_end_plan(m()); update plans set ended_due = d(-40)', 'select coach_apply_membership(m(), d(30))', 'ok');
select try('failed recurring payment: remove asks', $$insert into plans (user_id, plan_id, starts_on, ends_on, stripe_subscription_id, pay_failed) values (m(), 'founder', d(-30), d(1), 's', true)$$, 'select coach_end_plan(m())', 'refused');
select try('failed recurring payment: settled, then asked no more', $$insert into plans (user_id, plan_id, starts_on, ends_on, stripe_subscription_id, pay_failed) values (m(), 'founder', d(-30), d(-1), 's', true); select coach_end_plan(m(), false, 'paid_elsewhere')$$, 'select coach_apply_membership(m(), d(30))', 'ok', 'paid_elsewhere');
select try('settled from the profile', $$select hand(-1); select coach_end_plan(m(), false, 'owed')$$, $$select coach_settle_owed(m(), null, 'paid_elsewhere')$$, 'ok', 'paid_elsewhere');
select try('not signed in: remove, still owed', 'update imported_members set founder = true, due_now = true', $$select set_imported_membership('a@x.com', 'none', null, 'owed')$$, 'ok', 'owed');
select try('not signed in: added again, date refused', $$update imported_members set founder = true, due_now = true; select set_imported_membership('a@x.com', 'none', null, 'owed')$$, $$select set_imported_membership('a@x.com', 'through', d(30))$$, 'refused', 'owed');
select try('not signed in: removed before the date, added past it', $$update imported_members set founder = true, paid_through = d(9); select set_imported_membership('a@x.com', 'none')$$, $$select set_imported_membership('a@x.com', 'through', d(30))$$, 'refused');
create function owes(u uuid) returns boolean language sql as $$ select exists (select 1 from owed_members() where user_id = u and saved) $$;
select try('the debt follows them at first sign-in', $$insert into owed_payments (email, owed_date, status) values ('a@x.com', d(-1), 'owed')$$, $$insert into profiles (id, role, email) values ('00000000-0000-4000-8000-000000000009', 'client', 'a@x.com')$$, 'ok', 'owed') || case when owes('00000000-0000-4000-8000-000000000009') then '' else ' FAIL not moved' end;
select try('the debt follows a merge into an account', $$insert into owed_payments (email, owed_date, status) values ('a@x.com', d(-1), 'owed')$$, $$select link_pending_to_account('a@x.com', m2())$$, 'ok', 'owed') || case when owes(m2()) then '' else ' FAIL not moved' end;
select try('the debt follows two merged accounts', $$insert into owed_payments (user_id, owed_date, status) values (m2(), d(-1), 'owed')$$, $$insert into merge_log values (m(), m2())$$, 'ok', 'owed') || case when owes(m()) then '' else ' FAIL not moved' end;
delete from plans; select hand(-1);
select 'list shows a payment due ' || case when (select count(*) from owed_members() where user_id = m() and not saved) = 1 then 'PASS' else 'FAIL' end;
select 'grants ' || case when not has_function_privilege('anon', 'coach_apply_membership(uuid,date,boolean,text)', 'execute') and has_function_privilege('authenticated', 'set_imported_membership(text,text,date,text)', 'execute') then 'PASS' else 'FAIL' end;
\i supabase/patch_047_rollback.sql
drop function try(text, text, text, text, text);
create or replace function try(what text, setup text, act text, want text) returns text language plpgsql as $$ begin delete from plans; update imported_members set paid_through = null, due_now = false; if setup <> '' then execute setup; end if; execute act; return 'PASS ' || what; end $$;
select try('after the rollback a date works as before', 'select hand(-1)', 'select coach_apply_membership(m(), d(30), false)', 'ok');
select try('after the rollback, not signed in', 'update imported_members set founder = true, due_now = true', $$select set_imported_membership('a@x.com', 'through', d(30))$$, 'ok');
