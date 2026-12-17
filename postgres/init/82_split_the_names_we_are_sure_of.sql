-- 82 — split the names the register is already sure of
--
-- 81 added given_name and family_name and left them null. The phone ordering
-- falls back to `name`, so nothing is broken by that, but `name` cannot be
-- sorted the way a phone sorts contacts and first class is defined by having
-- the two halves at all.
--
-- Only rows that `personal.name_is_a_person` already accepts. Everything else
-- keeps both columns null, which is the register saying it does not know —
-- "Active Ability", "Chief Economist" and the 194 rows whose name is their
-- company are not people with an unusual surname.
--
-- First token is the given name, everything after it the family name, so
-- "Sandrena De Smaele" keeps "De Smaele" together and "July Ann Gabriel"
-- sorts under Ann Gabriel rather than losing half of itself. A middle name
-- counted as part of the surname sorts somewhere findable; a surname thrown
-- away does not.
--
-- Nothing already filled is touched: a person who corrected a split keeps it.

BEGIN;

UPDATE personal.person p
   SET given_name  = split_part(btrim(p.name), ' ', 1),
       family_name = btrim(substr(btrim(p.name),
                                  length(split_part(btrim(p.name), ' ', 1)) + 1))
 WHERE personal.name_is_a_person(p.name, p.organisation)
   AND p.given_name IS NULL
   AND p.family_name IS NULL
   -- Guard against a trailing-space name producing an empty surname.
   AND btrim(substr(btrim(p.name),
                    length(split_part(btrim(p.name), ' ', 1)) + 1)) <> '';

COMMIT;
