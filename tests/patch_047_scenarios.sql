-- Tries patch 047 on an empty local Postgres with stand-ins for the tables it uses.
-- From the repo root: psql -q -v ON_ERROR_STOP=1 -f tests/patch_047_scenarios.sql   (never on the real database)
create role anon; create role authenticated; create role service_role;
create table profiles (id uuid primary key, role text, name text);
create table plans (id uuid primary key default gen_random_uuid(), user_id uuid, plan_id text, starts_on date, ends_on date, credits int, stripe_subscription_id text, granted_by text, billing text, due_notified boolean default false, pay_failed boolean default false, created_at timestamptz default clock_timestamp());
create table renewal_reminders (plan_id uuid primary key, ends_on date);
create table imported_members (email text primary key, founder boolean default false, paid_through date, due_now boolean default false);
create function is_coach() returns boolean language sql as $$ select true $$;
create function fail(msg text) returns void language plpgsql as $$ begin raise exception '%', msg; end $$;
create function notify(uuid, text, text) returns void language sql as $$ select $$;
create function d(n int) returns date language sql as $$ select (now() at time zone 'America/Chicago')::date + n $$;
create function m() returns uuid language sql as $$ select '00000000-0000-4000-8000-000000000002'::uuid $$;
insert into profiles values (m(), 'client', 'A');
\i supabase/patch_047_owed_payment.sql
-- setup: SQL that prepares the member; act: the call; want: ok / refused; saved: choices recorded
create function try(what text, setup text, act text, want text, saved int default 0) returns text language plpgsql as $$
declare got text := 'ok'; n int; before int; rows int;
begin
  delete from plans; delete from imported_members; delete from owed_resolutions; insert into imported_members (email) values ('a@x.com');
  if setup <> '' then execute setup; end if;
  delete from owed_resolutions; select count(*) into before from plans;
  begin execute act; exception when others then got := case when sqlerrm like '%still owed%' then 'refused' else sqlerrm end; end;
  select count(*) into n from owed_resolutions; select count(*) into rows from plans;
  if got = 'refused' and rows <> before then got := 'refused but changed'; end if;
  return case when got = want and n = saved then 'PASS ' else 'FAIL (' || got || ', ' || n || ') ' end || what;
end $$;
create function hand(n int) returns void language sql as $$ insert into plans (user_id, plan_id, starts_on, ends_on, granted_by, billing) values (m(), 'founder', d(-30), d(n), 'coach', 'manual') $$;
\t on
\pset format unaligned
select try('first membership', '', 'select coach_apply_membership(m(), d(30), false, null)', 'ok');
select try('Vagaro row not set by hand', $$insert into plans (user_id, plan_id, starts_on, ends_on) values (m(), 'founder', d(-30), d(5))$$, 'select coach_apply_membership(m(), d(30), false, null)', 'ok');
select try('owed, later date, no choice', 'select hand(-1)', 'select coach_apply_membership(m(), d(30), false, null)', 'refused');
select try('owed, from an app not updated yet', 'select hand(-1)', 'select coach_apply_membership(p_user => m(), p_paid_through => d(30), p_due_now => false)', 'refused');
select try('owed, made-up choice', 'select hand(-1)', $$select coach_apply_membership(m(), d(30), false, 'x')$$, 'refused');
select try('owed, paid another way', 'select hand(-1)', $$select coach_apply_membership(m(), d(30), false, 'paid_elsewhere')$$, 'ok', 1);
select try('owed, free month', 'select hand(-1)', $$select coach_apply_membership(m(), d(30), false, 'free_month')$$, 'ok', 1);
select try('owed, payment due now', 'select hand(-1)', 'select coach_apply_membership(m(), null, true, null)', 'ok');
select try('due now, then a later date the same day', 'select hand(-1); select coach_apply_membership(m(), null, true, null)', 'select coach_apply_membership(m(), d(30), false, null)', 'refused');
select try('pushed later before it is due', 'select hand(2)', 'select coach_apply_membership(m(), d(30), false, null)', 'refused');
select try('moved earlier', 'select hand(20)', 'select coach_apply_membership(m(), d(10), false, null)', 'ok');
select try('same date again', 'select hand(20)', 'select coach_apply_membership(m(), d(20), false, null)', 'ok');
select try('settled once, owed again next month', $$select hand(-1); select coach_apply_membership(m(), d(1), false, 'free_month')$$, 'select coach_apply_membership(m(), d(30), false, null)', 'refused');
select try('recurring payment failed', $$insert into plans (user_id, plan_id, starts_on, ends_on, stripe_subscription_id, pay_failed) values (m(), 'founder', d(-30), d(-1), 's', true)$$, 'select coach_apply_membership(m(), d(30), false, null)', 'refused');
select try('recurring plan ended normally', $$insert into plans (user_id, plan_id, starts_on, ends_on, stripe_subscription_id) values (m(), 'founder', d(-30), d(-1), 's')$$, 'select coach_apply_membership(m(), d(30), false, null)', 'ok');
select try('not signed in: first date', 'update imported_members set founder = true', $$select set_imported_membership('a@x.com', 'through', d(30), null)$$, 'ok');
select try('not signed in: date passed', 'update imported_members set founder = true, paid_through = d(-1)', $$select set_imported_membership('a@x.com', 'through', d(30))$$, 'refused');
select try('not signed in: due now to a date', 'update imported_members set founder = true, due_now = true', $$select set_imported_membership('a@x.com', 'through', d(30), null)$$, 'refused');
select try('not signed in: with a choice', 'update imported_members set founder = true, due_now = true', $$select set_imported_membership('A@x.com', 'through', d(30), 'paid_elsewhere')$$, 'ok', 1);
select try('not signed in: remove', 'update imported_members set founder = true, due_now = true', $$select set_imported_membership('a@x.com', 'none')$$, 'ok');
select 'grants ' || case when not has_function_privilege('anon', 'coach_apply_membership(uuid,date,boolean,text)', 'execute') and has_function_privilege('authenticated', 'set_imported_membership(text,text,date,text)', 'execute') then 'PASS' else 'FAIL' end;
\i supabase/patch_047_rollback.sql
select try('after the rollback a date works as before', 'select hand(-1)', 'select coach_apply_membership(m(), d(30), false)', 'ok');
select try('after the rollback, not signed in', 'update imported_members set founder = true, due_now = true', $$select set_imported_membership('a@x.com', 'through', d(30))$$, 'ok');
