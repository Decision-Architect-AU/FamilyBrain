"""
Email decomposer.

Reads each ingested email and extracts ALL distinct items using an LLM:
  - calendar_event  → creates personal.event + Google Calendar entry
  - payment         → creates personal.note (financial_doc) for bill_calendar to schedule
  - observation     → creates personal.note
  - task            → creates personal.note with item_type='task'

Runs after ingest, marks email_decomposed = true when done.
Financial processor still handles structured attachments (PDFs, invoices).
"""
import json
import os
import re
from functools import lru_cache
import traceback
import psycopg2
import psycopg2.extras
import requests as req

from .llm_caller import caller_headers
from .ingest_client import inference_busy
from .audience import resolve_audience
from .filters import is_tentative_sender

from datetime import datetime, timezone, date, timedelta

# Pre-extract meeting links from raw email body before any truncation or stripping.
# These are preserved separately and stored in personal.event.meeting_url.
_MEETING_URL_RE = re.compile(
    r'https?://\S*(?:'
    r'zoom\.us/j/'
    r'|teams\.microsoft\.com/l/meetup-join/'
    r'|meet\.google\.com/[a-z]{3}-[a-z]{4}-[a-z]{3}'
    r'|webex\.com/meet/'
    r'|gotomeeting\.com/join/'
    r'|whereby\.com/'
    r'|bluejeans\.com/'
    r'|around\.co/'
    r')\S*',
    re.I
)

DB_URL      = os.environ["DATABASE_URL"]
OLLAMA_URL  = os.environ.get("OLLAMA_URL", "http://172.23.96.1:11434")
AGENT_MODEL = os.environ.get("MODEL_PARSER_2ND", os.environ.get("AGENT_MODEL", "qwen2.5:14b"))
INGESTOR_URL = os.environ.get("INGESTOR_URL", "")
GRAPH_API_URL = os.environ.get("GRAPH_API_URL", "http://graph-api:4003")

_BATCH = 20   # emails per run


def _spent_gpu(e: Exception) -> bool:
    """Did this failure actually use inference capacity?

    A refusal (HTTP 429 from the server's admission control) and a connection
    error both mean nothing ran, so neither may count against an email's
    attempt budget — otherwise a busy server would exhaust the budget of every
    queued email and we would abandon mail that was never even read.
    """
    if isinstance(e, req.exceptions.ConnectionError):
        return False
    status = getattr(getattr(e, "response", None), "status_code", None)
    return status not in (429, 503)


class DecomposeUnavailable(Exception):
    """The extraction LLM couldn't run — the email must stay queued, not be marked done.

    `spent_capacity` separates the two reasons that look identical from here:
      - False: nothing ran (connection refused, model not loaded). Retrying is
        free, and an outage must never use up an email's attempt budget.
      - True: the model ran and the work was thrown away (read timeout, output
        we couldn't parse). Retrying costs the full timeout of GPU time every
        cycle, so these attempts are counted and eventually abandoned.
    """

    def __init__(self, message: str, spent_capacity: bool = False):
        super().__init__(message)
        self.spent_capacity = spent_capacity


# Failed attempts (where the model actually ran) before an email is abandoned.
DECOMPOSE_MAX_ATTEMPTS = int(os.environ.get("DECOMPOSE_MAX_ATTEMPTS", "3"))

# Cheap first pass. Extraction on the 14B model costs 30-50s; this gate costs a
# fraction of a second on the small model and keeps most of that cost off the
# GPU entirely.
TRIAGE_MODEL = os.environ.get("MODEL_PARSER_1ST", "qwen2.5:3b")

_RELEVANCE_PROMPT = """Does this email contain anything to put in a family calendar or keep as a record?

YES if it contains any of: an appointment, booking, meeting or event with a date;
a bill, invoice, payment or amount owing; a deadline or date to act by; a school
or medical notice about a specific child or person; a tenancy, property or legal
document with dates.

NO if it is: a newsletter or marketing, general advice or an article, a
notification with no date or amount of its own ("your statement is ready", "new
sign-in"), a social or automated message, or anything where there is nothing
specific to diarise or file.

Answer with exactly one word: YES or NO.

From: {from_address}
Subject: {subject}
Body: {body}

Answer:"""


@lru_cache(maxsize=1)
def _household_addresses() -> frozenset[str]:
    """Our own connected inboxes."""
    try:
        with psycopg2.connect(DB_URL, cursor_factory=psycopg2.extras.RealDictCursor) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT lower(email_address) AS a FROM personal.email_account")
                return frozenset(r["a"] for r in cur.fetchall() if r["a"])
    except Exception:
        return frozenset()


# A date, a weekday or a month. Note the explicit suffixes rather than a
# trailing wildcard: "mar[a-z]*" matched "married", so a law firm's newsletter
# about marriage counted as dated and skipped the gate.
_HAS_A_DATE = re.compile(
    r'\b\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?\b'
    r'|\b\d{1,2}(?:st|nd|rd|th)\b'
    r'|\b(?:mon|tue|tues|wed|weds|thu|thur|thurs|fri|sat|sun)(?:day)?\b'
    r'|\b(?:jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)'
    r'(?:uary|ruary|ch|il|e|y|ust|tember|ober|ember)?\b'
    r'|\bmay\b', re.I)

# Words that make a dated email a thing to put in a calendar rather than prose
# that happens to mention a day.
_EVENTISH = re.compile(
    r'\b(disco|excursion|incursion|permission|assembly|carnival|fete|parade|'
    r'graduation|appointment|booking|booked|rehearsal|recital|concert|'
    r'mri|ultrasound|x-ray|scan|surgery|admission|photo day|book week|'
    r'due|deadline|invoice|statement|rent|settlement|vacate)\b', re.I)


def _must_extract(subject: str, body: str, from_address: str) -> str | None:
    """Reasons to extract without asking the gate. Returns the reason, or None."""
    sender = (from_address or "").lower().strip()
    if sender and sender in _household_addresses():
        # We don't email ourselves for fun. A self-sent message is a deliberate
        # act — usually a photographed letter or a note meant for FamilyBrain —
        # so it is never judged on its subject, which is typically three words
        # ("Olivia mri"). This is the case the gate is worst at and the one
        # where being wrong costs the most.
        return "from our own inbox"
    if _HAS_A_DATE.search(subject or ""):
        return "a date in the subject"
    # The date is usually in the body, not the subject: "Primary Campus Spooky
    # Disco" says nothing, while its body says "Thursday 22 October". A date
    # plus a word like "disco" or "appointment" is a calendar entry, and the
    # gate said otherwise for exactly these.
    text = f"{subject or ''}\n{(body or '')[:2000]}"
    if _HAS_A_DATE.search(text) and _EVENTISH.search(text):
        return "a date and an event word"
    return None


def _worth_extracting(subject: str, body: str, from_address: str) -> bool:
    """Cheap gate before the expensive extraction pass.

    Most email that reaches this stage has nothing to diarise — a law firm's
    newsletter was re-extracted every five minutes for weeks, each attempt
    holding the single GPU pipeline for its full 180s timeout, which is what
    made quarter-second triage calls wait minutes. Asking a small model one
    yes/no question first takes that cost off the GPU.

    Some mail skips the question entirely (see _must_extract): the gate is a
    cost optimisation, and it has no business overruling a clear signal. It
    answered "nothing to diarise" for "Save the date Spooky Disco" and for a
    permission slip, which is how a school event stayed off the calendar.

    Raises DecomposeUnavailable if the gate itself can't run, so the email
    stays queued rather than being dropped on an outage.
    """
    bypass = _must_extract(subject, body, from_address)
    if bypass:
        print(f"[decompose] extracting '{subject[:44]}' without the gate — {bypass}")
        return True
    try:
        resp = req.post(
            f"{OLLAMA_URL}/api/generate",
            json={"model": TRIAGE_MODEL,
                  "prompt": _RELEVANCE_PROMPT.format(
                      from_address=from_address or "(unknown)",
                      subject=subject or "(no subject)",
                      body=body[:1500].replace("\n", " ")),
                  "stream": False,
                  "options": {"temperature": 0.0, "num_predict": 4}},
            headers=caller_headers("relevance-gate"),
            timeout=(5, 60),
        )
        resp.raise_for_status()
        word = re.sub(r"[^a-z]", "", resp.json().get("response", "").strip().lower()[:6])
    except Exception as e:
        spent = _spent_gpu(e)
        raise DecomposeUnavailable(f"relevance gate: {e}", spent_capacity=spent) from e
    # Fail toward extracting: an unexpected answer must not silently drop an
    # email that might hold a real appointment.
    return word != "no"


def _extract_meeting_url(body: str) -> str | None:
    """Pull the first meeting join URL from the raw body before any truncation."""
    m = _MEETING_URL_RE.search(body)
    return m.group(0).rstrip(")>\"'.,") if m else None


_FORWARD_MARKER_RE = re.compile(
    r'-{2,}\s*forwarded message\s*-{2,}|'
    r'-{2,}\s*original message\s*-{2,}|'
    r'^begin forwarded message:|'
    r'^on .+ wrote:',
    re.I | re.M,
)
_ANNOTATION_DATE_RE = re.compile(r'\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\b')
_MONTHS = {m: i + 1 for i, m in enumerate(
    ['jan', 'feb', 'mar', 'apr', 'may', 'jun',
     'jul', 'aug', 'sep', 'oct', 'nov', 'dec'])}
# "28 October 2026" / "28th Oct" / "October 28, 2026" — year optional
_ANNOTATION_WORD_DATE_RE = re.compile(
    r'\b(?:(\d{1,2})(?:st|nd|rd|th)?\s+([a-z]{3,9})|([a-z]{3,9})\s+(\d{1,2})(?:st|nd|rd|th)?)'
    r',?\s*(\d{4})?\b', re.I)


def _annotation_with_date(body: str, received_iso: str | None = None) -> tuple[str, str] | None:
    """
    Return (annotation_text, iso_date) if the text above a forwarded/quoted
    marker (or the first ~200 chars, if there's no marker) contains a date —
    DD/MM/YYYY-style or written out ("28 October 2026"). A written date with
    no year resolves to its next occurrence on/after the email's received
    date (so "vacate by 28 October" in a September email means this year).

    Ground-truth safety net: a date in a short human annotation on a forward
    (e.g. "Loganholme to vacate on 28/10/2026") is easy for the LLM to bury
    under a vague dateless summary of the forwarded boilerplate below it.
    """
    m = _FORWARD_MARKER_RE.search(body)
    annotation = body[:m.start()].strip() if m else body[:200].strip()
    if not annotation:
        return None
    dm = _ANNOTATION_DATE_RE.search(annotation)
    if dm:
        day, month, year = dm.groups()
        if len(year) == 2:
            year = f"20{year}"
        try:
            return annotation, date(int(year), int(month), int(day)).isoformat()
        except ValueError:
            return None
    for wm in _ANNOTATION_WORD_DATE_RE.finditer(annotation):
        d1, mon1, mon2, d2, year = wm.groups()
        mon_word, day = (mon1, d1) if mon1 else (mon2, d2)
        month = _MONTHS.get((mon_word or '')[:3].lower())
        if not month:
            continue
        try:
            if year:
                return annotation, date(int(year), month, int(day)).isoformat()
            if received_iso:
                anchor = date.fromisoformat(received_iso[:10])
                cand = date(anchor.year, month, int(day))
                if cand < anchor:
                    cand = date(anchor.year + 1, month, int(day))
                return annotation, cand.isoformat()
        except ValueError:
            continue
    return None


def _ensure_annotation_date_captured(items: list, subject: str, body: str,
                                     received_date: str | None = None) -> list:
    """
    If a forwarded-message annotation has a real date and none of the LLM's
    extracted CALENDAR items already carries that date, append a
    calendar_event for it directly — belt-and-braces against the LLM
    classifying the whole email as a dateless "task" and dropping the actual
    deadline.

    Only calendar_event items count as "captured": tasks/observations become
    notes, not personal.event + Google Calendar rows, so an LLM "task" that
    happens to carry the date would otherwise suppress this net while the
    date still never reaches the calendar (the vacate-notice failure mode).
    """
    found = _annotation_with_date(body, received_date)
    if not found:
        return items
    annotation, iso_date = found
    already_captured = any(
        isinstance(it, dict) and it.get("type") == "calendar_event"
        and it.get("date") == iso_date for it in items
    )
    if already_captured:
        return items
    print(f"[decompose] annotation date safety net: adding calendar_event for {iso_date}")
    items.append({
        "type": "calendar_event",
        "title": subject[:80] or "Dated item from forwarded email",
        "detail": annotation[:500],
        "date": iso_date,
        "time": None,
        "relative_to": None,
        "relative_offset_days": None,
        "relative_anchor": None,
    })
    return items




_ROUTE_PROMPT = """What does this email carry? Reply with the matching words from this list, comma separated.

calendar - something happening at a date or time: an appointment, booking, meeting, event, or a deadline to act by
money - an invoice, bill, statement with an amount, payment request or receipt
task - it explicitly asks the reader to do something specific (sign and return, submit a form, book a time)
record - a fact worth keeping with no date and no amount: a policy change, a confirmation of something already done

Use several words only if the email genuinely carries several (a bill that also
confirms a meeting is "calendar, money"). Use the fewest that fit.

From: {from_address}
Subject: {subject}
Body: {body}

Words:"""

# One focused extractor per route. The single kitchen-sink prompt asked for all
# four item types at once under ~40 lines of rules, so it needed a 2048-token
# answer (4096 on retry) — routinely more than the model could produce inside
# the timeout, which meant the work was done and then thrown away. A prompt
# with one job answers in a few hundred tokens and finishes.
_COMMON_FIELDS = (
    '  "title": short descriptive title (max 80 chars)\n'
    '  "detail": full context — what/who/where/how much/reference numbers\n'
    '  "date": YYYY-MM-DD of the actual event/due date. '
    'Use {anchor} as the anchor for relative expressions ("in 6 weeks", "next Monday") '
    'and calculate the absolute date. Must NOT be the email received date ({anchor}) '
    'unless it genuinely falls that day. Null only if there is no date reference at all.\n'
    '  "time": HH:MM (24h) if a specific time is given, else null\n'
    '  "relative_to": title of the parent event this date hangs off, else null\n'
    '  "relative_offset_days": integer days after the parent event, else null\n'
    '  "relative_anchor": human description of the dependency, else null\n'
)

