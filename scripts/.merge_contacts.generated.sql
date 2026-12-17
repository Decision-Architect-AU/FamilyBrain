BEGIN;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (2294, 'no-reply@statements.ailo.io', 'merged',
        true,
        false,
        '2026-12-15T08:19:38+00:00')
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 2294 WHERE person_id = 2309;
UPDATE personal.ndis_support SET provider_id = 2294 WHERE provider_id = 2309;
UPDATE personal.event SET person_id = 2294 WHERE person_id = 2309;
UPDATE personal.note SET person_id = 2294 WHERE person_id = 2309;
UPDATE personal.email_account SET owner_person_id = 2294 WHERE owner_person_id = 2309;
UPDATE personal.medication SET person_id = 2294 WHERE person_id = 2309;
UPDATE personal.event_participant SET person_id = 2294 WHERE person_id = 2309;
UPDATE personal.asset SET person_id = 2294 WHERE person_id = 2309;
UPDATE personal.asset_availability SET person_id = 2294 WHERE person_id = 2309;
UPDATE personal.routine_gap SET provider_person_id = 2294 WHERE provider_person_id = 2309;
UPDATE personal.routine_gap SET resolved_by_person_id = 2294 WHERE resolved_by_person_id = 2309;
UPDATE personal.calendar_availability_hint SET person_id = 2294 WHERE person_id = 2309;
UPDATE personal.asset SET provider_person_id = 2294 WHERE provider_person_id = 2309;
UPDATE personal.invoice_line_item SET practitioner_person_id = 2294 WHERE practitioner_person_id = 2309;
UPDATE personal.invoice_line_item SET subject_person_id = 2294 WHERE subject_person_id = 2309;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 2294 WHERE suggested_person_id = 2309;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 2294 WHERE resolved_person_id = 2309;
UPDATE personal.person SET owner_person_id = 2294 WHERE owner_person_id = 2309;
UPDATE personal.contact_email SET person_id = 2294 WHERE person_id = 2309;

UPDATE personal.person_view v SET person_id = 2294
 WHERE v.person_id = 2309
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 2294
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2309;
UPDATE personal.person_view v SET viewer_person_id = 2294
 WHERE v.viewer_person_id = 2309
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 2294
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2309;
DELETE FROM personal.person WHERE id = 2309;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (2294, 'no-reply@access.ailo.io', 'merged',
        true,
        false,
        '2026-09-30T05:32:50+00:00')
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 2294 WHERE person_id = 2348;
UPDATE personal.ndis_support SET provider_id = 2294 WHERE provider_id = 2348;
UPDATE personal.event SET person_id = 2294 WHERE person_id = 2348;
UPDATE personal.note SET person_id = 2294 WHERE person_id = 2348;
UPDATE personal.email_account SET owner_person_id = 2294 WHERE owner_person_id = 2348;
UPDATE personal.medication SET person_id = 2294 WHERE person_id = 2348;
UPDATE personal.event_participant SET person_id = 2294 WHERE person_id = 2348;
UPDATE personal.asset SET person_id = 2294 WHERE person_id = 2348;
UPDATE personal.asset_availability SET person_id = 2294 WHERE person_id = 2348;
UPDATE personal.routine_gap SET provider_person_id = 2294 WHERE provider_person_id = 2348;
UPDATE personal.routine_gap SET resolved_by_person_id = 2294 WHERE resolved_by_person_id = 2348;
UPDATE personal.calendar_availability_hint SET person_id = 2294 WHERE person_id = 2348;
UPDATE personal.asset SET provider_person_id = 2294 WHERE provider_person_id = 2348;
UPDATE personal.invoice_line_item SET practitioner_person_id = 2294 WHERE practitioner_person_id = 2348;
UPDATE personal.invoice_line_item SET subject_person_id = 2294 WHERE subject_person_id = 2348;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 2294 WHERE suggested_person_id = 2348;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 2294 WHERE resolved_person_id = 2348;
UPDATE personal.person SET owner_person_id = 2294 WHERE owner_person_id = 2348;
UPDATE personal.contact_email SET person_id = 2294 WHERE person_id = 2348;

UPDATE personal.person_view v SET person_id = 2294
 WHERE v.person_id = 2348
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 2294
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2348;
UPDATE personal.person_view v SET viewer_person_id = 2294
 WHERE v.viewer_person_id = 2348
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 2294
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2348;
DELETE FROM personal.person WHERE id = 2348;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (2294, 'hello@ailo.io', 'merged',
        true,
        false,
        '2026-06-23T00:38:34+00:00')
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 2294 WHERE person_id = 2551;
UPDATE personal.ndis_support SET provider_id = 2294 WHERE provider_id = 2551;
UPDATE personal.event SET person_id = 2294 WHERE person_id = 2551;
UPDATE personal.note SET person_id = 2294 WHERE person_id = 2551;
UPDATE personal.email_account SET owner_person_id = 2294 WHERE owner_person_id = 2551;
UPDATE personal.medication SET person_id = 2294 WHERE person_id = 2551;
UPDATE personal.event_participant SET person_id = 2294 WHERE person_id = 2551;
UPDATE personal.asset SET person_id = 2294 WHERE person_id = 2551;
UPDATE personal.asset_availability SET person_id = 2294 WHERE person_id = 2551;
UPDATE personal.routine_gap SET provider_person_id = 2294 WHERE provider_person_id = 2551;
UPDATE personal.routine_gap SET resolved_by_person_id = 2294 WHERE resolved_by_person_id = 2551;
UPDATE personal.calendar_availability_hint SET person_id = 2294 WHERE person_id = 2551;
UPDATE personal.asset SET provider_person_id = 2294 WHERE provider_person_id = 2551;
UPDATE personal.invoice_line_item SET practitioner_person_id = 2294 WHERE practitioner_person_id = 2551;
UPDATE personal.invoice_line_item SET subject_person_id = 2294 WHERE subject_person_id = 2551;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 2294 WHERE suggested_person_id = 2551;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 2294 WHERE resolved_person_id = 2551;
UPDATE personal.person SET owner_person_id = 2294 WHERE owner_person_id = 2551;
UPDATE personal.contact_email SET person_id = 2294 WHERE person_id = 2551;

UPDATE personal.person_view v SET person_id = 2294
 WHERE v.person_id = 2551
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 2294
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2551;
UPDATE personal.person_view v SET viewer_person_id = 2294
 WHERE v.viewer_person_id = 2551
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 2294
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2551;
DELETE FROM personal.person WHERE id = 2551;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (2370, 'accounts@australianpropertyscout.com.au', 'merged',
        true,
        false,
        '2026-03-04T23:24:04+00:00')
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 2370 WHERE person_id = 2503;
UPDATE personal.ndis_support SET provider_id = 2370 WHERE provider_id = 2503;
UPDATE personal.event SET person_id = 2370 WHERE person_id = 2503;
UPDATE personal.note SET person_id = 2370 WHERE person_id = 2503;
UPDATE personal.email_account SET owner_person_id = 2370 WHERE owner_person_id = 2503;
UPDATE personal.medication SET person_id = 2370 WHERE person_id = 2503;
UPDATE personal.event_participant SET person_id = 2370 WHERE person_id = 2503;
UPDATE personal.asset SET person_id = 2370 WHERE person_id = 2503;
UPDATE personal.asset_availability SET person_id = 2370 WHERE person_id = 2503;
UPDATE personal.routine_gap SET provider_person_id = 2370 WHERE provider_person_id = 2503;
UPDATE personal.routine_gap SET resolved_by_person_id = 2370 WHERE resolved_by_person_id = 2503;
UPDATE personal.calendar_availability_hint SET person_id = 2370 WHERE person_id = 2503;
UPDATE personal.asset SET provider_person_id = 2370 WHERE provider_person_id = 2503;
UPDATE personal.invoice_line_item SET practitioner_person_id = 2370 WHERE practitioner_person_id = 2503;
UPDATE personal.invoice_line_item SET subject_person_id = 2370 WHERE subject_person_id = 2503;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 2370 WHERE suggested_person_id = 2503;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 2370 WHERE resolved_person_id = 2503;
UPDATE personal.person SET owner_person_id = 2370 WHERE owner_person_id = 2503;
UPDATE personal.contact_email SET person_id = 2370 WHERE person_id = 2503;

