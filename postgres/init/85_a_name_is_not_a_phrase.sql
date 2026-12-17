-- 85 — a name is not a phrase
--
-- `name_is_a_person` asked only that the first two words be plain capitalised
-- words, so anything that opened with two was a person however it went on.
-- Recovering names out of `email_message.from_name` walked straight into it:
--
--   Ray White Springwood & Shailer Park        an agency
--   Montigo Resorts Seminyak Via Booking.com   a hotel, via a booking site
--   Lily Blabey - Prd Real Estate Bendigo      a person with her agency bolted on
--   Westpac Customer Feedback                  a survey
--   Invoice Submission, My Loan Portal         not even nouns about people
--
-- All five passed, and all five would have been promoted into first or second
-- class and, where they had a phone number, into the list that syncs to a
-- phone.
--
-- Four more conditions, each the kind a person's name never trips:
--   * at most four words — "July Ann Gabriel" and "Sandrena De Smaele" pass,
--     a six-word trading name does not
--   * no ampersand, which joins businesses and not given names
--   * no digits and no .com, which belong to addresses and trading names
--   * the business-word list, widened by what this set turned up
--   * no space-dash-space, which a person's name never has: a hyphenated
--     surname is "Walden-Dickie", never "Walden - Dickie". It was turning
--     "Inclusive Education - Secondary" and "Reece King - Reece" into people.
--
-- And one of 83's two containment directions comes back out. It asked both
-- whether the name extends the company and whether the company extends the
-- name, and the second is the shape of good data: `organisation` on row 2323
-- reads "Toni Reid | The Savings Centre", so her name is a prefix of her
-- company and the rule called her the company. The direction that catches
-- "Brazilian Butterfly Robina" against `Brazilianbutterfly` is the first one,
-- and it stays.

BEGIN;

CREATE OR REPLACE FUNCTION personal.name_is_a_person(nm text, org text)
RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
  SELECT nm IS NOT NULL
     AND btrim(nm) <> ''
     AND NOT (personal.squeeze(org) IS NOT NULL
              AND personal.squeeze(nm) IS NOT NULL
              AND (personal.squeeze(nm) = personal.squeeze(org)
                OR personal.squeeze(nm) LIKE personal.squeeze(org) || '%'))
     -- A name is short. Four words covers a middle name and a two-part
     -- surname; past that it is a trading name.
     AND array_length(string_to_array(btrim(regexp_replace(nm, '\s+', ' ', 'g')),
                                      ' '), 1) BETWEEN 2 AND 4
     -- Joins businesses, never given names.
     AND nm !~ '&'
     -- "Walden-Dickie" is a surname; "Education - Secondary" is a department.
     AND nm !~ '\s[-–]\s'
     -- Addresses and trading names, not people.
     AND nm !~ '[0-9]'
     AND nm !~* '\.(com|net|org|au|io|co)\y'
     AND nm !~* ('\y(pty|ltd|limited|inc|llc|group|services?|solutions?|team|'
              || 'holdings?|partners?|associates?|agency|agencies|'
              || 'specialists?|properties|property|realty|insurance|finance|'
              || 'financial|bank|lawyers?|accountants?|clinic|dental|'
              || 'pharmacy|college|school|academy|council|department|office|'
              || 'centre|center|studio|company|corporation|enterprises?|'
              || 'industries|management|rentals?|lending|mortgage|brokers?|'
              || 'chief|manager|director|officer|coordinator|economist|'
              || 'care|support|australia|airlines|airways|telecom|energy|'
              || 'water|rail|post|invoices?|submissions?|reviews?|portal|'
              || 'loans?|tax|depreciation|feedback|resorts?|hotel|surveys?|'
              || 'statements?|notifications?|rewards?|bookings?|claims|'
              || 'enquiries|reception|news|newsletter|marketing|recruitment|'
              || 'mentoring|referrals?|discharges|parking|transport|'
              || 'communications?)\y')
     AND nm ~ '^[A-Z][a-z''’\-]+\s+[A-Z][a-z''’\-]+';
$$;

COMMENT ON FUNCTION personal.name_is_a_person IS
  'Two to four capitalised words, not the company under any spelling, no '
  'ampersand, digit, domain suffix, business word or job title. Conservative '
  'on purpose: a wrong person is worse than an unknown one, because the '
  'register decides who a notice concerns and what reaches a phone.';

-- Take the split back off whatever the tightened rule now rejects, as 83 did.
UPDATE personal.person p
   SET given_name = NULL, family_name = NULL
 WHERE p.given_name IS NOT NULL
   AND NOT personal.name_is_a_person(p.name, p.organisation)
   AND coalesce(p.contact_source, '') <> 'manual';

COMMIT;