_GUARDRAILS = (
    "- Copy the day exactly as stated: \"the 21st\" means day 21. Never shift it.\n"
    "- Do NOT invent, infer or guess any value. If it is not in the email, use null.\n"
    "- Ignore marketing copy, unsubscribe footers and auto-replies.\n"
)

# The original all-types prompt, kept for emails the router cannot place.
# Expensive (2048 tokens) but complete, so an unusual email still gets read.
_FALLBACK_PROMPT = (
    "Parse this email and extract ALL distinct actionable or notable items. "
    "An email might have zero items worth capturing, or several — return only real items.\n"
    'Return JSON: {{"items": [...]}}\n'
    "Each item has:\n"
    '  "type": one of "calendar_event" | "payment" | "observation" | "task"\n'
    + _COMMON_FIELDS +
    "  -- extra fields for specific types:\n"
    '  calendar_event: "end_date" (only if it genuinely runs multiple days), "location", "meeting_url"\n'
    '  payment: "amount" exactly as written or null, "biller", "reference" or null\n\n'
    "Type selection rules:\n"
    "- calendar_event: a booked appointment, meeting, deadline, or any document with a\n"
    "  date — one event per distinct date. An offer to meet, a booking link, a time still\n"
    "  being negotiated, or a meeting that already happened are NOT events: use observation.\n"
    "  An email re-confirming or changing an appointment describes the SAME meeting.\n"
    "- payment: an unpaid invoice, bill or explicit payment request with a real amount.\n"
    "  Not booking confirmations or receipts without a 'please pay'.\n"
    "- observation: a fact worth remembering — confirmations, receipts, policy updates.\n"
    "- task: an explicit ask of the reader ('please sign and return'), not general info.\n\n"
    "General rules:\n"
    "- Weigh the first 1-2 lines heavily: a short human note above forwarded content\n"
    "  (\"Loganholme to vacate on 28/10/2026\") is often the most important fact in the\n"
    "  email and must produce a calendar_event with that exact date, whatever the\n"
    "  boilerplate below it looks like. A vacate notice is an event, not 'review notice'.\n"
    "- A payment reminder and a meeting invite in one email are two separate items.\n"
    "- A plan with multiple dated steps is one calendar_event per step.\n"
    + _GUARDRAILS +
    '- If nothing is worth capturing: return {{"items": []}}'
)


_ROUTE_PROMPTS = {
    "calendar": (
        'Extract every dated thing in this email as JSON: {{"items": [...]}}\n'
        'Each item has "type": "calendar_event", plus:\n'
        + _COMMON_FIELDS +
        '  "end_date": YYYY-MM-DD only if it genuinely runs multiple days, else null\n'
        '  "location": string or null\n'
        '  "meeting_url": full video join URL if present, else null\n'
        "\nRules:\n"
        "- One item per distinct date. A document listing four dated steps is four items.\n"
        "- A booking already confirmed, a deadline, or a notice with a date all count.\n"
        "- An offer to meet, a booking link, or a time still being negotiated is NOT an\n"
        "  event. Neither is a meeting that already happened.\n"
        "- An end_date must be supported by the text saying it runs that long.\n"
        + _GUARDRAILS,
        700,
    ),
    "money": (
        'Extract every amount owed or paid in this email as JSON: {{"items": [...]}}\n'
        'Each item has "type": "payment", plus:\n'
        + _COMMON_FIELDS +
        '  "amount": exact dollar amount as written, or null\n'
        '  "biller": who is to be paid, or null\n'
        '  "reference": invoice/reference number as written, or null\n'
        "\nRules:\n"
        "- Use the due date as \"date\" when there is one.\n"
        "- Leave amount, biller and reference null when not stated — never guess them.\n"
        "- A receipt or paid confirmation is still an item; say so in \"detail\".\n"
        + _GUARDRAILS,
        500,
    ),
    "task": (
        'Extract what this email asks the reader to do, as JSON: {{"items": [...]}}\n'
        'Each item has "type": "task", plus:\n'
        + _COMMON_FIELDS +
        "\nRules:\n"
        "- Only an explicit ask: \"please sign and return\", \"submit by Friday\".\n"
        "- General information, greetings and passive reminders are not tasks.\n"
        "- Use the by-when as \"date\" if one is given.\n"
        + _GUARDRAILS,
        500,
    ),
    "record": (
        'Extract the facts worth keeping from this email as JSON: {{"items": [...]}}\n'
        'Each item has "type": "observation", plus:\n'
        + _COMMON_FIELDS +
        "\nRules:\n"
        "- One item per distinct fact: a policy change, a confirmation of something\n"
        "  already done, a reference number issued, a decision recorded.\n"
        "- Leave \"date\" null unless the fact itself is dated.\n"
        "- If there is nothing worth keeping, return an empty list.\n"
        + _GUARDRAILS,
        500,
    ),
}


def _prompt_header(subject: str, body: str, received_date: str) -> str:
    return (
        f"Email received: {received_date[:10]}\n"
        f"Subject: {subject}\n"
        f"Body (first 3000 chars):\n{body[:3000]}\n\n"
        "Reply with ONLY valid JSON — no prose, no markdown.\n\n"
    )


def _ask_for_items(prompt: str, num_predict: int, purpose: str,
                   model: str | None = None) -> list:
    """One model call that must answer with {"items": [...]}.

    Raises DecomposeUnavailable with spent_capacity set, so the caller can tell
    an outage (free to retry) from a timeout (the model ran and we discarded
    the answer, which costs the full timeout of exclusive GPU every retry).
    """
    try:
        resp = req.post(
            f"{OLLAMA_URL}/api/generate",
            json={"model": model or AGENT_MODEL, "prompt": prompt, "stream": False,
                  "options": {"num_predict": num_predict}},
            headers=caller_headers(purpose),
            timeout=180,
        )
        resp.raise_for_status()
        raw = resp.json().get("response", "")
    except Exception as e:
        spent = _spent_gpu(e)
        raise DecomposeUnavailable(f"{purpose}: {e}", spent_capacity=spent) from e

    m = re.search(r"\{.*\}", raw, re.DOTALL)
    if not m:
        return []
    text = m.group()
    try:
        return json.loads(text).get("items", [])
    except json.JSONDecodeError:
        # Truncated JSON — patch the tail so complete items aren't lost
        patched = re.sub(r',\s*\{[^}]*$', '', text).rstrip(",") + "]}"
        try:
            return json.loads(patched).get("items", [])
        except json.JSONDecodeError as e:
            raise DecomposeUnavailable(
                f"{purpose}: unparseable answer", spent_capacity=True) from e


def _route_email(subject: str, body: str, from_address: str) -> list[str]:
    """Which focused extractors should run. Empty list means "use the fallback".

    One small-model call. Routing costs a fraction of a second and lets each
    extractor ask for one thing in a few hundred tokens instead of one prompt
    asking for everything in 2048.
    """
    try:
        resp = req.post(
            f"{OLLAMA_URL}/api/generate",
            json={"model": TRIAGE_MODEL,
                  "prompt": _ROUTE_PROMPT.format(
                      from_address=from_address or "(unknown)",
                      subject=subject or "(no subject)",
                      body=body[:1500].replace("\n", " ")),
                  "stream": False,
                  "options": {"temperature": 0.0, "num_predict": 16}},
            headers=caller_headers("decompose-route"),
            timeout=(5, 60),
        )
        resp.raise_for_status()
        answer = resp.json().get("response", "").lower()
    except Exception as e:
        spent = _spent_gpu(e)
        raise DecomposeUnavailable(f"router: {e}", spent_capacity=spent) from e

    routes = [r for r in ("calendar", "money", "task", "record") if r in answer]
    # Everything at once is the router saying "I don't know" — the fallback
    # prompt handles those better than four narrow passes would.
    return [] if len(routes) == len(_ROUTE_PROMPTS) else routes


def _extract_items(subject: str, body: str, received_date: str,
                   from_address: str = "") -> list[dict]:
    """
    Decompose an email into typed items.

    Routes first, then runs only the extractors that apply. Falls back to the
    single all-types prompt when the router can't place the email, so nothing
    is lost on an unusual one.
    """
    header = _prompt_header(subject, body, received_date)
    routes = _route_email(subject, body, from_address)

    items: list[dict] = []
    if routes:
        print(f"[decompose] routed to: {', '.join(routes)}")
        for route in routes:
            template, budget = _ROUTE_PROMPTS[route]
            prompt = header + template.format(anchor=received_date[:10])
            items.extend(_ask_for_items(prompt, budget, f"decompose:{route}"))
    else:
        items = _ask_for_items(
            header + _FALLBACK_PROMPT.format(anchor=received_date[:10]),
            2048, "decompose:all-types")

    items = [i for i in items if isinstance(i, dict) and i.get("title")]
    return _ensure_annotation_date_captured(items, subject, body, received_date)


def _doc_date(received_at):
    """Brisbane-local date of the source email — stored on the note, not derived at query time."""
    try:
        import pytz
        from dateutil.parser import parse as dtparse
        return dtparse(str(received_at)).astimezone(pytz.timezone("Australia/Brisbane")).date()
    except Exception:
        return None


def _create_note(cur, email_id: int, title: str, body: str,
                  item_type: str, tags: list[str], received_at=None) -> int:
    cur.execute(
        """
        INSERT INTO personal.note (source, body, tags, item_type, source_email_id, document_date)
        VALUES ('email_decompose', %s, %s, %s, %s, %s)
        RETURNING id
        """,
        (f"{title}\n\n{body}", tags, item_type, email_id, _doc_date(received_at)),
    )
    row = cur.fetchone()
    return row["id"] if row else None


def _link_task_to_event(cur, task_id: int, title: str, detail: str,
                        title_to_event_id: dict | None) -> int | None:
    """Attach a task to the appointment it is about, if this email made one.

    personal.event.parent_event_id has existed since Increment 5, and the
    calendar writer already renders a parent's tasks into its description —
    but nothing ever set it. All 74 tasks had a null parent, so every one of
    them was an orphan: "Return Spooky Disco Permission Slip" sitting in a
    list with no way to know which disco, and the disco with no way to know
    anything was owed on it.

    An email that produces both a job and an appointment almost always means
    them to be about each other, so the candidates are the events this same
    email produced, and the link needs a word in common beyond the ones every
    task shares. Where nothing matches, the task stays unlinked rather than
    being guessed onto the nearest event.
    """
    if not title_to_event_id:
        return None
    text = f"{title or ''} {detail or ''}".lower()
    words = {w for w in re.findall(r"[a-z]{4,}", text)} - _TASK_LINK_NOISE
    if not words:
        return None

    best_id, best_overlap = None, 0
    for ev_title, ev_id in title_to_event_id.items():
        if ev_id == task_id:
            continue
        ev_words = {w for w in re.findall(r"[a-z]{4,}", (ev_title or "").lower())}
        ev_words -= _TASK_LINK_NOISE
        overlap = len(words & ev_words)
        if overlap > best_overlap:
            best_id, best_overlap = ev_id, overlap
    if not best_id or best_overlap < 1:
        return None

    cur.execute(
        "UPDATE personal.event SET parent_event_id = %s, updated_at = now() WHERE id = %s",
        (best_id, task_id),
    )
    print(f"[decompose] task {task_id} '{(title or '')[:34]}' belongs to event {best_id}")
    return best_id


# Words that appear in a job and in an appointment without connecting them.
_TASK_LINK_NOISE = {
    "urgent", "return", "signed", "please", "form", "forms", "slip", "note",
    "payment", "school", "olivia", "elliana", "shannon", "glenn", "family",
    "term", "week", "date", "today", "tomorrow", "reminder", "confirm",
}


# How far ahead a job without an action date is set to be looked at again.
#
# A job is not an appointment: "chase the lease" has no moment it happens, so
# effective_date is empty and nothing could ever judge it stale. review_date
# is the date to pick it up and decide, and every fresh notice about the same
# job pushes it out again — so a job only comes up for review once whoever
# wanted it has gone quiet.
TASK_REVIEW_DAYS = int(os.environ.get("TASK_REVIEW_DAYS", "14"))


# Phrasing that asks for a reminder about a job, rather than naming the job.
#
# The whole point of this system is that it remembers things, so "Set a
# reminder for electricity payment" is an instruction to do what has already
# been done. The job is "Pay electricity". Stripping the wrapper leaves a list
# that reads like a list of jobs instead of a list of notes about jobs.
_REMINDER_PREFIX = re.compile(
    r"^\s*(?:please\s+)?"
    r"(?:set(?:\s+up)?|create|add|make|put)\s+"
    r"(?:a|an|yourself\s+a)?\s*"
    r"(?:calendar\s+)?(?:reminder|note|alert)\s+"
    r"(?:to|for|about|that)\s+",
    re.I)
_REMEMBER_PREFIX = re.compile(
    r"^\s*(?:please\s+)?"
    r"(?:remember|don'?t\s+forget|make\s+sure)\s+(?:to|that\s+you)\s+",
    re.I)
# "... for the electricity payment" — a noun phrase, not a verb. Turn the
# subject back into the job it describes.
_PAYMENT_NOUN = re.compile(r"^(?:the\s+)?(.+?)\s+(?:payment|bill|invoice)$", re.I)


