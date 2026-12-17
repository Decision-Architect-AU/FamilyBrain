# Skill — the register of who we deal with

Use when a provider or contact needs adding, correcting or reconciling, and
when asked why a notice was attributed to the wrong person.

## Why the register is load-bearing

`personal.person` is not an address book. It is what decides who an email is
about.

`audience._provider_audience` resolves a provider's mail to **the people who
hold an active asset naming that sender**. That rule exists because two
separate faults turned out to share one shape:

- a household electricity bill was filed as a child's item, because her name
  appeared in the body
- every strings-teacher email was attributed to *both* children, because the
  cello routine carried no `provider_email`, so the sender could not be
  linked to Elliana and the notice fell through to a whole-school rule that
  applies to every enrolled child

Both fixes come back to the register. **A sender the register knows is a
sender the brain can attribute correctly**, and when this was first measured,
four assets carried a provider email while the brain routinely ingested mail
from 478 senders. The register was the bottleneck, not the rules.

## What counts as a contact, and which kind

Four classes. `personal.contact` is `personal.person` with them applied, and
`contact_class` is **computed on read, never stored** — 111 second-class rows
are a phone number away from first class and the FRM is where somebody types
one, so a written-down class would be wrong the moment it was typed. To
overrule a rule, set `manual_overrides->>'contact_class'`; the view prefers
it and reports `class_is_manual`.

| Class | What it is | Required | Phone |
|---|---|---|---|
| `family` | the household and the extended family | given + family name, `relationship` | **yes** |
| `first` | people the household does business with | given + family name **separate from the company**, and a phone | **yes** |
| `second` | partial business, or standing in for somebody | given + family name, and the company | no |
| `third` | generic, no-reply and receipt-tracking addresses | nothing — these are not people | never |

As the register stands, after the name recovery and the merge below ran:
**446 people — 13 family, 103 first, 122 second, 208 third**, and
`personal.contact_for_phone` is the 116 of those that belong in a phone,
ordered by surname. Before both passes it was 474 rows at 13 / 97 / 111 /
253: the merge took 28 rows that were one company's several addresses, and
the name recovery moved 17 rows out of third class by giving them back
their names.

Read that shape before changing the rules. Four fifths of what the derivation
found is machinery, and the fault the classes exist to fix is that all 474
rows sat on one page looking equally like people the family deals with.

### The three tests, each answerable on its own

A disagreement should be able to name which test it is with, so each is its
own function rather than one clause nobody can argue with.

- **`personal.name_is_a_person(name, organisation)`** — two capitalised
  words, not the company under any spelling, no business or job-title word.
  Deliberately strict: a wrong person is worse than an unknown one, because
  the register decides who a notice concerns.
- **`personal.email_is_generic(email)`** — the local part names a function:
  `no-reply@`, `accounts@`, `bookings@`, `customercare@`. Mail from it is
  worth keeping; a reply to it is not.
- **`personal.email_is_tracking(email)`** — minted for one message, six or
  more digits or twelve hex characters in the local part. It will never be
  reachable again.

### The address does not outrank the person

A generic or tracking address only decides the class when the row is **not**
otherwise a person we could ring. A real-estate agent reached through
`mdrealty@email.propertyme.com` is still that agent: the address is unusable,
the contact is not. Applying the address test first put 21 real people in
third class.

### A squeezed company name is still the company

`organisation` is full of domain squeezes, because that is where most of them
came from — the sender's domain with the dots removed. Comparing `name` to
`organisation` as plain strings therefore missed every case where the two
were spelled differently, and "Active Ability" against `Activeability`,
"Virgin Australia" against `Virginaustralia` and "Brazilian Butterfly Robina"
against `Brazilianbutterfly` were all classed **first** and sat in the phone
list between Acosta and Adams, phone numbers and all. `personal.squeeze()`
strips everything but letters and digits, and containment counts as identity:
the company with a suburb appended is the branch, not a person called Robina.

### Third class is read by company, not by person

```sql
SELECT * FROM personal.company_addresses WHERE domain LIKE '%propertyme%';
```

`personal.company_addresses` groups **every** address the household has heard
from by the sender's registrable domain — the ones folded into
`personal.contact_email` included — and reports how many are role addresses
and how many are per-message tracking. Built before the merge existed it read
only the primary address on each row, which meant that the moment the merge
ran it showed Booking.com with three addresses while the register held ten:
the one view whose whole job is "what emails do I have from xyz" was the one
place the folded addresses had disappeared from.