UPDATE personal.person_view v SET person_id = 2370
 WHERE v.person_id = 2503
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 2370
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2503;
UPDATE personal.person_view v SET viewer_person_id = 2370
 WHERE v.viewer_person_id = 2503
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 2370
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2503;
DELETE FROM personal.person WHERE id = 2503;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (2370, 'marketing@australianpropertyscout.com.au', 'merged',
        true,
        false,
        NULL)
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 2370 WHERE person_id = 2685;
UPDATE personal.ndis_support SET provider_id = 2370 WHERE provider_id = 2685;
UPDATE personal.event SET person_id = 2370 WHERE person_id = 2685;
UPDATE personal.note SET person_id = 2370 WHERE person_id = 2685;
UPDATE personal.email_account SET owner_person_id = 2370 WHERE owner_person_id = 2685;
UPDATE personal.medication SET person_id = 2370 WHERE person_id = 2685;
UPDATE personal.event_participant SET person_id = 2370 WHERE person_id = 2685;
UPDATE personal.asset SET person_id = 2370 WHERE person_id = 2685;
UPDATE personal.asset_availability SET person_id = 2370 WHERE person_id = 2685;
UPDATE personal.routine_gap SET provider_person_id = 2370 WHERE provider_person_id = 2685;
UPDATE personal.routine_gap SET resolved_by_person_id = 2370 WHERE resolved_by_person_id = 2685;
UPDATE personal.calendar_availability_hint SET person_id = 2370 WHERE person_id = 2685;
UPDATE personal.asset SET provider_person_id = 2370 WHERE provider_person_id = 2685;
UPDATE personal.invoice_line_item SET practitioner_person_id = 2370 WHERE practitioner_person_id = 2685;
UPDATE personal.invoice_line_item SET subject_person_id = 2370 WHERE subject_person_id = 2685;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 2370 WHERE suggested_person_id = 2685;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 2370 WHERE resolved_person_id = 2685;
UPDATE personal.person SET owner_person_id = 2370 WHERE owner_person_id = 2685;
UPDATE personal.contact_email SET person_id = 2370 WHERE person_id = 2685;

UPDATE personal.person_view v SET person_id = 2370
 WHERE v.person_id = 2685
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 2370
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2685;
UPDATE personal.person_view v SET viewer_person_id = 2370
 WHERE v.viewer_person_id = 2685
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 2370
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2685;
DELETE FROM personal.person WHERE id = 2685;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (2442, '4533970545-frhp.h4f3.pdpy.aruc@property.booking.com', 'merged',
        false,
        true,
        '2024-09-20T23:29:51+00:00')
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 2442 WHERE person_id = 2555;
UPDATE personal.ndis_support SET provider_id = 2442 WHERE provider_id = 2555;
UPDATE personal.event SET person_id = 2442 WHERE person_id = 2555;
UPDATE personal.note SET person_id = 2442 WHERE person_id = 2555;
UPDATE personal.email_account SET owner_person_id = 2442 WHERE owner_person_id = 2555;
UPDATE personal.medication SET person_id = 2442 WHERE person_id = 2555;
UPDATE personal.event_participant SET person_id = 2442 WHERE person_id = 2555;
UPDATE personal.asset SET person_id = 2442 WHERE person_id = 2555;
UPDATE personal.asset_availability SET person_id = 2442 WHERE person_id = 2555;
UPDATE personal.routine_gap SET provider_person_id = 2442 WHERE provider_person_id = 2555;
UPDATE personal.routine_gap SET resolved_by_person_id = 2442 WHERE resolved_by_person_id = 2555;
UPDATE personal.calendar_availability_hint SET person_id = 2442 WHERE person_id = 2555;
UPDATE personal.asset SET provider_person_id = 2442 WHERE provider_person_id = 2555;
UPDATE personal.invoice_line_item SET practitioner_person_id = 2442 WHERE practitioner_person_id = 2555;
UPDATE personal.invoice_line_item SET subject_person_id = 2442 WHERE subject_person_id = 2555;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 2442 WHERE suggested_person_id = 2555;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 2442 WHERE resolved_person_id = 2555;
UPDATE personal.person SET owner_person_id = 2442 WHERE owner_person_id = 2555;
UPDATE personal.contact_email SET person_id = 2442 WHERE person_id = 2555;

UPDATE personal.person_view v SET person_id = 2442
 WHERE v.person_id = 2555
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 2442
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2555;
UPDATE personal.person_view v SET viewer_person_id = 2442
 WHERE v.viewer_person_id = 2555
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 2442
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2555;
DELETE FROM personal.person WHERE id = 2555;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (2442, 'noreply-payments@booking.com', 'merged',
        true,
        false,
        '2026-02-20T02:14:11+00:00')
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 2442 WHERE person_id = 2648;
UPDATE personal.ndis_support SET provider_id = 2442 WHERE provider_id = 2648;
UPDATE personal.event SET person_id = 2442 WHERE person_id = 2648;
UPDATE personal.note SET person_id = 2442 WHERE person_id = 2648;
UPDATE personal.email_account SET owner_person_id = 2442 WHERE owner_person_id = 2648;
UPDATE personal.medication SET person_id = 2442 WHERE person_id = 2648;
UPDATE personal.event_participant SET person_id = 2442 WHERE person_id = 2648;
UPDATE personal.asset SET person_id = 2442 WHERE person_id = 2648;
UPDATE personal.asset_availability SET person_id = 2442 WHERE person_id = 2648;
UPDATE personal.routine_gap SET provider_person_id = 2442 WHERE provider_person_id = 2648;
UPDATE personal.routine_gap SET resolved_by_person_id = 2442 WHERE resolved_by_person_id = 2648;
UPDATE personal.calendar_availability_hint SET person_id = 2442 WHERE person_id = 2648;
UPDATE personal.asset SET provider_person_id = 2442 WHERE provider_person_id = 2648;
UPDATE personal.invoice_line_item SET practitioner_person_id = 2442 WHERE practitioner_person_id = 2648;
UPDATE personal.invoice_line_item SET subject_person_id = 2442 WHERE subject_person_id = 2648;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 2442 WHERE suggested_person_id = 2648;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 2442 WHERE resolved_person_id = 2648;
UPDATE personal.person SET owner_person_id = 2442 WHERE owner_person_id = 2648;
UPDATE personal.contact_email SET person_id = 2442 WHERE person_id = 2648;