def _plain_job_title(title: str) -> str:
    """Say the job, not that a reminder about the job is wanted."""
    if not title:
        return title
    urgent = ""
    m = re.match(r"^(\[URGENT\]\s*)", title, re.I)
    if m:
        urgent, title = m.group(1), title[m.end():]

    stripped = _REMINDER_PREFIX.sub("", title)
    if stripped == title:
        stripped = _REMEMBER_PREFIX.sub("", title)
    if stripped == title:
        return urgent + title

    stripped = stripped.strip()
    # Only when what is left is a noun phrase. "pay the water bill" is already
    # the job, and running it through here produced "Pay pay the water".
    noun = _PAYMENT_NOUN.match(stripped)
    if noun and not re.match(r"^(pay|settle|renew|transfer)\b", stripped, re.I):
        stripped = f"Pay {noun.group(1)}"
    if stripped:
        stripped = stripped[0].upper() + stripped[1:]
    return urgent + (stripped or title)


# Jobs that belong to the sender's footer, not to the reader.
#
# Every bulk email carries an unsubscribe line, so "Contact to stop emails"
# was being extracted over and over from mail that had nothing else in it.
# The prompt already says to ignore unsubscribe footers; a model following an
# instruction most of the time is not a filter.
_BOILERPLATE_TASK = re.compile(
    r"\b(unsubscrib\w*|opt[- ]?out|stop (?:receiving |getting )?(?:these )?emails?"
    r"|manage (?:your )?(?:email )?preferences|update (?:your )?preferences"
    r"|do not reply|no action (?:is )?(?:required|needed)"
    r"|view (?:this|it) in (?:your )?browser|add us to your address book)\b",
    re.I)


def _is_boilerplate_task(title: str, detail: str = "") -> bool:
    """Is this the mailing-list footer rather than a job?"""
    return bool(_BOILERPLATE_TASK.search(f"{title} {detail}"))




# Verbs are not jobs.
#
# "Extract what this email asks the reader to do" gave the model a verb
# detector, and a letter is full of verbs. The job list filled up with "Read
# attached document", "Understand when payment will be received", "Notify if
# have questions", "Visit AGL website for details", "No action required" —
# 113 of them, 8 of which reached the family's phones through Google Tasks.
# Not one is a thing anybody can do and then be finished with.
#
# Four kinds, each one the family named, and each a pattern rather than
# another line of prompt: the prompt already says passive reminders are not
# tasks, and a model following an instruction most of the time is not a
# filter.
#
# The escape hatch goes first and is deliberate. A stated due date or a
# dollar amount means somebody set a deadline or wants money, and that is a
# commitment whatever verb it is wrapped in — "Review rental income
# statement" by the 2nd is a job, "Review Premium Changes" is a newsletter.

# 1. Comprehension. Reading, noting and understanding are what you do with an
#    email, not what you do because of one.
#
#    "Review" needs the lookahead. On its own it is comprehension — "Review
#    Premium Changes" is an insurer telling you your premium went up — but
#    "Review and respond to recommendations" and "Review and sign the lease"
#    carry a second verb that is the actual job, and dropping those would lose
#    real work. So: review, unless something follows that has to be done.
_PASSIVE_VERB = re.compile(
    r'^\s*(?:please\s+)?(?:remember\s+to\s+)?'
    r'(?:re-?read|read(?:\s+and\s+\w+)?|understand|note(?:\s+that)?|be\s+aware'
    r'|take\s+note|familiaris[ez]e|acquaint|satisfy\s+yourself|keep\s+in\s+mind'
    r'|bear\s+in\s+mind|consider|observe|monitor|stay\s+informed'
    r'|review(?!\s+and\s+(?:respond|reply|sign|return|confirm|complete'
    r'|approve|submit|provide|send|pay|action|book|arrange)))\b', re.I)

# 2. Courtesy conditionals. "Let us know if you have any questions" is how a
#    letter ends. The condition is the tell: a job nobody has to do unless
#    something else happens first is not a job.
_COURTESY_IF = re.compile(
    r'\b(?:notify|contact|call|email|phone|reply|respond|get\s+in\s+touch'
    r'|let\s+(?:us|me|them)\s+know|advise|inform)\b[^.]{0,40}?'
    r'\bif\b[^.]{0,40}?'
    r'\b(?:questions?|queries|concerns?|issues?|problems?|clarification'
    r'|unsure|anything\s+else|further\s+(?:help|info\w*))\b', re.I)
_COURTESY_PHRASE = re.compile(
    r'\b(?:feel\s+free|do\s+not\s+hesitate|don.t\s+hesitate'
    r'|should\s+you\s+have\s+any'
    r'|if\s+you\s+have\s+any\s+(?:questions?|queries|concerns?)'
    r'|here\s+to\s+help|happy\s+to\s+help)\b', re.I)

# 3. Pointers at information. Being told where something is published is not a
#    job; the job, if there is one, is whatever the information turns out to
#    say.
_POINTER = re.compile(
    r'\b(?:further\s+information|for\s+more\s+information'
    r'|more\s+details?\s+(?:at|on|in)|see\s+(?:attached|below|above|website)'
    r'|refer\s+to|visit\s+(?:our\s+)?(?:\w+\s+)?(?:website|site|portal|page)'
    r'|view\s+(?:online|in\s+browser)|available\s+(?:on|at)\s+(?:our\s+)?website)\b',
    re.I)

# 4. Wording, not substance. These came off a draft therapy report the family
#    was marking up: grammar, spelling and tidying are edits the author makes
#    in the document, and a household job list is not a change log. Narrow on
#    purpose — "Remove GMFCS level reference" changes what the report claims
#    about a child, and it stays.
_WORDING_ONLY = re.compile(
    r'\b(?:grammar|grammatical|spelling|typo(?:s|graphical)?|punctuation'
    r'|rephras\w+|reword\w+|proofread\w*|capitalis\w+|formatting)\b', re.I)

_NOT_A_JOB_TESTS = (
    ("comprehension, not a job",  _PASSIVE_VERB),
    ("a courtesy conditional",    _COURTESY_IF),
    ("a courtesy conditional",    _COURTESY_PHRASE),
    ("a pointer at information",  _POINTER),
    ("a wording edit, not a job", _WORDING_ONLY),
)


def _not_a_job(title: str, detail: str = "",
               date_str: str | None = None) -> str | None:
    """Why this is not a job, or None if it is one.

    Returns the reason rather than True or False so the log says which test
    fired. A filter whose workings nobody can see is a filter nobody will
    trust enough to widen later.
    """
    text = f"{title or ''} {detail or ''}".strip()
    if not text:
        return "empty"
    if date_str or _HAS_AN_AMOUNT.search(text):
        return None
    for reason, pattern in _NOT_A_JOB_TESTS:
        if pattern.search(title or ""):
            return reason
    return None


def _find_duplicate_task(cur, title: str, effective_date) -> dict | None:
    """An open task that is already the same job.

    Events got a duplicate check on the create side; tasks never did, so
    re-reading an email — a retry, a re-sync, a thread that gets another
    reply — simply made the job again. Nobody wants "Return the permission
    slip" three times.

    Tasks need their own rule rather than the event one, because most have no
    date at all: the event check requires a matching effective_date and would
    never fire. So match on the words, and treat a missing date as agreeing
    with anything — which also lets a later email that names the due date
    improve the task already sitting there instead of adding a second copy.
    """
    # The urgency marker is decoration, not part of the job.
    plain = re.sub(r"^\[URGENT\]\s*", "", title or "", flags=re.I)
    tokens = list(dict.fromkeys(re.findall(r"[a-z0-9]{4,}", plain.lower())))
    if not tokens:
        return None
    need = max(2, len(tokens) - 1) if len(tokens) >= 2 else 1
    cur.execute(
        """
        SELECT id, effective_date, notes
          FROM personal.event
         WHERE event_type = 'task'
           AND coalesce(task_status, 'open') IN ('open', 'in_progress')
           AND status NOT IN ('cancelled', 'superseded')
           AND created_at > now() - interval '180 days'
           AND (effective_date IS NULL OR %(eff)s IS NULL
                OR effective_date = %(eff)s)
           AND (SELECT count(*) FROM unnest(%(toks)s::text[]) t
                WHERE position(t IN lower(title)) > 0) >= %(need)s
         ORDER BY created_at ASC
         LIMIT 1
        """,
        {"eff": effective_date, "toks": tokens, "need": need},
    )
    row = cur.fetchone()
    return dict(row) if row else None


# An amount of money, written the way a biller writes it.
_HAS_AN_AMOUNT = re.compile(r'\$\s?\d[\d,]*(?:\.\d{2})?\b')
# The language of being asked for money, rather than being asked to do a job.
_BILL_LANGUAGE = re.compile(
    r'\b(pay|payable|renew|renewal|premium|invoice|due|overdue|arrears'
    r'|membership|subscription|direct debit|bpay|instal?ment)\b', re.I)


def _looks_like_a_bill(title: str, detail: str) -> bool:
    """Is this "task" actually a request for money?

    "Renew RACQ Ultra Care" with "Pay $218.15" arrived as a task and sat
    among the family's jobs — return the permission slip, book the haircut —
    when it is a bill, and bills have their own pipeline, their own calendar
    and their own reckoning. The extractor is not wrong that somebody has to
    act; it is wrong about what kind of thing it is.

    An amount plus the language of being billed is enough. A job with no
    price on it stays a task, which is why "Return the signed form" is
    unaffected.
    """
    text = f"{title or ''} {detail or ''}"
    return bool(_HAS_AN_AMOUNT.search(text)) and bool(_BILL_LANGUAGE.search(text))


def _create_task_event(cur, email_id: int, title: str, detail: str,
                        date_str: str | None) -> int:
    """
    Increment 5 — task items become personal.event(event_type='task') rows,
    not personal.note. Confirmed live before this change: the channel/sync
    infrastructure this and the Google Tasks channel need
    (channel_resolver.materialise(), calendar_sync_map) is Event-only in
    practice — materialise() does a literal `UPDATE personal.event`, nothing
    for notes, despite its own docstring claiming both. Building task
    routing against Note would have meant duplicating that whole system a
    second time. Historical task-notes created before this change are left
    alone; only new tasks use this path.

    Dateless by default (starts_at/effective_date both NULL) unless the LLM
    extracted an actual due date — same pattern already proven for
    obligation/investigation/maintenance_request event types. task_status
    is a dedicated column, not the shared `status` column (see
    postgres/init/50_google_tasks.sql — status's CHECK constraint is
    calendar-lifecycle-specific and shared across every event type).
    """
    effective_date = None
    starts_at = None
    if date_str:
        try:
            effective_date = date.fromisoformat(date_str)
            starts_at = datetime.combine(effective_date, datetime.min.time()).replace(tzinfo=timezone.utc)
        except ValueError:
            pass

    # No urgency marker in the title. The extractor called almost
    # everything high — "[URGENT] Supervise students from 2:40 pm",
    # "[URGENT] Order Uniforms by 2 December" — so the prefix stopped
    # distinguishing anything and became the loudest word on a list where
    # 1,205 rows carried it. A marker that is on everything is not a marker,
    # and the calendar is a record to consult, not a thing that shouts. What
    # was genuinely time-critical already says so: the due date.
    #
    # The readers that strip the prefix stay — `_plain_job_title`,
    # `_find_duplicate_task` and `_ACTION_TITLE` — because the rows written
    # before this change still carry it and still have to dedupe and match
    # against rows written after.
    display_title = title

    existing = _find_duplicate_task(cur, display_title, effective_date)
    if existing:
        # Already on the list. If this telling of it carries a due date the
        # first one lacked, that is new information and worth keeping; the
        # task itself is not created twice.
        # Whatever else this notice does, it is a notice: somebody is still
        # asking, so the job is not stale and the review moves out.
        next_review = effective_date or (date.today() + timedelta(days=TASK_REVIEW_DAYS))
        if effective_date and not existing["effective_date"]:
            cur.execute(
                """UPDATE personal.event
                      SET effective_date = %s, starts_at = %s,
                          review_date = %s, updated_at = now()
                    WHERE id = %s""",
                (effective_date, starts_at, next_review, existing["id"]),
            )
            cur.connection.commit()
            print(f"[decompose] task {existing['id']} already open — "
                  f"added its due date {effective_date}")
        else:
            cur.execute(
                """UPDATE personal.event
                      SET review_date = greatest(coalesce(review_date, %s), %s),
                          updated_at = now()
                    WHERE id = %s""",
                (next_review, next_review, existing["id"]),
            )
            cur.connection.commit()
            print(f"[decompose] task {existing['id']} already open — "
                  f"not creating a second '{display_title[:50]}', "
                  f"review moved to {next_review}")
        return existing["id"]

    cur.execute(
        """
        INSERT INTO personal.event
            (title, event_type, status, provenance, calendar_source, notes,
             task_status, starts_at, effective_date, source_email_id, review_date)
        VALUES (%s, 'task', 'confirmed', 'email', 'email:decompose', %s,
                'open', %s, %s, %s, %s)
        RETURNING id
        """,
        (display_title, detail[:2000], starts_at, effective_date, email_id,
         # Reviewed on its action date when it has one, otherwise a fortnight
         # from now — the point at which silence starts to mean something.
         effective_date or (date.today() + timedelta(days=TASK_REVIEW_DAYS))),
    )
    event_id = cur.fetchone()["id"]
    # channel_resolver.materialise() opens its own separate connection and
    # updates by id — the insert above must be visible to it first, or its
    # UPDATE silently matches zero rows (no error, just a permanently NULL
    # next_update_at). Confirmed live: this exact ordering bug happened on
    # the very first test of this function.
    cur.connection.commit()

    from . import channel_resolver
    channel_resolver.materialise(event_id, item_type="task", effective_date=effective_date)

    return event_id