It groups on the domain and not on `organisation`, because that column is
derived and **113 rows carry an organisation that contradicts their own email
domain** — `brokersupport@thesavingscentre.com.au` is filed under Corelogic.
For the same reason the `company` label is only ever a name the domain
corroborates; where none does, the domain stands as its own label. Better to
read `thesavingscentre.com.au` than to call nine brokers Corelogic on the word
of one mis-attributed row.

Third-class rows are never synced anywhere.

### The name, split

`given_name` and `family_name` exist because first class is defined by having
both, and because a phone sorts on a surname and `name` cannot be sorted.
Filled only for rows `name_is_a_person` accepts — **240 of 474**, less the 19
that the squeeze rule later took back. Null means *not established*, never
that somebody has no surname. The first token is the given name and
everything after it the family name, so "Sandrena De Smaele" keeps `De
Smaele` together: a middle name counted into the surname still sorts
somewhere findable, a surname thrown away does not.

The same statement runs at the end of `populate_contacts.py`, so a contact
arriving tomorrow is split on arrival rather than waiting for a backfill.

### A name is not a phrase

Requiring only that the first two words be capitalised let anything through
that merely *started* like a name. Recovering names out of mail headers walked
into it at once: `Ray White Springwood & Shailer Park`, `Montigo Resorts
Seminyak Via Booking.com`, `Westpac Customer Feedback`, `Invoice Submission`
and `My Loan Portal` all passed, and all would have been promoted into first
or second class — into the phone list, where they had a number. So a name is
now also two to four words, with no ampersand, no digit, no domain suffix and
no space-dash-space. "Walden-Dickie" is a surname; "Education - Secondary" is
a department.

## Giving the register back the names the mail was carrying

`scripts/recover_names.py` — dry run by default.

`derive_contacts.py` named a contact from whatever it could find and fell back
to the sender's domain with the dots removed. `personal.email_message.from_name`
had the real answer the whole time:

| stored | in the mail |
|---|---|
| `Thesavingscentre` ×5 | Toni Reid, Alex Atzori, Emily Clements, Katrina Jones, Grace Byrne |
| `BAppSc(HMS), Bed(sec), Dip FSMB` | Reuben Way |
| `Dewr` | `WEST,Shannon` |
| `Lea, Petina`, `CURTIS, Camille` | the girls' own teachers, surname-first |

**17 rows were renamed**, all 17 third class before it ran; 6 became first
class and 11 second. A second run proposes nothing, which is the check
that matters. The class is
computed from the name, so correcting the name reclassifies the row — nothing
else has to be told, and so nothing can be told and then forgotten.

It proposes a name only where the parsed one passes `name_is_a_person` and the
stored one does not, so it can promote a row out of third class and never
demote one, and it leaves `contact_source = 'manual'` alone: a name somebody
typed outranks a name read out of a header.

## Merging the rows that are one company

`scripts/merge_contacts.py` — dry run by default, `--apply` in one
transaction. **28 rows were folded into 17 companies**, out of 115 that were
foldable at all; a second run folds nothing. Booking.com went from eight
rows to one with five per-message tracking addresses kept against it, Ailo
from four to one, Macquarie and Firstmac from three each to one.

Three restrictions, each put there by a dry run that proposed something
awful. Read them before loosening any of them.

**Only machinery folds.** A row folds only when its own address is generic or
per-message tracking — what third class actually names. A broker reached at
`toni@thesavingscentre.com.au` is third class only because her *name* was
unusable, and the first version folded her, Alex, Emily, Katrina and Grace
into one row called Thesavingscentre. **Run `recover_names.py` first**; names
back, then merge what is genuinely machinery.

**Never under a shared domain.** `personal.domain_is_shared()` excludes
eq.edu.au, which carries two of the girls' schools and four of their teachers,
and propertyme.com, a relay four unrelated agencies write through, and every
webmail host. Those rows stay third class; they simply are not merged. Add to
that list when a new relay turns up rather than widening the merge.

**Standing outranks the address.** Row 8 is `Centre of Movement OT`:
relationship `provider`, groups `{"olivia team", provider}`, an asset naming
it as the provider of Olivia's therapy. By address alone it is an `info@` and
the first survivor rule folded it into a bare `{contact}` row built from an
`accounts@` on the same domain. A relationship, a `provider` tag or a place on
a care team was put there on purpose: such a row is always the survivor, and
where two of them share a domain the merge skips that domain and says so,
because which to keep is a judgement about the household.