UPDATE personal.person_view v SET person_id = 2442
 WHERE v.person_id = 2648
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 2442
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2648;
UPDATE personal.person_view v SET viewer_person_id = 2442
 WHERE v.viewer_person_id = 2648
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 2442
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2648;
DELETE FROM personal.person WHERE id = 2648;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (2442, '5211840750-dzqw.vhpg.yqsw.bx7v@property.booking.com', 'merged',
        false,
        true,
        '2026-02-20T02:23:11+00:00')
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 2442 WHERE person_id = 2701;
UPDATE personal.ndis_support SET provider_id = 2442 WHERE provider_id = 2701;
UPDATE personal.event SET person_id = 2442 WHERE person_id = 2701;
UPDATE personal.note SET person_id = 2442 WHERE person_id = 2701;
UPDATE personal.email_account SET owner_person_id = 2442 WHERE owner_person_id = 2701;
UPDATE personal.medication SET person_id = 2442 WHERE person_id = 2701;
UPDATE personal.event_participant SET person_id = 2442 WHERE person_id = 2701;
UPDATE personal.asset SET person_id = 2442 WHERE person_id = 2701;
UPDATE personal.asset_availability SET person_id = 2442 WHERE person_id = 2701;
UPDATE personal.routine_gap SET provider_person_id = 2442 WHERE provider_person_id = 2701;
UPDATE personal.routine_gap SET resolved_by_person_id = 2442 WHERE resolved_by_person_id = 2701;
UPDATE personal.calendar_availability_hint SET person_id = 2442 WHERE person_id = 2701;
UPDATE personal.asset SET provider_person_id = 2442 WHERE provider_person_id = 2701;
UPDATE personal.invoice_line_item SET practitioner_person_id = 2442 WHERE practitioner_person_id = 2701;
UPDATE personal.invoice_line_item SET subject_person_id = 2442 WHERE subject_person_id = 2701;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 2442 WHERE suggested_person_id = 2701;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 2442 WHERE resolved_person_id = 2701;
UPDATE personal.person SET owner_person_id = 2442 WHERE owner_person_id = 2701;
UPDATE personal.contact_email SET person_id = 2442 WHERE person_id = 2701;

UPDATE personal.person_view v SET person_id = 2442
 WHERE v.person_id = 2701
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 2442
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2701;
UPDATE personal.person_view v SET viewer_person_id = 2442
 WHERE v.viewer_person_id = 2701
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 2442
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2701;
DELETE FROM personal.person WHERE id = 2701;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (2442, 'email.campaign@sg.booking.com', 'merged',
        true,
        false,
        '2025-04-28T23:27:47+00:00')
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 2442 WHERE person_id = 2715;
UPDATE personal.ndis_support SET provider_id = 2442 WHERE provider_id = 2715;
UPDATE personal.event SET person_id = 2442 WHERE person_id = 2715;
UPDATE personal.note SET person_id = 2442 WHERE person_id = 2715;
UPDATE personal.email_account SET owner_person_id = 2442 WHERE owner_person_id = 2715;
UPDATE personal.medication SET person_id = 2442 WHERE person_id = 2715;
UPDATE personal.event_participant SET person_id = 2442 WHERE person_id = 2715;
UPDATE personal.asset SET person_id = 2442 WHERE person_id = 2715;
UPDATE personal.asset_availability SET person_id = 2442 WHERE person_id = 2715;
UPDATE personal.routine_gap SET provider_person_id = 2442 WHERE provider_person_id = 2715;
UPDATE personal.routine_gap SET resolved_by_person_id = 2442 WHERE resolved_by_person_id = 2715;
UPDATE personal.calendar_availability_hint SET person_id = 2442 WHERE person_id = 2715;
UPDATE personal.asset SET provider_person_id = 2442 WHERE provider_person_id = 2715;
UPDATE personal.invoice_line_item SET practitioner_person_id = 2442 WHERE practitioner_person_id = 2715;
UPDATE personal.invoice_line_item SET subject_person_id = 2442 WHERE subject_person_id = 2715;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 2442 WHERE suggested_person_id = 2715;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 2442 WHERE resolved_person_id = 2715;
UPDATE personal.person SET owner_person_id = 2442 WHERE owner_person_id = 2715;
UPDATE personal.contact_email SET person_id = 2442 WHERE person_id = 2715;

UPDATE personal.person_view v SET person_id = 2442
 WHERE v.person_id = 2715
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 2442
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2715;
UPDATE personal.person_view v SET viewer_person_id = 2442
 WHERE v.viewer_person_id = 2715
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 2442
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2715;
DELETE FROM personal.person WHERE id = 2715;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (2442, '5242558798-uzs8.9v7q.cdf9.mfth@property.booking.com', 'merged',
        false,
        true,
        '2026-01-16T08:37:21+00:00')
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 2442 WHERE person_id = 2725;
UPDATE personal.ndis_support SET provider_id = 2442 WHERE provider_id = 2725;
UPDATE personal.event SET person_id = 2442 WHERE person_id = 2725;
UPDATE personal.note SET person_id = 2442 WHERE person_id = 2725;
UPDATE personal.email_account SET owner_person_id = 2442 WHERE owner_person_id = 2725;
UPDATE personal.medication SET person_id = 2442 WHERE person_id = 2725;
UPDATE personal.event_participant SET person_id = 2442 WHERE person_id = 2725;
UPDATE personal.asset SET person_id = 2442 WHERE person_id = 2725;
UPDATE personal.asset_availability SET person_id = 2442 WHERE person_id = 2725;
UPDATE personal.routine_gap SET provider_person_id = 2442 WHERE provider_person_id = 2725;
UPDATE personal.routine_gap SET resolved_by_person_id = 2442 WHERE resolved_by_person_id = 2725;
UPDATE personal.calendar_availability_hint SET person_id = 2442 WHERE person_id = 2725;
UPDATE personal.asset SET provider_person_id = 2442 WHERE provider_person_id = 2725;
UPDATE personal.invoice_line_item SET practitioner_person_id = 2442 WHERE practitioner_person_id = 2725;
UPDATE personal.invoice_line_item SET subject_person_id = 2442 WHERE subject_person_id = 2725;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 2442 WHERE suggested_person_id = 2725;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 2442 WHERE resolved_person_id = 2725;
UPDATE personal.person SET owner_person_id = 2442 WHERE owner_person_id = 2725;
UPDATE personal.contact_email SET person_id = 2442 WHERE person_id = 2725;

UPDATE personal.person_view v SET person_id = 2442
 WHERE v.person_id = 2725
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 2442
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2725;
UPDATE personal.person_view v SET viewer_person_id = 2442
 WHERE v.viewer_person_id = 2725
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 2442
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2725;
DELETE FROM personal.person WHERE id = 2725;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (2442, '4822309508-vzr2.uvch.rbgn.hav2@property.booking.com', 'merged',
        false,
        true,
        '2025-02-27T05:22:43+00:00')
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 2442 WHERE person_id = 2732;
UPDATE personal.ndis_support SET provider_id = 2442 WHERE provider_id = 2732;
UPDATE personal.event SET person_id = 2442 WHERE person_id = 2732;
UPDATE personal.note SET person_id = 2442 WHERE person_id = 2732;
UPDATE personal.email_account SET owner_person_id = 2442 WHERE owner_person_id = 2732;
UPDATE personal.medication SET person_id = 2442 WHERE person_id = 2732;
UPDATE personal.event_participant SET person_id = 2442 WHERE person_id = 2732;
UPDATE personal.asset SET person_id = 2442 WHERE person_id = 2732;
UPDATE personal.asset_availability SET person_id = 2442 WHERE person_id = 2732;
UPDATE personal.routine_gap SET provider_person_id = 2442 WHERE provider_person_id = 2732;
UPDATE personal.routine_gap SET resolved_by_person_id = 2442 WHERE resolved_by_person_id = 2732;
UPDATE personal.calendar_availability_hint SET person_id = 2442 WHERE person_id = 2732;
UPDATE personal.asset SET provider_person_id = 2442 WHERE provider_person_id = 2732;
UPDATE personal.invoice_line_item SET practitioner_person_id = 2442 WHERE practitioner_person_id = 2732;
UPDATE personal.invoice_line_item SET subject_person_id = 2442 WHERE subject_person_id = 2732;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 2442 WHERE suggested_person_id = 2732;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 2442 WHERE resolved_person_id = 2732;
UPDATE personal.person SET owner_person_id = 2442 WHERE owner_person_id = 2732;
UPDATE personal.contact_email SET person_id = 2442 WHERE person_id = 2732;