def _resolve_task_to_product(cur, title: str, detail: str) -> dict | None:
    """
    Fuzzy-match a task item's text against existing personal.product names.
    Products are few per household (a handful of warrantied
    appliances/fixtures, not hundreds), so direct pg_trgm similarity across
    the whole table is the simplest correct v1 approach — no need to first
    infer an asset/property context the way asset_matcher does for asset
    *events*, since we're matching a much smaller, flatter set.
    """
    text = f"{title} {detail}".strip()
    if not text:
        return None
    cur.execute(
        """
        SELECT id, asset_id, name, category, install_date, cost,
               vendor_org_ref, warranty_period_months, warranty_expiry_date,
               source_doc_ref, similarity(name, %(text)s) AS sim
        FROM personal.product
        WHERE similarity(name, %(text)s) > 0.25
        ORDER BY sim DESC
        LIMIT 1
        """,
        {"text": text},
    )
    return cur.fetchone()


def _apply_familybrain_label(acct: dict, provider_msg_id: str, value: str) -> None:
    """
    Apply a FamilyBrain/<value> tag to a message — reuses the exact existing
    per-provider label functions (gmail.py/outlook.py), same namespace as
    every other tag this system applies, rather than a new label-writing
    path. Used for all three Increment 4 investigation labels
    (knowledge-identified, investigation-pending, investigation-resolved).
    Best-effort: a labeling failure shouldn't stop the underlying lifecycle
    transition from taking effect.
    """
    if not acct or not provider_msg_id:
        return
    try:
        if acct.get("provider") == "gmail":
            from . import gmail as gmail_mod
            svc = gmail_mod._gmail_service(acct)
            gmail_mod.apply_ingested_label(acct, svc, provider_msg_id, value)
        elif acct.get("provider") == "outlook":
            from . import outlook as outlook_mod
            outlook_mod.apply_ingested_category(acct, provider_msg_id, value)
    except Exception as e:
        print(f"[decompose] FamilyBrain/{value} label failed for {provider_msg_id}: {e}")


def _check_product_investigation(cur, email_id: int, acct: dict | None,
                                   provider_msg_id: str, title: str, detail: str) -> None:
    """
    Increment 4, 4b: when a task item resolves to an existing Product, ask
    graph-api's check_product_completeness primitive (pure lookup, no LLM)
    whether a matching investigation_rule finds a documented gap (e.g. no
    warranty_period_months on file). On a gap: create a lightweight
    'maintenance_request' event for the task (mirrors wa-agent's
    obligations.py precedent of a direct, non-calendar-facing INSERT — this
    event never reaches Google Calendar, same invariant as event_type=
    'obligation'), then an 'investigation' event linked via the existing
    parent_event_id column (the same Postgres-FK mechanism already used for
    relative-event linking and obligations — not a new AGE graph edge; the
    interrogation primitives already query these Postgres columns directly).
    Tags the source email with FamilyBrain/knowledge-identified immediately,
    regardless of which follow_up_action the matched rule specifies — that
    decision belongs to 4c, not here.
    """
    product = _resolve_task_to_product(cur, title, detail)
    if not product:
        return

    try:
        resp = req.get(
            f"{GRAPH_API_URL}/interrogate/check_product_completeness",
            params={"product_id": product["id"], "trigger_event_type": "maintenance_request"},
            timeout=15,
        )
        resp.raise_for_status()
        result = resp.json()["result"]
    except Exception as e:
        print(f"[decompose] check_product_completeness failed for product {product['id']}: {e}")
        return

    if result.get("is_complete", True):
        return

    rule = result.get("rule_matched") or {}
    reason = rule.get("reason_template") or f"missing {result.get('missing_field')}"

    cur.execute(
        """
        INSERT INTO personal.event
            (title, event_type, status, provenance, calendar_source, notes, product_id)
        VALUES (%s, 'maintenance_request', 'confirmed', 'email', 'investigation', %s, %s)
        RETURNING id
        """,
        (title, detail[:500], product["id"]),
    )
    maintenance_event_id = cur.fetchone()["id"]

    cur.execute(
        """
        INSERT INTO personal.event
            (title, event_type, status, provenance, calendar_source, notes,
             product_id, parent_event_id, investigation_status, investigation_status_changed_at)
        VALUES (%s, 'investigation', 'confirmed', 'rule', 'investigation', %s,
                %s, %s, 'needs_review', now())
        RETURNING id
        """,
        (f"Investigation: {product['name']}", reason, product["id"], maintenance_event_id),
    )
    investigation_event_id = cur.fetchone()["id"]

    print(f"[decompose] product completeness gap on {product['name']!r} (product {product['id']}) — "
          f"created investigation event {investigation_event_id} (maintenance event {maintenance_event_id}): {reason}")

    _apply_familybrain_label(acct, provider_msg_id, "knowledge-identified")

    # 4c — draft the follow-up per the matched rule's follow_up_action.
    follow_up_action = rule.get("follow_up_action", "notify_only")
    _create_followup(cur, investigation_event_id, product, reason, result.get("evidence", {}),
                      follow_up_action, acct)


def _resolve_gmail_draft_account() -> dict | None:
    """
    All Increment 4 follow-up drafts go through the household's primary
    Gmail account regardless of which connected account received the
    original invoice — same convention weekly_digest.py already uses
    (main.py: provider == 'gmail' and is_primary_calendar).
    """
    from .db import get_enabled_accounts
    accounts = get_enabled_accounts()
    return next((a for a in accounts if a["provider"] == "gmail" and a.get("is_primary_calendar")), None)


# Language the spec explicitly forbids a follow-up from ever containing —
# stating a conclusion about coverage rather than asking about it.
_CONCLUSION_LANGUAGE = ("expired", "has lapsed", "no longer covered", "not covered", "is void", "voided")


def _compose_evidence_note(product: dict, reason: str, evidence: dict) -> str:
    """
    Evidence-quoting only — states what's documented, asks the specific
    missing-field question, never concludes a warranty/coverage status
    (spec 4c: *"installed [date] per invoice [ref], no warranty period on
    file — can you confirm coverage?"*, never *"your warranty has likely
    expired."*). Tries the model for natural phrasing; falls back to a
    template built directly from the evidence (no model call, can't
    hallucinate) whenever the model's own output slips into forbidden
    conclusion-language or the call fails outright.

    This mirrors wa-agent/src/synthesis.py's grounded/always-have-a-safe-
    fallback design principle without importing that module across the
    email-sync/wa-agent service boundary — its 7-section, glyph-marked
    WhatsApp digest contract doesn't fit a one-paragraph vendor email or
    internal note, so this is a small, deliberately separate composer for
    that different shape, not a second implementation of the same one.
    """
    bits = []
    if evidence.get("install_date"):
        bits.append(f"installed {evidence['install_date']}")
    if evidence.get("source_doc_ref"):
        bits.append(f"per {evidence['source_doc_ref']}")
    evidence_str = ", ".join(bits) if bits else "on file, but with limited detail"
    template = f"{product['name']} was {evidence_str}. {reason} Can you confirm?"

    try:
        prompt = (
            "Write ONE short, polite paragraph (2-3 sentences) for a follow-up email or internal note "
            "about a product. State ONLY the evidence given below as fact — do not add any detail not "
            "listed. Ask the specific question implied by the gap. Never claim or imply a warranty or "
            "coverage has expired, lapsed, or is void — state only what is documented and ask, do not "
            "conclude.\n\n"
            f"Product: {product['name']}\n"
            f"Evidence on file: {evidence_str}\n"
            f"Gap: {reason}"
        )
        resp = req.post(
            f"{OLLAMA_URL}/api/generate",
            json={"model": AGENT_MODEL, "prompt": prompt, "stream": False, "options": {"temperature": 0.3}},
            headers=caller_headers("decompose"),
            timeout=60,
        )
        resp.raise_for_status()
        text = resp.json().get("response", "").strip()
        if text and not any(b in text.lower() for b in _CONCLUSION_LANGUAGE):
            return text
        print(f"[decompose] evidence-note contained forbidden conclusion-language or was empty — using template")
    except Exception as e:
        print(f"[decompose] evidence-note composition failed, using template: {e}")
    return template


def _create_followup(cur, investigation_event_id: int, product: dict, reason: str,
                      evidence: dict, follow_up_action: str, acct: dict | None) -> None:
    """4c — dispatch the matched investigation_rule's follow_up_action."""
    if follow_up_action == "draft_vendor_email" and not product.get("vendor_org_ref"):
        print(f"[decompose] draft_vendor_email requested but product {product['id']} has no vendor_org_ref — falling back to draft_internal_note")
        follow_up_action = "draft_internal_note"

    if follow_up_action == "draft_vendor_email":
        gmail_acct = _resolve_gmail_draft_account()
        if not gmail_acct:
            print("[decompose] no primary Gmail account available for vendor draft — falling back to draft_internal_note")
            follow_up_action = "draft_internal_note"
        else:
            body = _compose_evidence_note(product, reason, evidence)
            try:
                from . import gmail as gmail_mod
                draft_id, thread_id, message_id = gmail_mod.create_draft(
                    gmail_acct, product["vendor_org_ref"],
                    f"Follow-up: {product['name']}", body,
                )
                cur.execute(
                    """UPDATE personal.event
                       SET investigation_status = 'awaiting_reply', investigation_status_changed_at = now(),
                           draft_thread_id = %s
                       WHERE id = %s""",
                    (thread_id, investigation_event_id),
                )
                _apply_familybrain_label(gmail_acct, message_id, "investigation-pending")
                print(f"[decompose] vendor draft created (draft {draft_id}, thread {thread_id}) for investigation {investigation_event_id}")
            except Exception as e:
                print(f"[decompose] vendor draft creation failed for investigation {investigation_event_id}: {e}")
            return

    if follow_up_action == "draft_internal_note":
        body = _compose_evidence_note(product, reason, evidence)
        cur.execute(
            """INSERT INTO personal.note (source, body, tags, item_type, document_date)
               VALUES ('investigation', %s, %s, 'task', CURRENT_DATE)""",
            (f"Investigation follow-up: {product['name']}\n\n{body}", ["investigation"]),
        )
        cur.execute(
            """UPDATE personal.event
               SET investigation_status = 'drafted', investigation_status_changed_at = now()
               WHERE id = %s""",
            (investigation_event_id,),
        )
        print(f"[decompose] internal note drafted for investigation {investigation_event_id}")
        return

    # notify_only — the investigation event itself is already
    # dashboard/query-visible, which serves as the notification. No draft,
    # no reply to wait for, so investigation_status stays 'needs_review'.


# Same fixed allowlist as graph-api's check_product_completeness.py —
# duplicated deliberately (small, cross-service, same established tolerance)
# rather than trusting an interpolated column name from an HTTP response.
_PRODUCT_FIELD_TYPES = {
    "warranty_period_months": "int",
    "warranty_expiry_date": "date",
    "install_date": "date",
    "cost": "numeric",
    "vendor_org_ref": "text",
}


def _extract_missing_field(body: str, field_name: str):
    """
    Lightweight, single-field extraction from a reply body — deliberately
    narrow (ask for exactly the one value check_product_completeness said
    was missing) rather than a general structured-extraction pass. Returns
    None (leave the investigation awaiting_reply) if the field genuinely
    isn't answered yet — never guesses.
    """
    if field_name not in _PRODUCT_FIELD_TYPES:
        return None
    prompt = (
        f'Extract the value of "{field_name}" from this email reply. '
        f"Reply with ONLY the value — a plain number, a date as YYYY-MM-DD, or short text — "
        f"or the single word NONE if it isn't actually answered.\n\n{body[:1500]}"
    )
    try:
        resp = req.post(
            f"{OLLAMA_URL}/api/generate",
            json={"model": AGENT_MODEL, "prompt": prompt, "stream": False, "options": {"temperature": 0.0}},
            headers=caller_headers("decompose"),
            timeout=60,
        )
        resp.raise_for_status()
        raw = resp.json().get("response", "").strip()
        if not raw or raw.upper().startswith("NONE"):
            return None
        ftype = _PRODUCT_FIELD_TYPES[field_name]
        if ftype == "int":
            m = re.search(r"\d+", raw)
            return int(m.group()) if m else None
        if ftype == "date":
            m = re.search(r"\d{4}-\d{2}-\d{2}", raw)
            return m.group() if m else None
        if ftype == "numeric":
            m = re.search(r"[\d.]+", raw)
            return float(m.group()) if m else None
        return raw[:500]
    except Exception as e:
        print(f"[decompose] field extraction failed for {field_name!r}: {e}")
        return None


def _resolve_investigation(cur, investigation_id: int, acct: dict | None, reply_msg_id: str) -> None:
    cur.execute(
        """UPDATE personal.event
           SET investigation_status = 'resolved', investigation_status_changed_at = now()
           WHERE id = %s""",
        (investigation_id,),
    )
    if acct and acct.get("provider") == "gmail" and reply_msg_id:
        try:
            from . import gmail as gmail_mod
            svc = gmail_mod._gmail_service(acct)
            gmail_mod.swap_ingested_label(acct, svc, reply_msg_id, "investigation-pending", "investigation-resolved")
        except Exception as e:
            print(f"[decompose] investigation-resolved label swap failed: {e}")
    elif acct and acct.get("provider") == "outlook" and reply_msg_id:
        # No category-removal path exists for Outlook yet — additive only,
        # same limitation noted for the pending label. Investigation status
        # in Postgres is the source of truth regardless.
        _apply_familybrain_label(acct, reply_msg_id, "investigation-resolved")


