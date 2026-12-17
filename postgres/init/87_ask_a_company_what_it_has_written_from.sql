-- 87 — ask a company what it has written from
--
-- `personal.company_addresses` was built before the merge existed and read
-- only `personal.contact.email`, the primary address on each row. Once the
-- merge ran it answered the wrong question: 28 addresses had moved into
-- `personal.contact_email` and vanished from the one view whose entire job is
-- "what emails do i have from xyz". Booking.com showed three addresses while
-- the register held eight.
--
-- It also grouped on `organisation`, which is derived text — "Booking",
-- "Property" and "Propertyme" are the same sender under three spellings, and
-- `brokersupport@thesavingscentre.com.au` is filed under Corelogic. The
-- domain is the evidence; the organisation name is an opinion about it.
--
-- So: group by registrable domain, over every address a contact has, and
-- carry a readable company label rather than grouping on one.

BEGIN;

-- Dropped rather than replaced: CREATE OR REPLACE VIEW cannot rename or
-- reorder a column, and this one leads with the domain instead of the company.
DROP VIEW IF EXISTS personal.company_addresses;

CREATE VIEW personal.company_addresses AS
WITH every_address AS (
  SELECT e.person_id, e.email, e.source, e.is_generic, e.is_tracking,
         e.last_seen_at,
         personal.registrable_domain(e.email) AS domain
    FROM personal.contact_all_emails e
   WHERE personal.registrable_domain(e.email) IS NOT NULL
)
SELECT a.domain,
       -- A label for the domain, and it must not be a person's name. The
       -- first version took the longest name on the domain, which labelled
       -- thesavingscentre.com.au "Jacqui O'Connell" — one of nine brokers —
       -- and gmail.com "Dr Hannah HORVATH". A company is not named after
       -- whoever happens to have the longest name there.
       --
       -- So: the longest name on the domain that does NOT read as a person,
       -- and failing that the domain itself. A shared domain never takes a
       -- label, because there is no one company behind it.
       CASE WHEN personal.domain_is_shared(a.domain) THEN a.domain
            ELSE coalesce(
              (SELECT p.name
                 FROM personal.person p
                 JOIN every_address b
                   ON b.person_id = p.id AND b.domain = a.domain
                WHERE p.name IS NOT NULL
                  AND NOT personal.name_is_a_person(p.name, p.organisation)
                -- A name that resembles its own domain first. Row 2703 is
                -- `brokersupport@thesavingscentre.com.au` named "Corelogic",
                -- which the derivation mis-attributed, and on length alone it
                -- labelled the whole firm Corelogic. "Thesavingscentre"
                -- squeezes to a prefix of the domain and wins on that.
                -- and only a name the domain corroborates. Where none
                -- does, the domain stands as its own label: better to show
                -- `thesavingscentre.com.au` than to call nine brokers
                -- Corelogic on the word of one mis-attributed row.
                  AND replace(a.domain, '.', '')
                        LIKE personal.squeeze(p.name) || '%'
                ORDER BY length(p.name) DESC
                LIMIT 1),
              a.domain)
       END                                               AS company,
       count(*)                                          AS addresses,
       count(DISTINCT a.person_id)                       AS contacts,
       count(*) FILTER (WHERE a.is_generic)              AS role_addresses,
       count(*) FILTER (WHERE a.is_tracking)             AS tracking_addresses,
       max(a.last_seen_at)                               AS last_heard,
       array_agg(DISTINCT a.email ORDER BY a.email)      AS email_addresses
  FROM every_address a
 GROUP BY a.domain;

COMMENT ON VIEW personal.company_addresses IS
  'Every address the household has heard from, grouped by the sender''s '
  'registrable domain — folded ones in personal.contact_email included. This '
  'is what answers "what emails do I have from xyz"; it is not a list of '
  'people, and it covers all four classes, because a company writes from a '
  'no-reply address and from its staff alike.';

COMMIT;