UPDATE personal.person_view v SET person_id = 2442
 WHERE v.person_id = 2732
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 2442
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2732;
UPDATE personal.person_view v SET viewer_person_id = 2442
 WHERE v.viewer_person_id = 2732
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 2442
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2732;
DELETE FROM personal.person WHERE id = 2732;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (2442, '5312155977-xjp8.rgc6.gxgt.vgsk@property.booking.com', 'merged',
        false,
        true,
        '2025-11-14T22:04:02+00:00')
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 2442 WHERE person_id = 2739;
UPDATE personal.ndis_support SET provider_id = 2442 WHERE provider_id = 2739;
UPDATE personal.event SET person_id = 2442 WHERE person_id = 2739;
UPDATE personal.note SET person_id = 2442 WHERE person_id = 2739;
UPDATE personal.email_account SET owner_person_id = 2442 WHERE owner_person_id = 2739;
UPDATE personal.medication SET person_id = 2442 WHERE person_id = 2739;
UPDATE personal.event_participant SET person_id = 2442 WHERE person_id = 2739;
UPDATE personal.asset SET person_id = 2442 WHERE person_id = 2739;
UPDATE personal.asset_availability SET person_id = 2442 WHERE person_id = 2739;
UPDATE personal.routine_gap SET provider_person_id = 2442 WHERE provider_person_id = 2739;
UPDATE personal.routine_gap SET resolved_by_person_id = 2442 WHERE resolved_by_person_id = 2739;
UPDATE personal.calendar_availability_hint SET person_id = 2442 WHERE person_id = 2739;
UPDATE personal.asset SET provider_person_id = 2442 WHERE provider_person_id = 2739;
UPDATE personal.invoice_line_item SET practitioner_person_id = 2442 WHERE practitioner_person_id = 2739;
UPDATE personal.invoice_line_item SET subject_person_id = 2442 WHERE subject_person_id = 2739;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 2442 WHERE suggested_person_id = 2739;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 2442 WHERE resolved_person_id = 2739;
UPDATE personal.person SET owner_person_id = 2442 WHERE owner_person_id = 2739;
UPDATE personal.contact_email SET person_id = 2442 WHERE person_id = 2739;

UPDATE personal.person_view v SET person_id = 2442
 WHERE v.person_id = 2739
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 2442
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2739;
UPDATE personal.person_view v SET viewer_person_id = 2442
 WHERE v.viewer_person_id = 2739
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 2442
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2739;
DELETE FROM personal.person WHERE id = 2739;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (2320, 'no-reply@council.brisbane.qld.gov.au', 'merged',
        true,
        false,
        '2026-11-16T00:58:29+00:00')
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 2320 WHERE person_id = 2384;
UPDATE personal.ndis_support SET provider_id = 2320 WHERE provider_id = 2384;
UPDATE personal.event SET person_id = 2320 WHERE person_id = 2384;
UPDATE personal.note SET person_id = 2320 WHERE person_id = 2384;
UPDATE personal.email_account SET owner_person_id = 2320 WHERE owner_person_id = 2384;
UPDATE personal.medication SET person_id = 2320 WHERE person_id = 2384;
UPDATE personal.event_participant SET person_id = 2320 WHERE person_id = 2384;
UPDATE personal.asset SET person_id = 2320 WHERE person_id = 2384;
UPDATE personal.asset_availability SET person_id = 2320 WHERE person_id = 2384;
UPDATE personal.routine_gap SET provider_person_id = 2320 WHERE provider_person_id = 2384;
UPDATE personal.routine_gap SET resolved_by_person_id = 2320 WHERE resolved_by_person_id = 2384;
UPDATE personal.calendar_availability_hint SET person_id = 2320 WHERE person_id = 2384;
UPDATE personal.asset SET provider_person_id = 2320 WHERE provider_person_id = 2384;
UPDATE personal.invoice_line_item SET practitioner_person_id = 2320 WHERE practitioner_person_id = 2384;
UPDATE personal.invoice_line_item SET subject_person_id = 2320 WHERE subject_person_id = 2384;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 2320 WHERE suggested_person_id = 2384;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 2320 WHERE resolved_person_id = 2384;
UPDATE personal.person SET owner_person_id = 2320 WHERE owner_person_id = 2384;
UPDATE personal.contact_email SET person_id = 2320 WHERE person_id = 2384;

UPDATE personal.person_view v SET person_id = 2320
 WHERE v.person_id = 2384
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 2320
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2384;
UPDATE personal.person_view v SET viewer_person_id = 2320
 WHERE v.viewer_person_id = 2384
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 2320
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2384;
DELETE FROM personal.person WHERE id = 2384;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (8, 'accounts@centreofmovement.com.au', 'merged',
        true,
        false,
        '2026-12-14T20:25:14+00:00')
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 8 WHERE person_id = 2304;
UPDATE personal.ndis_support SET provider_id = 8 WHERE provider_id = 2304;
UPDATE personal.event SET person_id = 8 WHERE person_id = 2304;
UPDATE personal.note SET person_id = 8 WHERE person_id = 2304;
UPDATE personal.email_account SET owner_person_id = 8 WHERE owner_person_id = 2304;
UPDATE personal.medication SET person_id = 8 WHERE person_id = 2304;
UPDATE personal.event_participant SET person_id = 8 WHERE person_id = 2304;
UPDATE personal.asset SET person_id = 8 WHERE person_id = 2304;
UPDATE personal.asset_availability SET person_id = 8 WHERE person_id = 2304;
UPDATE personal.routine_gap SET provider_person_id = 8 WHERE provider_person_id = 2304;
UPDATE personal.routine_gap SET resolved_by_person_id = 8 WHERE resolved_by_person_id = 2304;
UPDATE personal.calendar_availability_hint SET person_id = 8 WHERE person_id = 2304;
UPDATE personal.asset SET provider_person_id = 8 WHERE provider_person_id = 2304;
UPDATE personal.invoice_line_item SET practitioner_person_id = 8 WHERE practitioner_person_id = 2304;
UPDATE personal.invoice_line_item SET subject_person_id = 8 WHERE subject_person_id = 2304;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 8 WHERE suggested_person_id = 2304;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 8 WHERE resolved_person_id = 2304;
UPDATE personal.person SET owner_person_id = 8 WHERE owner_person_id = 2304;
UPDATE personal.contact_email SET person_id = 8 WHERE person_id = 2304;

