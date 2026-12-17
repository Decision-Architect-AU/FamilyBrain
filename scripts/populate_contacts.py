#!/usr/bin/env python3
"""Write the derived senders into the register, owned, with nobody's phone touched.

    python scripts/populate_contacts.py                # what it would do
    python scripts/populate_contacts.py --apply        # do it
    python scripts/populate_contacts.py --sender caity@centreofmovement.com.au

Dry run by default. `--apply` is one transaction: either the whole register
moves or none of it does.

**This writes to `personal.person` and `personal.person_view`. It does not
write to Outlook, Google, or any address book, and there is no flag here that
would.** `person_view.sync_enabled` records that a contact is meant to reach
somebody's phone; the code that would act on it does not exist yet, and
building it is a separate decision with a row count attached. See
*16-skill-contacts*.

## Why there is an owner at all

Glenn: "i don't need most of shannons contacts and she doesn't need most of
mine.. so need a owner and syncer type arrangement".

The owner is derived, not defaulted. Every candidate's mail arrived in a
household mailbox, `personal.email_account.owner_person_id` says whose that
is, so the question "whose contact is this?" has an answer in the data for
most of them. Measured over the 481 candidates, collapsed by person because
Glenn has two mailboxes:

    306  correspond with one person only      -> that person owns it
    175  correspond with both of them
     40  of those 175 have one side at >=80%  -> that person owns it
    135  are genuinely shared                 -> owner stays NULL

The 135 are the electricity retailer, the school and the property manager.
Writing "Glenn" into them because he is the obvious default would be 135 rows
that look derived and read as deliberate. *20-traps*: a placeholder is worse
than a blank, and a value that looks calculated does not get re-checked.

## Why a view row is not the same as sharing a contact

A `person_view` row is created for each family member whose own mailbox
corresponds with that sender — not for each family member. Shannon's 60
senders get a Shannon row and no Glenn row, which is the whole of what Glenn
asked for. Nothing here shares a contact between them: a pair exists because
that mailbox already has the mail.

`sync_enabled` is set on the owner's own pair and left false everywhere else.
For a shared sender, where no owner was derivable, it is left false on every
pair — because "both of them deal with this" is not an instruction about
whose phone it belongs in, and guessing would put 135 contacts somewhere
nobody asked for them.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import subprocess
import sys
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parent.parent

# The derivation is not reimplemented here. Loaded by path for the same reason
# it loads contact_extract by path: two copies of "who is a candidate" would
# answer differently within a week.
_spec = importlib.util.spec_from_file_location(
    "derive_contacts", ROOT / "scripts" / "derive_contacts.py")
derive_contacts = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(derive_contacts)

psql_json = derive_contacts.psql_json
_lit = derive_contacts._lit

# A sender one mailbox sees this much of belongs to that mailbox's owner even
# though another mailbox saw some too. Below it, the sender is shared and the
# owner is left null.
DOMINANT = 0.8


# ---------------------------------------------------------------------------
# Who corresponds with whom
# ---------------------------------------------------------------------------

REACH_SQL = """
SELECT jsonb_pretty(jsonb_agg(r)) FROM (
  SELECT lower(m.from_address)                       AS addr,
         a.owner_person_id                           AS viewer,
         count(*)                                    AS received,
         count(*) FILTER (WHERE m.ingest_status = 'ingested') AS ingested,
         max(m.received_at)                          AS last_at
    FROM personal.email_message m
    JOIN personal.email_account a ON a.id = m.account_id
   WHERE m.from_address LIKE '%@%'
     AND a.owner_person_id IS NOT NULL
   GROUP BY 1, 2
) r;
"""

# Every mailbox has to name an owner or the derivation silently loses that
# mailbox's senders. Migration 80 fills the two that were null; this is here
# so a mailbox added later fails loudly instead.
UNOWNED_ACCOUNT_SQL = """
SELECT jsonb_agg(jsonb_build_object('id', id, 'address', email_address))
  FROM personal.email_account WHERE owner_person_id IS NULL;
"""

FAMILY_SQL = """
SELECT jsonb_agg(jsonb_build_object('id', id, 'name', name))
  FROM personal.person WHERE groups && ARRAY['family'];