References are enumerated from `pg_constraint`, not listed in the script —
twenty foreign keys point at `personal.person`, two of them `ON DELETE
CASCADE`, and a hand-written list of them was wrong once already.

## Where a contact comes from

In order of how much the system should trust it.

| Source | `contact_source` | Carries a date? | Trust |
|---|---|---|---|
| A person typed it | `manual` | no | highest — never overwritten automatically |
| An email signature | `email_signature` | **yes** (`received_at`) | high, and self-correcting |
| An invoice or document | `pipeline` | yes (`document_date`) | high for practitioners |
| An address book | `address_book` | no | lowest — reconciled, not believed |

### The address book is downstream

Glenn's Outlook contacts and the family's phone contacts are **an input, not
the source of truth**, and the direction matters more than it looks.

An address-book row has no date and no provenance. It says "Cindy Blignaut,
YMCA Queensland" and cannot say when that became true or who said so. A
signature read out of last week's mail says "YMCA Varsity College OSHC" *and*
which message said it. So when the two disagree, the mail is the one that can
be argued with, and the address book is the one that quietly preserves
whatever was typed years ago.

Make the address book the source of truth and every stale company name in it
overwrites something the mail got right last week. Make it an input and it
becomes what it is good at: evidence of people the household knows but has
not emailed, and a check on what the extraction missed.

### Reading our own homework, again

The Week Ahead digest was ingested back into FamilyBrain and eight events
were extracted out of the household's own summary. Outgoing mail now carries
`X-FamilyBrain-Generated: 1` and triage refuses it ahead of every other rule
(*20-traps*).

**Contacts have the same loop, and it is worse**, because an address book is
read far more often than a sent folder. If FamilyBrain ever writes a derived
contact into Outlook and then reads Outlook contacts back in, it finds its
own guess sitting there looking like independent corroboration, and a wrong
organisation becomes a confirmed one.

So anything written outward must be identifiable afterwards — the same
lesson as the `fb` tag on calendar entries, which is the only handle a
cleanup has. A contact FamilyBrain wrote carries a marker (an Outlook
category, or a line in `personalNotes`), and the reader **skips its own
marked rows** rather than counting them as evidence.

### Our own mailboxes are senders too

`personal.email_message.from_address` carries the household's own addresses,
because mail the family sends comes back in — self-copies, sent-items sync, a
thread everybody is on. Measured: **1,237 ingested messages from
`glenn_w_west@hotmail.com`, 1,152 from `shannon.garner@gmail.com`, 442 from
`samthemerchant@gmail.com`**. None of them is somebody the household deals
with, so the candidate query excludes every address in
`personal.email_account`.

That had to be fixed before the first apply could commit, and only one of the
three was stopped on purpose. `shannon.garner@gmail.com` matches person 3, so
the populate tried to write Shannon as a contact seen by Shannon and
`person_view_not_self` refused the whole transaction — the guard doing its
job. The other two were saved by accident: `samthemerchant@gmail.com` cleared
the ingest ratio at 0.90 and reached the candidate set, dropped only because
no signature in that mail names anybody, and `glenn_w_west@hotmail.com` sits
at 0.43 against a `MIN_RATIO` of 0.5 — raise the ingest rate on that mailbox
and it becomes a contact. Neither matches a person row by email, because
Glenn's row carries no address, so either would have arrived as a **new
person: a second Glenn in the register**.

## How a contact gets in

Four stages, and the point of separating them is that each can be wrong on
its own.

**1. Extract** — `email-sync/src/contact_extract.py`, from a stored body.
Returns name, role, organisation, mobile, landline, address and website, with
`None` for anything the message did not say. It guesses nothing: a wrong
provider is worse than an unknown one, because the register is what decides
who a notice concerns.

Three things it refuses, each a real fault it was built after:

- **The quoted history is somebody else's signature.** A reply from the
  speech pathologist carries Shannon's "From:" block, address and phone and
  all. `strip_quoted` cuts everything from the first reply marker, and the
  attachment text with it — that is where the ABNs, BSBs and invoice numbers
  live.
- **The salutation names the reader.** The physio practice opens "Dear Miss
  Olivia West" and signs off with a team name. Unguarded, the first
  name-shaped line in that body is the household's own child, who would then
  become the audience for every invoice the practice sends. The family's
  names are passed in the way `resolve_audience` already takes them.
