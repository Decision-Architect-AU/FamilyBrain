#!/usr/bin/env python3
"""Give the register back the names the mail was already carrying.

    python scripts/recover_names.py            # what it would change
    python scripts/recover_names.py --apply    # change it

## The fault

`derive_contacts.py` named a contact from whatever it could find, and where it
found nothing it fell back to the sender's domain with the dots taken out. So
the register holds `Thesavingscentre` five times — once for Toni, Alex, Emily,
Trina and Grace, five brokers at one firm — and a financial adviser filed as
`BAppSc(HMS), Bed(sec), Dip FSMB`, which is his qualifications.

`personal.email_message.from_name` had the answer the whole time:

    Thesavingscentre                 <- Alex Atzori | TSC Mortgage Brokers
    BAppSc(HMS), Bed(sec), Dip FSMB  <- Reuben Way
    Dewr                             <- WEST,Shannon
    Positiverealestate               <- Lila Ghani

238 of the 251 third-class rows have a from_name. The class is computed from
the name, so correcting the name reclassifies the row: nothing else has to be
told, and nothing can be told and then forgotten.

## Why this runs before the merge

`merge_contacts.py` folds third-class rows by company. Run first, it would
fold Toni, Alex, Emily, Trina and Grace into one row called Thesavingscentre
and keep their addresses as a company's secondary addresses — tidy, wrong,
and unrecoverable without re-reading the mail. Names first, then merge what
is genuinely machinery.

## What it will not do

It proposes a name only where the parsed one passes
`personal.name_is_a_person` and the stored one does not, so it can promote a
row out of third class and never demote one. `contact_source = 'manual'` is
left alone: a name somebody typed outranks a name read out of a header.
"""
from __future__ import annotations

import argparse
import importlib.util
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "derive_contacts", ROOT / "scripts" / "derive_contacts.py")
derive_contacts = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(derive_contacts)
psql_json, _lit = derive_contacts.psql_json, derive_contacts._lit


# The most-used display name per address. Ties go to the longer one, which is
# usually the fuller form: "LEA, Petina (plea1)" over "Lea, Petina".
CANDIDATES_SQL = """
WITH best AS (
  SELECT lower(m.from_address) AS addr, m.from_name,
         row_number() OVER (PARTITION BY lower(m.from_address)
                            ORDER BY count(*) DESC, length(m.from_name) DESC)
           AS rn
    FROM personal.email_message m
   WHERE m.from_name IS NOT NULL AND btrim(m.from_name) <> ''
   GROUP BY 1, 2)
SELECT jsonb_agg(jsonb_build_object(
         'id', c.id, 'name', c.name, 'org', c.organisation,
         'email', lower(c.email), 'from_name', b.from_name,
         'class', c.contact_class, 'reads_as_a_person', c.reads_as_a_person,
         'source', c.contact_source) ORDER BY c.id)
  FROM personal.contact c
  JOIN best b ON b.addr = lower(c.email) AND b.rn = 1
 WHERE coalesce(c.contact_source, '') <> 'manual';
"""

# Words that mean the display name is a department or a product, not a person,
# even when it is shaped like two capitalised words. Read off the live set:
# "Varsity College OSHC", "ATO SMSF news", "OSHC Communications", "Agency
# Mail", "Client Services", "Customer Care".
NOT_A_PERSON = re.compile(
    r"\b(oshc|ato|team|news|communications?|services?|care|admin|support|"
    r"college|school|council|health|energy|mail|notifications?|alerts?|"
    r"statements?|accounts?|payments?|claims|enquiries|reception|office|"
    r"group|limited|ltd|pty|plus|bank|insurance|realty|property)\b",
    re.I)
# \b, not \y: Postgres wants \y and Python raises on it. The migrations
# carry the same note the other way round, because the first version of this
# file was written with the SQL spelling.