"""

# ---------------------------------------------------------------------------
# Whose team is this provider on
# ---------------------------------------------------------------------------

# Glenn: "also i care about olivias medical team.. so that is another
# customised grouping".
#
# No column for it. `person.groups` is already text[] and `FRM_FACETS` in
# dashboard/src/lib/frm.ts already makes `groups` a filter chip on every
# register, with the values read off the rows — so a grouping appears in the
# UI the moment a row carries the tag. What was missing is that the tag was on
# nobody: all four provider rows carried `{provider}` and nothing else, which
# is why the Providers register files Olivia's three clinicians next to a
# property mentor.
#
# One tag per family member rather than a special case for Olivia, named from
# their own first name, because there is more than one such team — Olivia is
# the NDIS participant and Elliana's people are choir, cello and dancing.
# "team" and not "care": the same derivation puts a property mentor on Glenn's,
# and calling that care would be wrong.
#
# **Derived from the asset's own owner, never from an event's.** The tempting
# wider rule is "an event whose person_id is this child, through its asset, to
# that asset's provider". Measured: it finds 0 providers the asset rule misses,
# because every event belonging to a family member sits on an asset belonging
# to the same one. It buys nothing and it is exactly the shape of the fault
# migration 79 was written for — a household electricity bill filed as a
# child's item. The first household asset to get a child's event would put the
# electricity retailer on her medical team.
#
# No vocabulary list of specialities anywhere in here. *20-traps*: a list that
# has to grow once per instance is a test at the wrong altitude.
CARE_TEAM_CTE = """
team AS (
  -- the asset names a provider row outright
  SELECT lower(split_part(c.name, ' ', 1)) || ' team' AS tag,
         pr.id AS provider_id, NULL::text AS provider_addr,
         c.name AS member, pr.name AS provider,
         'asset.provider_person_id' AS evidence, a.name AS via_asset,
         true AS is_provider
    FROM personal.asset a
    JOIN personal.person c  ON c.id = a.person_id
                           AND c.groups && ARRAY['family']
    JOIN personal.person pr ON pr.id = a.provider_person_id
   WHERE a.status = 'active'
  UNION
  -- the asset names a provider by address, under one of the same keys
  -- audience._provider_audience reads, so the care tag and the attribution
  -- can never disagree about what a provider email is
  --
  -- `sender_address` earns the team tag but NOT the `provider` group. It
  -- means "this address sends the mail about this asset", which is the shape
  -- of a mailing platform rather than a practitioner: it is how
  -- no-reply@app.classmanager.com arrives on Elliana's dancing. That address
  -- really is her dancing correspondent, so the tag is right; calling
  -- ClassManager a provider is the mistake *16-skill-contacts* already names.
  SELECT lower(split_part(c.name, ' ', 1)) || ' team',
         NULL::bigint, lower(f.value),
         c.name, lower(f.value),
         'asset.facts.' || f.key, a.name,
         f.key <> 'sender_address'
    FROM personal.asset a
    JOIN personal.person c ON c.id = a.person_id
                          AND c.groups && ARRAY['family'],
         jsonb_each_text(a.facts) AS f(key, value)
   WHERE a.status = 'active'
     AND f.key IN ('provider_email', 'contact_email', 'sender_address',
                   'billing_email')
     AND f.value LIKE '%@%'
)"""

# Only `status = 'active'`. A clinician on a closed asset is an ex-clinician,
# and the register should say who the team is now. All 11 pairs are active
# today, so this changes nothing yet and prevents the wrong thing later.
CARE_REPORT_SQL = f"""
WITH {CARE_TEAM_CTE}
SELECT jsonb_pretty(jsonb_agg(t ORDER BY t.tag, t.provider)) FROM (
  SELECT tag, member, provider, evidence, via_asset,
         (SELECT id FROM personal.person p
           WHERE p.id = team.provider_id
              OR (team.provider_addr IS NOT NULL
                  AND lower(p.email) = team.provider_addr)
           LIMIT 1) AS person_id
    FROM team
) t;
"""


def care_sql() -> str:
    """Tag each provider with whose team they are on, inside the transaction.

    Done in SQL rather than from the plan, so the 448 rows the statements
    above have just inserted are matched too — a Python-side pass would be
    working from ids that did not exist when it read the database.

    The tags are added to `groups` and never replace it: a provider is still a
    provider, and `{{provider, 'olivia team'}}` is the point.

    `provider` is added alongside the team tag, from the same evidence. An
    asset naming somebody as its provider is the register's own statement that
    they are one, so it is not a guess — and without it Elliana's cello
    teacher would arrive as a `contact`, be absent from the Providers register
    entirely, and the new chip would not help Glenn on the register he was
    actually complaining about. `sender_address` evidence is excluded from
    that promotion; see the CTE.

    Guarded by a `@>` test over both tags at once, so a second run matches
    nothing and updates nothing. The result is sorted and deduplicated, which
    makes the value stable across runs rather than growing an order that
    depends on the order rows happened to arrive.
    """
    return f"""
