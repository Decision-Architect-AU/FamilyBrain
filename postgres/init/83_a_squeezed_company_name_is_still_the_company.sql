-- 83 — a squeezed company name is still the company
--
-- `name_is_a_person` compared `name` against `organisation` as strings, and
-- that let the company through whenever the two were spelled differently:
--
--   name "Active Ability"              organisation "Activeability"
--   name "Virgin Australia"            organisation "Virginaustralia"
--   name "Brazilian Butterfly Robina"  organisation "Brazilianbutterfly"
--
-- All three read as two capitalised words, none carries a business word, and
-- all three have a phone number — so all three were classed FIRST and landed
-- in the list of contacts that belong in somebody's phone, between Acosta and
-- Adams. The organisation column is full of domain squeezes because that is
-- where most of them came from: the sender's domain with the dots taken out.
--
-- So compare the squeezed forms, and treat containment as identity too: a
-- name that is the company with a suburb bolted on ("Brazilian Butterfly
-- Robina" against "Brazilianbutterfly") is the branch, not a person called
-- Robina.

BEGIN;

CREATE OR REPLACE FUNCTION personal.squeeze(t text)
RETURNS text LANGUAGE sql IMMUTABLE AS $$
  SELECT nullif(regexp_replace(lower(coalesce(t, '')), '[^a-z0-9]', '', 'g'), '');
$$;

COMMENT ON FUNCTION personal.squeeze IS
  'Lowercase, letters and digits only. "Active Ability", "activeability" and '
  '"Active-Ability" all squeeze to the same string, which is how the register '
  'tells that a name and a domain-derived organisation are one thing.';

CREATE OR REPLACE FUNCTION personal.name_is_a_person(nm text, org text)
RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
  SELECT nm IS NOT NULL
     AND btrim(nm) <> ''
     -- Not the company, however either of them is spelled, and not the
     -- company with something appended.
     AND NOT (personal.squeeze(org) IS NOT NULL
              AND personal.squeeze(nm) IS NOT NULL
              AND (personal.squeeze(nm) = personal.squeeze(org)
                OR personal.squeeze(nm) LIKE personal.squeeze(org) || '%'
                OR personal.squeeze(org) LIKE personal.squeeze(nm) || '%'))
     AND nm !~* ('\y(pty|ltd|limited|inc|llc|group|services?|solutions?|team|'
              || 'holdings?|partners?|associates?|agency|agencies|'
              || 'specialists?|properties|property|realty|insurance|finance|'
              || 'financial|bank|lawyers?|accountants?|clinic|dental|'
              || 'pharmacy|college|school|academy|council|department|office|'
              || 'centre|center|studio|company|corporation|enterprises?|'
              || 'industries|management|rentals?|lending|mortgage|brokers?|'
              || 'chief|manager|director|officer|coordinator|economist|'
              || 'care|support|australia|airlines|airways|telecom|energy|'
              || 'water|rail|post)\y')
     AND nm ~ '^[A-Z][a-z''’\-]+\s+[A-Z][a-z''’\-]+';
$$;

COMMENT ON FUNCTION personal.name_is_a_person IS
  'Conservative: two capitalised words, not the company under any spelling, '
  'no business or job-title word. "Alex Stournaras" passes; "Active '
  'Ability", "Virgin Australia", "Chief Economist" and "Averse To Risk" do '
  'not, and all four are live rows that reached the phone list before this.';

-- The split written by 82 followed the old rule, so take it back off the rows
-- the new one rejects. Only where nobody has corrected it by hand: a human
-- edit outranks a derivation (*20-traps*, and `contact_source = manual`).
UPDATE personal.person p
   SET given_name = NULL, family_name = NULL
 WHERE p.given_name IS NOT NULL
   AND NOT personal.name_is_a_person(p.name, p.organisation)
   AND coalesce(p.contact_source, '') <> 'manual';

COMMIT;