UPDATE personal.person_view v SET person_id = 8
 WHERE v.person_id = 2304
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 8
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2304;
UPDATE personal.person_view v SET viewer_person_id = 8
 WHERE v.viewer_person_id = 2304
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 8
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2304;
DELETE FROM personal.person WHERE id = 2304;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (2462, 'noreply@corelogic.com.au', 'merged',
        true,
        false,
        '2026-01-29T00:38:44+00:00')
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 2462 WHERE person_id = 2454;
UPDATE personal.ndis_support SET provider_id = 2462 WHERE provider_id = 2454;
UPDATE personal.event SET person_id = 2462 WHERE person_id = 2454;
UPDATE personal.note SET person_id = 2462 WHERE person_id = 2454;
UPDATE personal.email_account SET owner_person_id = 2462 WHERE owner_person_id = 2454;
UPDATE personal.medication SET person_id = 2462 WHERE person_id = 2454;
UPDATE personal.event_participant SET person_id = 2462 WHERE person_id = 2454;
UPDATE personal.asset SET person_id = 2462 WHERE person_id = 2454;
UPDATE personal.asset_availability SET person_id = 2462 WHERE person_id = 2454;
UPDATE personal.routine_gap SET provider_person_id = 2462 WHERE provider_person_id = 2454;
UPDATE personal.routine_gap SET resolved_by_person_id = 2462 WHERE resolved_by_person_id = 2454;
UPDATE personal.calendar_availability_hint SET person_id = 2462 WHERE person_id = 2454;
UPDATE personal.asset SET provider_person_id = 2462 WHERE provider_person_id = 2454;
UPDATE personal.invoice_line_item SET practitioner_person_id = 2462 WHERE practitioner_person_id = 2454;
UPDATE personal.invoice_line_item SET subject_person_id = 2462 WHERE subject_person_id = 2454;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 2462 WHERE suggested_person_id = 2454;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 2462 WHERE resolved_person_id = 2454;
UPDATE personal.person SET owner_person_id = 2462 WHERE owner_person_id = 2454;
UPDATE personal.contact_email SET person_id = 2462 WHERE person_id = 2454;

UPDATE personal.person_view v SET person_id = 2462
 WHERE v.person_id = 2454
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 2462
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2454;
UPDATE personal.person_view v SET viewer_person_id = 2462
 WHERE v.viewer_person_id = 2454
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 2462
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2454;
DELETE FROM personal.person WHERE id = 2454;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (2481, 'admin@daringandyoung.com', 'merged',
        true,
        false,
        '2026-12-14T23:27:37+00:00')
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 2481 WHERE person_id = 2459;
UPDATE personal.ndis_support SET provider_id = 2481 WHERE provider_id = 2459;
UPDATE personal.event SET person_id = 2481 WHERE person_id = 2459;
UPDATE personal.note SET person_id = 2481 WHERE person_id = 2459;
UPDATE personal.email_account SET owner_person_id = 2481 WHERE owner_person_id = 2459;
UPDATE personal.medication SET person_id = 2481 WHERE person_id = 2459;
UPDATE personal.event_participant SET person_id = 2481 WHERE person_id = 2459;
UPDATE personal.asset SET person_id = 2481 WHERE person_id = 2459;
UPDATE personal.asset_availability SET person_id = 2481 WHERE person_id = 2459;
UPDATE personal.routine_gap SET provider_person_id = 2481 WHERE provider_person_id = 2459;
UPDATE personal.routine_gap SET resolved_by_person_id = 2481 WHERE resolved_by_person_id = 2459;
UPDATE personal.calendar_availability_hint SET person_id = 2481 WHERE person_id = 2459;
UPDATE personal.asset SET provider_person_id = 2481 WHERE provider_person_id = 2459;
UPDATE personal.invoice_line_item SET practitioner_person_id = 2481 WHERE practitioner_person_id = 2459;
UPDATE personal.invoice_line_item SET subject_person_id = 2481 WHERE subject_person_id = 2459;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 2481 WHERE suggested_person_id = 2459;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 2481 WHERE resolved_person_id = 2459;
UPDATE personal.person SET owner_person_id = 2481 WHERE owner_person_id = 2459;
UPDATE personal.contact_email SET person_id = 2481 WHERE person_id = 2459;

UPDATE personal.person_view v SET person_id = 2481
 WHERE v.person_id = 2459
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 2481
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2459;
UPDATE personal.person_view v SET viewer_person_id = 2481
 WHERE v.viewer_person_id = 2459
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 2481
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2459;
DELETE FROM personal.person WHERE id = 2459;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (2572, 'info@trans.firstmac.com.au', 'merged',
        true,
        false,
        '2026-11-09T23:04:43+00:00')
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 2572 WHERE person_id = 2435;
UPDATE personal.ndis_support SET provider_id = 2572 WHERE provider_id = 2435;
UPDATE personal.event SET person_id = 2572 WHERE person_id = 2435;
UPDATE personal.note SET person_id = 2572 WHERE person_id = 2435;
UPDATE personal.email_account SET owner_person_id = 2572 WHERE owner_person_id = 2435;
UPDATE personal.medication SET person_id = 2572 WHERE person_id = 2435;
UPDATE personal.event_participant SET person_id = 2572 WHERE person_id = 2435;
UPDATE personal.asset SET person_id = 2572 WHERE person_id = 2435;
UPDATE personal.asset_availability SET person_id = 2572 WHERE person_id = 2435;
UPDATE personal.routine_gap SET provider_person_id = 2572 WHERE provider_person_id = 2435;
UPDATE personal.routine_gap SET resolved_by_person_id = 2572 WHERE resolved_by_person_id = 2435;
UPDATE personal.calendar_availability_hint SET person_id = 2572 WHERE person_id = 2435;
UPDATE personal.asset SET provider_person_id = 2572 WHERE provider_person_id = 2435;
UPDATE personal.invoice_line_item SET practitioner_person_id = 2572 WHERE practitioner_person_id = 2435;
UPDATE personal.invoice_line_item SET subject_person_id = 2572 WHERE subject_person_id = 2435;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 2572 WHERE suggested_person_id = 2435;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 2572 WHERE resolved_person_id = 2435;
UPDATE personal.person SET owner_person_id = 2572 WHERE owner_person_id = 2435;
UPDATE personal.contact_email SET person_id = 2572 WHERE person_id = 2435;

UPDATE personal.person_view v SET person_id = 2572
 WHERE v.person_id = 2435
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 2572
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2435;
UPDATE personal.person_view v SET viewer_person_id = 2572
 WHERE v.viewer_person_id = 2435
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 2572
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2435;
DELETE FROM personal.person WHERE id = 2435;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (2572, 'sales@firstmac.com.au', 'merged',
        true,
        false,
        '2026-01-12T22:37:14+00:00')
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 2572 WHERE person_id = 2455;
UPDATE personal.ndis_support SET provider_id = 2572 WHERE provider_id = 2455;
UPDATE personal.event SET person_id = 2572 WHERE person_id = 2455;
UPDATE personal.note SET person_id = 2572 WHERE person_id = 2455;
UPDATE personal.email_account SET owner_person_id = 2572 WHERE owner_person_id = 2455;
UPDATE personal.medication SET person_id = 2572 WHERE person_id = 2455;
UPDATE personal.event_participant SET person_id = 2572 WHERE person_id = 2455;
UPDATE personal.asset SET person_id = 2572 WHERE person_id = 2455;
UPDATE personal.asset_availability SET person_id = 2572 WHERE person_id = 2455;
UPDATE personal.routine_gap SET provider_person_id = 2572 WHERE provider_person_id = 2455;
UPDATE personal.routine_gap SET resolved_by_person_id = 2572 WHERE resolved_by_person_id = 2455;
UPDATE personal.calendar_availability_hint SET person_id = 2572 WHERE person_id = 2455;
UPDATE personal.asset SET provider_person_id = 2572 WHERE provider_person_id = 2455;
UPDATE personal.invoice_line_item SET practitioner_person_id = 2572 WHERE practitioner_person_id = 2455;
UPDATE personal.invoice_line_item SET subject_person_id = 2572 WHERE subject_person_id = 2455;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 2572 WHERE suggested_person_id = 2455;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 2572 WHERE resolved_person_id = 2455;
UPDATE personal.person SET owner_person_id = 2572 WHERE owner_person_id = 2455;
UPDATE personal.contact_email SET person_id = 2572 WHERE person_id = 2455;

