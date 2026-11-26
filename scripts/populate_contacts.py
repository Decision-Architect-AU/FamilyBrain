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

EXISTING_SQL = """
SELECT jsonb_agg(jsonb_build_object('id', id, 'addr', lower(email),
                                    'name', name, 'source', contact_source))
  FROM personal.person WHERE email LIKE '%@%';
"""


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
            if known.get("source") == "manual":
                skipped.append((addr, f"person {known['id']} was typed by hand"))
                continue
            people_update.append(row)
        else:
            people_new.append(row)

        for viewer in sorted(seen):
            views.append({
                "addr": addr, "viewer": viewer,
                "viewer_name": family[viewer],
                # sync only on the owner's own pair, and never on a shared
                # sender's pairs
                "sync": owner is not None and viewer == owner,
            })

    return {"new": people_new, "update": people_update, "views": views,
            "skipped": skipped, "family": family}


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
    for r in p["new"] + p["update"]:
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

    print(f"{len(p['new'])} people to create, "
          f"{len(p['update'])} to update, "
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
    print(f"\nwritten: {len(p['new'])} created, {len(p['update'])} updated, "
          f"{len(p['views'])} view rows")
    print("No address book was touched. person_view.sync_enabled records an "
          "intention; nothing reads it yet.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