def normalise(raw: str) -> str | None:
    """Turn a display name into a person's name, or give up.

    Every rule here was written against a shape that is in the register. None
    of them guesses: where a shape is not recognised the name is left alone
    and the row keeps whatever it had.
    """
    s = (raw or "").strip()
    if not s or "@" in s:
        return None                       # the address used as its own name

    # "Toni Reid | The Savings Centre", "Alex Atzori | TSC Mortgage Brokers"
    if "|" in s:
        s = s.split("|")[0].strip()
    # "Sam at Positive Real Estate" — leaves a first name, which fails the
    # person test below, which is the right answer.
    s = re.split(r"\s+at\s+", s, maxsplit=1)[0].strip()
    # "LEA, Petina (plea1)" — the login in brackets
    s = re.sub(r"\s*\([^)]*\)\s*$", "", s).strip()
    # Trailing qualifications and roles after a comma or dash, but only where
    # what precedes already looks like a whole name.
    s = re.sub(r"\s*[-–]\s*(principal|manager|director|teacher|admin\w*)\s*$",
               "", s, flags=re.I).strip()

    # "WEST,Shannon", "Lea, Petina", "CURTIS, Camille" — the school and the
    # public service both write a sender this way.
    m = re.fullmatch(r"([A-Za-z'’\-]+)\s*,\s*([A-Za-z'’\-]+)", s)
    if m:
        s = f"{m.group(2)} {m.group(1)}"

    # ALL CAPS surnames, which Queensland Education sends in bulk.
    s = " ".join(w if (w[:1].isupper() and not w.isupper()) or not w.isalpha()
                 else w.capitalize()
                 for w in s.split())

    if NOT_A_PERSON.search(s):
        return None
    return s or None


def split_name(n: str) -> tuple[str, str]:
    first, _, rest = n.strip().partition(" ")
    return first, rest.strip()


def person_test(cands: list[dict]) -> list[bool]:
    """Ask the database, so the rule here is the rule the ontology uses.

    The index is carried in the VALUES rows and sorted on. An earlier version
    used `row_number() OVER ()` with no ORDER BY, which Postgres is free to
    assign in any order — so the verdicts came back shuffled against the names
    and the report accepted "Invoice Submission" while rejecting "Toni Reid".
    It read as a bad regex for a while, because the answers were all plausible
    and only their pairing was wrong.
    """
    if not cands:
        return []
    rows = ", ".join(
        f"({i}, {_lit(c['new_name'])}, "
        f"{_lit(c['org']) if c['org'] else 'NULL'})"
        for i, c in enumerate(cands))
    sql = (f"SELECT jsonb_agg(personal.name_is_a_person(n, o) ORDER BY i) "
           f"FROM (VALUES {rows}) v(i, n, o);")
    return psql_json(sql)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    rows = psql_json(CANDIDATES_SQL)
    proposed = []
    for r in rows:
        if r["reads_as_a_person"]:
            continue                       # already has a usable name
        n = normalise(r["from_name"])
        if not n or n.strip().lower() == (r["name"] or "").strip().lower():
            continue
        proposed.append({**r, "new_name": n})

    ok = person_test(proposed)
    accepted = [p for p, good in zip(proposed, ok) if good]

    print(f"{len(rows)} rows have a display name in the mail")
    print(f"  {len(proposed)} parsed to something different from what is stored")
    print(f"  {len(accepted)} of those read as a person and would be taken\n")

    by_class = {}
    for p in accepted:
        by_class[p["class"]] = by_class.get(p["class"], 0) + 1
    for k, v in sorted(by_class.items()):
        print(f"  {v:4d} currently {k} class")

    print("\n  what changes")
    for p in accepted[:20]:
        first, last = split_name(p["new_name"])
        print(f"    {p['id']:5d}  {(p['name'] or '')[:30]:32} -> "
              f"{first} {last}".rstrip())

    rejected = [p for p, good in zip(proposed, ok) if not good]
    if rejected:
        print(f"\n  {len(rejected)} parsed but left alone — not people:")
        for p in rejected[:8]:
            print(f"    {p['id']:5d}  {(p['name'] or '')[:30]:32} "
                  f"<- {p['from_name'][:34]}")

    if not accepted:
        print("\nnothing to recover")
        return 0
    if not args.apply:
        print("\nDry run. Nothing written. Re-run with --apply.")
        return 0

    out = ["BEGIN;"]
    for p in accepted:
        first, last = split_name(p["new_name"])
        out.append(
            f"UPDATE personal.person SET name = {_lit(p['new_name'])}, "
            f"given_name = {_lit(first)}, family_name = {_lit(last)} "
            f"WHERE id = {p['id']} "
            f"AND coalesce(contact_source, '') <> 'manual';")
    out.append("COMMIT;")
    sql = "\n".join(out)
    (ROOT / "scripts" / ".recover_names.generated.sql").write_text(
        sql, encoding="utf-8")
    res = subprocess.run(
        ["docker", "exec", "-i", "familybrain-postgres", "psql", "-U", "geoff",
         "-d", "openclaw", "-v", "ON_ERROR_STOP=1", "-f", "-"],
        input=sql, capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=900)
    if res.returncode != 0:
        print("nothing was committed:")
        print((res.stdout + res.stderr).strip()[-1500:])
        return 1
    print(f"\nrenamed {len(accepted)} contacts from their own mail")
    return 0


if __name__ == "__main__":
    sys.exit(main())
