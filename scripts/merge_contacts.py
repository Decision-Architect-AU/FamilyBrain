#!/usr/bin/env python3
"""Fold the third-class rows that are one company into one row each.

    python scripts/merge_contacts.py              # what it would do
    python scripts/merge_contacts.py --apply      # do it

Dry run by default. `--apply` is one transaction: either the whole merge
happens or none of it does.

## What it merges, and what it refuses to

Only `contact_class = 'third'`, only rows whose ADDRESS is generic or
tracking, and only where the shared domain is not a platform. All three
restrictions were put there by a dry run that proposed something awful. First and second class rows
share domains all the time — 98 first-class contacts sit on 18 domains,
because four people work at The Savings Centre and three at Positive Real
Estate — so folding by domain there would merge colleagues into one person.
Third class is not purely machinery either, which is the second restriction.
A broker whose row the derivation named after her company is third class only
because her NAME is unusable, and folding her into the company would lose her.
So a row folds only when its own address is generic (`no-reply@`, `accounts@`)
or per-message tracking — the things Glenn's definition actually names. An
address like `toni@thesavingscentre.com.au` keeps its row whatever its name
says, and `recover_names.py` is what gives it a name back.

The third restriction is `personal.domain_is_shared`: eq.edu.au carries two
schools and four teachers, propertyme.com is a relay four agencies write
through. One domain is one sender for most of the register and nonsense for
those, so they are never a merge key.

Grouping is by domain and not by `organisation`, because `organisation` is
derived and wrong in places — `brokersupport@thesavingscentre.com.au` is
filed under Corelogic, and grouping on that text would have pulled it into
the wrong company. The address is the evidence; the organisation name is an
opinion about it.

## Nothing is thrown away

Every folded address lands in `personal.contact_email` with its
last-seen date, so "what emails do I have from xyz" still answers. Every
reference to a folded row is repointed at the survivor first — and the
references are enumerated from `pg_constraint` rather than listed here,
because this register is referenced by twenty foreign keys and a hand-written
list of them was wrong once already this month.
"""
from __future__ import annotations

import argparse
import collections
import importlib.util
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

_spec = importlib.util.spec_from_file_location(
    "derive_contacts", ROOT / "scripts" / "derive_contacts.py")
derive_contacts = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(derive_contacts)
psql_json = derive_contacts.psql_json
_lit = derive_contacts._lit


# Every column in the database that points at a person, read from the
# catalogue. personal.person_view's two are ON DELETE CASCADE, which is the
# dangerous kind: a delete would take the view rows with it silently rather
# than refusing. They are repointed like all the others.
FOREIGN_KEYS_SQL = """
SELECT jsonb_agg(jsonb_build_object(
         'table', c.conrelid::regclass::text,
         'column', a.attname,
         'on_delete', c.confdeltype))
  FROM pg_constraint c
  JOIN unnest(c.conkey) k(att) ON true
  JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = k.att
 WHERE c.contype = 'f' AND c.confrelid = 'personal.person'::regclass;
"""

# The third-class rows, with everything the survivor rule needs.
CANDIDATES_SQL = """
SELECT jsonb_agg(jsonb_build_object(
         'id', id, 'name', name, 'org', organisation, 'email', lower(email),
         'domain', personal.registrable_domain(email),
         'phone', reachable_phone,
         'is_tracking', email_is_tracking, 'is_generic', email_is_generic,
         'last_seen', last_contact_at,
         'relationship', relationship, 'groups', coalesce(groups, '{}')) ORDER BY id)
  FROM personal.contact
 WHERE contact_class = 'third'
   AND email IS NOT NULL
   AND personal.registrable_domain(email) IS NOT NULL
   -- Only machinery folds. A person's address keeps its own row.
   AND (email_is_generic OR email_is_tracking)
   -- And never under a platform, a department or a webmail host.
   AND NOT personal.domain_is_shared(personal.registrable_domain(email));
"""


