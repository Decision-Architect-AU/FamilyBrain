# Traps

Every one of these has cost real time here, and most have recurred. They are
listed because recognising them is faster than rediscovering them.

## Substring matching

Four separate bugs, one cause:

| Pattern | Matched | Result |
|---|---|---|
| `car` | **car**e | every care arrangement filed as a vehicle |
| `pro` | ap**pro**ved | a LinkedIn plan matched to the word "approved" |
| `rent` | cur**rent** | "a current Blue Card" treated as money owed |
| `camp` | **camp**us | a school campus read as a school camp |

Use word boundaries. In Python, `re.search(r"(?<!\w)" + re.escape(w) + r"(?!\w)", text)`.
In Postgres, `\y` — **not** `\b`, which Postgres reads as backspace.

A fifth, found later and worth its own line because it reads as the opposite
kind of bug: the household's surname is **West**, and the test that keeps the
family's own names out of an extracted contact used a plain `in`. So
"Westpac Banking Corp" was excluded as though it were the family — a true
rule, applied to the wrong span. See `contact_extract._names_the_household`.

## A vocabulary list that does not converge

A statement arrives as an HTML table, html2text gives every cell its own
short line, and two capitalised words alone on a line cannot be told from a
person's name by shape. So a list of label words was written to tell them
apart, and it worked, one case at a time:

| Refused | Promoted into its place |
|---|---|
| "Current Tenancy", "Shared Account" | "PDF Reader", "Job Address" |
| "Account Type", "Key Details" | "Time Zone", "Investor Target Return" |
| "Folio Summary", "Invoice Total AUD" | "General Advice", "Thirty-One Thousand Dollars" |

Every entry bought exactly one case, because the supply of two-capitalised-word
table cells is unbounded. **When a list has to grow once per instance, the
test is at the wrong altitude.** `contact_extract.looks_like_document` asks
instead whether the text as a whole is a document — mostly cells — and if it
is, takes no name out of it at all unless the sender's own address
corroborates one. One test, and the list stopped growing.

The same shape is worth watching for anywhere a guard list is kept: ask
whether the next ten cases are enumerable or endless.

## Backslashes through a shell heredoc

Writing `\\b` inside a non-raw Python string in a `<<'PY'` heredoc produces
`\b` — which in a regular string is **chr(8), a backspace**, not a word
boundary. The pattern compiles cleanly and matches nothing at all.

Write patch scripts to a file and run the file. If you must use a heredoc,
check the result with `grep -c $'\x08' <file>`.

## `updated_at` is not "when were we last told"

It moves whenever anything internal touches a row — a sync, a repair, a
backfill. Measured by `updated_at`, 76 of 78 stale jobs looked freshly active
because somebody had been working on the pipeline that day. For "when did we
last hear about this", join to the source email's `received_at`.

## Counters that count attempts

`generate_events` reported `events_created: 350` every five minutes for hours
while creating nothing, because the counter incremented per attempt rather
than per row written. A log line that reads the same number forever is a log
line nobody can read. Count `cur.rowcount`.

## No-op upserts that are not no-ops

An `ON CONFLICT DO UPDATE` with no change test fires on every pass. Harmless
until you see what it sets: `updated_at = now()` and `gcal_event_id = NULL`
told the calendar writer that 350 events had changed and had never been
written, twelve times an hour. Add an `IS DISTINCT FROM` test over the
columns that matter — and leave `updated_at` and the calendar pointer *out*
of that test, since they are consequences of a change, not evidence of one.

## Two systems both doing their job

The generator asserts the rule's label; enrichment improves it and spreads
the better version across the series. Each is right, and together they
rewrote 220 events at each other indefinitely. When two writers share a
column, record which of them last had a claim on it — that is what
`generated_title` is for.

## A "does this already exist" check that only looks at open rows

`task_track_insurance_policies` raises a job to pay a premium.
`task_settle_paid_policies` ticks one off when a payment confirmation
arrives. The first asked "is there already an **open** job for this?", and
the second had marked the new one `done` within half a second — so the
answer was always no. **4,040 copies** of one Terri Scheer premium, one
every five minutes from 9 to 26 November 2026, every one of them `done` and
therefore invisible on the to-do list the whole time it grew.

Two faults, and both matter:

- **Existence is not openness.** A settled row is still a row. If something
  asks whether it has already done a thing, the answer must not depend on
  what happened to the result afterwards. Key the check on identity — here
  the title *and* the due date, so next year's premium is still a new job —
  and let it see every state.
- **A document settles only the debt it names.** The confirmation was real:
  the premium due 28/12/2025 had been paid. It closed the job for the
  renewal due 28/12/2026, because the match was on the policy number alone
  and that number appears on both letters. The asset said `status:
  outstanding`, `amount_due: 1610.11` and `paid: yes` at the same time and
  nobody noticed, because nothing reads a contradiction.
- **A fact written from a document inherits that document's period, and
  nothing stores it.** `paid: yes` means "paid for the cover this
  confirmation bought", but the word carries no expiry, so it goes on
  answering for premiums it was never about. The tracker now drops `paid`,
  `paid_evidence` and `paid_confirmed_on` when a letter names a premium
  falling due at or after `covered_to`, rather than writing `outstanding`
  beside them. **If a fact is only true of a period, either store the period
  with it or remove the fact when the period lapses — never leave a record
  holding two answers, because the reader cannot tell which is current.**
- **Two fixes can cancel each other out.** What had stopped the settle task
  re-writing `paid: yes` was a guard comparing `paid_evidence` against the
  text it was about to write. Clearing a stale `paid` necessarily clears the
  evidence with it, so the guard passed again, and the two tasks flipped the
  flag back and forth on every cycle — the register's answer depending on
  which had run most recently. Both now ask the same question, *what is the
  last due date this letter can speak for*. **After changing what one task
  writes, run the tasks that read it, alternately, and check the answer
  stops moving.**

The guard already existed for calendar entries a few lines further down —
*"settles the renewal at the start of that period, never the one at the
end"* — and had never been applied to the jobs. **When you write a rule
about which rows a document may touch, check whether the same function
touches other kinds of row and leaves them unguarded.**

A third relative of this is in `task_sync.push_outbound`: deleting a remote
task dropped the mapping, which made the row look never-pushed, which
re-created it. 71 copies of "Attend Year 3 Assembly". The shape recurs — a
cleanup step that erases the evidence the dedupe check depends on.

## A read that leaves a trace on somebody's account

`pull_tasks` called `_ensure_task_list`, which creates the FamilyBrain list
when it cannot find one. So *looking* at an account's tasks made a list on
it. One read of Shannon's account, to find out what had been pushed there,
left an empty FamilyBrain list in her Google Tasks — and she had never been
part of the Google Tasks sync at all.

"Reads need no permission" is only true of reads that read. Before using a
helper in a diagnostic, check what it writes: a find-or-create is a write
wearing a reader's name, and so is anything that touches `last_synced_at`,
a cursor or a cache on the far side. `_ensure_task_list` now takes
`create`, and `pull_tasks` passes `False` and returns `[]` — the honest
answer for an account that has never been pushed to.

## Google throttles a bulk delete part-way through

Clearing 1,420 orphaned completed tasks off the FamilyBrain list, one API
call each as fast as they would go, deleted 1,178 and then returned HTTP
**403** for every one of the remaining 242. A 403 reads like a permission
problem and is not: it is `rateLimitExceeded`, and a single delete
immediately afterwards succeeded. Re-run at about three a second, with
backoff, and all 242 went in one round with no failures.

So for any bulk operation against a Google API: **pace it, back off rather
than give up, re-read the remote list each round instead of working from
the set you fetched at the start, and before concluding a 403 means you
lack access, try exactly one call by hand.** And write the backup first —
tasks deleted through the API do not go to a trash.

## Building from the main checkout tests the main checkout

`docker compose` must be run from `C:\Users\Glenn\ClaudeCode\openclaw`,
because the compose project name comes from the directory and a worktree
would start a second stack. But the build then uses **main's** files, not
your branch's. Editing in a worktree, building from the main checkout and
testing gives a pass or a fail for code you did not write.

It is not a subtle failure once you look for it: the fix above was tested
this way and the thing it was meant to prevent happened anyway, which is
the good case. **Merge to main before building, and confirm the change is
in the container** — `docker exec <container> grep -c '<new line>'
/app/src/<file>.py` — before believing any test of it.