def _check_investigation_reply(cur, acct: dict | None, provider_msg_id: str,
                                 thread_id: str | None, body: str) -> None:
    """
    4d — a reply's thread_id matching an awaiting_reply investigation's
    draft_thread_id is the resolution trigger: a plain equality check, the
    first real use of thread_id anywhere in this codebase (captured on every
    email_message row all along, never joined/filtered on before this
    increment — deliberately chosen over the title-token-overlap heuristic
    used for calendar dedup, since here we already know exactly which
    thread we're waiting on).
    """
    if not thread_id:
        return
    cur.execute(
        """
        SELECT id, product_id FROM personal.event
        WHERE draft_thread_id = %s AND investigation_status = 'awaiting_reply'
        """,
        (thread_id,),
    )
    inv = cur.fetchone()
    if not inv:
        return

    try:
        resp = req.get(
            f"{GRAPH_API_URL}/interrogate/check_product_completeness",
            params={"product_id": inv["product_id"], "trigger_event_type": "maintenance_request"},
            timeout=15,
        )
        resp.raise_for_status()
        result = resp.json()["result"]
    except Exception as e:
        print(f"[decompose] resolution completeness check failed for investigation {inv['id']}: {e}")
        return

    missing_field = result.get("missing_field")
    if not missing_field:
        # Already complete via some other path (e.g. manual dashboard edit) —
        # just close the investigation out.
        print(f"[decompose] investigation {inv['id']} already complete — resolving")
        _resolve_investigation(cur, inv["id"], acct, provider_msg_id)
        return

    extracted = _extract_missing_field(body, missing_field)
    if extracted is None:
        print(f"[decompose] reply for investigation {inv['id']} didn't answer {missing_field} — leaving awaiting_reply")
        return

    cur.execute(
        f"UPDATE personal.product SET {missing_field} = %s, updated_at = now() WHERE id = %s",
        (extracted, inv["product_id"]),
    )
    print(f"[decompose] investigation {inv['id']} resolved — {missing_field} = {extracted!r}")
    _resolve_investigation(cur, inv["id"], acct, provider_msg_id)


# Event types that are context-only (don't commit person time)
_CONTEXT_TYPES = {"SCHOOL_HOLIDAY", "PUBLIC_HOLIDAY", "HOLIDAY", "LEAVE"}


def _resolve_person_id(text: str) -> int | None:
    """Try to resolve a person_id by matching known person names against event text.

    Tries full-name match first, then first-name-only for individuals (no organisation)
    whose first name is unique in the person table — handles titles like "Olivia Physio…"
    where the full name "Olivia West" doesn't appear.
    """
    try:
        with psycopg2.connect(DB_URL, cursor_factory=psycopg2.extras.RealDictCursor) as c:
            with c.cursor() as cur:
                cur.execute("SELECT id, name, organisation FROM personal.person")
                persons = cur.fetchall()
        text_lower = text.lower()

        # Full name match
        for person in persons:
            name = (person.get("name") or "").lower()
            if name and len(name) > 2 and name in text_lower:
                return person["id"]

        # First-name match — individuals only, unique first name required
        first_name_map: dict[str, list[int]] = {}
        for person in persons:
            if person.get("organisation"):
                continue  # skip orgs/providers — first names like "Centre" would false-match
            name = (person.get("name") or "").strip()
            first = name.split()[0].lower() if name else ""
            if first and len(first) > 2:
                first_name_map.setdefault(first, []).append(person["id"])

        for first, ids in first_name_map.items():
            if len(ids) == 1 and first in text_lower:
                return ids[0]

    except Exception:
        pass
    return None


def _resolve_routine_asset(text: str, person_id: int | None) -> tuple[int | None, int | None]:
    """
    Match event text against a routine asset's name or synonyms — this is
    what ties an email like "Beginner Strings Blue - Term 3" or "Melodies
    Choir - Upcoming Performances" back to the right routine even when it
    doesn't land on the exact date of a generated placeholder (the only
    other linkage mechanism, via slot_key in _supersede_placeholder/
    _enrich_asset_from_confirmed — informational/schedule emails usually
    don't hit that path at all).
    Longest matching name/synonym wins so a more specific match (e.g.
    "beginner strings blue") beats a shorter one (e.g. "strings").

    Returns (asset_id, asset_person_id) — an event whose own text never names
    a person ("Gold Coast Eisteddfod" alone says nothing about who's
    attending) can still inherit one from the routine it just matched, since
    an event that isn't tied to a person/entity/property is close to
    meaningless on its own — something has to be the subject of it.
    """
    try:
        with psycopg2.connect(DB_URL, cursor_factory=psycopg2.extras.RealDictCursor) as c:
            with c.cursor() as cur:
                if person_id:
                    cur.execute(
                        "SELECT id, name, synonyms, person_id FROM personal.asset "
                        "WHERE asset_type = 'routine' AND status = 'active' "
                        "AND (person_id = %s OR person_id IS NULL)",
                        (person_id,),
                    )
                else:
                    cur.execute(
                        "SELECT id, name, synonyms, person_id FROM personal.asset "
                        "WHERE asset_type = 'routine' AND status = 'active'"
                    )
                routines = cur.fetchall()
        text_lower = text.lower()

        best_id, best_person_id, best_len = None, None, 0
        for routine in routines:
            candidates = [routine["name"]] + list(routine.get("synonyms") or [])
            for cand in candidates:
                cand_lower = (cand or "").lower().strip()
                if len(cand_lower) > 2 and cand_lower in text_lower and len(cand_lower) > best_len:
                    best_id, best_person_id, best_len = routine["id"], routine.get("person_id"), len(cand_lower)
        return best_id, best_person_id
    except Exception:
        return None, None


def _supersede_placeholder(cur, slot_key: str, new_event_id: int,
                            incoming_rank: int) -> dict | None:
    """
    If a generated placeholder exists for this slot_key with lower/equal rank,
    supersede it and return the superseded event row (includes gen_asset_id for
    asset enrichment). Returns None if no placeholder was found or rank too low.
    """
    cur.execute("""
        SELECT id, precedence_rank, gen_asset_id FROM personal.event
        WHERE slot_key = %s
          AND status = 'generated'
          AND provenance = 'rule'
        ORDER BY precedence_rank DESC
        LIMIT 1
    """, (slot_key,))
    row = cur.fetchone()
    if row and incoming_rank >= row["precedence_rank"]:
        cur.execute("""
            UPDATE personal.event
            SET status = 'superseded', superseded_by_event_id = %s
            WHERE id = %s
        """, (new_event_id, row["id"]))
        return dict(row)
    return None


def _enrich_asset_from_confirmed(cur, asset_id: int, confirmed_item: dict,
                                  confirmed_event_id: int) -> None:
    """Write ground-truth fields from a confirmed event back into the source asset.

    Called when a confirmed calendar event (rank >= generated) supersedes a routine
    placeholder — the slot match is the confidence signal (equivalent to ~90%+).
    Enriches asset.facts with confirmed time/location/provider and appends a note.
    """
    import json as _json
    from datetime import datetime as _dt, timezone as _tz

    title    = confirmed_item.get("title") or ""
    notes    = confirmed_item.get("detail") or ""
    location = confirmed_item.get("location") or ""
    time_str = confirmed_item.get("time") or ""        # "08:00" or "8:00am"
    date_str = confirmed_item.get("date") or ""

    # Normalise time to HH:MM
    confirmed_time = None
    if time_str:
        try:
            for fmt in ("%I:%M%p", "%I:%M %p", "%H:%M", "%I%p"):
                try:
                    confirmed_time = _dt.strptime(time_str.strip().upper(), fmt.upper()).strftime("%H:%M")
                    break
                except ValueError:
                    continue
        except Exception:
            pass

    # Try to resolve provider from event text against person table
    provider_person_id = None
    try:
        cur.execute("SELECT id, name FROM personal.person WHERE organisation IS NOT NULL")
        providers = cur.fetchall()
        text_lower = f"{title} {notes} {location}".lower()
        for p in providers:
            name = (p["name"] or "").lower()
            if name and len(name) > 3 and name in text_lower:
                provider_person_id = p["id"]
                break
    except Exception:
        pass

    # Build fact patch — only fields we actually have
    fact_patch: dict = {"last_confirmed_date": date_str} if date_str else {}
    if confirmed_time:
        fact_patch["confirmed_time"] = confirmed_time
    if location:
        fact_patch["confirmed_location"] = location

    note_line = f"Confirmed {date_str}: {title}"
    if location:
        note_line += f" @ {location}"

    try:
        cur.execute("""
            UPDATE personal.asset
            SET facts    = facts || %s::jsonb,
                notes    = CASE
                             WHEN notes IS NULL OR notes = '' THEN %s
                             WHEN notes NOT LIKE '%%' || %s || '%%' THEN notes || E'\n' || %s
                             ELSE notes
                           END,
                provider_person_id = COALESCE(provider_person_id, %s)
            WHERE id = %s
        """, (
            _json.dumps(fact_patch),
            note_line, date_str, note_line,
            provider_person_id,
            asset_id,
        ))
        print(f"[decompose] enriched asset {asset_id} from confirmed event {confirmed_event_id}"
              + (f" — provider person {provider_person_id}" if provider_person_id else ""))
    except Exception as e:
        print(f"[decompose] asset enrichment failed for asset {asset_id}: {e}")


# Titles that describe a job arising from an event rather than the event: they
# share nearly every word with it, so token-overlap dedup happily collapsed the
# two and kept the wrong one.
# Note the bracket form is matched without a trailing \b: there is no word
# boundary between "]" and the space in "[URGENT] Return ...", so requiring one
# silently excluded the very titles this exists to catch.
# The bracket alternative stays for the 1,205 rows written while
# _create_task_event still prefixed titles with it; they have to keep
# matching the ones written after it stopped.
#
# The verbs below are what the live data opens with, not a guess: every one
# appears at least twice among the email-born tasks, except `supervise` and
# `repay`, seen on rows that came in from Google Tasks. The list was short
# enough before only because the prefix was carrying the titles it misses —
# "Attend Neurology Review", "Contact Hospital if Unavailable", "Notify if
# can't attend" are all jobs about an event, and all of them were matching
# on "[URGENT]" rather than on their verb.
_ACTION_TITLE_SQL = (
    r'^\s*(?:\[?urgent\]?[:\s]|'
    r'(?:volunteer|return|sign|submit|confirm|book|pay|renew|rsvp|register|'
    r'bring|order|collect|drop off|pick up|send|complete|review|check|'
    r'arrange|organise|organize|'
    r'adjust|apply|attend|call|cancel|clarify|contact|get|join|notify|print|'
    r'provide|reply|repay|reschedule|respond|seek|share|supervise|verify)\b)'
)
_ACTION_TITLE = re.compile(_ACTION_TITLE_SQL, re.I)

# Postgres regex is not Python's: \b there means a backspace character, not a
# word boundary — the word boundary is \y. Passing the Python pattern to
# Postgres silently matched nothing, so the exclusion below did nothing and a
# volunteer task still superseded the event it was about.
_ACTION_TITLE_PG = _ACTION_TITLE_SQL.replace(r"\b", r"\y")


def _find_similar_existing_event(cur, title: str, effective_dt, exclude_id: int) -> int | None:
    """Does an existing event already describe the same real-world thing?

    Same shape as ingestor's triage.py _content_already_processed, applied on
    the calendar-create side: upsert_event's own dedup only catches
    exact/substring title matches, which misses e.g. LLM-extracted "Vacate
    Notice" against a manually-created "Vacate 215a Drews Road, Loganholme
    (Notice to Leave)" for the same date — the exact pair that produced a
    live duplicate (event 1119044 vs 1118795). Require significant token
    overlap (unique [a-z0-9]{4,} tokens, threshold ~all-but-one) AND the same
    effective_date — title alone or date alone both over-match (two distinct
    property events on a busy day; two unrelated docs sharing address
    tokens). Fail toward returning None (no supersede, event stands as-is)
    on any uncertainty — a missed duplicate costs a stray calendar entry, a
    wrong match silently buries a real distinct event.
    """
    tokens = list(dict.fromkeys(re.findall(r'[a-z0-9]{4,}', title.lower())))
    if not tokens:
        return None
    # A thing to DO about an event is not the event. "Volunteer for Spooky
    # Disco" and "Return Spooky Disco permission slip" share almost every
    # token with "Spooky Disco", and one of them superseded the disco itself —
    # leaving the jobs on the calendar and not the thing they are about.
    # Compare like with like. A job arising from an event shares nearly every
    # word with it, so collapsing across the two kept the task and buried the
    # event; but two tasks for the same job should still collapse together.
    is_action = bool(_ACTION_TITLE.search(title))
    kind_clause = ("title ~* %(action)s" if is_action else "title !~* %(action)s")
    need = max(2, len(tokens) - 1) if len(tokens) >= 2 else 1
    cur.execute(
        """
        SELECT id FROM personal.event
        WHERE id != %(exclude_id)s
          AND effective_date = %(eff)s
          AND status NOT IN ('cancelled', 'superseded')
          AND """ + kind_clause + """
          AND (SELECT count(*) FROM unnest(%(toks)s::text[]) t
               WHERE position(t IN lower(title)) > 0) >= %(need)s
        ORDER BY created_at ASC
        LIMIT 1
        """,
        {"exclude_id": exclude_id, "eff": effective_dt, "toks": tokens,
         "need": need, "action": _ACTION_TITLE_PG},
    )
    row = cur.fetchone()
    return row["id"] if row else None


# Commercial show/event advertising — a season or a session we were told
# about, not a booking we hold. Deliberately venue/box-office flavoured so a
# school concert or recital (which the family really does attend) is untouched.
_PROMO_KW = re.compile(
    r'\b(the musical|now showing|opening night|box office|matinee|cabaret|'
    r'on sale now|tickets? (?:from|on sale)|book now|limited season|'
    r'playing (?:now|until|from|\d)|final weeks?|world premiere|'
    r'live in concert|comedy festival|touring)\b', re.I)
# Evidence we actually hold a seat for it.
# Note: deliberately NOT a bare "your tickets" — promo copy says "get your
# tickets now", so that phrase is advertising, not proof of a booking.
_BOOKED_KW = re.compile(
    r'\b(booking (?:reference|number|confirmed)|your (?:booking|reservation)|'
    r'your tickets? (?:are|is|have been|for)|order #|confirmation (?:number|code)|'
    r'e-?ticket|tickets? attached|reservation confirmed|seat [a-z]?\d+)\b', re.I)


