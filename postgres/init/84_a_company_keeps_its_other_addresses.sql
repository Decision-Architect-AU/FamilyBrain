-- 84 — a company keeps its other addresses
--
-- Glenn, on third class: "these should be grouped by company, never really
-- going to be used, listed as secondary email addresses for company, just for
-- saying what emails do i have from 'xyz' and they show up."
--
-- `personal.person.email` is one column with a unique index on lower(email),
-- so the only way the register could record five Booking.com addresses was as
-- five people called Booking. It did:
--
--   booking                 5 rows  noreply@, noreply-payments@, rewards@,
--                                   email.campaign@sg., customer.service@
--   property                5 rows  five per-message tracking addresses at
--                                   property.booking.com
--   australianpropertyscout 4 rows  team.luketeeuwsen@, mentoring@,
--                                   accounts@, marketing@
--
-- 251 third-class rows span 52 registrable domains. Folded to one row each,
-- 199 rows stop pretending to be people and become what they are: other ways
-- one company has written to this household.
--
-- The addresses are kept, every one. The question third class answers is
-- "what have I had from xyz", and it cannot answer that if the addresses are
-- thrown away with the rows.

BEGIN;

CREATE TABLE IF NOT EXISTS personal.contact_email (
  id          bigserial PRIMARY KEY,
  person_id   bigint NOT NULL REFERENCES personal.person(id) ON DELETE CASCADE,
  email       text   NOT NULL,

  -- Why this address is on this row, in the same vocabulary as
  -- person.contact_source so there is one spelling of provenance.
  --   primary     the address in person.email
  --   merged      folded in from a row that was the same company
  --   manual      typed by a person
  source      text   NOT NULL DEFAULT 'merged',

  -- What kind of address it is, decided by the same two functions the
  -- ontology uses, so the class and this agree by construction.
  is_generic  boolean NOT NULL DEFAULT false,
  is_tracking boolean NOT NULL DEFAULT false,

  -- When mail from it last arrived, carried over from the row it came from.
  -- Not updated_at, which moves whenever anything internal touches the row.
  last_seen_at timestamptz,

  created_at  timestamptz NOT NULL DEFAULT now(),

  CONSTRAINT contact_email_source_known
    CHECK (source IN ('primary', 'merged', 'manual'))
);

-- One address belongs to one contact. The same uniqueness person.email has,
-- so a merge cannot put an address on two companies and a later derivation
-- cannot re-create a row for an address already folded in.
CREATE UNIQUE INDEX IF NOT EXISTS idx_contact_email_lower
  ON personal.contact_email (lower(email));
CREATE INDEX IF NOT EXISTS idx_contact_email_person
  ON personal.contact_email (person_id);

COMMENT ON TABLE personal.contact_email IS
  'Every other address a contact has written from. Third-class rows are '
  'folded by registrable domain into one row per company and their addresses '
  'land here, which is what answers "what have I had from xyz".';

-- ---------------------------------------------------------------------------
-- The registrable domain
-- ---------------------------------------------------------------------------

-- `no-reply@notifications.ailo.io` and `hello@ailo.io` are one company;
-- `do-not-reply@mailer.brisbane.qld.gov.au` and
-- `no-reply@council.brisbane.qld.gov.au` are one council. Subdomains are how
-- a sender separates its machinery, not how it separates itself.
--
-- The first version of this was one regex, and it was wrong in the worst
-- available way:
--
--   ^(?:[a-z0-9-]+\.)*([a-z0-9-]+\.(?:com|net|org|gov|edu|asn|id)\.au|...)$
--
-- The leading `(?:[a-z0-9-]+\.)*` is greedy, so on `centreofmovement.com.au`
-- it ate `centreofmovement.` and left `com.au` for the capture — which the
-- last alternative, the ordinary two-label case, matched happily. Every
-- .com.au address in the register therefore came back as the domain
-- **`com.au`**, and the merge dry run proposed folding 128 unrelated
-- companies — South East Water, Amazon, two councils, four banks — into one
-- contact. It did not read as a bug; it read as a very successful merge.
--
-- Taking the labels apart and counting them cannot do that. Each branch says
-- how many labels it keeps, and a reader can check it by eye:
--
-- Not a full public-suffix list — the Australian multi-label suffixes this
-- household actually receives, then the ordinary two-label case. A domain
-- this gets wrong groups two companies or splits one, and both show up on
-- the page rather than silently.
CREATE OR REPLACE FUNCTION personal.registrable_domain(addr text)
RETURNS text LANGUAGE sql IMMUTABLE AS $$
  SELECT CASE
    WHEN n IS NULL OR n < 2 THEN NULL
    -- <name>.<state>.gov.au — four labels
    WHEN n >= 4 AND l[n] = 'au' AND l[n-1] = 'gov'
         AND l[n-2] IN ('qld','nsw','vic','wa','sa','tas','nt','act')
      THEN array_to_string(l[n-3 : n], '.')
    -- <name>.com.au and the rest of the second-level suffixes — three labels
    WHEN n >= 3 AND l[n] = 'au'
         AND l[n-1] IN ('com','net','org','gov','edu','asn','id')
      THEN array_to_string(l[n-2 : n], '.')
    -- everything else — two labels
    ELSE array_to_string(l[n-1 : n], '.')
  END
    FROM (SELECT l, array_length(l, 1) AS n
            FROM (SELECT string_to_array(
                    nullif(lower(split_part(coalesce(addr, ''), '@', 2)), ''),
                    '.') AS l) a) b;
$$;

COMMENT ON FUNCTION personal.registrable_domain IS
  'The company part of an address: ailo.io from notifications.ailo.io, '
  'brisbane.qld.gov.au from mailer.brisbane.qld.gov.au, westpac.com.au from '
  'e.westpac.com.au. Handles the .com.au and .<state>.gov.au suffixes this '
  'household receives, not the whole public suffix list.';

-- ---------------------------------------------------------------------------
-- Every address a contact is known by, primary and folded alike
-- ---------------------------------------------------------------------------

CREATE OR REPLACE VIEW personal.contact_all_emails AS
SELECT p.id AS person_id, lower(p.email) AS email, 'primary'::text AS source,
       personal.email_is_generic(p.email)  AS is_generic,
       personal.email_is_tracking(p.email) AS is_tracking,
       p.last_contact_at                   AS last_seen_at
  FROM personal.person p WHERE p.email IS NOT NULL
UNION ALL
SELECT e.person_id, lower(e.email), e.source, e.is_generic, e.is_tracking,
       e.last_seen_at
  FROM personal.contact_email e;

COMMENT ON VIEW personal.contact_all_emails IS
  'One row per address per contact, the primary one included, so "what have I '
  'had from xyz" is a single join rather than a union everybody rewrites.';

COMMIT;