## A container keeps the config it was created with

`docker compose up -d <svc>` recreates a container from the compose file.
`docker restart`, and a reboot of the Windows host, do not: they start the
same container again with the environment and `/etc/hosts` it was built with,
however old that is and however much the compose file has moved on.

Fixing the hardcoded WSL2 bridge IP changed nine services in
`docker-compose.yml`. Eight were recreated; `familybrain-wa-agent` was not,
and it had been created on 28 November, a fortnight before the fix. It
survived the restart still holding `OLLAMA_URL=http://172.23.96.1:11434` — a
bridge address that no longer exists — and with no `host.docker.internal`
line in `/etc/hosts` at all, so both halves of that fix were missing from
exactly one container. Every model call it made timed out. The image was
current and `md5sum` of its source matched the checkout, which is what makes
this hard to see: nothing is stale except the environment.

**After changing the compose file, ask every container what it holds, not
the one you were thinking about**, and remember that the answer can be
correct everywhere except the service nobody touched since:

```bash
for c in $(docker ps --format '{{.Names}}'); do
  printf "%-28s %s\n" "$c" "$(docker exec $c sh -c 'echo $OLLAMA_URL' 2>/dev/null)"
done
```

## Timezones

Everything is stored UTC; the household is Brisbane (UTC+10, no DST). A 9am
school day is `23:00` the *previous* day in UTC. Grouping by `starts_at::date`
silently shifts every morning event back a day and makes Monday look like
Sunday. Always `AT TIME ZONE 'Australia/Brisbane'`.

## An absence is not an error message

The appointment updater selected nothing for two days because of an
unaliased column. `main.py` caught the exception and printed it; nothing
said "failing", and the only symptom was that appointments stopped. When
something is missing, confirm each stage *ran* before asking why its answer
was wrong.

## A success message is not a success

`/ingest/text` reported "⚠️ Could not save — ingestor unavailable" for every
post, for the life of the system, while the ingestor was up and answering.
The caller sent `body`; `/ingest/message` requires `body_text`. One wrong
field name, and because the only two ways to notice were a message naming
the wrong cause and a `raise_for_status()` that cannot see `{"ok": false}`
inside a `200`, nothing was ever ingested through the family's own
conversational channel and nobody knew.

Two habits come out of it. **An error message must name the failure it
actually had** — "unavailable" for a 400 sent everyone looking at the wrong
service. And **a 200 is not a yes**: this ingestor returns `{"ok": false,
"error": ...}` on a failed write, so check the body, not the status.

## FamilyBrain reading its own homework

The Week Ahead digest is composed here and delivered to a household inbox.
Triage rule 0c — "from one of us, about one of us" — then force-ingested it,
and the decomposer extracted events out of the summary. Eight events were
created from digests before anyone noticed, two of them live on a calendar.

Outgoing mail now carries `X-FamilyBrain-Generated: 1` and triage refuses it
ahead of every other rule. **Anything new that writes outward has to carry
that header too**, or the loop reopens. A header was chosen over a subject
match or a sent-message id because it reaches every recipient and every
mailbox; the subject fallback is only for copies sent before the header
existed, and for Outlook, whose Graph payload drops custom headers.

## "Grade" is not "Year"

The school writes "Year 3". The dance school writes "Grade 3/4", "Grade 2",
"Grade 1", "Prep". The class pattern matched only `year|yr`, so none of the
dance school's notices resolved to a child and every one of them fell
through to the whole-school rule — which attributes a notice to *every*
enrolled child. A Grade 3/4 dance assembly became "Olivia & Elliana" when
only Elliana dances.

And a grade reference says who the notice was *addressed* to, not who in
this house attends. The end-of-year email covers Prep, Grade 1, Grade 2 and
Grade 3/4, which between them cover both children. So `resolve_audience`
now checks the sender first: **a provider's mail concerns the people who
have an active asset with that provider.** One routine, provider Little
Groovers, person Elliana — so Elliana, whatever grades the email lists.

## Senders whose subjects carry no keyword