WITH {CARE_TEAM_CTE}
UPDATE personal.person p
   SET groups = (SELECT array_agg(DISTINCT x ORDER BY x)
                   FROM unnest(p.groups || t.want) x)
  FROM (SELECT provider_id, provider_addr,
               CASE WHEN bool_or(is_provider)
                    THEN array_agg(DISTINCT tag) || ARRAY['provider']
                    ELSE array_agg(DISTINCT tag) END AS want
          FROM team GROUP BY provider_id, provider_addr) t
 WHERE (p.id = t.provider_id
        OR (t.provider_addr IS NOT NULL AND lower(p.email) = t.provider_addr))
   AND NOT (p.groups @> t.want);"""

# Every column the upsert can touch, so the dry run can say which ones would
# actually change on each existing row. 448 inserts into a 19-row table are
# easy to reason about; the handful of UPDATEs are the part that could quietly
# overwrite something a person typed, and a count of them is not enough to
# tell.
EXISTING_SQL = """
SELECT jsonb_agg(jsonb_build_object(
         'id', id, 'addr', lower(email),
         -- Named for the column, because UPSERT_RULE and the change
         -- detector look it up by the column's own name.
         'contact_source', contact_source,
         'name', name, 'organisation', organisation, 'speciality', speciality,
         'mobile', mobile, 'phone', phone, 'address', address,
         'last_contact', last_contact_at, 'owner', owner_person_id,
         'groups', groups))
  FROM personal.person WHERE email LIKE '%@%';
"""

# What the upsert does to each column, so the report and the SQL cannot drift:
# 'keep' means COALESCE(existing, new) — the new value lands only on a blank.
UPSERT_RULE = {
    "name": "keep", "organisation": "keep", "speciality": "keep",
    "mobile": "keep", "phone": "keep", "address": "keep",
    "owner": "keep", "contact_source": "keep",
    # the one column where the newer answer is the right one
    "last_contact": "greatest",
}


def reach() -> dict[str, dict[int, dict]]:
    """Per sender, which family member's mailbox got their mail and how much."""
    unowned = psql_json(UNOWNED_ACCOUNT_SQL)
    if unowned:
        raise SystemExit(
            "these mailboxes name no owner, so their senders cannot be "
            "attributed — set personal.email_account.owner_person_id first:\n"
            + "\n".join(f"  {a['id']}  {a['address']}" for a in unowned))
    out: dict[str, dict[int, dict]] = {}
    for row in psql_json(REACH_SQL):
        out.setdefault(row["addr"], {})[row["viewer"]] = row
    return out


def owner_of(seen: dict[int, dict]) -> int | None:
    """The one family member this sender belongs to, or None if they share it.

    None is an answer. See the module docstring: 135 of 481 senders have no
    single owner and inventing one for them is the mistake this guards.
    """
    if not seen:
        return None
    if len(seen) == 1:
        return next(iter(seen))
    total = sum(v["received"] for v in seen.values())
    top = max(seen, key=lambda k: seen[k]["received"])
    if total and seen[top]["received"] / total >= DOMINANT:
        return top
    return None


# ---------------------------------------------------------------------------
# What to write
# ---------------------------------------------------------------------------

