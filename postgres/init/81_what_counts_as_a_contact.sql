-- 81 — what counts as a contact, and which kind
--
-- Glenn: "need to create some ontology rules for what is an appropriate
-- contact. First class contacts - contacts we interact with do business
-- with, require a legitimate firstname, lastname, seperate to company name,
-- company is not required, email address not required, phone number is.
-- these should be well ordered and synced to phone. Family contacts -
-- Firstname lastname, relationship required, preferably date of birth,
-- synced to phone. second class contacts - contacts do partial business
-- with, or filling in for someone on holiday, business name and firstname
-- lastname required only. Third class contacts - not very useful but
-- potentially important, generic emails, do not reply, randomised email
-- links for receipt/reply tracking, these should be grouped by company,
-- never really going to be used, listed as secondary email addresses for
-- company, just for saying what emails do i have from "xyz" and they show
-- up."
--
-- The register holds 474 people and the four classes fall out of it as
-- 13 / 84 / 98 / 279. That shape is the point: four fifths of what the
-- derivation found is machinery — no-reply, notifications, receipt
-- tracking — and the register has no way to say so, so all 474 sit on one
-- page looking equally like people the family deals with.
--
-- ---------------------------------------------------------------------------
-- Why the class is a view and not a column
-- ---------------------------------------------------------------------------
--
-- A stored class would be wrong the moment anybody typed a phone number.
-- 98 second-class rows are a phone number away from first class, and the FRM
-- is exactly where a person fills one in. Written down, the class would have
-- to be recomputed on every edit by something that remembers to — and a
-- derived value that looks calculated does not get re-checked (*20-traps*,
-- "A placeholder is not a name"). Computed on read, it cannot go stale and
-- there is nothing to re-run.
--
-- What IS stored is the two things a rule cannot derive: the name split,
-- because "Michael Saadie NAB" needs a human to say where the person ends,
-- and an override, because a rule that cannot be overruled is a rule that
-- argues with the person who knows.

BEGIN;

-- ---------------------------------------------------------------------------
-- The name, split
-- ---------------------------------------------------------------------------

-- "a legitimate firstname, lastname, seperate to company name" needs the two
-- halves to exist. `name` is one column and always has been, so the register
-- cannot currently say whether "Active Ability" is a given name and a surname
-- or a business — and it holds 194 rows where `name` and `organisation` are
-- the same string.
--
-- Nullable, and null means "not established", never "no surname". A single
-- mononym stays in `name` with both of these empty and classifies as third,
-- which is the honest answer: we do not know who it is.
ALTER TABLE personal.person ADD COLUMN IF NOT EXISTS given_name  text;
ALTER TABLE personal.person ADD COLUMN IF NOT EXISTS family_name text;

COMMENT ON COLUMN personal.person.given_name IS
  'First name, where the register is confident the row is a person. NULL means '
  'not established, never that the person has no first name.';
COMMENT ON COLUMN personal.person.family_name IS
  'Surname, on the same terms as given_name. Sorting a phone contact list '
  'needs this on its own; `name` cannot be sorted on.';

-- Ordering for the phone, which is what "well ordered" asks for: surname then
-- given name, falling back to `name` so a row without the split still sorts
-- somewhere sensible rather than last.
CREATE INDEX IF NOT EXISTS idx_person_sort_name
  ON personal.person (coalesce(family_name, name), coalesce(given_name, ''));

-- ---------------------------------------------------------------------------
-- The tests, each one alone, so a disagreement can name which one it is with
-- ---------------------------------------------------------------------------

-- Postgres regexes, not Python's: \y is the word boundary here, and \b is a
-- backspace character. Passing a Python pattern straight in matches nothing,
-- silently — see *20-traps*, and `_ACTION_TITLE_PG` in the decomposer, which
-- is the same mistake already paid for once.

-- A local-part that addresses a role, a machine or a mailbox nobody reads.
CREATE OR REPLACE FUNCTION personal.email_is_generic(addr text)
RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
  SELECT addr IS NOT NULL
     AND split_part(lower(addr), '@', 1) ~
         ('^(no[-_.]?reply|do[-_.]?not[-_.]?reply|donotreply|noreply|info|'
       || 'admin|accounts?|billing|support|contact|hello|enquiries|enquiry|'
       || 'sales|service|help|office|mail|email|team|bookings?|reception|'
       || 'notifications?|alerts?|updates?|news|newsletter|marketing|'
       || 'invoices?|payments?|careers|jobs|privacy|legal|webmaster|'
       || 'postmaster|customercare|customerservice|emaildelivery|eticket|'
       || 'messaging-service|invoicereminders)([-_.+].*)?$');
$$;

COMMENT ON FUNCTION personal.email_is_generic IS
  'The address names a function, not a person: no-reply@, accounts@, '
  'bookings@. Mail from it is still worth keeping; a reply to it is not.';

-- A local-part minted per message, so that a receipt or a reply can be
-- matched back to a thread. Six digits or twelve hex characters is the
-- shape; a long opaque run of letters and numbers is the other.
CREATE OR REPLACE FUNCTION personal.email_is_tracking(addr text)
RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
  SELECT addr IS NOT NULL
     AND (split_part(lower(addr), '@', 1) ~ '(^|[-_.+])[0-9]{6,}'
       OR split_part(lower(addr), '@', 1) ~ '[0-9a-f]{12,}'
       OR split_part(lower(addr), '@', 1) ~ '^[a-z0-9]{20,}$');
$$;

