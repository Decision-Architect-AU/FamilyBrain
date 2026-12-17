-- 86 — some domains are not a company
--
-- The merge groups third-class rows by registrable domain on the argument
-- that one domain is one sender. For most of the register that holds. For
-- some it is badly wrong, and the dry run said so out loud:
--
--   eq.edu.au       9 rows — the Queensland education department. Within it
--                   sit varsitycollege, caningerabass and oneschool, which
--                   are different schools, plus four teachers at the girls'
--                   own school addressed as plea1@, dbeaz5@, ccurt13@,
--                   astac27@. Folding on eq.edu.au merges two schools and
--                   four teachers into one contact.
--   propertyme.com  6 rows — a mail relay. M&D Realty, PRD Nationwide
--                   Bendigo, R&W Plus VIC and S&W Plus all write through
--                   email.propertyme.com, and the local part is the only
--                   thing that tells them apart.
--
-- A free webmail domain is the same problem at a larger scale, and the
-- register will meet one as soon as a contact writes from gmail.
--
-- These are not excluded from third class — a no-reply address at a school is
-- still a no-reply address. They are excluded from being a MERGE KEY, which
-- is a narrower claim and the only one the evidence supports.

BEGIN;

CREATE OR REPLACE FUNCTION personal.domain_is_shared(dom text)
RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
  SELECT lower(coalesce(dom, '')) IN (
    -- Departments and platforms that many unrelated senders write through.
    'eq.edu.au', 'propertyme.com', 'oneschool.eq.edu.au',
    'health.qld.gov.au', 'ndis.gov.au',
    -- Free webmail: never evidence that two senders are one organisation.
    'gmail.com', 'googlemail.com', 'hotmail.com', 'hotmail.com.au',
    'outlook.com', 'outlook.com.au', 'live.com', 'live.com.au',
    'yahoo.com', 'yahoo.com.au', 'bigpond.com', 'bigpond.com.au',
    'bigpond.net.au', 'icloud.com', 'me.com', 'mac.com', 'aol.com',
    'optusnet.com.au', 'iinet.net.au', 'tpg.com.au', 'protonmail.com');
$$;

COMMENT ON FUNCTION personal.domain_is_shared IS
  'The domain is a platform, a department or a webmail host, so two addresses '
  'under it are not evidence of one company. Such rows are still third class; '
  'they are simply never merged together. Add to this list when a new relay '
  'turns up rather than widening the merge.';

COMMIT;