def _is_unbooked_promo(title: str, detail: str, body: str) -> bool:
    """Is this a show being advertised to us rather than one we've booked?

    "Menopause The Musical ... Playing 30 Sept" came out of a promotional
    email and was written straight into the Family calendar as though it were
    an appointment. Those belong on Tentative until a booking exists.
    """
    text = f"{title} {detail}"
    if not _PROMO_KW.search(text) and not _PROMO_KW.search(body[:2000]):
        return False
    return not _BOOKED_KW.search(f"{text} {body[:2000]}")


# Things that genuinely run for days. Everything else with a long span is the
# LLM having paired a start date with an unrelated later date in the email.
_MULTI_DAY_KW = re.compile(
    r'\b(holiday|holidays|school break|break|vacation|camp|cruise|trip|tour|'
    r'festival|conference|retreat|term \d|semester|leave|exhibition|'
    r'stay|away|season|program(?:me)?|championships?|carnival)\b', re.I)
# A deadline is a moment, never a range, however many dates surround it.
_DEADLINE_KW = re.compile(
    r'\b(deadline|due|closes?|closing|expires?|expiry|cut[- ]?off|'
    r'last day|final day|rsvp|submit by)\b', re.I)
_MAX_UNEXPLAINED_SPAN_DAYS = 3


def _sane_end_date(title: str, detail: str, date_str: str, end_str):
    """Drop an end_date that would smear a one-off event across the calendar.

    "Applications ... open until Friday 11th September 2026" became an all-day
    event from 11 Sep to 17 Oct — a five-week banner sitting across every day
    in Google Calendar, still visible weeks after the deadline passed, because
    the model paired the deadline with an unrelated later date in the email.
    Long spans are kept only when the text actually describes something
    multi-day (a holiday, a camp, a conference).
    """
    if not end_str:
        return end_str
    try:
        span = (date.fromisoformat(end_str) - date.fromisoformat(date_str)).days
    except (TypeError, ValueError):
        return None
    if span <= 0:
        return None
    text = f"{title} {detail}"
    if _DEADLINE_KW.search(title) or (
            span > _MAX_UNEXPLAINED_SPAN_DAYS and not _MULTI_DAY_KW.search(text)):
        print(f"[decompose] dropped end_date {end_str} for '{title[:40]}' "
              f"({span}d span, nothing says it runs that long) — single-day event")
        return None
    return end_str


_FREE_MAIL_DOMAINS = {
    "gmail.com", "googlemail.com", "hotmail.com", "outlook.com", "live.com",
    "msn.com", "yahoo.com", "yahoo.com.au", "icloud.com", "me.com",
    "bigpond.com", "bigpond.net.au", "optusnet.com.au",
}


def _find_same_sender_event(cur, from_address: str | None, effective_dt,
                            time_str: str | None, exclude_id: int) -> int | None:
    """Is this the same meeting an organisation already told us about?

    A booking tends to arrive several times from one counterparty — the
    booking-system confirmation, then an assistant's "just confirming Joe will
    meet you at 11:00am on the 21st", then a "switching to Zoom" note — each
    extracted under a different title ("Discovery Call" vs "Meeting with Joe"),
    so the title-token check in _find_similar_existing_event never matches
    them. Same sender organisation + same date is the stronger signal:
      - both timed and the times agree → same meeting
      - incoming untimed → same meeting only if that sender rarely produces
        events (≤3 in ±30 days), so a school sending several same-day items
        doesn't get collapsed
    Free-mail senders are excluded — the domain says nothing about who they are.
    """
    if not from_address or "@" not in from_address:
        return None
    domain = from_address.rsplit("@", 1)[1].strip().lower().rstrip(">")
    if not domain or domain in _FREE_MAIL_DOMAINS:
        return None
    pattern = f"%From: %@{domain}%"
    cur.execute(
        """
        SELECT id,
               to_char(starts_at AT TIME ZONE 'Australia/Brisbane', 'HH24:MI') AS hhmm,
               starts_at::time <> '00:00'::time AS timed
        FROM personal.event
        WHERE id != %(exclude_id)s
          AND effective_date = %(eff)s
          AND status NOT IN ('cancelled', 'superseded')
          AND notes ILIKE %(pat)s
        ORDER BY created_at ASC
        """,
        {"exclude_id": exclude_id, "eff": effective_dt, "pat": pattern},
    )
    same_day = cur.fetchall()
    if not same_day:
        return None
    if time_str:
        for row in same_day:
            if row["timed"] and row["hhmm"] == time_str:
                return row["id"]
        return None
    if len(same_day) != 1:
        return None
    cur.execute(
        """
        SELECT count(*) AS n FROM personal.event
        WHERE status NOT IN ('cancelled', 'superseded')
          AND notes ILIKE %(pat)s
          AND effective_date BETWEEN %(eff)s - 30 AND %(eff)s + 30
        """,
        {"pat": pattern, "eff": effective_dt},
    )
    return same_day[0]["id"] if cur.fetchone()["n"] <= 3 else None


_DAY_SUFFIX = r'(?:st|nd|rd|th)'
_MONTH_WORD = r'(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?'
# Explicit day-of-month mentions: "the 21st", "21 September", "September 21",
# "21/09". Each yields (day, month-or-None, match span).
_EXPLICIT_DAY_RES = [
    re.compile(rf'\b(\d{{1,2}})\s*{_DAY_SUFFIX}?\s+(?:of\s+)?{_MONTH_WORD}', re.I),
    re.compile(rf'\b{_MONTH_WORD}\s+(\d{{1,2}}){_DAY_SUFFIX}?\b', re.I),
    re.compile(rf'\b(\d{{1,2}}){_DAY_SUFFIX}\b', re.I),
    re.compile(r'\b(\d{1,2})[/.](\d{1,2})(?:[/.]\d{2,4})?\b'),
]
_RELATIVE_DATE_RE = re.compile(
    r'\b(today|tonight|tomorrow|next (?:week|month)|this (?:week|weekend)|'
    r'monday|tuesday|wednesday|thursday|friday|saturday|sunday|'
    r'in \d+ (?:days?|weeks?|months?)|\+\s*\d+\s*(?:days?|weeks?))\b', re.I)
# A relative expression that names a day, as opposed to one that just means
# "now". "Next Tuesday" could be the date the model produced and cannot be
# checked from the text; "apply today" in a mailout could not.
_POINTS_AT_A_DAY = re.compile(
    r'\b(tomorrow|tonight|next (?:week|month|mon|tues|wednes|thurs|fri|satur|sun)'
    r'|this (?:week|weekend|coming)|'
    r'monday|tuesday|wednesday|thursday|friday|saturday|sunday|'
    r'in \d+ (?:days?|weeks?|months?)|\+\s*\d+\s*(?:days?|weeks?))\b', re.I)
_TIME_NEAR_RE = re.compile(r'\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b|\b(\d{1,2}):(\d{2})\b', re.I)


def _explicit_day_refs(text: str) -> list[tuple[int, int | None, tuple[int, int]]]:
    refs = []
    for i, rx in enumerate(_EXPLICIT_DAY_RES):
        for m in rx.finditer(text):
            try:
                if i == 0:
                    day, month = int(m.group(1)), _MONTHS[m.group(2)[:3].lower()]
                elif i == 1:
                    day, month = int(m.group(2)), _MONTHS[m.group(1)[:3].lower()]
                elif i == 2:
                    day, month = int(m.group(1)), None
                else:
                    day, month = int(m.group(1)), int(m.group(2))
            except (KeyError, ValueError):
                continue
            if 1 <= day <= 31 and (month is None or 1 <= month <= 12):
                refs.append((day, month, m.span()))
    return refs


def _correct_hallucinated_year(item: dict, body: str, anchor: str) -> None:
    """Pull a wildly-past date forward when the text never stated a year.

    School notices say "Thursday 22 October" and leave the year implied. With
    a weak anchor the model has filled in years as far back as 2020, putting a
    live event six years in the past where nothing will ever show it.

    Only acts when the body contains no 4-digit year at all — if the email
    states one, it is right and we are not.
    """
    date_str = item.get("date")
    if not date_str or re.search(r'\b(19|20)\d{2}\b', body[:4000]):
        return
    try:
        parsed = date.fromisoformat(date_str)
        anchor_date = date.fromisoformat(anchor[:10])
    except (TypeError, ValueError):
        return
    if (anchor_date - parsed).days <= 180:
        return
    for candidate_year in (anchor_date.year, anchor_date.year + 1):
        try:
            shifted = parsed.replace(year=candidate_year)
        except ValueError:
            continue
        if shifted >= anchor_date - timedelta(days=7):
            print(f"[decompose] year correction: '{item.get('title', '')[:40]}' "
                  f"{date_str} -> {shifted} (no year stated in the email)")
            item["date"] = shifted.isoformat()
            return


def _date_is_stated(item: dict, body: str) -> bool:
    """Does the email actually say the day this entry was given?

    _ground_event_date corrects a date the email contradicts, but says
    nothing about a date the email never mentions at all — and that one goes
    straight onto the real calendar as a confirmed appointment. It is how an
    expired application deadline and a show nobody booked came to sit among
    the family's real commitments: the model produced a plausible date and
    nothing asked where it came from.

    A date is taken as stated when the email names that day, when the entry
    is anchored to something else and derived by code, or when the email
    talks in relative terms this cannot check ("next Tuesday"). Everything
    left is a date the model supplied on its own.
    """
    date_str = item.get("date")
    if not date_str:
        return True                  # dateless entries are judged elsewhere
    if item.get("relative_to") or item.get("relative_offset_days"):
        return True                  # derived by code from an anchor
    try:
        when = date.fromisoformat(date_str)
    except ValueError:
        return True
    text = (body or "")[:6000]
    if _POINTS_AT_A_DAY.search(text):
        return True                  # unverifiable rather than unstated
    for day, month, _span in _explicit_day_refs(text):
        if day == when.day and (month is None or month == when.month):
            return True
    # Numeric forms a person writes, which _explicit_day_refs does not cover.
    for form in (when.strftime("%d/%m"), f"{when.day}/{when.month}",
                 when.isoformat(), when.strftime("%d-%m"),
                 when.strftime("%d.%m")):
        if form in text:
            return True
    return False


def _ground_event_date(item: dict, body: str) -> None:
    """Correct an LLM calendar date that disagrees with a day the email states.

    The 14b model will turn "Joe will meet you at 11:00am on the 21st" into
    date 2026-09-22 with no time. When the email names days explicitly and the
    LLM's day isn't one of them, snap to the single stated day within ±3 days
    (picking up an adjacent time like "11:00am" if the LLM dropped it).
    Left alone when the date is relative/derived, when the email mentions
    relative days ("next Tuesday") we can't verify, or when the evidence is
    ambiguous — this only fixes clear misreads, it never discards events.
    """
    date_str = item.get("date")
    if not date_str or item.get("relative_to") or item.get("relative_offset_days"):
        return
    try:
        llm_date = date.fromisoformat(date_str)
    except ValueError:
        return
    text = body[:4000]
    refs = _explicit_day_refs(text)
    if not refs:
        return
    if any(d == llm_date.day and (mo is None or mo == llm_date.month) for d, mo, _ in refs):
        return
    if _RELATIVE_DATE_RE.search(text):
        return
    nearby = {}
    for d, mo, span in refs:
        try:
            cand = date(llm_date.year, mo or llm_date.month, d)
        except ValueError:
            continue
        if abs((cand - llm_date).days) <= 3:
            nearby.setdefault(cand, span)
    if len(nearby) != 1:
        return
    (cand, span), = nearby.items()
    print(f"[decompose] date grounding: '{item.get('title', '')[:40]}' {date_str} → {cand} (stated in email)")
    item["date"] = cand.isoformat()
    if not item.get("time"):
        window = text[max(0, span[0] - 40):span[1] + 40]
        tm = _TIME_NEAR_RE.search(window)
        if tm:
            if tm.group(3):
                h, mi = int(tm.group(1)), int(tm.group(2) or 0)
                h = h % 12 + (12 if tm.group(3).lower() == "pm" else 0)
            else:
                h, mi = int(tm.group(4)), int(tm.group(5))
            if 0 <= h < 24 and 0 <= mi < 60:
                item["time"] = f"{h:02d}:{mi:02d}"


_FORWARD_NOISE = re.compile(r'^\s*((fw|fwd|re)\s*:\s*)+', re.I)


def _clean_event_title(title: str) -> str:
    """Strip forwarding noise. "Fw: Spooky Disco permission slip" is not a title."""
    cleaned = _FORWARD_NOISE.sub("", title or "").strip()
    return re.sub(r"\s{2,}", " ", cleaned) or (title or "").strip()


def _sender_names(email_meta: dict | None) -> tuple[str, ...]:
    """First names and the local part of the sender, for exclusion."""
    meta = email_meta or {}
    parts: list[str] = []
    for value in (meta.get("from_name"), meta.get("from_address")):
        if not value:
            continue
        local = str(value).split("@")[0]
        parts.extend(re.split(r"[.\s_\-]+", local))
    return tuple(p for p in parts if len(p) > 2)


def _is_sender_person(person_id: int, sender_names: tuple[str, ...]) -> bool:
    """Is this person only here because they sent the email?"""
    if not sender_names:
        return False
    try:
        with psycopg2.connect(DB_URL, cursor_factory=psycopg2.extras.RealDictCursor) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT name FROM personal.person WHERE id = %s", (person_id,))
                row = cur.fetchone()
        if not row:
            return False
        first = (row["name"] or "").split()[0].lower()
        return bool(first) and first in {n.lower() for n in sender_names}
    except Exception:
        return False