COMMENT ON FUNCTION personal.email_is_tracking IS
  'The address was generated for one message — receipt or reply tracking. '
  'It will never be reachable again, so it is not a way to contact anybody.';

-- Does the name read as a person at all? Three ways it does not: it is the
-- company, it carries a word that belongs to a business or a job title, or
-- it is a single word.
CREATE OR REPLACE FUNCTION personal.name_is_a_person(nm text, org text)
RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
  SELECT nm IS NOT NULL
     AND btrim(nm) <> ''
     -- "a legitimate firstname, lastname, seperate to company name"
     AND lower(btrim(nm)) IS DISTINCT FROM lower(btrim(coalesce(org, '~')))
     AND nm !~* ('\y(pty|ltd|limited|inc|llc|group|services?|solutions?|team|'
              || 'holdings?|partners?|associates?|agency|agencies|'
              || 'specialists?|properties|property|realty|insurance|finance|'
              || 'financial|bank|lawyers?|accountants?|clinic|dental|'
              || 'pharmacy|college|school|academy|council|department|office|'
              || 'centre|center|studio|company|corporation|enterprises?|'
              || 'industries|management|rentals?|lending|mortgage|brokers?|'
              || 'chief|manager|director|officer|coordinator|economist|'
              || 'care|support)\y')
     -- Two plain capitalised words to start with. Deliberately strict: a
     -- wrong person is worse than an unknown one, because the register is
     -- what decides who a notice concerns.
     AND nm ~ '^[A-Z][a-z''’\-]+\s+[A-Z][a-z''’\-]+';
$$;

COMMENT ON FUNCTION personal.name_is_a_person IS
  'Conservative: two capitalised words, not the company name, no business or '
  'job-title word. "Alex Stournaras" passes, "Active Ability", "Chief '
  'Economist" and "Averse To Risk" do not, and all three are live rows.';

-- ---------------------------------------------------------------------------
-- The classes
-- ---------------------------------------------------------------------------

CREATE OR REPLACE VIEW personal.contact AS
SELECT p.*,
       coalesce(p.mobile, p.phone)                       AS reachable_phone,
       personal.name_is_a_person(p.name, p.organisation) AS reads_as_a_person,
       personal.email_is_generic(p.email)                AS email_is_generic,
       personal.email_is_tracking(p.email)               AS email_is_tracking,
       coalesce(
         -- A person who knows better has the last word. Stored in the
         -- manual_overrides jsonb the table already carries for this, so no
         -- second place to look and no column to keep in step.
         nullif(p.manual_overrides->>'contact_class', ''),
         CASE
           -- Family first, and by the group rather than by the shape of the
           -- row: a grandparent with no phone and no email is still family.
           WHEN p.groups && ARRAY['family', 'extended'] THEN 'family'

           -- Third class is about the ADDRESS, but only decides the class
           -- when the row is not otherwise a person we can ring. A real
           -- estate agent reached through a propertyme tracking address is
           -- still that agent: the address is unusable, the contact is not.
           WHEN NOT personal.name_is_a_person(p.name, p.organisation)
                AND (personal.email_is_generic(p.email)
                  OR personal.email_is_tracking(p.email)
                  OR p.name !~ '\s')
             THEN 'third'

           -- "phone number is [required]", and company and email are not.
           WHEN personal.name_is_a_person(p.name, p.organisation)
                AND coalesce(p.mobile, p.phone) IS NOT NULL
             THEN 'first'

           -- "business name and firstname lastname required only" — and the
           -- company is allowed to be unknown, because the fault then is a
           -- missing company, not a wrong class.
           WHEN personal.name_is_a_person(p.name, p.organisation)
             THEN 'second'

           ELSE 'third'
         END)                                            AS contact_class,
       (p.manual_overrides ? 'contact_class')             AS class_is_manual
  FROM personal.person p;

COMMENT ON VIEW personal.contact IS
  'personal.person with the contact ontology applied. contact_class is one of '
  'family, first, second, third — computed, never stored, so adding a phone '
  'number promotes a row the moment it is typed. Override by setting '
  'manual_overrides->>''contact_class''.';

-- What is allowed to reach a phone, and in what order. First class and family
-- only: second class has no number to sync and third class is machinery.
CREATE OR REPLACE VIEW personal.contact_for_phone AS
SELECT id, name, given_name, family_name, organisation, relationship,
       reachable_phone, email, date_of_birth, contact_class, owner_person_id
  FROM personal.contact
 WHERE contact_class IN ('family', 'first')
 ORDER BY coalesce(family_name, name), coalesce(given_name, '');

COMMENT ON VIEW personal.contact_for_phone IS
  'The contacts that belong in somebody''s phone, surname-ordered. Reading '
  'this writes nothing: a sync still needs its own agreement and its own row '
  'count — see 16-skill-contacts.';

-- Third class grouped the way Glenn asked to read it: "what emails do i have
-- from xyz". One row per company, with its addresses gathered.
CREATE OR REPLACE VIEW personal.company_addresses AS
SELECT coalesce(nullif(btrim(organisation), ''), '(no company)') AS company,
       count(*)                                                  AS addresses,
       max(last_contact_at)                                      AS last_heard,
       array_agg(DISTINCT lower(email) ORDER BY lower(email))
         FILTER (WHERE email IS NOT NULL)                        AS email_addresses
  FROM personal.contact
 WHERE contact_class = 'third'
 GROUP BY 1;

COMMENT ON VIEW personal.company_addresses IS
  'Third-class addresses gathered under their company, which is the only way '
  'they are meant to be read: not as people, but as the answer to "what have '
  'I had from xyz".';

COMMIT;
