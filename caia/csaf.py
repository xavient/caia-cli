"""Cisco's published per-advisory advisory documents (CSAF) — the two scope statements only.

The third external interface this tool depends on, after the PSIRT advisory API (`psirt`) and the
bundle page (`erp`). Standard library only.

**This document is a bounded source, not an authority.** It may supply exactly two values — an
advisory's `Vulnerable Products` statement and its `Products Confirmed Not Vulnerable` statement —
plus its own identity (to prove the right document was read) and its revision (so a reader can tell
which version they are looking at). It may supply nothing else: not a title, severity, score, CVE,
publication date, fixing release, affected platform, or product tree, every one of which it also
carries and the advisory API already owns. A disagreement with the API is resolved in the API's
favour without exception (constitution 3.3.1, Technology & Data Constraints -> Advisory scope
statements; see contracts/csaf-access.md).

That boundary is why `statements()` reads two note titles and stops. There is deliberately no code
here to read the others, for the same reason `erp` has no code to read the bundle page's other
columns: the cheapest way to keep a rule is to leave no route to breaking it.

**Nothing here decides anything.** A scope statement is context for a human reader. It never becomes
a verdict, never enters a count, and never narrows a row's population. Constitution IV's
error-versus-undecided rule is satisfied without raising: `UNREACHABLE` ("we could not ask") and
`NO_CONTENT` ("we asked and Cisco published nothing") are separate causes, which is a finer
distinction than an exception could carry, and a retrieval failure leaves every verdict untouched.

Four behaviours are load-bearing and were established against the live source on 2026-07-28 rather
than from documentation:

* **A missing document is served as HTTP 200 with a zero-length body**, and the content type declares
  a generic download rather than JSON. Neither signal detects absence, so classification comes from
  the body alone.
* **Only the `document` object is read.** It is the first top-level key in all 25 documents examined
  and holds both the notes and the tracking identity, while `product_tree` behind it accounts for the
  rest of a payload that reaches 1.8 MB. Reading just `document` transferred 3.4% of the bytes.
* **The buffer is decoded strictly.** Decoding a partially-read buffer with `errors="ignore"` would
  silently drop a multi-byte character split across a chunk boundary — corrupting the very text this
  module exists to reproduce faithfully. A `UnicodeDecodeError` means "read more", not "give up".
* **Structure is carried by whitespace.** Paragraphs are blank-line separated, lists are one item per
  line with no blank between them, and sub-headings are marked *only* by two or more leading spaces.
  Collapsing whitespace destroys all three, turning four named products into one sentence.

Nothing about any device is sent. The request is unauthenticated, carries no credentials, and the
only value that leaves the machine is the advisory identifier already inside the URL the advisory API
supplied (Constitution V).
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request

HOST = "sec.cloudapps.cisco.com"

# Titles as Cisco publishes them. Present in 29 of 29 documents examined, under exactly these
# strings; selection is by title and never by position, because the surrounding notes vary.
VULNERABLE_TITLE = "Vulnerable Products"
NOT_VULNERABLE_TITLE = "Products Confirmed Not Vulnerable"

# Short by design: retrieval accompanies work already paid for, so a stalled document must fail fast
# and cheaply rather than hold up the rest of the bundle (FR-039).
DEFAULT_TIMEOUT = 15

# FR-046. Cisco publishes no request allowance for this host, so none is assumed — but the advisory
# API's ~2.1 s interval exists to satisfy a published per-minute quota this host does not have, and
# applying it would push 25 retrievals past 50 s and breach FR-039's budget. 200 ms sits inside the
# specified 150–250 ms band: 24 gaps cost ~5 s on top of ~9 s of requests, about 19% of a 72 s run.
COURTESY_DELAY = 0.2

# Read granularity, and the point at which we stop trying to be clever. `document` completed within
# 11,464–29,591 bytes across the reference bundle, so 512 KB is a wide margin; beyond it we read the
# whole body rather than risk looping.
CHUNK_BYTES = 16 * 1024
BUFFER_CAP = 512 * 1024

# --------------------------------------------------------------------------- #
# Unavailability causes — a closed set (FR-045)
# --------------------------------------------------------------------------- #
# Every unavailable statement resolves to exactly one of these. The set is closed so that a new
# failure mode cannot render as a blank cell: anything unclassifiable becomes UNREADABLE, never
# nothing. A blank cell reads as "Cisco affects no products", which is the claim Principle IV
# forbids the report from making by accident.
UNREACHABLE = "unreachable"
NO_CONTENT = "no-content"
UNREADABLE = "unreadable"
IDENTITY_MISMATCH = "identity-mismatch"
NOT_REACHED = "not-reached"

CAUSES = (UNREACHABLE, NO_CONTENT, UNREADABLE, IDENTITY_MISMATCH, NOT_REACHED)


class CsafError(Exception):
    """Base class. A retrieval failure never becomes an absence of affected products."""


class CsafUnreachableError(CsafError):
    """Cisco could not be reached (DNS, TCP, TLS, proxy, timeout, HTTP error). Retryable once."""


class CsafUnreadableError(CsafError):
    """A response arrived but no `document` object could be read from it. Not retryable."""


class CsafEmptyError(CsafError):
    """The response body was empty — how Cisco serves a document that does not exist."""


# --------------------------------------------------------------------------- #
# Text model
# --------------------------------------------------------------------------- #
class Block:
    """One line of a statement, classified. The unit that makes structure testable without HTML.

    `kind` is `heading`, `text`, or `break`. Line breaks between consecutive `text` blocks are
    significant: they are what distinguishes a one-item-per-line product list from a wrapped
    paragraph (FR-017).
    """

    __slots__ = ("kind", "text")

    HEADING = "heading"
    TEXT = "text"
    BREAK = "break"

    def __init__(self, kind, text=""):
        self.kind = kind
        self.text = text

    def __eq__(self, other):
        return (isinstance(other, Block)
                and self.kind == other.kind and self.text == other.text)

    def __hash__(self):
        return hash((self.kind, self.text))

    def __repr__(self):  # pragma: no cover - debugging aid
        return f"Block({self.kind!r}, {self.text[:40]!r})"


class ScopeStatement:
    """One of the two statements, as the report will present it.

    Exactly one of `blocks` (non-empty) and `unavailable` (a cause) is set — never both, never
    neither. That invariant is what makes "never silently blank" (FR-026) structural rather than a
    rendering convention a future edit could forget.
    """

    __slots__ = ("title", "blocks", "unavailable")

    def __init__(self, title, blocks=(), unavailable=""):
        if bool(blocks) == bool(unavailable):
            raise ValueError(
                "a ScopeStatement carries either blocks or an unavailable cause, never both or "
                f"neither (title={title!r}, blocks={len(blocks)}, unavailable={unavailable!r})")
        if unavailable and unavailable not in CAUSES:
            raise ValueError(f"{unavailable!r} is not one of the closed cause set {CAUSES}")
        self.title = title
        self.blocks = tuple(blocks)
        self.unavailable = unavailable

    @property
    def available(self):
        return not self.unavailable

    def text(self):
        """The statement as plain text, for tests and for anything that is not HTML."""
        return "\n".join("" if b.kind == Block.BREAK else b.text for b in self.blocks)

    def __repr__(self):  # pragma: no cover - debugging aid
        state = self.unavailable or f"{len(self.blocks)} blocks"
        return f"ScopeStatement({self.title!r}, {state})"


class AdvisoryScope:
    """Both statements for one advisory, plus what proves where they came from."""

    __slots__ = ("advisory_id", "vulnerable", "not_vulnerable", "revision")

    def __init__(self, advisory_id, vulnerable, not_vulnerable, revision=""):
        self.advisory_id = advisory_id
        self.vulnerable = vulnerable
        self.not_vulnerable = not_vulnerable
        self.revision = revision

    @property
    def statements(self):
        return (self.vulnerable, self.not_vulnerable)

    @property
    def fully_available(self):
        return all(s.available for s in self.statements)

    def __repr__(self):  # pragma: no cover - debugging aid
        return (f"AdvisoryScope({self.advisory_id!r}, "
                f"vulnerable={self.vulnerable!r}, not_vulnerable={self.not_vulnerable!r})")


def unavailable_scope(advisory_id, cause):
    """Both statements unavailable for the same reason. Never a blank pair."""
    return AdvisoryScope(
        advisory_id,
        ScopeStatement(VULNERABLE_TITLE, unavailable=cause),
        ScopeStatement(NOT_VULNERABLE_TITLE, unavailable=cause))


# --------------------------------------------------------------------------- #
# The two permitted normalisations (FR-013, FR-014, FR-015)
# --------------------------------------------------------------------------- #
# This set is CLOSED. Anything that alters Cisco's text and is not one of these two is a defect, not
# a refinement — the constitution requires a test per normalisation plus a test asserting no other
# alteration occurs, precisely because "we tidied it slightly" is how a security advisory gets
# silently edited.

# Normalisation 1 (FR-014): Cisco embeds link targets inline as `Text ["target"]`, where the target
# is either an intra-advisory anchor (`#fs`) or an external URL. Present in 25 of 25.
_LINK_MARKUP = re.compile(r'\s*\["[^"]*"\]')

# Normalisation 2 (FR-015): a sentence whose entire content directs the reader to another section of
# *this* advisory. Requiring the `["#…"]` anchor is what keeps this narrow: it drops the 31 purely
# navigational sentences in the reference bundle and keeps all 25 substantive ones that merely name a
# section, such as "Only products listed in the Vulnerable Products section … are known to be
# affected". Those 25 look almost identical to a careless pattern, and dropping them would delete a
# claim about which products are affected.
_NAVIGATIONAL = re.compile(
    r'^(?:For information about[^.]*|For more information[^.]*),?\s*'
    r'see the [^.]*\["#[^"]*"\][^.]*section of this advisory\.$')

_SENTENCE_SPLIT = re.compile(r'(?<=\.)\s+')

# A sub-heading is marked only by leading indentation — there is no other signal in the format.
_INDENTED = re.compile(r'^ {2,}\S')


def strip_link_markup(text):
    """Normalisation 1: remove `["target"]`, keep the link text (FR-014)."""
    return _LINK_MARKUP.sub("", text)


def drop_navigational(text):
    """Normalisation 2: remove sentences that only point at another section (FR-015).

    Sentence-scoped rather than paragraph-scoped: 13 of 25 advisories weave these directions between
    real content, so dropping whole paragraphs would take substance with them.
    """
    kept = [s for s in _SENTENCE_SPLIT.split(text.strip())
            if not _NAVIGATIONAL.match(s.strip())]
    return " ".join(kept)


def _normalise_line(line):
    """Both normalisations, in order. Navigational sentences are matched *before* link markup is
    removed, because the anchor is what identifies them."""
    return strip_link_markup(drop_navigational(line)).strip()


def parse_blocks(text, normalise=True):
    """Split a statement into classified `Block`s, preserving Cisco's structure (FR-017).

    Line-oriented on purpose. Every line survives as its own block, so a product list written one
    item per line stays one item per line; blank lines become `break` blocks with runs collapsed.
    """
    blocks = []
    for line in str(text or "").split("\r\n"):
        heading = bool(_INDENTED.match(line))
        body = _normalise_line(line) if normalise else line.strip()
        if not body:
            if blocks and blocks[-1].kind != Block.BREAK:
                blocks.append(Block(Block.BREAK))
            continue
        blocks.append(Block(Block.HEADING if heading else Block.TEXT, body))
    while blocks and blocks[-1].kind == Block.BREAK:
        blocks.pop()
    return tuple(blocks)


def statement(title, text):
    """Build a `ScopeStatement` from Cisco's raw note text.

    Guards FR-016: if the normalisations would empty something Cisco published as non-empty, the
    un-normalised text is shown instead. Across the reference bundle this never triggers, which is
    exactly why it is here — an untested fallback in a rarely-reached path is how a statement
    silently becomes an empty cell.
    """
    raw = str(text or "")
    if not raw.strip():
        return ScopeStatement(title, unavailable=NO_CONTENT)
    blocks = parse_blocks(raw)
    if not blocks:
        blocks = parse_blocks(raw, normalise=False)
    if not blocks:  # pragma: no cover - unreachable: raw is non-blank, so a line survives
        return ScopeStatement(title, unavailable=NO_CONTENT)
    return ScopeStatement(title, blocks=blocks)


# --------------------------------------------------------------------------- #
# Extract selection (FR-031, FR-048)
# --------------------------------------------------------------------------- #
# A statement rendering to this many characters or fewer is shown whole; only a longer one is
# collapsed. The disclosure exists to stop a 4,783-character statement dominating its row, not to
# hide a 420-character one.
#
# 900 is drawn from the measured distribution across the reference bundle: `Vulnerable Products`
# ranges 217–4,783 characters (median 1,016) and `Products Confirmed Not Vulnerable` 218–818. So
# every not-vulnerable statement renders whole — which is what keeps Cisco's list of ruled-out
# products visible — while the long multi-section scope statements collapse.
COLLAPSE_ABOVE_CHARS = 900


def _rendered_length(blocks):
    """Characters a reader would see, counting a paragraph break as a newline."""
    return sum(1 if b.kind == Block.BREAK else len(b.text) + 1 for b in blocks)


def split_extract(blocks):
    """Split blocks into (extract, remainder) for the report's collapsed presentation.

    A statement short enough to sit in a cell is returned whole, with an empty remainder, so the
    report shows no disclosure control for it (see `COLLAPSE_ABOVE_CHARS`). Collapsing a short
    statement hides substance for no benefit: `Products Confirmed Not Vulnerable` opens with the
    boilerplate "Only products listed in the Vulnerable Products section…" in 25 of 25 advisories,
    and the products Cisco actually rules out follow it — so an unconditional extract would show the
    least useful sentence and hide the list.

    The extract is the statement's **scope claim** — everything before the first sub-heading — plus
    the *title* of every sub-heading, as an outline of the sections that follow. Where there is no
    sub-heading it is everything up to the first blank line.

    A sub-heading's body is never in the extract, and this is the whole point. Sub-headings name
    products in some advisories (`Cisco IOS XE Software`) and diagnostic procedures in others
    (`Determine the Snort Configuration on …`). An earlier rule showed each heading with its opening
    paragraph, which on `cisco-sa-ftd-tcp-dos-rHfqnwRg` discarded the scope claim above the first
    heading and displayed five troubleshooting steps in its place — the exact misrepresentation this
    presentation exists to prevent (research Decision 5).
    """
    blocks = tuple(blocks)
    if _rendered_length(blocks) <= COLLAPSE_ABOVE_CHARS:
        return blocks, ()
    first_heading = next((i for i, b in enumerate(blocks) if b.kind == Block.HEADING),
                         None)
    if first_heading is None:
        cut = next((i for i, b in enumerate(blocks) if b.kind == Block.BREAK), len(blocks))
        return blocks[:cut], blocks[cut:]

    keep = list(range(first_heading))
    keep += [i for i, b in enumerate(blocks) if b.kind == Block.HEADING]
    chosen = sorted(set(keep))
    extract = _drop_edge_breaks([blocks[i] for i in chosen])
    remainder = _drop_edge_breaks([b for i, b in enumerate(blocks) if i not in set(chosen)])
    return tuple(extract), tuple(remainder)


def _drop_edge_breaks(blocks):
    """Trim break blocks from both ends, and collapse runs left by the split."""
    out = []
    for block in blocks:
        if block.kind == Block.BREAK and (not out or out[-1].kind == Block.BREAK):
            continue
        out.append(block)
    while out and out[-1].kind == Block.BREAK:
        out.pop()
    return out


# --------------------------------------------------------------------------- #
# Reading the document
# --------------------------------------------------------------------------- #
_DECODER = json.JSONDecoder()


def _document_value_start(text):
    """Index of the value after `"document":`, or -1 if not yet in the buffer."""
    key = text.find('"document"')
    if key < 0:
        return -1
    colon = text.find(':', key)
    if colon < 0:
        return -1
    index = colon + 1
    while index < len(text) and text[index] in ' \t\r\n':
        index += 1
    return index if index < len(text) else -1


def _document_from(text):
    """Parse the `document` object out of a (possibly partial) buffer, or return None.

    `raw_decode` raises while the value is incomplete, which is what lets the caller simply read
    more. No brace counting and no JSON repair.
    """
    start = _document_value_start(text)
    if start < 0:
        return None
    try:
        value, _ = _DECODER.raw_decode(text, start)
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def fetch_document(url, timeout=DEFAULT_TIMEOUT, opener=None,
                   chunk_bytes=CHUNK_BYTES, buffer_cap=BUFFER_CAP):
    """Read only as much of the response as the `document` object needs (FR-040).

    Raises `CsafEmptyError` for the zero-length body Cisco serves when a document does not exist,
    `CsafUnreachableError` when it could not be fetched, and `CsafUnreadableError` when a body
    arrived but held no `document`.
    """
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    open_url = opener or urllib.request.urlopen
    try:
        response = open_url(request, timeout=timeout)
    except urllib.error.HTTPError as exc:
        raise CsafUnreachableError(
            f"Cisco returned HTTP {getattr(exc, 'code', '?')} for the advisory document."
        ) from None
    except Exception as exc:  # noqa: BLE001 - URLError, timeout, ssl, proxy errors
        raise CsafUnreachableError(
            f"Cisco's Security Center could not be reached ({type(exc).__name__})."
        ) from None

    buffer = b""
    try:
        with response:
            while True:
                try:
                    part = response.read(chunk_bytes)
                except Exception as exc:  # noqa: BLE001 - a mid-stream drop is still unreachable
                    raise CsafUnreachableError(
                        f"The advisory document was cut short ({type(exc).__name__})."
                    ) from None
                if not part:
                    break
                buffer += part
                if len(buffer) > buffer_cap:
                    break
                try:
                    text = buffer.decode("utf-8")
                except UnicodeDecodeError:
                    # A chunk boundary split a character. Reading more completes it; decoding with
                    # errors="ignore" here would drop it and corrupt the text silently.
                    continue
                document = _document_from(text)
                if document is not None:
                    return document
            # Past the cap, or the stream ended without `document` completing: fall back to the
            # whole body, which is also the path for a payload that is not shaped as expected.
            buffer += response.read()
    except CsafError:
        raise

    if not buffer.strip():
        raise CsafEmptyError(
            "Cisco returned an empty body for the advisory document. This is how a document that "
            "does not exist is served — it arrives as a success, not as a 404.")
    document = _document_from(buffer.decode("utf-8", "replace"))
    if document is None:
        try:
            payload = json.loads(buffer.decode("utf-8", "replace"))
        except ValueError:
            payload = None
        document = (payload or {}).get("document") if isinstance(payload, dict) else None
    if not isinstance(document, dict):
        raise CsafUnreadableError(
            "The advisory document could not be read: no document section was found in Cisco's "
            "response.")
    return document


# --------------------------------------------------------------------------- #
# Turning a document into statements
# --------------------------------------------------------------------------- #
def statements(document, advisory_id):
    """The two statements from one `document`, or raise on an identity mismatch.

    Reads two note titles and the tracking block. Nothing else is touched, deliberately: the
    document also carries a title, dates, a product tree and per-CVE remediations, all of which the
    advisory API owns (FR-021).
    """
    tracking = (document or {}).get("tracking") or {}
    stated = str(tracking.get("id") or "")
    if stated and stated != advisory_id:
        raise CsafUnreadableError(
            f"The document fetched for {advisory_id} identifies itself as {stated}.")

    by_title = {}
    for note in (document or {}).get("notes") or []:
        title = str((note or {}).get("title") or "")
        if title in (VULNERABLE_TITLE, NOT_VULNERABLE_TITLE) and title not in by_title:
            by_title[title] = note.get("text")

    def one(title):
        if title not in by_title:
            return ScopeStatement(title, unavailable=NO_CONTENT)
        return statement(title, by_title[title])

    return (one(VULNERABLE_TITLE), one(NOT_VULNERABLE_TITLE),
            str(tracking.get("version") or ""))


# --------------------------------------------------------------------------- #
# Retrieval
# --------------------------------------------------------------------------- #
def retrieve(advisory_id, url, timeout=DEFAULT_TIMEOUT, opener=None, sleep=None,
             chunk_bytes=CHUNK_BYTES, buffer_cap=BUFFER_CAP):
    """Both statements for one advisory. Never raises — an `AdvisoryScope` always comes back.

    Retries **once** on a transport failure, and never on an empty body, unreadable content, or an
    identity mismatch: each of those is deterministic, so a second attempt would fail identically and
    only spend time. Attempts therefore never exceed two (FR-043).
    """
    if not url:
        return unavailable_scope(advisory_id, NO_CONTENT)

    pause = sleep or time.sleep
    last = None
    for attempt in (1, 2):
        try:
            document = fetch_document(url, timeout=timeout, opener=opener,
                                      chunk_bytes=chunk_bytes, buffer_cap=buffer_cap)
        except CsafEmptyError:
            return unavailable_scope(advisory_id, NO_CONTENT)
        except CsafUnreadableError:
            return unavailable_scope(advisory_id, UNREADABLE)
        except CsafUnreachableError as exc:
            last = exc
            if attempt == 1:
                pause(COURTESY_DELAY)
                continue
            return unavailable_scope(advisory_id, UNREACHABLE)

        try:
            vulnerable, not_vulnerable, revision = statements(document, advisory_id)
        except CsafUnreadableError:
            # The identity check is the only mismatch `statements` reports, and showing another
            # advisory's scope is worse than showing none (FR-020).
            return unavailable_scope(advisory_id, IDENTITY_MISMATCH)
        return AdvisoryScope(advisory_id, vulnerable, not_vulnerable, revision)

    return unavailable_scope(advisory_id, UNREACHABLE)  # pragma: no cover - loop always returns


def retrieve_many(targets, on_progress=None, timeout=DEFAULT_TIMEOUT, opener=None,
                  sleep=None, delay=None):
    """`{advisory_id: AdvisoryScope}` for every target. One entry per target, always.

    Sequential with a courtesy delay, never a concurrent burst: Cisco publishes no request allowance
    for this host, so the product does not assume one (FR-046).

    Prints nothing, prompts for nothing, writes nothing, exits nothing. Progress goes to
    `on_progress(index, total, advisory_id)` if the caller wants it (FR-047, FR-038).
    """
    # Resolved at call time, not bound as a default: a default argument would capture the value at
    # import and quietly ignore anything that adjusts the module constant afterwards.
    if delay is None:
        delay = COURTESY_DELAY
    pause = sleep or time.sleep
    items = list(targets.items()) if hasattr(targets, "items") else list(targets)
    total = len(items)
    scopes = {}
    for index, (advisory_id, url) in enumerate(items, 1):
        if on_progress is not None:
            on_progress(index, total, advisory_id)
        if index > 1 and delay:
            pause(delay)
        scopes[advisory_id] = retrieve(advisory_id, url, timeout=timeout, opener=opener,
                                       sleep=sleep)
    return scopes


def missing_count(scopes, advisory_ids):
    """How many advisories are missing at least one scope statement (FR-030).

    Counts an advisory absent from `scopes` as missing, so a caller that never retrieved cannot
    report a reassuring zero.
    """
    missing = 0
    for advisory_id in advisory_ids:
        scope = (scopes or {}).get(advisory_id)
        if scope is None or not scope.fully_available:
            missing += 1
    return missing