UPDATE personal.person_view v SET person_id = 2572
 WHERE v.person_id = 2455
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 2572
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2455;
UPDATE personal.person_view v SET viewer_person_id = 2572
 WHERE v.viewer_person_id = 2455
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 2572
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2455;
DELETE FROM personal.person WHERE id = 2455;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (2507, 'support@kamatera.com', 'merged',
        true,
        false,
        '2026-06-18T22:40:42+00:00')
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 2507 WHERE person_id = 2570;
UPDATE personal.ndis_support SET provider_id = 2507 WHERE provider_id = 2570;
UPDATE personal.event SET person_id = 2507 WHERE person_id = 2570;
UPDATE personal.note SET person_id = 2507 WHERE person_id = 2570;
UPDATE personal.email_account SET owner_person_id = 2507 WHERE owner_person_id = 2570;
UPDATE personal.medication SET person_id = 2507 WHERE person_id = 2570;
UPDATE personal.event_participant SET person_id = 2507 WHERE person_id = 2570;
UPDATE personal.asset SET person_id = 2507 WHERE person_id = 2570;
UPDATE personal.asset_availability SET person_id = 2507 WHERE person_id = 2570;
UPDATE personal.routine_gap SET provider_person_id = 2507 WHERE provider_person_id = 2570;
UPDATE personal.routine_gap SET resolved_by_person_id = 2507 WHERE resolved_by_person_id = 2570;
UPDATE personal.calendar_availability_hint SET person_id = 2507 WHERE person_id = 2570;
UPDATE personal.asset SET provider_person_id = 2507 WHERE provider_person_id = 2570;
UPDATE personal.invoice_line_item SET practitioner_person_id = 2507 WHERE practitioner_person_id = 2570;
UPDATE personal.invoice_line_item SET subject_person_id = 2507 WHERE subject_person_id = 2570;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 2507 WHERE suggested_person_id = 2570;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 2507 WHERE resolved_person_id = 2570;
UPDATE personal.person SET owner_person_id = 2507 WHERE owner_person_id = 2570;
UPDATE personal.contact_email SET person_id = 2507 WHERE person_id = 2570;

UPDATE personal.person_view v SET person_id = 2507
 WHERE v.person_id = 2570
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 2507
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2570;
UPDATE personal.person_view v SET viewer_person_id = 2507
 WHERE v.viewer_person_id = 2570
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 2507
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2570;
DELETE FROM personal.person WHERE id = 2570;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (2575, 'no-reply@notification.macquarie.com', 'merged',
        true,
        false,
        '2026-11-19T06:27:39+00:00')
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 2575 WHERE person_id = 2345;
UPDATE personal.ndis_support SET provider_id = 2575 WHERE provider_id = 2345;
UPDATE personal.event SET person_id = 2575 WHERE person_id = 2345;
UPDATE personal.note SET person_id = 2575 WHERE person_id = 2345;
UPDATE personal.email_account SET owner_person_id = 2575 WHERE owner_person_id = 2345;
UPDATE personal.medication SET person_id = 2575 WHERE person_id = 2345;
UPDATE personal.event_participant SET person_id = 2575 WHERE person_id = 2345;
UPDATE personal.asset SET person_id = 2575 WHERE person_id = 2345;
UPDATE personal.asset_availability SET person_id = 2575 WHERE person_id = 2345;
UPDATE personal.routine_gap SET provider_person_id = 2575 WHERE provider_person_id = 2345;
UPDATE personal.routine_gap SET resolved_by_person_id = 2575 WHERE resolved_by_person_id = 2345;
UPDATE personal.calendar_availability_hint SET person_id = 2575 WHERE person_id = 2345;
UPDATE personal.asset SET provider_person_id = 2575 WHERE provider_person_id = 2345;
UPDATE personal.invoice_line_item SET practitioner_person_id = 2575 WHERE practitioner_person_id = 2345;
UPDATE personal.invoice_line_item SET subject_person_id = 2575 WHERE subject_person_id = 2345;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 2575 WHERE suggested_person_id = 2345;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 2575 WHERE resolved_person_id = 2345;
UPDATE personal.person SET owner_person_id = 2575 WHERE owner_person_id = 2345;
UPDATE personal.contact_email SET person_id = 2575 WHERE person_id = 2345;

UPDATE personal.person_view v SET person_id = 2575
 WHERE v.person_id = 2345
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 2575
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2345;
UPDATE personal.person_view v SET viewer_person_id = 2575
 WHERE v.viewer_person_id = 2345
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 2575
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2345;
DELETE FROM personal.person WHERE id = 2345;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (2575, 'no-reply@communications.macquarie.com', 'merged',
        true,
        false,
        '2026-05-26T02:02:18+00:00')
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 2575 WHERE person_id = 2444;
UPDATE personal.ndis_support SET provider_id = 2575 WHERE provider_id = 2444;
UPDATE personal.event SET person_id = 2575 WHERE person_id = 2444;
UPDATE personal.note SET person_id = 2575 WHERE person_id = 2444;
UPDATE personal.email_account SET owner_person_id = 2575 WHERE owner_person_id = 2444;
UPDATE personal.medication SET person_id = 2575 WHERE person_id = 2444;
UPDATE personal.event_participant SET person_id = 2575 WHERE person_id = 2444;
UPDATE personal.asset SET person_id = 2575 WHERE person_id = 2444;
UPDATE personal.asset_availability SET person_id = 2575 WHERE person_id = 2444;
UPDATE personal.routine_gap SET provider_person_id = 2575 WHERE provider_person_id = 2444;
UPDATE personal.routine_gap SET resolved_by_person_id = 2575 WHERE resolved_by_person_id = 2444;
UPDATE personal.calendar_availability_hint SET person_id = 2575 WHERE person_id = 2444;
UPDATE personal.asset SET provider_person_id = 2575 WHERE provider_person_id = 2444;
UPDATE personal.invoice_line_item SET practitioner_person_id = 2575 WHERE practitioner_person_id = 2444;
UPDATE personal.invoice_line_item SET subject_person_id = 2575 WHERE subject_person_id = 2444;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 2575 WHERE suggested_person_id = 2444;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 2575 WHERE resolved_person_id = 2444;
UPDATE personal.person SET owner_person_id = 2575 WHERE owner_person_id = 2444;
UPDATE personal.contact_email SET person_id = 2575 WHERE person_id = 2444;