def plan(cands: list[dict]) -> dict:
    """Decide every row before writing any of them, so the dry run is the truth.

    The dry run and the apply read the same plan. A report built separately
    from the thing it describes has been wrong here before — *20-traps*,
    "check that a stage ran before asking why its answer is wrong".
    """
    seen_by = reach()
    family = {p["id"]: p["name"] for p in psql_json(FAMILY_SQL)}
    existing = {p["addr"]: p for p in psql_json(EXISTING_SQL)}

    people_new, people_update, views, skipped = [], [], [], []
    for cand in cands:
        addr = cand["email"]
        seen = seen_by.get(addr, {})
        # A viewer must be a household member; migration 80's trigger enforces
        # it, and this keeps the script from offering a row that would fail.
        seen = {v: d for v, d in seen.items() if v in family}
        if not seen:
            skipped.append((addr, "no household mailbox corresponds with them"))
            continue

        owner = owner_of(seen)
        row = {
            "addr": addr,
            "name": cand.get("person_name") or cand.get("organisation"),
            "organisation": cand.get("organisation"),
            "role": cand.get("role"),
            "mobile": cand.get("mobile"),
            "phone": cand.get("landline") or cand.get("national"),
            "address": cand.get("address"),
            "last_contact": cand.get("last_contact"),
            "owner": owner,
            "shared_between": sorted(seen) if owner is None else None,
        }
        # A row with no name is a row nobody can read. 78_a_placeholder_is_not
        # _a_name went in because the generator had been writing 'Untitled'.
        if not row["name"]:
            skipped.append((addr, "nothing in the mail names them"))
            continue

        known = existing.get(addr)
        if known:
            row["id"] = known["id"]
            # Never overwrite something a person typed. contact_source
            # 'manual' is the record of that, and migration 79 added it for
            # exactly this moment.
            if known.get("contact_source") == "manual":
                skipped.append((addr, f"person {known['id']} was typed by hand"))
                continue
            # Work out now, from the same rules the SQL uses, which columns
            # would actually move — and say so in the report rather than
            # leaving "5 to update" to be taken on trust.
            changes = []
            for col, rule in UPSERT_RULE.items():
                old = known.get(col)
                new = row.get("last_contact") if col == "last_contact" else \
                    row.get("contact_source", "email_signature") \
                    if col == "contact_source" else row.get(col)
                if rule == "keep":
                    if not old and new:
                        changes.append((col, old, new))
                elif rule == "greatest":
                    if new and (not old or str(new) > str(old)):
                        changes.append((col, old, new))
            if not (known.get("groups") or []):
                changes.append(("groups", known.get("groups"), ["contact"]))
            row["changes"] = changes
            row["known"] = known
            people_update.append(row)
        else:
            people_new.append(row)

        for viewer in sorted(seen):
            # Nobody needs a view of themselves, which is what
            # person_view_not_self says and what aborted the first apply.
            # The candidate query no longer offers a household mailbox, so
            # this should be unreachable; it stays because the cost of being
            # wrong about that is a transaction that fails after the report
            # has already been read and agreed to.
            if row.get("id") == viewer:
                continue
            views.append({
                "addr": addr, "viewer": viewer,
                "viewer_name": family[viewer],
                # sync only on the owner's own pair, and never on a shared
                # sender's pairs
                "sync": owner is not None and viewer == owner,
            })

    # Read with the same query the write uses, so the report cannot describe
    # something other than what runs. The only difference is that at report
    # time an address the populate has not inserted yet resolves to no
    # person_id, which is itself worth printing — see report().
    care = psql_json(CARE_REPORT_SQL)
    about_to_exist = {r["addr"] for r in people_new}
    for row in care:
        row["will_match"] = bool(row.get("person_id")) or \
            (row.get("provider") or "") in about_to_exist

    return {"new": people_new, "update": people_update, "views": views,
            "skipped": skipped, "family": family, "care": care}


# ---------------------------------------------------------------------------
# The write
# ---------------------------------------------------------------------------

def _val(v) -> str:
    return "NULL" if v in (None, "") else _lit(str(v))