- **A document is not a signature.** A statement arrives as an HTML table,
  html2text gives each cell its own line, and two capitalised words on a line
  are indistinguishable from a name by shape alone. "Invoice Total AUD",
  "Discretionary Trust", "Conditional Approval", "Folio Summary" and
  "Customers Signature" were every one of them read as people.

  **The vocabulary answer does not converge.** It was tried: refusing
  "Current Tenancy", "Shared Account" and "Account Type" promoted "PDF
  Reader", "Job Address", "Time Zone", "Investor Target Return", "General
  Advice" and "Thirty-One Thousand Dollars" into their place, one new list
  entry per case. So `looks_like_document` tests the text as a whole instead:
  a document is mostly cells — short lines that are a label, an amount, a
  date or a bare number — and a message somebody wrote is mostly sentences.
  In a document the question is not which cell to take but whether to take
  one at all, and the answer is **only a name the sender's own address
  corroborates**. `felicia@lotussettlements.com.au` signs a settlement
  statement "Felicia Singkang" and the local part agrees, so that is a
  person; no cell in any of these statements looks like `emaildelivery`.

  A local part that merely repeats its own domain vouches for nobody —
  `nab@updates.nab.com.au` is a departmental address, and on the first
  attempt at this rule its three letters corroborated "NAB Private Wealth"
  into the person column.

- **An organisation is not a person.** Thirty of the first 321 derived names
  were organisations: "Macquarie Bank", "Brisbane City Council", "Alinta
  Energy", "Varsity College", "Centre Of Movement", "Cancer Council", "South
  East Water". Each arrived through the **From display name**, which
  `_ROLE_ACCOUNT` was already guarding against for "Accounts Department" and
  "no-reply" — the same objection, through a different door. Every one would
  have become a person who does not exist with a provider's mail attributed
  to them. `_NOT_A_PERSON` refuses them and `_display_organisation` files
  them where they belong, which beats squeezing the domain into
  "Centreofmovement".

  Street types are deliberately absent from that list though `_PLACE_WORDS`
  has them: "dr" is a street and a doctor, and the rule that decides who a
  provider is must not be one that cannot tell "Smith Drive" from "Dr Smith".

- **The household's own entity is not the sender's organisation.** An agent's
  statement about the family's own rental names the family's own trust —
  "West Investment Property SMSF Pty Ltd as trustee for West Investment
  Property SMSF Trust" — and recorded against the agent's address that is the
  "Dear Miss Olivia West" fault exactly, one column over. `_organisation`
  takes `exclude_names` for the same reason the person column does.

  Those names are matched **as words** now. "West" is the family's surname
  and a substring of "Westpac Banking Corp", so the plain `in` test threw the
  bank out along with the trust. Word boundaries are the first thing
  *20-traps* asks for and this was the third call site to want them.

- **A platform is not an organisation.** `samthemerchant@gmail.com` — Glenn's
  own address — produced the organisation "Gmail", and a Google Calendar
  invitation in Shannon's mail produced "Calendar", because the only URL in
  the body was the RSVP link. This is the free-mail fault in the organisation
  column; `_is_platform_host` reads `FREE_MAIL_DOMAINS` and `_HOST_PLATFORM`,
  which sit next to each other so that a domain added to one gets considered
  for the other.

**2. Resolve** — against `personal.person`, by the two-tier rule already in
`ingestor/src/practitioner_matcher.py`: exact match, then `pg_trgm`
similarity, then `personal.practitioner_review_queue` when it is ambiguous.
Never silently fork a near-duplicate, never silently merge two people. Reuse
that function rather than writing a second resolver — two resolvers
disagreeing about whether "S. Chen" is Simone Chen is a fault nothing
reports.

Match on the **email address** first where there is one. It is the only field
in a signature that is unique and does not change spelling.

**3. Merge**, field by field, in this precedence:

1. `manual_overrides` wins, always. That contract exists so a human
   correction survives the next automatic pass.
2. A field whose `contact_source` is `manual` is not overwritten by a derived
   one.
3. Between two derived values, the later **`received_at`** wins — never
   `updated_at`, which moves whenever anything internal touches a row.
4. A value is never replaced by an empty one. A provider who omitted their
   mobile this week has not lost it.