def has_standing(r: dict) -> bool:
    """The row means something to the rest of the register.

    Row 8 is `Centre of Movement OT`: relationship `provider`, groups
    `{"olivia team", provider}`, and an asset naming it as the provider of
    Olivia's therapy. By address alone it is an `info@` at a clinic and the
    first survivor rule folded it into row 2304, a bare `{contact}` the
    derivation made from an `accounts@` on the same domain — taking the
    provider tag and the care-team membership with it.

    A relationship, a `provider` tag or a place on somebody's care team was
    put there on purpose. Such a row is always the survivor and is never
    folded away.
    """
    return bool(r.get("relationship")) or any(
        g == "provider" or g.endswith(" team") for g in (r.get("groups") or []))


def survivor(rows: list[dict]) -> dict:
    """The row the others fold into.

    Standing in the register first. Then a real address before a per-message
    one, because a tracking address is unreachable by definition and a company
    should not be known by it. Then a row with a phone number, then the one we
    heard from most recently, then the oldest id — so the choice is the same on
    every run.
    """
    return sorted(rows, key=lambda r: (
        not has_standing(r),
        bool(r["is_tracking"]),
        r["phone"] is None,
        r["last_seen"] is None,
        "" if r["last_seen"] is None else _invert(r["last_seen"]),
        r["id"],
    ))[0]


def _invert(ts: str) -> str:
    """Sort a timestamp descending inside an ascending key."""
    return "".join(chr(0x10FFFD - ord(c)) if ord(c) < 128 else c for c in ts)


def plan() -> dict:
    rows = psql_json(CANDIDATES_SQL)
    by_domain: dict[str, list[dict]] = collections.defaultdict(list)
    for r in rows:
        by_domain[r["domain"]].append(r)

    groups, skipped = [], []
    for dom, members in sorted(by_domain.items()):
        if len(members) < 2:
            continue
        standing = [m for m in members if has_standing(m)]
        if len(standing) > 1:
            # Two rows on one domain that both mean something — a care team
            # and a provider tag, say. Which to keep is a judgement about the
            # household, not about addresses, so this does not guess.
            skipped.append({"domain": dom, "rows": standing})
            continue
        keep = survivor(members)
        groups.append({
            "domain": dom,
            "keep": keep,
            "fold": [m for m in members if m["id"] != keep["id"]],
        })
    return {"rows": rows, "domains": by_domain, "groups": groups,
            "skipped": skipped}


def references(folded_ids: list[int]) -> list[dict]:
    """How many rows in the rest of the database point at what we would fold."""
    fks = psql_json(FOREIGN_KEYS_SQL)
    if not folded_ids:
        return []
    ids = ", ".join(str(i) for i in folded_ids)
    parts = [
        f"SELECT {_lit(fk['table'])} AS tbl, {_lit(fk['column'])} AS col, "
        f"{_lit(fk['on_delete'])} AS on_delete, "
        f"count(*) AS n FROM {fk['table']} WHERE {fk['column']} IN ({ids})"
        for fk in fks
    ]
    sql = ("SELECT jsonb_agg(r) FROM (" + " UNION ALL ".join(parts)
           + ") r WHERE r.n > 0;")
    return psql_json(sql)


def write_sql(p: dict) -> str:
    out = ["BEGIN;"]
    fks = psql_json(FOREIGN_KEYS_SQL)
    for g in p["groups"]:
        keep = g["keep"]["id"]
        for m in g["fold"]:
            # The address first, while the row it came from still exists.
            out.append(f"""
INSERT INTO personal.contact_email
       (person_id, email, source, is_generic, is_tracking, last_seen_at)
VALUES ({keep}, {_lit(m['email'])}, 'merged',
        {str(bool(m['is_generic'])).lower()},
        {str(bool(m['is_tracking'])).lower()},
        {_lit(m['last_seen']) if m['last_seen'] else 'NULL'})
ON CONFLICT (lower(email)) DO NOTHING;""")
            # Then everything that points at it.
            for fk in fks:
                if fk["table"] == "personal.person_view":
                    continue   # handled below, it has its own uniqueness
                out.append(
                    f"UPDATE {fk['table']} SET {fk['column']} = {keep} "
                    f"WHERE {fk['column']} = {m['id']};")
            # person_view is unique on (person_id, viewer_person_id), so a
            # blind repoint can collide with a row the survivor already has.
            out.append(f"""
UPDATE personal.person_view v SET person_id = {keep}
 WHERE v.person_id = {m['id']}
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.person_id = {keep}
                      AND w.viewer_person_id = v.viewer_person_id);
DELETE FROM personal.person_view WHERE person_id = {m['id']};
UPDATE personal.person_view v SET viewer_person_id = {keep}
 WHERE v.viewer_person_id = {m['id']}
   AND NOT EXISTS (SELECT 1 FROM personal.person_view w
                    WHERE w.viewer_person_id = {keep}
                      AND w.person_id = v.person_id);
DELETE FROM personal.person_view WHERE viewer_person_id = {m['id']};""")
            out.append(f"DELETE FROM personal.person WHERE id = {m['id']};")
    out.append("COMMIT;")
    return "\n".join(out)