def write_sql(p: dict) -> str:
    """One transaction. Upserts on lower(email), which is what idx_person_email
    _lower indexes and what the comparison already matches senders on.

    `groups` gets 'contact' and not 'provider': a sender the household
    corresponds with is a contact, and calling all 481 providers would put
    them on the FRM provider register, which is a curated list of people the
    family pays. 79's comment on guessing a group applies — a wrong group puts
    somebody on a list they do not belong on and nothing contradicts it after.
    """
    out = ["BEGIN;"]
    # An existing row with nothing to fill is left alone rather than
    # upserted into the values it already holds. trg_person_updated
    # stamps updated_at on every row an UPDATE touches, and updated_at
    # is read here as "when were we last told" -- measured by it, 76 of
    # 78 stale jobs once looked freshly active because somebody had been
    # working on the pipeline. A second run of this script used to
    # re-stamp 460 rows and move nothing. See 20-traps, "No-op upserts
    # that are not no-ops".
    for r in p["new"] + [u for u in p["update"] if u["changes"]]:
        out.append(f"""
INSERT INTO personal.person
       (name, email, organisation, speciality, mobile, phone, address,
        last_contact_at, contact_source, owner_person_id, groups)
VALUES ({_val(r['name'])}, {_val(r['addr'])}, {_val(r['organisation'])},
        {_val(r['role'])}, {_val(r['mobile'])}, {_val(r['phone'])},
        {_val(r['address'])}, {_val(r['last_contact'])}, 'email_signature',
        {_val(r['owner'])}, ARRAY['contact'])
ON CONFLICT (lower(email)) WHERE email IS NOT NULL DO UPDATE SET
  -- COALESCE the existing value first: a derived pass must not blank a field
  -- somebody filled in, and most of these senders say less about themselves
  -- than the register already knows.
  name            = COALESCE(personal.person.name, EXCLUDED.name),
  organisation    = COALESCE(personal.person.organisation, EXCLUDED.organisation),
  speciality      = COALESCE(personal.person.speciality, EXCLUDED.speciality),
  mobile          = COALESCE(personal.person.mobile, EXCLUDED.mobile),
  phone           = COALESCE(personal.person.phone, EXCLUDED.phone),
  address         = COALESCE(personal.person.address, EXCLUDED.address),
  -- last_contact_at is the exception: the newer answer is the right one.
  last_contact_at = GREATEST(personal.person.last_contact_at,
                             EXCLUDED.last_contact_at),
  owner_person_id = COALESCE(personal.person.owner_person_id,
                             EXCLUDED.owner_person_id),
  contact_source  = COALESCE(personal.person.contact_source,
                             EXCLUDED.contact_source),
  groups          = CASE WHEN personal.person.groups = '{{}}'
                         THEN EXCLUDED.groups ELSE personal.person.groups END;""")

    for v in p["views"]:
        out.append(f"""
INSERT INTO personal.person_view (person_id, viewer_person_id, sync_enabled, source)
SELECT id, {v['viewer']}, {str(v['sync']).lower()}, 'derived'
  FROM personal.person WHERE lower(email) = {_lit(v['addr'])}
ON CONFLICT (person_id, viewer_person_id) DO NOTHING;""")
    out.append(care_sql())
    # Split the names of the rows just written, by the same rule and the same
    # statement as migration 82 — one definition of where a given name ends,
    # in SQL, so the pipeline and the backfill cannot drift. Without this a
    # contact arriving tomorrow has no given_name, sorts by `name` in the
    # phone list and cannot be first class, which asks for both halves.
    out.append("""
UPDATE personal.person p
   SET given_name  = split_part(btrim(p.name), ' ', 1),
       family_name = btrim(substr(btrim(p.name),
                                  length(split_part(btrim(p.name), ' ', 1)) + 1))
 WHERE personal.name_is_a_person(p.name, p.organisation)
   AND p.given_name IS NULL
   AND p.family_name IS NULL
   AND btrim(substr(btrim(p.name),
                    length(split_part(btrim(p.name), ' ', 1)) + 1)) <> '';""")
    out.append("COMMIT;")
    return "\n".join(out)


def apply(sql: str) -> None:
    path = ROOT / "scripts" / ".populate_contacts.generated.sql"
    path.write_text(sql, encoding="utf-8")
    # Written to a file and run from the file rather than passed as an
    # argument: the statements carry apostrophes, newlines and non-ASCII, and
    # CLAUDE.md records two separate occasions when quoting one of those
    # through a shell produced something that ran cleanly and did the wrong
    # thing.
    for cmd in (["docker", "cp", str(path),
                 "familybrain-postgres:/tmp/populate_contacts.sql"],
                ["docker", "exec", "familybrain-postgres", "psql", "-U", "geoff",
                 "-d", "openclaw", "-v", "ON_ERROR_STOP=1",
                 "-f", "/tmp/populate_contacts.sql"]):
        done = subprocess.run(cmd, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=900)
        if done.returncode != 0:
            raise SystemExit("the write failed and nothing was committed:\n"
                             + done.stderr.strip())
    print(done.stdout.strip()[-2000:])