Little Groovers Dance Co sends "Concert Tomorrow Grade 1 Varsity !!", "Class
Postponed Today", "Grade 1 Performance Tomorrow" — date-critical, with not
one transactional word in the subject. 11 of their 13 emails fell through to
the LLM and were skipped, so a dance concert came and went with nothing on
the calendar. Compass was the same case and was fixed the same way. **A
provider the children actually attend belongs in
`_ALWAYS_INGEST_DOMAINS`**, not left to a judgement call per email — and
because a skip keeps no body, the misjudgement is unrecoverable.

## An entry nobody can delete is an entry that keeps its reminders

291 copies of "Olivia's birthday" sat on the shared family calendar from June
2026 until the day arrived, and then the phone rang 291 times. The same
incident left 291 "Ellies birthday", 1,006 "Speech therapy" and 349 "Physio".
Two faults compounded:

- The entries were written before `_stable_gcal_id` existed, so each got a
  random Google id, and before `REMINDERS_OFF_GCAL` existed, so each kept
  `useDefault: true` — the calendar's own notification settings.
- `purge_orphan_gcal.py` cannot touch them. It only deletes an untracked
  entry carrying an `fb_id` extended property or `#familybrain` in the
  description, and these have neither. That caution is right — "never touch
  events the user created manually, even if we're the creator" — but it means
  a flood written before the tagging existed is permanent until somebody
  identifies it another way.

The other way is the shape: 291 entries with the same title, the same start
and the same end, created inside one six-day window. Nobody hand-creates
that. **Anything that writes to a calendar must be identifiable afterwards**
— the fb tag is not decoration, it is the only handle a cleanup has.

## An event with no name

An appointment turned up with a blank title. Blank is worse than wrong: a
wrong title can be corrected because you can read it, while an entry saying
"(No title)" at 2pm tells the family there is something on and nothing about
it, so the only way to find out is to go hunting through email for whatever
produced it.

`personal.event` now has `event_title_is_a_name`, a CHECK requiring at least
one letter — `''`, `'   '`, `'-'`, `'...'` and `'???'` are all refused, and
no length rule, because "MRI" is a perfectly good title. The constraint is on
the table rather than in each writer because five paths insert events (the
rules generator, the decomposer, the appointment updater, the task sync, and
hand-written SQL) and a guard in four of them is not a guard.

## A placeholder is not a name

`event_title_is_a_name` requires a letter, so it refuses `''`, `'-'` and
`'...'`. It does not refuse `(no title)` — and that is the one the family
actually had: a fortnightly Monday 3pm series running to March 2027, twelve
rows, ten of them on a calendar, all called "(no title)".

Both calendar importers read the entry's name with a default standing in for
it — `ev.get("subject", "(no title)")` on Outlook,
`ev.get("summary", "(no title)")` on Google — and wrote the result through to
`personal.event` and back onto the routed calendar. The same meeting had been
read from the other parent's Gmail as "Glenn & Shannon Property Check-In",
and *that* copy never reached a calendar. The named one is the one nobody
got.

**A placeholder is worse than a blank.** A blank fails a NOT NULL and gets
noticed. A placeholder satisfies every check, looks like data to the
generator, the digest and the calendar writer, and the only way to learn what
the entry is is to hunt through two mailboxes for whatever produced it.

The fix is in both places, because five paths insert events:
`calendar_router.usable_calendar_title()` recovers a name from the body — an
Outlook user who leaves the subject blank has usually typed the detail there
— and skips the entry with a log line when there is nothing, rather than
inventing a name. `personal.title_is_a_placeholder()` is the same rule on the
table.

Two things to know about that constraint. It is **NOT VALID**, because
validating it would have meant failing until somebody deleted ten entries off
a shared calendar, and the importers would have gone on writing new ones for
however long that took. And NOT VALID does not mean the old rows are exempt:
it skips them at validation time, not at write time, so they will accept no
update except one that gives them a real name. An attempt to annotate their
notes from inside the same migration failed on the constraint it had just
added.

## "$0" is not "we don't know"

The week-ahead digest was asked for an expected spend per child. Of 22
routines, none carried an amount and the routines register had no field to
put one in — so the honest output was not a number. Printing "Expected
spend: $0" under each child would have been read as a quiet week rather than
an empty column, and nobody re-checks a figure that looks calculated.

So the spend line is **absent** when there is nothing to total, and one note
at the foot of the email says how many of the children's items are linked to
something with no price on it, and names the first few. It returns nothing
the moment any figure exists, so it removes itself as the register fills up
— a prompt that cannot be turned off is one people learn to look past.

