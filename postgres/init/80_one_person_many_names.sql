-- 80 — one person, and a different name in every family member's phone
--
-- Glenn: "i notice that for my dad it's dad, for shannon it's glenns dad and
-- for kids it's poppy.. same person synced differently across family
-- members.. so maybe each contact needs a family member handle.. auto
-- populated to be the same.. but i don't need most of shannons contacts and
-- she doesn't need most of mine.. so need a owner and syncer type
-- arrangement"
--
-- Two separate requirements in there, and the second is the load-bearing one:
--
--   1. One person, several names. Ray West is one man; Glenn calls him Dad,
--      Shannon calls him Glenn's Dad, the children call him Poppy.
--   2. One person, several audiences. 481 senders are about to be written to
--      the register and most of Shannon's belong only to Shannon.
--
-- `relationship` cannot answer either, and that is the fault to fix rather
-- than a value to fill in. It is one text column on the person, so it holds
-- one viewpoint, and it is ALREADY holding the wrong one: id 6 "Ray West"
-- carries 'grandfather' and id 5 "Meg West" carries 'grandmother'. Those are
-- the children's words. To Glenn they are Dad and Mum. Nobody wrote a wrong
-- value — the column has no room for the question "whose relationship?", so
-- whoever wrote it first decided for everyone.
--
-- So the viewpoint moves off the person and into a row per (person, viewer),
-- and the person keeps only what is true however you are related to them.

BEGIN;

-- ---------------------------------------------------------------------------
-- The mailbox-to-person link, which has to exist before an owner can be
-- derived from anything.
-- ---------------------------------------------------------------------------

-- `email_account.owner_person_id` has been nullable and null since it was
-- added: account 5 (shannon.garner@gmail.com) names Shannon, and accounts 1
-- and 3 name nobody. Both of those are Glenn's — glenn_w_west@hotmail.com and
-- samthemerchant@gmail.com — and until they say so, every derivation that
-- asks "whose mail is this?" has to hardcode the answer. Three scripts would
-- have hardcoded it differently.
--
-- Matched on the address rather than the id, so this is a statement about
-- which mailboxes belong to whom and not about two integers.
UPDATE personal.email_account a
   SET owner_person_id = p.id
  FROM personal.person p
 WHERE p.name = 'Glenn West'
   AND p.groups && ARRAY['family']
   AND a.owner_person_id IS NULL
   AND lower(a.email_address) IN ('glenn_w_west@hotmail.com',
                                  'samthemerchant@gmail.com');

-- ---------------------------------------------------------------------------
-- One row per address
-- ---------------------------------------------------------------------------

-- Migration 79 added `idx_person_email_lower` to make the lookup by address
-- fast, and left it non-unique. That was fine while the register held 19 rows
-- a person had typed. It is not fine now: `populate_contacts.py` is about to
-- upsert 481 senders keyed on the address, and an upsert needs a unique index
-- to infer its conflict target. Without one the insert cannot say "this
-- address is already here" and the only alternatives are a read-then-write
-- race or a second row for a sender the register already knows.
--
-- Verified empty before adding: 0 addresses in `personal.person` appear
-- twice under `lower(email)`. The partial predicate matches 79's, so a
-- person row with no email — most of the household, and every school — is
-- unaffected and any number of them can coexist.
DROP INDEX IF EXISTS personal.idx_person_email_lower;
CREATE UNIQUE INDEX IF NOT EXISTS idx_person_email_lower
  ON personal.person (lower(email)) WHERE email IS NOT NULL;

-- ---------------------------------------------------------------------------
-- Who a contact belongs to
-- ---------------------------------------------------------------------------

-- The family member whose dealing this is. Derived from the mail: which
-- household mailbox corresponds with this sender.
--
-- NULLABLE, and null is a real answer rather than a gap. Measured over the
-- 481 candidate senders, collapsed by owning person rather than by mailbox
-- because Glenn has two:
--
--     306 correspond with exactly one person   (246 Glenn, 60 Shannon)
--     175 correspond with both of them, of which only 40 have one side
--         carrying 80% or more of the traffic
--
-- That leaves 135 senders — the electricity retailer, the school, the
-- property manager — that genuinely belong to both. Writing 'Glenn' into
-- those because he is the obvious default would produce 135 rows that look
-- derived, read as deliberate and are never questioned again. *20-traps*:
-- a placeholder is worse than a blank, and a value that looks calculated does
-- not get re-checked. Null here means "both of them deal with this one", and
-- `person_view` is where that is actually recorded.
ALTER TABLE personal.person
  ADD COLUMN IF NOT EXISTS owner_person_id bigint
  REFERENCES personal.person(id);

COMMENT ON COLUMN personal.person.owner_person_id IS
  'The family member this contact belongs to, derived from which household '
  'mailbox corresponds with them. NULL means more than one of them does — '
  'see person_view for who sees the contact.';