# ---------------------------------------------------------------------------

def report(p: dict) -> None:
    owners = Counter()
    for r in p["new"] + p["update"]:
        owners[r["owner"]] += 1
    syncing = Counter(v["viewer"] for v in p["views"] if v["sync"])
    per_viewer = Counter(v["viewer"] for v in p["views"])

    moving = [u for u in p["update"] if u["changes"]]
    print(f"{len(p['new'])} people to create, "
          f"{len(moving)} to update"
          + (f" ({len(p['update']) - len(moving)} already match, left"
             f" untouched)" if len(moving) != len(p["update"]) else "")
          + ", "
          f"{len(p['views'])} view rows, "
          f"{len(p['skipped'])} senders skipped\n")

    print("owner, derived from which mailbox has the mail")
    for pid, n in owners.most_common():
        who = p["family"].get(pid, "shared — no single owner") if pid else \
            "shared — no single owner, left NULL"
        print(f"  {n:4}  {who}")

    print("\nview rows per family member (sync on / total)")
    for pid, n in per_viewer.most_common():
        print(f"  {syncing[pid]:4} / {n:<4}  {p['family'].get(pid, pid)}")

    if p["skipped"]:
        print(f"\nskipped, by reason")
        for reason, n in Counter(r for _, r in p["skipped"]).most_common():
            print(f"  {n:4}  {reason}")

    if p["update"]:
        print(f"\nthe {len(p['update'])} existing rows that change, "
              "column by column")
        for r in sorted(p["update"], key=lambda r: r["addr"]):
            k = r["known"]
            print(f"  person {k['id']}  {k.get('name') or '(no name)'}  "
                  f"<{r['addr']}>   contact_source="
                  f"{k.get('contact_source') or 'NULL'}")
            if not r["changes"]:
                print("      nothing changes — every column it could fill is "
                      "already filled")
            for col, old, new in r["changes"]:
                print(f"      {col:14} {str(old)[:28]:28} -> {str(new)[:48]}")
        print("      (no column with a value in it is ever replaced, except "
              "last_contact, which takes the later date)")

    print("\ncare groupings — whose team each provider is on, and the evidence")
    by_tag: dict[str, list[dict]] = {}
    for row in p["care"]:
        by_tag.setdefault(row["tag"], []).append(row)
    if not by_tag:
        print("  none — no active asset names a provider")
    for tag in sorted(by_tag):
        rows = by_tag[tag]
        providers = {r["provider"] for r in rows}
        unmatched = {r["provider"] for r in rows if not r["will_match"]}
        print(f"  {len(providers):4}  {tag}"
              + (f"   ({len(unmatched)} will not match a person row)"
                 if unmatched else ""))
        for r in sorted(rows, key=lambda r: (r["provider"], r["evidence"])):
            mark = " " if r["will_match"] else "!"
            print(f"      {mark} {r['provider'][:42]:42} "
                  f"{r['evidence']:28} {r['via_asset']}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true",
                    help="write it (default is to report what would be written)")
    ap.add_argument("--sender", help="one address only")
    ap.add_argument("--sql", metavar="PATH", help="write the SQL out and stop")
    args = ap.parse_args()

    cands = derive_contacts.derive(args.sender)
    p = plan(cands)
    report(p)

    sql = write_sql(p)
    if args.sql:
        pathlib.Path(args.sql).write_text(sql, encoding="utf-8")
        print(f"\nSQL written to {args.sql}")
        return 0
    if not args.apply:
        print("\nDry run. Nothing written. Re-run with --apply.")
        print("Nothing here writes to any address book whichever way it is run.")
        return 0
    apply(sql)
    # The same count the dry run printed, and for the same reason: a row that
    # matched with nothing to fill was never sent.
    written_updates = len([u for u in p["update"] if u["changes"]])
    print(f"\nwritten: {len(p['new'])} created, {written_updates} updated, "
          f"{len(p['views'])} view rows")
    print("No address book was touched. person_view.sync_enabled records an "
          "intention; nothing reads it yet.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