The same reasoning put `paid_by` on the asset in the first place. The
dangerous number here was never a missing one.

## Verbs are not jobs

"Extract what this email asks the reader to do" gave the model a verb
detector, and a letter is full of verbs. The job list filled with "Read
attached document", "Understand when payment will be received", "Notify if
have questions", "Visit AGL website for details" — 113 of them, 8 on the
family's phones. The prompt already said passive reminders are not tasks; a
model following an instruction most of the time is not a filter. See
*11-skill-todo-triage* for the four kinds and the two guards that stop the
filter eating real work.

## A decoration something else was quietly matching on

The `[URGENT] ` prefix on task titles was decoration — nothing rendered it
specially, and the weekly digest decides urgency from words like *due* and
*expires*, not from the prefix. So removing it looked free.

It was not. `_ACTION_TITLE` in `email-sync/src/email_decomposer.py` decides
whether a title is a job *arising from* an event or the event itself, and
gets it wrong in a way that matters: a job that looks like an event can
supersede the event it is about, leaving the chore on the calendar and
burying the appointment. It matched either a leading `[URGENT]` **or** one
of twenty-two verbs — and "Attend Neurology Review", "Contact Hospital if
Unavailable", "Notify if can't attend" and "Supervise students from 2:40 pm"
were all matching on the prefix, because `attend`, `contact`, `notify` and
`supervise` were never in the verb list. Dropping the prefix would have
quietly re-armed a bug that already has its own entry here.

**Before deleting a field, grep for every reader of it, and read what each
one does with it.** The dangerous reader is not the one that displays the
value; it is the one that branches on its presence. The verb list has since
been widened to what the live titles actually open with, and both engines
were checked together — Python's `re` decides the incoming title, Postgres
decides which rows it is compared against, and the patterns differ by
`\b` versus `\y`, so a title can be an action on one side and not the other.

## Your own mailbox is a sender too

Every derivation that reads `personal.email_message.from_address` sees the
household's own addresses, because mail the family sends comes back into the
mailboxes it was sent from — self-copies, sent-items sync, a thread everybody
is on. It is not a trickle: 1,237 ingested messages from one of them, 1,152
from another, 442 from the third. A rule about "who we hear from" counts the
family as somebody the family hears from.

The register's populate hit this and **one of the three was stopped by a
guard; the other two were saved by luck**. The one that matched a person row
tried to write that person as a contact seen by herself, and a check
constraint refused the transaction. Of the other two, one was dropped only
because no signature in that mail names anybody, and one sat a hundredth
under an ingest-ratio threshold. Both would otherwise have been created as new
people — a second and third row for someone already in the register.

**A guard that catches one case is not a guard against the class.** When one
instance of a fault is refused loudly, look for its siblings before being
reassured: they are usually in the same query, and they are usually quieter.
Exclude `personal.email_account` where the candidates are chosen rather than
where they are written.

## A trigger nobody clears

`next_update_at` means "revisit this row at this time". `appointment_updater`
recomputes it on every successful write and leaves it NULL when there is
nothing more to do. `task_sync.push_outbound` read the same column as one of
its three eligibility tests and never wrote it back — so a task whose trigger
time had passed stayed eligible for the rest of its life. Eighteen tasks were
being re-pushed to Google Tasks on every cycle, about 1,700 needless writes a
day, against the one API here that answers "Quota Exceeded" and keeps
answering it.

Nothing looked wrong. The count did not grow, the list did not gain
duplicates, no error was logged. The only symptom was `push_outbound=18`
every fifteen minutes forever, which is the same shape as the counter that
read 350 for hours — **a number that never changes is not a healthy number.**

The fix has a trap inside it. `trg_event_updated` sets `updated_at = now()`
on any update to `personal.event`, so clearing `next_update_at` makes the
*other* eligibility clause — `updated_at > last_synced_at` — true, and the
loop returns wearing a different clause. Clear the trigger **before** the
sync-map write, never after: that write sets `last_synced_at = now()`, which
lands later, and closes both. Verified by running the sync twice: 18, then 0.

