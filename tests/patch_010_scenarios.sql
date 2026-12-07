-- Run against a scratch database built from schema.sql + patches 001-004 (+ auth stubs). Not for production.
\set ON_ERROR_STOP 0
\set A '00000000-0000-0000-0000-0000000000a1'
\set B '00000000-0000-0000-0000-0000000000b1'
\set K '00000000-0000-0000-0000-00000000000c'
insert into auth.users(id,email) values (:'K','kwan@x'),(:'A','a@x'),(:'B','b@x');
update profiles set role='coach' where email='kwan@x'; update profiles set name='Ann' where email='a@x'; update profiles set name='Bob' where email='b@x';
insert into locations(name,is_main) select 'Studio',true where not exists(select 1 from locations);
insert into classes(starts_at,name,cap,location_id) select now()+interval '2 days','Class',30,id from locations limit 1;
insert into signatures(user_id,doc,version) select id,k,'1.0' from profiles, unnest(array['waiver','terms']) k where role='client';
\echo -- due now blocks booking
set request.jwt.claim.sub=:'K'; select coach_apply_membership(:'A', null, true);
set request.jwt.claim.sub=:'A'; select book_class((select id from classes limit 1));
\echo -- paid through date: can book; after it blocked + alert once
set request.jwt.claim.sub=:'K'; select coach_apply_membership(:'A', (now() at time zone 'America/Chicago')::date + 10, false);
set request.jwt.claim.sub=:'A'; select book_class((select id from classes limit 1));
reset request.jwt.claim.sub; delete from bookings; update plans set ends_on = current_date - 3;
set request.jwt.claim.sub=:'A'; select book_class((select id from classes limit 1));
reset request.jwt.claim.sub; select flag_payment_due(); select flag_payment_due();
\echo -- Stripe payment clears due
select grant_plan(:'A','founder','Card',9900,'ref1',current_date+30,'sub1'); select my_payment_due() is null;
\echo -- member shares credits (member-initiated)
delete from plans; select grant_plan(:'A','pack8','Coach',0);
set request.jwt.claim.sub=:'A';
select share_credits('nobody@x'); select share_credits('a@x'); select share_credits('b@x');
select * from my_credit_shares();
set request.jwt.claim.sub=:'B'; select * from my_credit_shares();
select book_class((select id from classes limit 1));
reset request.jwt.claim.sub; select p.name, pl.credits from plans pl join profiles p on p.id=pl.user_id where pl.credits is not null;
set request.jwt.claim.sub=:'B'; select cancel_booking((select id from classes limit 1));
reset request.jwt.claim.sub; select credits from plans;
\echo -- stop sharing: friend cannot book; only owner can remove
set request.jwt.claim.sub=:'B'; select unshare_credits(:'A');
set request.jwt.claim.sub=:'A'; select unshare_credits(:'B');
set request.jwt.claim.sub=:'B'; select book_class((select id from classes limit 1));
\echo -- promos
set request.jwt.claim.sub=:'K'; select coach_save_promo(null,'welcome10',10,null,null,null,5,true); select coach_save_promo(null,'WELCOME10',null,500,null,null,null,true); select coach_save_promo(null,'FREE5',null,null,5,null,2,true); select coach_save_promo(null,'BAD',10,null,5,null,null,true);
reset request.jwt.claim.sub; select check_promo('welcome10'); select check_promo('nope');
\echo -- credit promo redeemed by members
set request.jwt.claim.sub=:'B'; select redeem_credit_code('free5'); select redeem_credit_code('free5'); select redeem_credit_code('welcome10');
reset request.jwt.claim.sub; select p.name, pl.plan_id, pl.credits from plans pl join profiles p on p.id=pl.user_id where pl.user_id=:'B';
set request.jwt.claim.sub=:'A'; select redeem_credit_code('free5'); select redeem_credit_code('free5');
reset request.jwt.claim.sub; select code, uses from promos where code='FREE5';
set request.jwt.claim.sub=:'K'; select coach_save_promo(null,'FREE5',null,null,5,null,2,true);
set role authenticated; set request.jwt.claim.sub=:'A'; select coach_save_promo(null,'HACK',10,null,null,null,null,true); select * from promos; select * from payment_due();
\echo -- end plan: keep vs cancel future bookings
reset role; reset request.jwt.claim.sub; delete from bookings; delete from plans; delete from notices; update classes set starts_at = now() + interval '7 days';
select grant_plan(:'A','pack8','Coach',0);
set request.jwt.claim.sub=:'A'; select book_class((select id from classes limit 1));
set request.jwt.claim.sub=:'K'; select coach_end_plan(:'A');
reset request.jwt.claim.sub; select count(*) as bookings_kept from bookings;
set request.jwt.claim.sub=:'K'; select coach_end_plan(:'A', true);
reset request.jwt.claim.sub; select count(*) as bookings_after_cancel from bookings; select credits as credit_returned from plans; select left(body,90) from notices where kind='classmove';