5. Write only on `IS DISTINCT FROM`. An `ON CONFLICT DO UPDATE` with no
   change test fires on every pass, and this is the fault that told the
   calendar writer 350 events had changed twelve times an hour.

**4. Publish, only on agreement.** See below.

## Writing outward needs agreement, every time

Calendars, Google Tasks, email and address books reach other people and are
awkward to undo. The expensive mistakes here were all of this kind: 291
duplicate calendar entries that then rang 291 times, 2,571 orphaned tasks,
97 duplicates on the shared family calendar.

**Do not write contacts to Outlook, Google or any account without Glenn's
explicit agreement, and say how many rows first.** Reads need no permission;
go and look. Writes do, and an approval for one batch is not an approval for
the next.

## The columns

`personal.person` was extended rather than joined to a new table, because a
provider, a contact and a family member differ by `groups` and nothing else.

- `groups` (text[]) decides which register someone appears on: `family`,
  `provider`, `contact`, plus the family's own words. **This is the field
  that matters** — `relationship` only says which list they are on.
- `speciality` says what a provider is *for*.
- `mobile` is separate from `phone`, because a signature usually carries both
  and the difference matters to whoever is deciding whether to ring now.
- `last_contact_at` is when we last actually heard from them, fed from the
  source email's `received_at`.
- `contact_source` is the table above, constrained to those four values.
- `source_email_id` points at the message that said so, the way
  `personal.note` and `personal.asset` already do. A derived field nobody can
  trace is a field nobody can argue with.
- `owner_person_id` is the family member whose contact this is, derived from
  which household mailbox corresponds with them. **Null means more than one of
  them deals with this contact** — see below.
- `x_handle` holds the handle without the `@`; `linkedin_url` holds a URL. The
  two differ on purpose: on X the handle is the identifier and the URL falls
  out of it, while on LinkedIn the slug is a changeable vanity string and the
  URL is what anybody actually has to hand.
- `lower(email)` is UNIQUE now, partial on `email IS NOT NULL`. One row per
  address, so an upsert over hundreds of senders cannot fork the register.
  Rows with no email are unaffected.

## One person, and a different name in every phone

Glenn: *"i notice that for my dad it's dad, for shannon it's glenns dad and
for kids it's poppy.. same person synced differently across family members..
so maybe each contact needs a family member handle.. auto populated to be the
same.. but i don't need most of shannons contacts and she doesn't need most of
mine.. so need a owner and syncer type arrangement"*

Two requirements, and the second is the load-bearing one.

**`relationship` could not answer either, and that is the fault.** It is one
text column on the person, so it holds one viewpoint — and it was already
holding the wrong one. Ray West carried `grandfather` and Meg West
`grandmother`: the children's words, not Glenn's. Nobody wrote a wrong value;
the column has no room for the question *whose relationship?*, so whoever
wrote it first decided for everyone.

`personal.person_view` is one row per (contact, family member who sees them).
`personal.person_as_seen` is the view to read — it coalesces `display_name`
and `relationship` down to the canonical person so no consumer has to
remember it. The full column list is in *01-data-model*. The three decisions
worth knowing here:

- **`display_name` null means "same as everybody else".** That is Glenn's
  "auto populated to be the same", expressed as a blank rather than hundreds
  of copies of `person.name`. A copied default goes stale the moment the
  canonical name is corrected, and cannot be told apart from a name somebody
  chose. Dad / Glenn's Dad / Poppy are three overrides over one *Ray West*.
- **A view row is not a shared contact.** A pair exists because that member's
  own mailbox already has the sender's mail — nothing shares a contact across
  the household. Shannon's 70 senders get a Shannon row and no Glenn row,
  which is the whole of what Glenn asked for.
- **The owner is the correspondent, not the subject.** Caity Spence and
  Centre of Movement OT are Olivia's physio and OT, and both derive an owner
  of **Shannon** — because Shannon's mailbox is the one their mail arrives in.
  That is correct and it is not a contradiction: `owner_person_id` answers
  *whose dealing is this*, and the care tag answers *whose team is this*. They
  are different questions about the same row, and a single column trying to
  answer both is the mistake `relationship` already made. Simone Seeney, the
  speech therapist, corresponds with both of them and so has no owner at all
  while still carrying `olivia team`.
- **An owner is derived or left null, never defaulted.** Of 453 senders
  written, 254 are Glenn's, 70 are Shannon's, and **129 are shared** — the
  electricity retailer, the school, the property manager. Writing "Glenn"
  into those 129 because he is the obvious default would be 129 rows that look
  derived and read as deliberate. *20-traps*: a placeholder is worse than a
  blank, and a value that looks calculated does not get re-checked.