**If a column makes a row eligible for work, the work has to consume it.**
Two readers of one trigger column, only one of which writes it back, is the
same fault as two writers of one title column (see "Two systems both doing
their job") seen from the other side.

## Rate limits

The Google Tasks API returns 403 "Quota Exceeded" and keeps returning it. A
delete loop with no backoff failed 2,571 times in a row. Worse, that script
removed each sync-map row whether or not the delete had succeeded — which
orphaned 2,571 live tasks and started a re-import flood. **Only record that
something is gone once it is gone.**

## Deterministic ids cut both ways

Google Calendar entries use `fb{event_id:012x}`, so a rewrite updates in
place rather than duplicating — good. But it also means a lost
`gcal_event_id` cannot be recovered by searching, and the old entry becomes
an orphan nothing can find. The id is invertible, though: `int(gid[2:], 16)`
gives the event back, which is how 97 duplicates were identified safely.

## A greedy prefix will eat the answer and leave the suffix

`personal.registrable_domain()` started as one regex:

```
^(?:[a-z0-9-]+\.)*([a-z0-9-]+\.(?:com|net|org|gov|edu|asn|id)\.au|...|[a-z0-9-]+\.[a-z]{2,})$
```

On `centreofmovement.com.au` the greedy `(?:[a-z0-9-]+\.)*` ate
`centreofmovement.` and left `com.au`, which the ordinary two-label
alternative matched happily. **Every .com.au address in the register came back
as the domain `com.au`**, and the contact merge proposed folding 128 unrelated
companies — South East Water, Amazon, two councils, four banks — into one
contact.

It did not read as a bug. It read as a very successful merge, which is what
made it dangerous: the only reason it was caught is that the script prints the
rows it would touch before touching them.

Where a rule is "take the last N labels", count the labels. Taking a string
apart and counting is checkable by eye; one regex with a greedy prefix and an
ordered alternation is not.

## `row_number() OVER ()` has no order to give you

Asking the database to verify a list of candidate names:

```sql
SELECT jsonb_agg(personal.name_is_a_person(n, o) ORDER BY i)
  FROM (SELECT row_number() OVER () i, n, o FROM (VALUES ...) v(n, o)) t;
```

With no `ORDER BY` inside the window, Postgres assigns those numbers in
whatever order it likes, so the verdicts came back **shuffled against the
names they belonged to**. The report then accepted "Invoice Submission" and
rejected "Toni Reid", and it read as a bad regex for some time, because every
answer was plausible on its own and only the pairing was wrong.

Carry the index in the rows themselves — `(0, 'Toni Reid', ...)` — where it
cannot be reassigned.

**An answer that is individually plausible hides a misalignment completely.**

## Swapping a model leaves its callers behind

Commenting one entry out of `inference-server/models.yaml` to free the GPU is
a one-line change with nine consequences. Every caller that named the old
model kept naming it, and the server answered each one:

```
HTTP 404  {"detail":"Model OpenVINO/Qwen3.6-35B-A3B-int4-ov not loaded"}
```

Nothing looked broken from any single vantage point. The server was up,
listening on 0.0.0.0:11434, reachable from inside the containers in 0.01s,
and answered a direct `/api/generate` in 12 seconds. The containers had the
right `OLLAMA_URL`. Mail was syncing, the decomposer was running, maintenance
completed in 10.2s with every counter at zero.

**The number that gave it away was `total` in `/api/metrics`: 1 request in
3.1 hours of uptime, and that one was my own test.** A stack with nothing
wrong with it and nothing going through it looks exactly like a quiet night
until you ask what the server has actually been asked to do.

Two things made it worse than a rename should be:

`query_flags_review.py` had `REVIEW_MODEL` as a bare literal with no env
override, so it could not be repointed by configuration at all — it asked for
a name that no longer existed, got a 404 per review, and logged nothing.
**A caller that cannot be redirected by config is a caller that gets left
behind.** It now reads `MODEL_PARSER_DEEP` like the others.

And `.env` overrides the compose defaults, so changing
`${MODEL_PARSER_DEEP:-...}` in five places in `docker-compose.yml` changes
nothing on this machine while line 95 of `.env` still names the old model.

Before swapping a model, `grep -rn` for its name across `.py`, `.tsx`, `.yml`
**and** `.env`, and check `/api/metrics` afterwards: `total` should move.