CREATE INDEX IF NOT EXISTS idx_person_owner
  ON personal.person (owner_person_id) WHERE owner_person_id IS NOT NULL;

-- ---------------------------------------------------------------------------
-- Handles
-- ---------------------------------------------------------------------------

-- X stores the handle; LinkedIn stores the URL. Not an inconsistency —
-- on X the handle IS the identifier and the URL is derivable from it
-- (x.com/<handle>), so storing the URL would mean parsing it back out every
-- time anyone wanted to @-mention somebody. On LinkedIn the public slug is a
-- vanity string the member can change, there is no at-name to mention, and
-- what anybody actually has to hand is the URL they copied out of the address
-- bar. Store what the source gives you and what the consumer needs; here
-- those point opposite ways.
--
-- The checks exist because this is a column CommentOS will read, and a
-- malformed handle fails at the point of use rather than the point of entry.
-- X's own rule is 1–15 characters of letters, digits and underscore, with no
-- leading '@' — if somebody pastes '@geoff' the constraint says so now
-- instead of CommentOS building 'x.com/@geoff' later.
ALTER TABLE personal.person ADD COLUMN IF NOT EXISTS x_handle text;
ALTER TABLE personal.person DROP CONSTRAINT IF EXISTS person_x_handle_shape;
ALTER TABLE personal.person ADD CONSTRAINT person_x_handle_shape
  CHECK (x_handle IS NULL OR x_handle ~ '^[A-Za-z0-9_]{1,15}$');

ALTER TABLE personal.person ADD COLUMN IF NOT EXISTS linkedin_url text;
ALTER TABLE personal.person DROP CONSTRAINT IF EXISTS person_linkedin_url_shape;
ALTER TABLE personal.person ADD CONSTRAINT person_linkedin_url_shape
  CHECK (linkedin_url IS NULL
         OR linkedin_url ~* '^https?://([a-z]{2,3}\.)?linkedin\.com/');

COMMENT ON COLUMN personal.person.x_handle IS
  'X handle without the leading @, e.g. geoff not @geoff. The URL is '
  'x.com/<handle>.';
COMMENT ON COLUMN personal.person.linkedin_url IS
  'Full LinkedIn profile URL. Stored as a URL and not a slug because the '
  'slug is a changeable vanity string and there is no at-name to mention.';

-- ---------------------------------------------------------------------------
-- One row per (contact, family member who sees them)
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS personal.person_view (
  id                bigserial PRIMARY KEY,
  created_at        timestamptz NOT NULL DEFAULT now(),
  updated_at        timestamptz NOT NULL DEFAULT now(),

  -- the contact, and the family member looking at them
  person_id         bigint NOT NULL REFERENCES personal.person(id)
                    ON DELETE CASCADE,
  viewer_person_id  bigint NOT NULL REFERENCES personal.person(id)
                    ON DELETE CASCADE,

  -- What this viewer calls them. NULL means "the same as everybody else",
  -- which is Glenn's "auto populated to be the same" — expressed as a blank
  -- rather than as 656 copies of `person.name`.
  --
  -- A copied default would be the worse of the two: it goes stale the moment
  -- somebody corrects the canonical name, and it cannot be told apart from a
  -- name a viewer chose. Read it through `personal.person_as_seen`, which
  -- coalesces. 'Dad', 'Glenn's Dad' and 'Poppy' are three overrides over one
  -- canonical "Ray West", and no one of them has to win.
  display_name      text,

  -- This viewer's own kinship word. 'father' from Glenn, 'father in law' from
  -- Shannon, 'grandfather' from Olivia — the question `person.relationship`
  -- could not ask.
  relationship      text,

  -- Whether this contact should reach this viewer's own address book.
  --
  -- Defaults FALSE, so a pair created by any future code is off until
  -- somebody says otherwise. Nothing reads this column yet: making it
  -- actually write to Outlook or Google is a separate decision and a separate
  -- change, and this project has twice paid for a bulk write nobody had
  -- agreed to (291 duplicate calendar entries, 2,571 orphaned tasks). The
  -- flag records an intention; it does not act on one.
  sync_enabled      boolean NOT NULL DEFAULT false,

  -- The provider id in that viewer's address book, once a write happens, so
  -- the second write updates rather than duplicates. Null until then.
  external_ref      text,
  synced_at         timestamptz,

  -- Where this pair came from, same vocabulary as person.contact_source.
  source            text NOT NULL DEFAULT 'derived',

  CONSTRAINT person_view_unique UNIQUE (person_id, viewer_person_id),
  -- Nobody needs a view of themselves.
  CONSTRAINT person_view_not_self CHECK (person_id <> viewer_person_id),
  CONSTRAINT person_view_source_known
    CHECK (source IN ('derived', 'manual', 'address_book'))
);