UPDATE personal.person_view v SET person_id = 2575
 WHERE v.person_id = 2444
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 2575
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2444;
UPDATE personal.person_view v SET viewer_person_id = 2575
 WHERE v.viewer_person_id = 2444
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 2575
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2444;
DELETE FROM personal.person WHERE id = 2444;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (2399, 'customerservice@mamoney.com.au', 'merged',
        true,
        false,
        '2026-04-10T04:16:14+00:00')
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 2399 WHERE person_id = 2374;
UPDATE personal.ndis_support SET provider_id = 2399 WHERE provider_id = 2374;
UPDATE personal.event SET person_id = 2399 WHERE person_id = 2374;
UPDATE personal.note SET person_id = 2399 WHERE person_id = 2374;
UPDATE personal.email_account SET owner_person_id = 2399 WHERE owner_person_id = 2374;
UPDATE personal.medication SET person_id = 2399 WHERE person_id = 2374;
UPDATE personal.event_participant SET person_id = 2399 WHERE person_id = 2374;
UPDATE personal.asset SET person_id = 2399 WHERE person_id = 2374;
UPDATE personal.asset_availability SET person_id = 2399 WHERE person_id = 2374;
UPDATE personal.routine_gap SET provider_person_id = 2399 WHERE provider_person_id = 2374;
UPDATE personal.routine_gap SET resolved_by_person_id = 2399 WHERE resolved_by_person_id = 2374;
UPDATE personal.calendar_availability_hint SET person_id = 2399 WHERE person_id = 2374;
UPDATE personal.asset SET provider_person_id = 2399 WHERE provider_person_id = 2374;
UPDATE personal.invoice_line_item SET practitioner_person_id = 2399 WHERE practitioner_person_id = 2374;
UPDATE personal.invoice_line_item SET subject_person_id = 2399 WHERE subject_person_id = 2374;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 2399 WHERE suggested_person_id = 2374;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 2399 WHERE resolved_person_id = 2374;
UPDATE personal.person SET owner_person_id = 2399 WHERE owner_person_id = 2374;
UPDATE personal.contact_email SET person_id = 2399 WHERE person_id = 2374;

UPDATE personal.person_view v SET person_id = 2399
 WHERE v.person_id = 2374
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 2399
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2374;
UPDATE personal.person_view v SET viewer_person_id = 2399
 WHERE v.viewer_person_id = 2374
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 2399
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2374;
DELETE FROM personal.person WHERE id = 2374;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (2651, 'no-reply@comms.ramsayhealth.com.au', 'merged',
        true,
        false,
        NULL)
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 2651 WHERE person_id = 2547;
UPDATE personal.ndis_support SET provider_id = 2651 WHERE provider_id = 2547;
UPDATE personal.event SET person_id = 2651 WHERE person_id = 2547;
UPDATE personal.note SET person_id = 2651 WHERE person_id = 2547;
UPDATE personal.email_account SET owner_person_id = 2651 WHERE owner_person_id = 2547;
UPDATE personal.medication SET person_id = 2651 WHERE person_id = 2547;
UPDATE personal.event_participant SET person_id = 2651 WHERE person_id = 2547;
UPDATE personal.asset SET person_id = 2651 WHERE person_id = 2547;
UPDATE personal.asset_availability SET person_id = 2651 WHERE person_id = 2547;
UPDATE personal.routine_gap SET provider_person_id = 2651 WHERE provider_person_id = 2547;
UPDATE personal.routine_gap SET resolved_by_person_id = 2651 WHERE resolved_by_person_id = 2547;
UPDATE personal.calendar_availability_hint SET person_id = 2651 WHERE person_id = 2547;
UPDATE personal.asset SET provider_person_id = 2651 WHERE provider_person_id = 2547;
UPDATE personal.invoice_line_item SET practitioner_person_id = 2651 WHERE practitioner_person_id = 2547;
UPDATE personal.invoice_line_item SET subject_person_id = 2651 WHERE subject_person_id = 2547;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 2651 WHERE suggested_person_id = 2547;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 2651 WHERE resolved_person_id = 2547;
UPDATE personal.person SET owner_person_id = 2651 WHERE owner_person_id = 2547;
UPDATE personal.contact_email SET person_id = 2651 WHERE person_id = 2547;

UPDATE personal.person_view v SET person_id = 2651
 WHERE v.person_id = 2547
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 2651
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2547;
UPDATE personal.person_view v SET viewer_person_id = 2651
 WHERE v.viewer_person_id = 2547
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 2651
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2547;
DELETE FROM personal.person WHERE id = 2547;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (2373, 'customercare@resimac.com.au', 'merged',
        true,
        false,
        '2026-11-07T15:37:58+00:00')
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 2373 WHERE person_id = 2301;
UPDATE personal.ndis_support SET provider_id = 2373 WHERE provider_id = 2301;
UPDATE personal.event SET person_id = 2373 WHERE person_id = 2301;
UPDATE personal.note SET person_id = 2373 WHERE person_id = 2301;
UPDATE personal.email_account SET owner_person_id = 2373 WHERE owner_person_id = 2301;
UPDATE personal.medication SET person_id = 2373 WHERE person_id = 2301;
UPDATE personal.event_participant SET person_id = 2373 WHERE person_id = 2301;
UPDATE personal.asset SET person_id = 2373 WHERE person_id = 2301;
UPDATE personal.asset_availability SET person_id = 2373 WHERE person_id = 2301;
UPDATE personal.routine_gap SET provider_person_id = 2373 WHERE provider_person_id = 2301;
UPDATE personal.routine_gap SET resolved_by_person_id = 2373 WHERE resolved_by_person_id = 2301;
UPDATE personal.calendar_availability_hint SET person_id = 2373 WHERE person_id = 2301;
UPDATE personal.asset SET provider_person_id = 2373 WHERE provider_person_id = 2301;
UPDATE personal.invoice_line_item SET practitioner_person_id = 2373 WHERE practitioner_person_id = 2301;
UPDATE personal.invoice_line_item SET subject_person_id = 2373 WHERE subject_person_id = 2301;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 2373 WHERE suggested_person_id = 2301;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 2373 WHERE resolved_person_id = 2301;
UPDATE personal.person SET owner_person_id = 2373 WHERE owner_person_id = 2301;
UPDATE personal.contact_email SET person_id = 2373 WHERE person_id = 2301;

UPDATE personal.person_view v SET person_id = 2373
 WHERE v.person_id = 2301
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 2373
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2301;
UPDATE personal.person_view v SET viewer_person_id = 2373
 WHERE v.viewer_person_id = 2301
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 2373
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2301;
DELETE FROM personal.person WHERE id = 2301;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (2673, 'info@sellinstyle.com.au', 'merged',
        true,
        false,
        '2026-10-23T02:32:20+00:00')
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 2673 WHERE person_id = 2623;
UPDATE personal.ndis_support SET provider_id = 2673 WHERE provider_id = 2623;
UPDATE personal.event SET person_id = 2673 WHERE person_id = 2623;
UPDATE personal.note SET person_id = 2673 WHERE person_id = 2623;
UPDATE personal.email_account SET owner_person_id = 2673 WHERE owner_person_id = 2623;
UPDATE personal.medication SET person_id = 2673 WHERE person_id = 2623;
UPDATE personal.event_participant SET person_id = 2673 WHERE person_id = 2623;
UPDATE personal.asset SET person_id = 2673 WHERE person_id = 2623;
UPDATE personal.asset_availability SET person_id = 2673 WHERE person_id = 2623;
UPDATE personal.routine_gap SET provider_person_id = 2673 WHERE provider_person_id = 2623;
UPDATE personal.routine_gap SET resolved_by_person_id = 2673 WHERE resolved_by_person_id = 2623;
UPDATE personal.calendar_availability_hint SET person_id = 2673 WHERE person_id = 2623;
UPDATE personal.asset SET provider_person_id = 2673 WHERE provider_person_id = 2623;
UPDATE personal.invoice_line_item SET practitioner_person_id = 2673 WHERE practitioner_person_id = 2623;
UPDATE personal.invoice_line_item SET subject_person_id = 2673 WHERE subject_person_id = 2623;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 2673 WHERE suggested_person_id = 2623;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 2673 WHERE resolved_person_id = 2623;
UPDATE personal.person SET owner_person_id = 2673 WHERE owner_person_id = 2623;
UPDATE personal.contact_email SET person_id = 2673 WHERE person_id = 2623;