`sync_enabled` goes on the owner's own pair and nowhere else — 324 of 621
pairs. For a shared sender it is false on every pair, because "both of them
deal with this" is not an instruction about whose phone it belongs in.
**Nothing reads the column yet.** It records an intention; the code that would
act on one does not exist, and building it is a separate decision with a row
count attached.

## Whose team is this provider on

Glenn: *"also i care about olivias medical team.. so that is another
customised grouping"*.

**No column for this, and no schema change.** `person.groups` is already
`text[]`, and `FRM_FACETS` in `dashboard/src/lib/frm.ts` already makes
`groups` a filter chip on every register with the values read off the rows —
so a grouping appears in the UI the moment a row carries the tag. What was
missing is that the tag was on nobody. All four provider rows carried
`{provider}` and nothing else, which is why the Providers register filed
Olivia's three clinicians next to a property mentor.

**One tag per family member, named from their own first name**, not a special
case for Olivia: she is the NDIS participant and Elliana's people are choir,
cello and dancing, so there is more than one such team and there will be
more. The word is `team` and not `care`, because the same derivation puts a
property mentor on Glenn's and calling that care would be wrong.

The evidence is an **active asset belonging to that family member** that names
a provider, either as `provider_person_id` or by address under one of the
`provider_email` / `contact_email` / `sender_address` / `billing_email` keys
— the same keys `audience._provider_audience` reads, so the care tag and the
attribution can never disagree about what a provider email is. `status =
'active'` only: a clinician on a closed asset is an ex-clinician.

### The event path was measured and rejected

The tempting wider rule is *an event whose `person_id` is this child, through
its asset, to that asset's provider*. **It finds 0 providers the asset rule
misses** — every event belonging to a family member sits on an asset belonging
to the same one — so it buys nothing, and it is exactly the shape of the fault
migration 79 was written for. The household electricity bill was filed as a
child's item because her name was in the body; the first household asset to
acquire a child's event would put the electricity retailer on her medical
team. Not untried: measured at zero and left out.

There is **no vocabulary list of specialities** driving any of this, and there
must not be. *20-traps*: a list that has to grow once per instance is a test
at the wrong altitude.

### A provider the asset names is a provider

`provider` is added alongside the team tag, from the same evidence. An asset
naming somebody as its provider is the register's own statement that they are
one, so it is not a guess — and without it Elliana's cello teacher arrives as
a `contact`, is absent from the Providers register entirely, and the new chip
does not help on the register Glenn was complaining about. It takes `provider`
from 4 rows to 9.

`sender_address` evidence is excluded from that promotion. It means "this
address sends the mail about this asset", which is the shape of a mailing
platform rather than a practitioner — it is how `no-reply@app.classmanager.com`
arrives on Elliana's dancing. That address really is her dancing
correspondent, so the team tag is right; calling ClassManager a provider is
the mistake this document already names. It is the one row of the nine that
stays `{contact, 'elliana team'}`.

### What it leaves undone, on purpose

Three of Olivia's assets name a real part of her team and no provider at all —
**Neurology**, **Ophthalmology - Terrace Eye Centre** and **CHQ Disability
Rehab**, each with no `provider_person_id` and no address in `facts`. They
cannot be tagged, because there is nothing to tag. That is the right failure:
an unrouted provider is easy to spot on the register and fix, a wrongly
assigned clinician is not.

Before any of this could be derived, `personal.email_account.owner_person_id`
had to say whose each mailbox is. It named Shannon's and nobody else's;
accounts 1 and 3 (`glenn_w_west@hotmail.com`, `samthemerchant@gmail.com`) are
both Glenn's and now say so. `populate_contacts.py` refuses to run while any
mailbox names no owner, rather than silently dropping that mailbox's senders.

### A provider the register did not call a provider

`practitioner_matcher` created every practitioner with `relationship =
'provider'` and `groups = '{}'`, so none of them was a provider by the field
that decides. Two rows arrived that way. The ingestor now writes both, the
fuzzy match looks at both, and
`postgres/init/79_a_provider_the_register_calls_one.sql` copies the register
name already in `relationship` across to `groups` — inventing nothing, so a
row whose `relationship` names no register is left alone rather than guessed
at.