COMMENT ON TABLE personal.person_view IS
  'How one family member sees one contact: their name for them, their '
  'relationship word, and whether it syncs to their address book. The '
  'viewpoint that personal.person.relationship had nowhere to put.';

CREATE INDEX IF NOT EXISTS idx_person_view_viewer
  ON personal.person_view (viewer_person_id);
CREATE INDEX IF NOT EXISTS idx_person_view_person
  ON personal.person_view (person_id);
CREATE INDEX IF NOT EXISTS idx_person_view_syncing
  ON personal.person_view (viewer_person_id) WHERE sync_enabled;

DROP TRIGGER IF EXISTS trg_person_view_updated ON personal.person_view;
CREATE TRIGGER trg_person_view_updated BEFORE UPDATE ON personal.person_view
  FOR EACH ROW EXECUTE FUNCTION personal.set_updated_at();

-- A viewer is a member of the household, not any of the 481 senders. That
-- cannot be a CHECK constraint, because it is a fact about another row.
--
-- Worth a trigger rather than a comment: the table is about to be filled by a
-- script iterating over senders, and the failure it guards against — a
-- provider arriving in the viewer column — would be silent, would read as
-- data, and would put somebody's plumber in the position of having an opinion
-- about what to call Ray West.
CREATE OR REPLACE FUNCTION personal.person_view_viewer_is_family()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM personal.person
                  WHERE id = NEW.viewer_person_id
                    AND groups && ARRAY['family']) THEN
    RAISE EXCEPTION
      'person_view.viewer_person_id % is not a household member '
      '(person.groups must contain ''family'')', NEW.viewer_person_id;
  END IF;
  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_person_view_viewer_is_family
  ON personal.person_view;
CREATE TRIGGER trg_person_view_viewer_is_family
  BEFORE INSERT OR UPDATE OF viewer_person_id ON personal.person_view
  FOR EACH ROW EXECUTE FUNCTION personal.person_view_viewer_is_family();

-- ---------------------------------------------------------------------------
-- The read side
-- ---------------------------------------------------------------------------

-- What a contact looks like to one family member, with the canonical row
-- showing through wherever that member has not overridden it. Every consumer
-- that wants "Shannon's address book" reads this and never has to remember
-- the coalesce.
CREATE OR REPLACE VIEW personal.person_as_seen AS
SELECT v.id               AS person_view_id,
       v.viewer_person_id,
       w.name             AS viewer_name,
       p.id               AS person_id,
       COALESCE(v.display_name, p.name) AS name,
       v.display_name IS NOT NULL       AS name_overridden,
       COALESCE(v.relationship, p.relationship) AS relationship,
       p.name             AS canonical_name,
       p.organisation,
       p.email,
       p.mobile,
       p.phone,
       p.address,
       p.x_handle,
       p.linkedin_url,
       p.groups,
       p.owner_person_id,
       p.last_contact_at,
       v.sync_enabled,
       v.external_ref,
       v.synced_at,
       v.source
  FROM personal.person_view v
  JOIN personal.person p ON p.id = v.person_id
  JOIN personal.person w ON w.id = v.viewer_person_id;

COMMENT ON VIEW personal.person_as_seen IS
  'personal.person_view joined to the canonical person, with display_name '
  'and relationship coalesced to the person row. Read this, not person_view, '
  'unless you specifically want to know whether a name was overridden.';

-- ---------------------------------------------------------------------------
-- The viewpoint already in `relationship`, moved to where it belongs
-- ---------------------------------------------------------------------------

-- Ray West is 'grandfather' and Meg West is 'grandmother'. Those are Olivia's
-- and Elliana's words, so they become Olivia's and Elliana's rows. The
-- canonical `relationship` is left alone rather than rewritten to Glenn's
-- word, because nothing here knows that Ray is Glenn's father rather than
-- Shannon's — the register records a grandparent, not whose. Guessing would
-- put a wrong fact where a right one used to be.
--
-- Deliberately narrow: two rows, by name, where the children exist and the
-- word is a grandparent's. A general rule inferring viewpoints from
-- `relationship` text would be the vocabulary list that *20-traps* says does
-- not converge.
INSERT INTO personal.person_view
       (person_id, viewer_person_id, relationship, source)
SELECT g.id, c.id, g.relationship, 'derived'
  FROM personal.person g
  CROSS JOIN personal.person c
 WHERE g.name IN ('Ray West', 'Meg West')
   AND g.relationship IN ('grandfather', 'grandmother')
   AND c.name IN ('Olivia West', 'Elliana West')
   AND c.groups && ARRAY['family']
ON CONFLICT (person_id, viewer_person_id) DO NOTHING;

COMMIT;