def report(p: dict) -> None:
    folded = [m for g in p["groups"] for m in g["fold"]]
    singles = sum(1 for v in p["domains"].values() if len(v) == 1)
    print(f"{len(p['rows'])} third-class rows are foldable at all "
          f"(generic or tracking address, company domain), "
          f"across {len(p['domains'])} domains")
    print(f"  {len(p['groups'])} domains with more than one row")
    print(f"  {singles} already a single row, left alone")
    print(f"  {len(folded)} rows fold away, leaving {len(p['rows']) - len(folded)}\n")

    print("the biggest groups, and which row each keeps")
    for g in sorted(p["groups"], key=lambda g: -len(g["fold"]))[:8]:
        print(f"\n  {g['domain']}  ({len(g['fold']) + 1} rows)")
        k = g["keep"]
        print(f"    keep {k['id']:5d}  {(k['name'] or '')[:26]:28} {k['email']}")
        for m in g["fold"]:
            print(f"    fold {m['id']:5d}  {(m['name'] or '')[:26]:28} {m['email']}")

    if p["skipped"]:
        print(f"\n{len(p['skipped'])} domains left alone — more than one row "
              f"there has standing in the register:")
        for sk in p["skipped"]:
            print(f"  {sk['domain']}")
            for r in sk["rows"]:
                print(f"    {r['id']:5d}  {(r['name'] or '')[:26]:28} "
                      f"{r['relationship'] or ''} {r['groups']}")

    refs = references([m["id"] for m in folded])
    print("\nwhat points at the rows that would fold")
    if not refs:
        print("  nothing — no row elsewhere references any of them")
    for r in refs:
        kind = {"a": "NO ACTION", "c": "CASCADE", "n": "SET NULL"}.get(
            r["on_delete"], r["on_delete"])
        print(f"  {r['n']:5d}  {r['tbl']}.{r['col']}  ({kind}) — repointed")

    odd = [g for g in p["groups"]
           if g["keep"]["org"] and g["domain"].split(".")[0]
           not in (g["keep"]["org"] or "").lower().replace(" ", "")]
    if odd:
        print(f"\n{len(odd)} survivors whose company name does not look like "
              f"their domain — worth an eye, not a blocker:")
        for g in odd[:6]:
            print(f"  {g['domain']:34} organisation={g['keep']['org']}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    p = plan()
    report(p)
    if not p["groups"]:
        print("\nnothing to merge")
        return 0
    if not args.apply:
        print("\nDry run. Nothing written. Re-run with --apply.")
        return 0

    sql = write_sql(p)
    path = ROOT / "scripts" / ".merge_contacts.generated.sql"
    path.write_text(sql, encoding="utf-8")
    out = subprocess.run(
        ["docker", "exec", "-i", "familybrain-postgres", "psql", "-U", "geoff",
         "-d", "openclaw", "-v", "ON_ERROR_STOP=1", "-f", "-"],
        input=sql, capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=900)
    if out.returncode != 0:
        print("the merge failed and nothing was committed:")
        print(out.stdout.strip()[-1500:])
        print(out.stderr.strip()[-1500:])
        return 1
    folded = sum(len(g["fold"]) for g in p["groups"])
    print(f"\nmerged: {folded} rows folded into {len(p['groups'])} companies, "
          f"{folded} addresses kept in personal.contact_email")
    return 0


if __name__ == "__main__":
    sys.exit(main())