UPDATE personal.person_view v SET person_id = 2673
 WHERE v.person_id = 2623
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 2673
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2623;
UPDATE personal.person_view v SET viewer_person_id = 2673
 WHERE v.viewer_person_id = 2623
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 2673
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2623;
DELETE FROM personal.person WHERE id = 2623;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (2298, 'no-reply@feedback.terrischeer.com.au', 'merged',
        true,
        false,
        '2026-09-15T02:21:45+00:00')
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 2298 WHERE person_id = 2638;
UPDATE personal.ndis_support SET provider_id = 2298 WHERE provider_id = 2638;
UPDATE personal.event SET person_id = 2298 WHERE person_id = 2638;
UPDATE personal.note SET person_id = 2298 WHERE person_id = 2638;
UPDATE personal.email_account SET owner_person_id = 2298 WHERE owner_person_id = 2638;
UPDATE personal.medication SET person_id = 2298 WHERE person_id = 2638;
UPDATE personal.event_participant SET person_id = 2298 WHERE person_id = 2638;
UPDATE personal.asset SET person_id = 2298 WHERE person_id = 2638;
UPDATE personal.asset_availability SET person_id = 2298 WHERE person_id = 2638;
UPDATE personal.routine_gap SET provider_person_id = 2298 WHERE provider_person_id = 2638;
UPDATE personal.routine_gap SET resolved_by_person_id = 2298 WHERE resolved_by_person_id = 2638;
UPDATE personal.calendar_availability_hint SET person_id = 2298 WHERE person_id = 2638;
UPDATE personal.asset SET provider_person_id = 2298 WHERE provider_person_id = 2638;
UPDATE personal.invoice_line_item SET practitioner_person_id = 2298 WHERE practitioner_person_id = 2638;
UPDATE personal.invoice_line_item SET subject_person_id = 2298 WHERE subject_person_id = 2638;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 2298 WHERE suggested_person_id = 2638;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 2298 WHERE resolved_person_id = 2638;
UPDATE personal.person SET owner_person_id = 2298 WHERE owner_person_id = 2638;
UPDATE personal.contact_email SET person_id = 2298 WHERE person_id = 2638;

UPDATE personal.person_view v SET person_id = 2298
 WHERE v.person_id = 2638
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 2298
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2638;
UPDATE personal.person_view v SET viewer_person_id = 2298
 WHERE v.viewer_person_id = 2638
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 2298
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2638;
DELETE FROM personal.person WHERE id = 2638;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (2336, 'hello@t.wemoney.com.au', 'merged',
        true,
        false,
        '2024-12-11T07:57:19+00:00')
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 2336 WHERE person_id = 2383;
UPDATE personal.ndis_support SET provider_id = 2336 WHERE provider_id = 2383;
UPDATE personal.event SET person_id = 2336 WHERE person_id = 2383;
UPDATE personal.note SET person_id = 2336 WHERE person_id = 2383;
UPDATE personal.email_account SET owner_person_id = 2336 WHERE owner_person_id = 2383;
UPDATE personal.medication SET person_id = 2336 WHERE person_id = 2383;
UPDATE personal.event_participant SET person_id = 2336 WHERE person_id = 2383;
UPDATE personal.asset SET person_id = 2336 WHERE person_id = 2383;
UPDATE personal.asset_availability SET person_id = 2336 WHERE person_id = 2383;
UPDATE personal.routine_gap SET provider_person_id = 2336 WHERE provider_person_id = 2383;
UPDATE personal.routine_gap SET resolved_by_person_id = 2336 WHERE resolved_by_person_id = 2383;
UPDATE personal.calendar_availability_hint SET person_id = 2336 WHERE person_id = 2383;
UPDATE personal.asset SET provider_person_id = 2336 WHERE provider_person_id = 2383;
UPDATE personal.invoice_line_item SET practitioner_person_id = 2336 WHERE practitioner_person_id = 2383;
UPDATE personal.invoice_line_item SET subject_person_id = 2336 WHERE subject_person_id = 2383;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 2336 WHERE suggested_person_id = 2383;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 2336 WHERE resolved_person_id = 2383;
UPDATE personal.person SET owner_person_id = 2336 WHERE owner_person_id = 2383;
UPDATE personal.contact_email SET person_id = 2336 WHERE person_id = 2383;

UPDATE personal.person_view v SET person_id = 2336
 WHERE v.person_id = 2383
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 2336
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2383;
UPDATE personal.person_view v SET viewer_person_id = 2336
 WHERE v.viewer_person_id = 2383
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 2336
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2383;
DELETE FROM personal.person WHERE id = 2383;

INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES (2589, 'westpaccustomerfeedbackwbc@surveys.westpac.com.au', 'merged',
        false,
        true,
        '2025-02-18T21:23:07+00:00')
ON CONFLICT (lower(email)) DO NOTHING;
UPDATE personal.ndis_plan SET person_id = 2589 WHERE person_id = 2569;
UPDATE personal.ndis_support SET provider_id = 2589 WHERE provider_id = 2569;
UPDATE personal.event SET person_id = 2589 WHERE person_id = 2569;
UPDATE personal.note SET person_id = 2589 WHERE person_id = 2569;
UPDATE personal.email_account SET owner_person_id = 2589 WHERE owner_person_id = 2569;
UPDATE personal.medication SET person_id = 2589 WHERE person_id = 2569;
UPDATE personal.event_participant SET person_id = 2589 WHERE person_id = 2569;
UPDATE personal.asset SET person_id = 2589 WHERE person_id = 2569;
UPDATE personal.asset_availability SET person_id = 2589 WHERE person_id = 2569;
UPDATE personal.routine_gap SET provider_person_id = 2589 WHERE provider_person_id = 2569;
UPDATE personal.routine_gap SET resolved_by_person_id = 2589 WHERE resolved_by_person_id = 2569;
UPDATE personal.calendar_availability_hint SET person_id = 2589 WHERE person_id = 2569;
UPDATE personal.asset SET provider_person_id = 2589 WHERE provider_person_id = 2569;
UPDATE personal.invoice_line_item SET practitioner_person_id = 2589 WHERE practitioner_person_id = 2569;
UPDATE personal.invoice_line_item SET subject_person_id = 2589 WHERE subject_person_id = 2569;
UPDATE personal.practitioner_review_queue SET suggested_person_id = 2589 WHERE suggested_person_id = 2569;
UPDATE personal.practitioner_review_queue SET resolved_person_id = 2589 WHERE resolved_person_id = 2569;
UPDATE personal.person SET owner_person_id = 2589 WHERE owner_person_id = 2569;
UPDATE personal.contact_email SET person_id = 2589 WHERE person_id = 2569;

UPDATE personal.person_view v SET person_id = 2589
 WHERE v.person_id = 2569
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = 2589
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = 2569;
UPDATE personal.person_view v SET viewer_person_id = 2589
 WHERE v.viewer_person_id = 2569
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = 2589
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = 2569;
DELETE FROM personal.person WHERE id = 2569;
COMMIT;