### One provider on gmail is not every gmail sender

`_provider_audience` matched a sender's **domain** against a provider
address, with no free-mail guard — which triage and the decomposer both have.
Latent while no asset recorded a free-mail provider, and live the moment the
register was filled out from senders: a sole-trader tutor on gmail would have
attributed all 1,655 ingested gmail messages, Shannon's own among them, to
whichever child held that asset. The exact address always matches; the domain
only matches when it identifies an organisation.
`contact_extract.FREE_MAIL_DOMAINS` is the list, and `triage.py` keeps its
own copy because it is built into a different image — if you add a domain,
add it in both.

### A mailing platform is not a provider

`propertytree@propertytree.com` and `emaildelivery@console.com.au` are
real-estate software. They send every agency's statements from the one
address and put the agency in the display name, so the sender arrives as
"Moneybags Property" one month and another agency the next. Glenn's address
book had recorded one of them as the platform ("PropertyTree") and the other
as a single agency ("AH Realty Australia"); the extraction had whichever
agency the most recent statement was about.

Neither side is wrong about its own message. **The extraction's job is to say
what this message said; noticing that one address keeps naming different
organisations is the merge stage's.** A sender whose organisation changes
between messages has no organisation, and recording one would churn the
register every statement — which is the "no-op upsert that is not a no-op"
with a different cause. Until the merge stage exists, these two addresses are
why there is no organisation worth writing for them.

## What the comparison with Outlook found

Thirty-four contacts in `glenn_w_west@hotmail.com` against 478 senders the
brain derives. Three matched on an email address, 31 were Outlook's alone,
and 30 of those 31 have an address the brain has never derived — the cait,
atcgc and bigpond addresses of people the household knows and does not email.
That is the address book doing what it is good at, and the argument for
reading it rather than believing it.

The useful part was the small part. Two disagreements and five
fields-FamilyBrain-had, across three senders, and every one of them pointed
at the extraction rather than at a row:

| Sender | Outlook said | The brain said | What it really was |
|---|---|---|---|
| `emaildelivery@console.com.au` | AH Realty Australia | "Current Tenancy", org "West Investment Property SMSF Pty" | a table cell, and the household's own trust |
| `propertytree@propertytree.com` | PropertyTree | "Moneybags Property" | an organisation in the person column |
| `shannon.garner@gmail.com` | Shannon Garner | org "Calendar" | a Google Calendar RSVP link read as a website |

Three senders, four separate faults, none of them fixable in a row. That is
the comparison earning its keep: the counts said "2 disagreements" and the
disagreements said what was wrong with the pipeline.

## The commands

Derive the candidates from mail FamilyBrain has already read:

```bash
python scripts/derive_contacts.py                       # the report
python scripts/derive_contacts.py --json candidates.json
python scripts/derive_contacts.py --sender caity@centreofmovement.com.au
```

A candidate is a sender the brain **routinely** ingests — two or more
ingested and a majority of their mail ingested — plus every address on
`personal.email_filter` (`sender_allow`, `sender_tentative`), every address
named as a provider on an asset, and every address already on a person row.
Having ingested one message from somebody is not the test; most of those are
newsletters that carried a date once.

Reconcile against Glenn's Outlook address book:

```bash
python scripts/compare_contacts.py --json findings.json
```

Both read only. Neither writes to the database, and neither writes to an
address book.

Write the candidates into the register, owned:

```bash
python scripts/populate_contacts.py                     # what it would do
python scripts/populate_contacts.py --sql out.sql       # the statements, unrun
python scripts/populate_contacts.py --apply             # do it
```

**Dry run by default**, and `--apply` is one transaction — either the whole
register moves or none of it does. It writes `personal.person` and
`personal.person_view` and **nothing else**; there is no flag in it that would
reach an address book.

Two things it will not do. It skips a sender whose mail names nobody rather
than inventing a label — 28 of 481, and `78_a_placeholder_is_not_a_name` went
in because the generator had been writing "Untitled". And it skips a row whose
`contact_source` is `manual`, because a derived pass must never overwrite what
a person typed. Everywhere else it `COALESCE`s the existing value first, so a
field the register already knows survives a sender who says less about
themselves than the register does. `last_contact_at` is the one exception, and
takes the `GREATEST` — the newer answer is the right one there.

The dry run and the apply are built from the same plan rather than the report
being assembled separately from the thing it describes. *20-traps*: check that
a stage ran before asking why its answer is wrong.