def _create_calendar_event(cur, item: dict, calendar_source: str, email_id: int,
                             ingestor_url: str, received_date: str = "",
                             title_to_event_id: dict | None = None,
                             pre_extracted_meeting_url: str | None = None,
                             email_meta: dict | None = None,
                             email_body: str = "") -> int | None:
    """Create a calendar event. Returns the new event id, or None on failure."""
    from .db import upsert_event
    title    = _clean_event_title(item.get("title", ""))
    detail   = item.get("detail", "")
    date_str = item.get("date")
    time_str = item.get("time")
    end_str  = item.get("end_date")
    location = item.get("location")
    # LLM-extracted URL takes precedence; pre-extracted regex URL is the fallback
    meeting_url = item.get("meeting_url") or pre_extracted_meeting_url
    relative_to     = item.get("relative_to")
    offset_days     = item.get("relative_offset_days")
    relative_anchor = item.get("relative_anchor")

    if not date_str:
        return None

    # Reject all-day events where the LLM defaulted to the email received date
    if not time_str and date_str == received_date[:10]:
        return None

    end_str = _sane_end_date(title, detail, date_str, end_str)

    try:
        if time_str:
            starts_at = datetime.fromisoformat(f"{date_str}T{time_str}:00+10:00")
            ends_at   = starts_at + timedelta(hours=1)
        else:
            starts_at = date.fromisoformat(date_str)
            ends_at   = date.fromisoformat(end_str) + timedelta(days=1) if end_str else None

        cal_id = f"decompose:{email_id}:{re.sub(r'[^a-z0-9]', '', title.lower()[:30])}:{date_str}"

        # Build notes with LLM detail + source provenance footer
        # Who this is about, most specific signal first: a named child, else a
        # class/year, else the whole school. Resolved BEFORE the write, because
        # the title and notes are part of what gets written — doing it
        # afterwards left "Primary Campus Spooky Disco" attributed to the
        # school itself, as though Varsity College were attending.
        sender_names = _sender_names(email_meta)
        # The body matters here: a school notice's title is often just
        # "Primary Campus Spooky Disco", and the school is named further down.
        # Deliberately excludes the model's `detail`: it is a paraphrase that
        # differs on every run, and when it happened to name a child the
        # whole-school notice flipped from "both children" to one of them —
        # twice, to different children. Who an event concerns is a fact about
        # the email, so read the email.
        # The whole body, not a slice: school notices name the school in the
        # footer, past any reasonable prefix, and a 2000-character window
        # missed it — so a whole-school notice looked like nobody's and fell
        # through to being pinned on one child by routine inheritance.
        audience_text = "\n".join([title, (email_body or "")[:20000]])
        audience = resolve_audience(
            audience_text, exclude_names=sender_names,
            sender_address=(email_meta or {}).get("from_address", ""))
        audience_note = ""
        people = audience["person_ids"]
        if len(people) == 1:
            audience_person_id = people[0]
        elif len(people) > 1:
            # More than one child is covered, whether the notice named their
            # classes or just the school. Pinning it on the first of them was
            # how a whole-school disco became Olivia's (and, on another run,
            # Elliana's), so name them all and attribute it to neither.
            audience_person_id = None
            who = " & ".join(audience["names"])
            if who and who.lower() not in title.lower():
                title = f"{who} {title}"
            audience_note = f"Applies to: {', '.join(audience['names'])}"
        else:
            audience_person_id = _resolve_person_id(f"{title} {detail}")
            # Don't let the sender become the subject of their own forward.
            if audience_person_id and _is_sender_person(audience_person_id, sender_names):
                audience_person_id = None

        notes_parts = [audience_note] if audience_note else []
        notes_parts += [detail[:500]] if detail else []
        if email_meta:
            src_lines = []
            if email_meta.get("account_email"):
                src_lines.append(f"Source: {email_meta['account_email']}")
            if email_meta.get("from_address"):
                src_lines.append(f"From: {email_meta['from_address']}")
            if email_meta.get("received_at"):
                src_lines.append(f"Received: {str(email_meta['received_at'])[:10]}")
            if src_lines:
                notes_parts.append("\n".join(src_lines))
        notes = "\n\n".join(notes_parts)

        event_id = upsert_event(
            title=title,
            starts_at=starts_at,
            ends_at=ends_at,
            event_type="inferred",
            calendar_source=calendar_source,
            calendar_event_id=cal_id,
            notes=notes,
            ingestor_url=ingestor_url or None,
            location=location,
        )

        if not event_id:
            return None

        effective_dt = date.fromisoformat(date_str)
        dup_of = (_find_similar_existing_event(cur, title, effective_dt, exclude_id=event_id)
                  or _find_same_sender_event(cur, (email_meta or {}).get("from_address"),
                                             effective_dt, time_str, exclude_id=event_id))
        if dup_of:
            cur.execute(
                "UPDATE personal.event SET status = 'superseded', superseded_by_event_id = %s WHERE id = %s",
                (dup_of, event_id),
            )
            # A follow-up about the same meeting often carries the newest
            # logistics (Zoom link, venue) — keep them on the surviving event
            if meeting_url or location:
                cur.execute(
                    """UPDATE personal.event
                       SET meeting_url = COALESCE(%s, meeting_url),
                           location    = COALESCE(%s, location)
                       WHERE id = %s""",
                    (meeting_url, location, dup_of),
                )
            print(f"[decompose] '{title[:40]!r}' on {date_str} duplicates existing event {dup_of} — superseded {event_id}")
            if title_to_event_id is not None:
                title_to_event_id[title.lower().strip()] = dup_of
            return dup_of

        # Stage 2: set provenance/status and attempt slot override
        event_type   = item.get("event_type", "inferred").upper()

        # Audience was resolved before the write (see above), so the title and
        # notes already carry it.
        person_id = audience_person_id

        # Resolve routine asset by name/synonym match — the only other route to
        # this (slot_key override in _supersede_placeholder below) requires
        # landing on the exact date of a generated placeholder, which
        # informational/schedule emails ("Beginner Strings Blue - Term 3",
        # "Melodies Choir - Upcoming Performances") usually never do.
        routine_asset_id, routine_person_id = _resolve_routine_asset(f"{title} {detail}", person_id)
        # An event whose text names no person ("Gold Coast Eisteddfod" alone
        # says nothing about who's attending) inherits one from the routine —
        # every event should trace back to a person/entity/property, not float
        # unattached.
        #
        # Except at entity level: a school-wide notice deliberately belongs to
        # no single child, and inheriting one from a matched routine quietly
        # re-pinned the whole-school disco onto Olivia, which is the thing the
        # audience resolution exists to prevent.
        if len(audience["person_ids"]) < 2:
            person_id = person_id or routine_person_id

        # Classify incoming event
        from .slot_classify import classify as _classify_slot
        slot_class, blocks_person, rank = _classify_slot(event_type)
        slot_key = f"{person_id}:{effective_dt}:{slot_class}" if person_id else None
        needs_review = False

        # Update event with provenance/status and slot fields.
        # Status stays 'confirmed' — events go to GCal regardless of whether we resolved
        # a person (concerts, family events, etc. have no person but are still valid).
        # Exception: a show we were merely advertised goes in suspended, which
        # the calendar writer routes to Tentative with the reason attached.
        _sender = (email_meta or {}).get("from_address") or ""
        if _is_unbooked_promo(title, detail, email_body or ""):
            ev_status, susp_reason = "suspended", "advertised show — no booking held"
            print(f"[decompose] '{title[:40]}' looks advertised, not booked — routing to Tentative")
        elif is_tentative_sender(_sender):
            # An invitation states a real date, so every test for "did the
            # email actually say when" passes and the entry lands on the
            # family calendar as though attendance were settled. For a
            # provider who sends a session every week or two, that is how a
            # calendar fills with things nobody agreed to go to.
            ev_status = "suspended"
            susp_reason = f"invitation from {_sender} — nothing booked"
            print(f"[decompose] '{title[:40]}' is an invitation from {_sender} — "
                  f"routing to Tentative")
        elif not _date_is_stated(item, email_body or ""):
            # The third destination. The gate used to be binary — a confident
            # entry on the real calendar, or nothing — so a date the model
            # invented was indistinguishable from one the email stated. This
            # is the case for Tentative: keep it, mark why, and let a person
            # decide rather than either asserting it or losing it.
            ev_status = "suspended"
            susp_reason = f"date {date_str} is not stated in the email"
            print(f"[decompose] '{title[:40]}' — {date_str} not found in the "
                  f"email, routing to Tentative")
        else:
            ev_status, susp_reason = "confirmed", None
        # When the audience resolved, it is authoritative: overwrite rather
        # than COALESCE, and correct the title too. upsert_event matches an
        # existing row by calendar_event_id and leaves its title and person
        # alone, so without this a row written before the audience was
        # understood keeps its wrong attribution through every re-run — the
        # school disco stayed pinned on "Varsity College" no matter how many
        # times it was re-decomposed.
        audience_resolved = audience["level"] is not None
        cur.execute("""
            UPDATE personal.event
            SET provenance      = 'email',
                status          = %s,
                suspended_reason = %s,
                slot_key        = %s,
                slot_class      = %s,
                blocks_person   = %s,
                precedence_rank = %s,
                person_id       = CASE WHEN %s THEN %s ELSE COALESCE(person_id, %s) END,
                asset_id        = COALESCE(asset_id, %s),
                occurrence_date = %s,
                title           = %s,
                notes           = %s
            WHERE id = %s
        """, (ev_status, susp_reason, slot_key, slot_class, blocks_person, rank,
              audience_resolved, person_id, person_id,
              routine_asset_id, effective_dt, title, notes, event_id))
        if routine_asset_id:
            print(f"[decompose] linked event {event_id} ({title[:40]!r}) to routine asset {routine_asset_id}")

        # Attempt override: supersede a generated placeholder in the same slot
        if slot_key and event_type not in _CONTEXT_TYPES:
            superseded_row = _supersede_placeholder(cur, slot_key, event_id, rank)
            if superseded_row:
                print(f"[decompose] overrode generated placeholder for slot {slot_key}")
                if superseded_row.get("gen_asset_id"):
                    _enrich_asset_from_confirmed(cur, superseded_row["gen_asset_id"], item, event_id)

        # Store meeting_url, location, and relative dependency
        if meeting_url or location or relative_to or offset_days or relative_anchor:
            parent_id = (title_to_event_id or {}).get(relative_to.lower().strip()) if relative_to else None
            cur.execute(
                """UPDATE personal.event
                   SET parent_event_id = %s,
                       relative_offset_days = %s,
                       relative_anchor = %s,
                       meeting_url = COALESCE(%s, meeting_url),
                       location    = COALESCE(%s, location)
                   WHERE id = %s""",
                (parent_id, offset_days, relative_anchor, meeting_url, location, event_id),
            )

        if title_to_event_id is not None:
            title_to_event_id[title.lower().strip()] = event_id

        return event_id
    except Exception as e:
        print(f"[decompose] calendar event failed for '{title}': {e!r}")
        traceback.print_exc()
        return None


_PLACEHOLDER_PATTERNS = re.compile(
    r'\b(123\s*main|example\.com|123456789|bsb\s*:\s*123|acct?\s*:\s*123|'
    r'your\s+(name|address|bsb|account)|placeholder|lorem\s+ipsum|'
    r'xx+|00000|11111|99999)\b',
    re.IGNORECASE,
)


def _looks_fabricated(item: dict) -> bool:
    """Return True if a payment item contains hallucinated placeholder values."""
    check_fields = [
        item.get("biller", ""),
        item.get("reference", ""),
        item.get("detail", ""),
        item.get("amount", ""),
    ]
    combined = " ".join(str(f) for f in check_fields if f)
    return bool(_PLACEHOLDER_PATTERNS.search(combined))


def _create_payment_note(cur, item: dict, email_id: int, received_at=None) -> None:
    """Create a financial_doc note so bill_calendar picks it up."""
    if _looks_fabricated(item):
        print(f"[decompose] rejected fabricated payment item: {item.get('title', '')}")
        return
    biller  = item.get("biller") or item.get("title", "Unknown")
    amount  = item.get("amount") or ""
    ref     = item.get("reference") or ""
    detail  = item.get("detail", "")
    date_s  = item.get("date", "")

    body_parts = [f"Biller: {biller}"]
    if amount:
        body_parts.append(f"Amount: {amount}")
    if date_s:
        body_parts.append(f"Due: {date_s}")
    if ref:
        body_parts.append(f"Reference: {ref}")
    if detail:
        body_parts.append(f"\n{detail}")

    cur.execute(
        """
        INSERT INTO personal.note (source, body, item_type, source_email_id, document_date)
        VALUES ('financial_doc', %s, 'payment', %s, %s)
        ON CONFLICT DO NOTHING
        RETURNING id
        """,
        ("\n".join(body_parts), email_id, _doc_date(received_at)),
    )


def _fetch_attachment_text_for_email(account: dict, provider_msg_id: str) -> str:
    """
    Fetch attachment bytes from any email with no text body, then POST to the
    ingestor's /ingest/extract endpoint (which has Tesseract OCR) to get text.
    Handles both Gmail and Outlook.
    """
    import base64
    try:
        provider = account.get("provider", "")
        if provider == "outlook":
            from .financial_processor import _outlook_attachments
            attachments, _ = _outlook_attachments(account, provider_msg_id)
        elif provider == "gmail":
            from .financial_processor import _gmail_attachments
            attachments, _ = _gmail_attachments(account, provider_msg_id)
        else:
            return ""

        parts = []
        for fname, data in attachments:
            try:
                resp = req.post(
                    f"{INGESTOR_URL}/ingest/extract",
                    json={"content_b64": base64.b64encode(data).decode(), "filename": fname},
                    timeout=60,
                )
                text = resp.json().get("text", "") if resp.ok else ""
                if text.strip():
                    parts.append(text)
            except Exception as ex:
                print(f"[decompose] ingestor extract failed for {fname}: {ex}")
        return "\n\n".join(parts).replace("\x00", "")
    except Exception as e:
        print(f"[decompose] attachment fetch failed for {provider_msg_id}: {e}")
        return ""


