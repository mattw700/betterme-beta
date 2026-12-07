\set ON_ERROR_STOP 0
\set A '00000000-0000-0000-0000-0000000000a1'
\set B '00000000-0000-0000-0000-0000000000b1'
\set K '00000000-0000-0000-0000-00000000000c'
update classes set starts_at = now() + interval '2 days';
\echo -- Ann due-now cannot book
set request.jwt.claim.sub=:'K'; select coach_apply_membership(:'A', null, true);
set request.jwt.claim.sub=:'A'; select book_class((select id from classes limit 1));
\echo -- Ann paid through 10 days: books founder only on weekdays
set request.jwt.claim.sub=:'K'; select coach_apply_membership(:'A', (now() at time zone 'America/Chicago')::date + 10, false);
set request.jwt.claim.sub=:'A'; select book_class((select id from classes limit 1));
\echo -- membership lapses after date (simulate): set ends_on past
reset request.jwt.claim.sub; update plans set ends_on = current_date - 1; delete from bookings;
set request.jwt.claim.sub=:'A'; select book_class((select id from classes limit 1));
select flag_payment_due();
\echo -- shared credits
reset request.jwt.claim.sub; delete from plans; select grant_plan(:'A','pack8','Coach',0);
set request.jwt.claim.sub=:'K'; select coach_link_credits(:'B',:'A');
set request.jwt.claim.sub=:'B'; select book_class((select id from classes limit 1));
reset request.jwt.claim.sub; select name, credits from plans join profiles on profiles.id=user_id;
set request.jwt.claim.sub=:'B'; select cancel_booking((select id from classes limit 1));
reset request.jwt.claim.sub; select credits from plans;
\echo -- unlinked Bob cannot
set request.jwt.claim.sub=:'K'; select coach_unlink_credits(:'B');
set request.jwt.claim.sub=:'B'; select book_class((select id from classes limit 1));
\set ON_ERROR_STOP 0
\set A '00000000-0000-0000-0000-0000000000a1'
\set K '00000000-0000-0000-0000-00000000000c'
set request.jwt.claim.sub=:'K'; select coach_apply_membership(:'A', (now() at time zone 'America/Chicago')::date + 1, false);
reset request.jwt.claim.sub; update plans set ends_on = current_date - 3;
set request.jwt.claim.sub=:'A'; select book_class((select id from classes limit 1));
reset request.jwt.claim.sub; select flag_payment_due(); select kind from notices order by kind;
\echo -- Stripe pays: new founder row via grant_plan clears due
select grant_plan(:'A','founder','Card',9900,'ref1',current_date+30,'sub1');
select my_payment_due() is null; set request.jwt.claim.sub=:'A'; select my_payment_due() is null;
select coach_end_plan(:'A');