### If the address book cannot be read

`Contacts.Read` is consented separately from mail and the calendar, and was
not granted for years — MSAL refuses the scope with `AADSTS70000` and Graph
answers `403 ErrorAccessDenied` on a mail token. Account 1 has since signed
in again and grants `Mail.Read`, `Mail.ReadWrite`, `Calendars.ReadWrite` and
`Contacts.Read`. For an account that has not, or whose consent is withdrawn:

```bash
docker exec -it familybrain-email-sync python -m src.auth_helper --outlook --save-account 1
```

That prints a code for `microsoft.com/link`; the person signs in themselves
and the refresh token is written straight to `personal.email_account`, never
printed.

**Do not add `Contacts.Read` to `OUTLOOK_SCOPES` in
`email-sync/src/outlook.py`.** That list is what `_token()` passes on every
refresh, and a refresh token is only valid for the scopes it was consented
for — asking for one it lacks does not downgrade, it fails the whole request
with `invalid_grant`. It would stop all Outlook mail and calendar sync for
any account that had not signed in again. `CONTACT_SCOPES` is separate so the
contacts reader is the only thing that breaks, and `read_contacts` turns that
break into a logged skip naming the scope and the command.

`read_contacts` returns `None` when the account is unreadable and `[]` when
the address book is empty. Those are different answers, and collapsing them
would make a missing permission look like a household that knows nobody.

## What is not done

- **The register is populated.** `populate_contacts.py --apply` was run on
  17 December 2026, with the counts agreed in front of it: **455 people
  created, 5 updated, 629 view rows, 26 senders skipped**. The register now
  holds **474 people and 633 view rows, 329 of them syncing** — 257 Glenn's,
  72 Shannon's, and 131 senders left shared with no owner because "both of
  them deal with this" is not an instruction about whose phone it belongs in.
  The FRM reads 4 on Family contacts, 9 on Providers and 461 on Contacts. The
  care tagging in the same transaction reported `UPDATE 9` — 3 `olivia team`,
  5 `elliana team`, 1 `glenn team` — and took the `provider` group from 4 rows
  to 9. **Run again it reports 0 to create and 0 to update, and touches
  nothing**: `max(updated_at)` does not move, which is the check that matters,
  because an existing row with nothing to fill is now left alone rather than
  upserted into the values it already holds.
- **Nothing reads `person_view.sync_enabled`.** The column records which
  contacts are meant to reach whose phone. No code acts on it, so no address
  book can change because of it. Writing that code is a separate change and a
  separate agreement.
- **The 26 skipped senders have no name in their mail at all.** Not a bug to
  fix by lowering the bar — a row nobody can read is worse than a sender the
  register has not heard of.
- **The canonical `relationship` still carries the children's word.** Ray
  West is `grandfather` and Meg West is `grandmother`, which is how the
  original four `person_view` rows read them — against Olivia and Elliana,
  moved out of
  `person.relationship` where they had been standing in for everybody's
  viewpoint. The canonical `relationship` was left as it was rather than
  rewritten to Glenn's word, because nothing in the register knows whether Ray
  is Glenn's father or Shannon's. That is a fact to be told, not derived.
- **Nine of 266 derived names are still not people.** Four are organisations
  ("ME Accountants", "Y Queensland", "Luxury Escapes", "TPG Internet") and
  three are labels ("Investor Target Return", "General Advice",
  "Participating Restaurants+"); the remaining two are "Kiki Offer" and
  "Kirstyn Offer", where Offer is probably a surname and the vocabulary
  cannot tell. All nine come through a **From display name**, which no
  structural test reaches — the body tests cannot help, because the display
  name is not in the body. Left visible rather than hidden.

  For reference, that column held 321 names before this pass and 30 of them
  were organisations. The extraction fixes took it to 266 names: 63 dropped,
  8 found that the junk had been hiding, 17 replaced. Every other column was
  unchanged except organisation, which lost 20 platform names ("Gmail",
  "Xero", "Stripe", "Calendar") and improved 36 from a domain squeeze to a
  real name — "Brisbane" to "Brisbane City Council", "Littlegrooversdanceco"
  to "Little Groovers Dance Co", "Ndis" to "National Disability Insurance
  Agency".
- **Shannon's and the other accounts' address books are not read.** The
  reader takes an account id and nothing is Outlook-specific about the
  comparison, but only account 1 has been consented.
