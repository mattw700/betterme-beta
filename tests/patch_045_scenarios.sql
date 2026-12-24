-- Tries patch 045 on an empty local Postgres, with stand-ins for the vault, the web call and the tables it reads.
-- From the repo root: psql -q -v ON_ERROR_STOP=1 -f tests/patch_045_scenarios.sql   (never on the real database)
create schema if not exists extensions; create schema vault; create schema net;
create table vault.decrypted_secrets (name text, decrypted_secret text); insert into vault.decrypted_secrets values ('push_webhook_secret', 'x');
create table net.sent (round int, body jsonb);
create table round (n int); insert into round values (0);
create function net.http_post(url text, headers jsonb, body jsonb) returns bigint language sql as $$ insert into net.sent select n, $3 from public.round returning 1::bigint $$;
create table profiles (id uuid primary key, role text, created_at timestamptz default now());
insert into profiles values ('00000000-0000-4000-8000-000000000001', 'coach'), ('00000000-0000-4000-8000-000000000002', 'client');
create function coach_id() returns uuid language sql stable as $$ select id from public.profiles where role = 'coach' order by created_at limit 1 $$;
create table business_settings (id int primary key, rules jsonb); insert into business_settings values (1, '{"cap":40}');
create table notices (id uuid default gen_random_uuid(), to_user uuid, kind text, body text);
\i supabase/patch_045_coach_alert_switches.sql
create trigger notices_push after insert on notices for each row execute function push_on_notice();
create function try(what text, r jsonb, want text) returns text language plpgsql as $$
declare got text; saved int;
begin
  update round set n = n + 1; update business_settings set rules = '{"cap":40}'::jsonb || r;
  insert into notices (to_user, kind, body) select u, k, 'x' from (values ('00000000-0000-4000-8000-000000000001'::uuid), ('00000000-0000-4000-8000-000000000002')) v(u), unnest(array['book', 'cancel', 'sale']) k;
  get diagnostics saved = row_count;
  select string_agg(case when body ->> 'to_user' like '%1' then 'kwan ' else 'member ' end || (body ->> 'kind'), ', ' order by body ->> 'to_user', body ->> 'kind') into got from net.sent where round = (select n from round);
  return case when got = want and saved = 6 then 'PASS ' || what else 'FAIL ' || what || ': ' || coalesce(got, 'nothing') end;
end $$;
\t on
\pset format unaligned
select try('no switch saved yet: everything goes out', '{}', 'kwan book, kwan cancel, kwan sale, member book, member cancel, member sale');
select try('New booking off: only his booking alerts stop', '{"alertBook":false}', 'kwan cancel, kwan sale, member book, member cancel, member sale');
select try('Cancellation off: only his cancellation alerts stop', '{"alertBook":true,"alertCancel":false}', 'kwan book, kwan sale, member book, member cancel, member sale');
select try('both off', '{"alertBook":false,"alertCancel":false}', 'kwan sale, member book, member cancel, member sale');
select try('both back on', '{"alertBook":true,"alertCancel":true}', 'kwan book, kwan cancel, kwan sale, member book, member cancel, member sale');
\i supabase/patch_045_rollback.sql
select try('after the rollback everything goes out again', '{"alertBook":false,"alertCancel":false}', 'kwan book, kwan cancel, kwan sale, member book, member cancel, member sale');