def _store_note_body(email_id: int, body: str) -> int:
    """Insert a note for the given email body text and link it to the email. Returns note id."""
    with psycopg2.connect(DB_URL, cursor_factory=psycopg2.extras.RealDictCursor) as c:
        with c.cursor() as cur:
            cur.execute(
                """
                INSERT INTO personal.note (source, body, item_type, source_email_id)
                VALUES ('email_attachment', %s, 'observation', %s)
                RETURNING id
                """,
                (body, email_id),
            )
            note_id = cur.fetchone()["id"]
            cur.execute(
                "UPDATE personal.email_message SET note_id = %s WHERE id = %s",
                (note_id, email_id),
            )
        c.commit()
    return note_id


def _finish_decompose(email_id: int, reason: str | None = None) -> None:
    """Mark an email done, recording why if it was never extracted."""
    try:
        with psycopg2.connect(DB_URL) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """UPDATE personal.email_message
                          SET email_decomposed = true,
                              ingest_error = COALESCE(%s, ingest_error)
                        WHERE id = %s""",
                    (f"decompose skipped: {reason}" if reason else None, email_id),
                )
            conn.commit()
    except Exception as e:
        print(f"[decompose] could not mark email {email_id} done: {e}")


def _note_failed_attempt(email_id: int, error: str) -> bool:
    """Count an attempt where the model ran. Returns True if we're giving up.

    Retrying an email whose extraction reliably times out costs the full
    timeout of exclusive GPU time every cycle, forever — two emails doing this
    were enough to starve everything else on the box.
    """
    try:
        with psycopg2.connect(DB_URL, cursor_factory=psycopg2.extras.RealDictCursor) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """UPDATE personal.email_message
                          SET decompose_attempts = decompose_attempts + 1
                        WHERE id = %s
                    RETURNING decompose_attempts""",
                    (email_id,),
                )
                row = cur.fetchone()
                attempts = row["decompose_attempts"] if row else 0
                give_up = attempts >= DECOMPOSE_MAX_ATTEMPTS
                if give_up:
                    cur.execute(
                        """UPDATE personal.email_message
                              SET email_decomposed = true,
                                  ingest_error = %s
                            WHERE id = %s""",
                        (f"decompose abandoned after {attempts} attempts: {error[:160]}", email_id),
                    )
            conn.commit()
        if give_up:
            print(f"[decompose] email {email_id} abandoned after {attempts} failed attempts "
                  f"— it will not be retried again")
        else:
            print(f"[decompose] email {email_id} attempt {attempts}/{DECOMPOSE_MAX_ATTEMPTS} failed")
        return give_up
    except Exception as e:
        print(f"[decompose] could not record attempt for email {email_id}: {e}")
        return False


def _process_one_email(email: dict, accounts: list[dict], calendar_source: str) -> list[int]:
    """
    Decompose a single already-fetched email row (as returned by the SELECT in
    decompose_emails / decompose_email_by_id) into notes/events. Returns the ids
    of any personal.event rows created (via calendar_event items) — empty list
    if nothing was created or the email failed to process.

    Never raises — mirrors decompose_emails' original per-email try/except so
    one bad email doesn't take down a batch run.
    """
    email_id     = email["id"]
    subject      = email["subject"] or ""
    body         = email["note_body"] or ""
    # Every relative date in the prompt resolves against this. A forwarded
    # email can arrive with no received_at, and an empty anchor is how
    # "Thursday 22 October" became 22 October *2020* — the model had nothing
    # to count from and invented a year. Fall back to when we ingested it,
    # then to today, so the anchor is never blank.
    received_at  = str(email.get("received_at") or email.get("ingest_at")
                       or date.today().isoformat())
    account_id   = email["account_id"]
    provider_id  = email["provider_msg_id"] or ""
    acct         = next((a for a in accounts if a["id"] == account_id), None)
    email_meta   = {
        "account_email": acct["email_address"] if acct else None,
        "from_address":  email.get("from_address") or email.get("from_name"),
        "received_at":   email["received_at"],
    }

    # 4d — is this email a reply to a drafted investigation follow-up?
    # Independent of decomposition below: runs whether or not the LLM
    # extracts any items, and regardless of body/attachment presence.
    try:
        with psycopg2.connect(DB_URL) as rconn:
            with rconn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as rcur:
                _check_investigation_reply(rcur, acct, provider_id, email.get("thread_id"), body)
            rconn.commit()
    except Exception as e:
        print(f"[decompose] investigation-reply check failed for email {email_id}: {e}")

    # If no body text and email has no note, try extracting text from attachments (any provider)
    if not body.strip() and not email["note_id"] and provider_id:
        acct = next((a for a in accounts if a["id"] == account_id), None)
        if acct:
            att_text = _fetch_attachment_text_for_email(acct, provider_id)
            att_text = att_text.replace("\x00", "")  # Postgres rejects NUL bytes
            if att_text.strip():
                print(f"[decompose] extracted {len(att_text)} chars from attachments for email {email_id}")
                _store_note_body(email_id, att_text)
                body = att_text

    # Nothing to read means nothing to extract. These used to go to the model
    # anyway — three "Statement Notification" emails with empty bodies were
    # re-sent every cycle — and an empty prompt invites a long, useless answer.
    if not body.strip():
        print(f"[decompose] email {email_id} '{subject[:40]}' has no body or attachment text "
              f"— nothing to extract")
        _finish_decompose(email_id, reason="no body to extract from")
        return []

    title_to_event_id: dict = {}
    try:
        # Pre-extract meeting URL from raw body before truncation — used as fallback
        # if the LLM misses it or the link is buried below the 3000-char prompt window.
        pre_meeting_url = _extract_meeting_url(body)

        # Cheap gate before the expensive pass: most of what reaches here has
        # nothing to diarise, and extraction costs 30-50s of exclusive GPU.
        if not _worth_extracting(subject, body, email.get("from_address") or ""):
            print(f"[decompose] '{subject[:50]}' has nothing to diarise — skipping extraction")
            _finish_decompose(email_id, reason="no calendar/record content")
            return []

        items = _extract_items(subject, body, received_at,
                               email.get("from_address") or "")

        if items:
            print(f"[decompose] '{subject[:60]}': {len(items)} item(s)")
            if pre_meeting_url:
                print(f"[decompose] pre-extracted meeting URL: {pre_meeting_url[:80]}")

        # Process each item in its own transaction so wconn locks release between
        # items — prevents self-deadlock when upsert_event (second connection) dedup-
        # checks a row that wconn already holds a lock on from a previous item.
        for item in items:
            itype = item.get("type")
            title = item.get("title", "")
            detail = item.get("detail", "")

            if itype == "calendar_event":
                _ground_event_date(item, body)
                _correct_hallucinated_year(item, body, received_at)
                # A meeting dated before the email arrived already happened
                # ("thanks for your time on Zoom yesterday") — it's a record,
                # not something to put in the calendar
                if item.get("date") and received_at and item["date"] < received_at[:10]:
                    print(f"[decompose] '{title[:40]}' dated {item['date']} is before the email "
                          f"({received_at[:10]}) — keeping as observation, not an event")
                    itype = "observation"

            # A bill that came through as a job to do belongs in the money
            # pipeline, not on the family's task list.
            if itype == "task" and _looks_like_a_bill(title, detail):
                print(f"[decompose] '{title[:40]}' names an amount and asks for "
                      f"payment — recording as a bill, not a task")
                itype = "payment"

            with psycopg2.connect(DB_URL) as wconn:
                with wconn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as wcur:
                    if itype == "calendar_event":
                        _create_calendar_event(wcur, item, calendar_source,
                                                email_id, INGESTOR_URL,
                                                received_date=received_at,
                                                title_to_event_id=title_to_event_id,
                                                pre_extracted_meeting_url=pre_meeting_url,
                                                email_meta=email_meta,
                                                email_body=body)

                    elif itype == "payment":
                        _create_payment_note(wcur, item, email_id, received_at)

                    elif itype == "observation":
                        _create_note(wcur, email_id, title, detail, itype, [], received_at)

                    elif itype == "task":
                        if _is_boilerplate_task(title, detail):
                            print(f"[decompose] '{title[:50]}' is mailing-list "
                                  f"boilerplate, not a job — dropped")
                            continue
                        not_job = _not_a_job(title, detail, item.get("date"))
                        if not_job:
                            print(f"[decompose] '{title[:50]}' is {not_job} "
                                  f"— dropped")
                            continue
                        # Say the job, not that a reminder about it is wanted.
                        title = _plain_job_title(title)
                        task_event_id = _create_task_event(wcur, email_id, title, detail,
                                                            item.get("date"))
                        # Tie it to the appointment it is about, so the job and
                        # the thing it is for can find each other.
                        _link_task_to_event(wcur, task_event_id, title, detail,
                                            title_to_event_id)
                        # Increment 4, 4b — does this task concern an existing
                        # Product with a documented knowledge gap (e.g. no
                        # warranty on file)? Same transaction/connection as
                        # the event write above.
                        _check_product_investigation(wcur, email_id, acct, provider_id, title, detail)
                wconn.commit()

        with psycopg2.connect(DB_URL) as wconn:
            with wconn.cursor() as wcur:
                wcur.execute(
                    """UPDATE personal.email_message
                          SET email_decomposed = true, decompose_attempts = 0
                        WHERE id = %s""",
                    (email_id,),
                )
            wconn.commit()

        return list(title_to_event_id.values())

    except Exception as e:
        err_str = str(e).lower()
        # Network/API errors — leave email_decomposed = false so it retries next cycle
        is_transient = isinstance(e, DecomposeUnavailable) or any(x in err_str for x in (
            "name or service not known", "unable to find the server",
            "nameresolutionerror", "connectionerror", "connection reset",
            "timeout", "timed out", "max retries",
        ))
        print(f"[decompose] {'transient failure, will retry' if is_transient else 'failed'} "
              f"for email {email_id} '{subject[:40]}': {e!r}")
        traceback.print_exc()
        # An attempt that actually used the GPU counts against the budget, so a
        # permanently-failing email stops being retried. An outage does not.
        if is_transient and getattr(e, "spent_capacity", False):
            if _note_failed_attempt(email_id, str(e)):
                return list(title_to_event_id.values())
        if not is_transient:
            # Only mark done for non-network failures (parse errors, malformed content)
            try:
                with psycopg2.connect(DB_URL) as ec:
                    with ec.cursor() as ecur:
                        ecur.execute(
                            "UPDATE personal.email_message SET email_decomposed = true WHERE id = %s",
                            (email_id,),
                        )
                    ec.commit()
            except Exception:
                pass
        return list(title_to_event_id.values())


def decompose_email_by_id(email_id: int, accounts: list[dict]) -> list[int]:
    """
    Targeted decompose for item_review — processes exactly one email regardless
    of its received_at/category/backlog position, so a just-recovered (possibly
    months-old) email is handled immediately instead of waiting behind the
    normal batch ordering. Returns ids of any personal.event rows created.
    """
    calendar_source = "email:decompose"
    with psycopg2.connect(DB_URL, cursor_factory=psycopg2.extras.RealDictCursor) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT em.id, em.subject, em.from_address, em.received_at,
                       em.account_id, em.provider_msg_id, em.note_id, em.thread_id,
                       n.body AS note_body
                FROM   personal.email_message em
                LEFT   JOIN personal.note n ON n.id = em.note_id
                WHERE  em.id = %s
                """,
                (email_id,),
            )
            email = cur.fetchone()

    if not email:
        return []
    return _process_one_email(email, accounts, calendar_source)


def decompose_emails(accounts: list[dict]) -> int:
    """
    Process a batch of ingested emails that haven't been decomposed yet.
    Returns number of emails processed.
    """
    # Extraction is the most expensive thing this service asks of the GPU, and
    # at 100% GPU this host drops its network connection. If the model is
    # already backed up, wait for the next cycle instead of adding to it —
    # nothing is lost, the emails stay queued.
    if inference_busy():
        print("[decompose] inference server is backed up — deferring this batch")
        return 0

    gmail_acct = next((a for a in accounts if a["provider"] == "gmail"), None)
    # Use a neutral source so appointment_updater picks these up and writes them to GCal.
    # (gmail:... source is skipped by the updater as it assumes those events already exist in GCal)
    calendar_source = "email:decompose"

    with psycopg2.connect(DB_URL, cursor_factory=psycopg2.extras.RealDictCursor) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT em.id, em.subject, em.from_address, em.received_at,
                       em.account_id, em.provider_msg_id, em.note_id, em.thread_id,
                       n.body AS note_body
                FROM   personal.email_message em
                LEFT   JOIN personal.note n ON n.id = em.note_id
                WHERE  em.email_decomposed = false
                  AND  em.ingest_status = 'ingested'
                  AND  em.category NOT IN ('junk', 'marketing', 'newsletter', 'notification')
                  -- Outlook/Exchange meeting-response auto-notifications (Declined:/Accepted:/
                  -- Tentative:/Canceled:) carry no new information to extract — they're RSVP
                  -- echoes of an existing calendar invite. A single recurring meeting set decades
                  -- into the future can generate hundreds of these, one per occurrence, each
                  -- burning a full LLM call for nothing. Filter at the SQL level so they never
                  -- reach the LLM at all — the same discipline as the junk/marketing exclusion.
                  AND  em.subject !~* '^(declined|accepted|tentative|cancel+ed):'
                ORDER  BY
                  -- Recent emails (< 48 h) always surface first — prevents new activity
                  -- dates being starved by the historical backlog
                  CASE WHEN em.received_at > now() - INTERVAL '48 hours' THEN 0 ELSE 1 END,
                  -- Within each recency band, time-sensitive categories come first
                  CASE WHEN em.category IN ('finance', 'health', 'medical', 'ndis',
                                            'insurance', 'legal', 'school') THEN 0 ELSE 1 END,
                  em.received_at DESC
                LIMIT  %s
                """,
                (_BATCH,),
            )
            emails = list(cur.fetchall())

    if not emails:
        return 0

    print(f"[decompose] processing {len(emails)} email(s)")
    processed = 0

    for email in emails:
        _process_one_email(email, accounts, calendar_source)
        processed += 1

    return processed
