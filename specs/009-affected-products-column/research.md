# Phase 0 Research: Affected Products Column

**Feature**: 009-affected-products-column · **Date**: 2026-07-28

Every measurement here was taken against live Cisco sources on 2026-07-28, using the 25 advisories
of ERP-75736 plus 4 published between April 2024 and March 2026 from outside that bundle.

---

## Decision 1 — Retrieval lives in a new module, `caia/csaf.py`

**Decision.** A new shared-surface module owns the retrieval, extraction and normalisation of an
advisory's published scope statements. It becomes "the only module that reads Cisco's published
advisory documents", mirroring `psirt` (advisory API) and `erp` (bundle page).

**Rationale.** Both existing candidates are worse, and one of them is worse for a reason that
matters more than tidiness:

- **`erp.py` is deliberately built to be incapable of supplying advisory facts.** Its own docstring
  states the rule and the enforcement: *"This page is a scope selector, not an authority… There is
  no code here to read the details table's other columns, deliberately: the cheapest way to keep a
  rule is to leave no route to breaking it."* Putting advisory-content retrieval inside it would
  place a fact-supplying path in the one module designed to have none — dismantling a safeguard
  someone built on purpose, to save creating a file. The shared host (`sec.cloudapps.cisco.com`) is
  the only argument for it, and a host is not a responsibility.
- **`psirt.py` fits the data but not the mechanics.** It is defined as the only module that talks to
  the *advisory API*: authenticated, token-managed, and paced to a published per-minute quota. Scope
  retrieval is unauthenticated (FR-022), on a different host, and paced by courtesy rather than
  quota (FR-046). Mixing them would put an unauthenticated code path inside the module that owns the
  credentials — the opposite of the separation FR-022 exists to guarantee.

The module carries the pure work too (extraction, normalisation, the block model, extract
selection), matching how `erp.py` holds a pure `parse()` beside its `fetch()`. That keeps
FR-013's per-normalisation tests runnable with no network and no credentials, and avoids adding
two modules to the constitution instead of one.

**Consequence — constitution PATCH required.** Principle VI's *criterion* was already broadened in
3.3.0 to cover "modules that retrieve Cisco-published content a report attributes to Cisco", so the
rule already reaches this module. Only the enumeration needs the name added, which is a non-semantic
refinement: **3.3.0 → 3.3.1**. `README.md`'s shared-surface table gains a row, and its `erp.py` row
("the only module that talks to Cisco's Security Center") must be corrected — both in this PR, per
the Documentation gate.

**Alternatives considered.** Extend `erp.py` (rejected above). Extend `psirt.py` (rejected above).
Put normalisation in `bundle_report.py` as presentation — rejected because normalisation decides
what the report *attributes to Cisco*, which the amended Principle VI criterion places on the shared
surface, and because a report module cannot be unit-tested for FR-013 without rendering HTML.

---

## Decision 2 — Read only the `document` object, not the whole file (FR-040)

**Decision.** Stream the response and stop as soon as the top-level `document` object can be parsed
in full. Fall back to reading the entire body if that is not achieved within a fixed buffer cap.

**Rationale.** FR-040 is a SHOULD, and the naive alternative is expensive enough to be an
operational problem rather than an inefficiency. Measured:

| | Full documents | `document` only |
| --- | --- | --- |
| Reference bundle (25 advisories) | 12,579,885 B | 423,632 B |
| Largest single advisory | 1,740,490 B | 22,931 B |
| Share transferred | 100% | **3.4%** (floor) |

**Post-implementation correction.** 3.4% is the size of the `document` objects themselves — a floor a
chunked reader cannot quite reach, because it over-reads by up to one chunk per document. A live
6-advisory run of the finished reader measured **131,072 B against 2,527,829 B, or 5.2%**, at a 16 KB
chunk size. The gap is chunk granularity alone and narrows as documents grow. The saving is ~95%
either way, so the decision stands; the 3.4% figure should be read as the theoretical floor rather
than the delivered number.

Cisco serves these uncompressed, with no `Content-Encoding`, `ETag`, `Last-Modified` or
`Cache-Control`, so neither compression nor conditional requests reduce the cost. Reading less is
the only available lever, and 12.9 MB per review over a corporate proxy is the thing FR-039's time
bound is most likely to break against.

**Why it is simple rather than fragile.** `json.JSONDecoder().raw_decode(text, index)` parses a
single JSON value starting at an offset and raises `ValueError` if that value is incomplete. So the
loop is: accumulate a chunk, locate the value after `"document"`, attempt `raw_decode`, and on
failure read more. No JSON repair, no brace counting, no guessing where the object ends. Verified
assumptions across all 25 documents:

- `document` is the **first top-level key** in all 25.
- `document.notes` precedes `product_tree` in all 25.
- `document` contains **both** `notes` (the statements) and `tracking` (the FR-020 identity check
  and the FR-035 revision) in all 25 — so one read satisfies all three requirements.

**Verified live, not just on saved files.** Three advisories fetched over HTTP with the incremental
reader: 16,384 B / 32,768 B / 32,768 B read against full sizes of 64 KB / 1.74 MB / 323 KB, in
0.29–0.46 s, with `tracking.id` matching and both statements present each time. Re-run against the
largest advisory with a deliberately hostile 997-byte chunk size: 22,931 B read, text intact.

**One trap worth naming.** Decoding a partially-read buffer with `errors="ignore"` can silently drop
a multi-byte character split across a chunk boundary, corrupting text in a feature whose entire
purpose is faithful rendering. The buffer MUST therefore be decoded **strictly**, treating
`UnicodeDecodeError` as "read more" rather than as a failure. No scope statement in the 25-advisory
sample contains a non-ASCII character, so this is currently unexercised — which is exactly why it
needs to be a written rule rather than a thing noticed later.

**Alternatives considered.** Read the whole body and parse normally (simplest; rejected on the 12.9
MB measurement). HTTP `Range` requests (rejected: the cut point is not known in advance and a
truncated JSON body cannot be parsed). Truncate at `"product_tree"` and repair the JSON by appending
a brace (rejected as fragile string surgery where `raw_decode` does the job correctly). `cvrfUrl`
(the XML form) instead — measured at 1,144,626 B for an advisory whose CSAF is 1,740,490 B, so
still far larger than 23 KB, and it would add an XML parser for no gain.

---

## Decision 3 — The pointer is already in hand; no URL is ever constructed (FR-019)

**Decision.** Take the document location from the `csafUrl` field of the advisory record the report
already holds. Never build it from the advisory identifier.

**Rationale.** This is what makes FR-019 free rather than a burden, and it is the reason the
constitution could admit the source at all — the tool follows Cisco's own reference instead of
discovering a second source. `csafUrl` was present in **100%** of advisory records checked (6 of 6
from one device-scoped question, 28 of 28 from another, 1 of 1 from a direct lookup), and every
value matched the published pattern.

The plumbing already exists in both directions:

- An advisory that **impacts** something: its record is on the device result, and
  `bundle.Row.record` already exposes it.
- An advisory that impacts **nothing**: `analyzer.fetch_missing_records` already performs one
  `client.get_advisory()` per such advisory (measured at 1 of 25 for the reference bundle) and that
  response carries `csafUrl` too.

So every row can reach its pointer with **zero additional advisory-API requests**, satisfying
FR-024 by construction. `Row` gains a `csaf_url` property; `bundle` gains a pure
`scope_targets()` returning `{advisory_id: csaf_url}` so the terminal layer can fetch before
rendering.

**Alternatives considered.** Derive the URL from the identifier (rejected: FR-019 forbids it, and the
API-supplied pointer is the whole constitutional basis for the feature). Note that the two published
paths — `/content/…` and `/contentjson/…` — were verified to serve **byte-identical** documents; the
API publishes the `contentjson` form, and following the pointer means the tool never has to know
that.

---

## Decision 4 — Normalisation is line-oriented, and reproduces the required output exactly

**Decision.** Parse each statement into an ordered sequence of blocks — `heading`, `text`, `break` —
one per source line, then apply the two normalisations from FR-014 and FR-015 per line.

**Rationale.** Structure is carried entirely by whitespace, and all three carriers break under naive
handling: paragraphs are blank-line separated, lists are one item per line with no blank between
them, and sub-headings are marked *only* by two or more leading spaces (present in 13 of 25). A
line-oriented model preserves all three without interpreting any of them, which is what FR-017
requires.

**Validated.** The two normalisations applied to the worked example reproduce the required output
**character for character**. Across the reference bundle they separate cleanly: 31 sentences are
purely navigational and removed (`For information about which … see the Fixed Software section of
this advisory.` ×30; `For more information, see the …` ×1), and 25 substantive sentences that merely
name a section are retained (`Only products listed in the Vulnerable Products section …`). Applied to
all 50 statements, **none is emptied** — so FR-016 is a guard against a case that does not currently
arise, not a routine path.

**Alternatives considered.** Sentence-splitting the whole statement and rejoining (rejected: destroys
the line structure that distinguishes a product list from a paragraph). Dropping any sentence
containing a `["#…"]` anchor (rejected: that removes the 25 substantive "Only products listed…"
sentences the required output keeps — the distinction is *purely navigational*, not *mentions a
section*). Treating two-space indentation as insignificant whitespace (rejected: it is the only
sub-heading signal in the format).

---

## Decision 5 — The extract must lead with the scope claim (spec defect found and fixed)

**Decision.** The extract is: all text preceding the first sub-heading, plus the *title* of every
sub-heading as an outline. Not "every sub-heading with its opening paragraph".

**Rationale — this corrects the specification.** FR-031 originally read "every sub-heading with its
opening paragraph", carried over from BRD-006. Implementing it against real data showed it fails on
`cisco-sa-ftd-tcp-dos-rHfqnwRg`, and fails in the exact way FR-031 exists to prevent. That
advisory's sub-headings are **diagnostic procedures**, not products:

```
Determine the Snort Configuration on Cisco Secure FTD Software
Determine the Cisco Secure FTD Software SSL or Decryption Policy Configuration
Determine Whether a Cisco Secure FTD Software SSL or Decryption Policy Configuration Blocks …
```

Its actual scope claim — *"this vulnerability affected Cisco products if they were running a
vulnerable release of Cisco Secure FTD Software or Cisco FirePOWER Services and the following
conditions were met…"* plus its three conditions — sits **above** the first sub-heading, so the
original rule discarded it and showed five procedure headings in its place. A reader would have seen
troubleshooting steps where the scope should be.

The assumption underneath the original rule was that sub-headings name products. They do in some
advisories (`Open Source Snort 3`, `Cisco Secure Firewall Threat Defense Software`, `Cisco IOS XE
Software`) and name procedures in others. The revised rule is correct for both shapes: where
headings are products, their titles *are* the scope outline; where headings are procedures, the lead
paragraph carries the scope and the titles show what else is there.

Spec updated: **FR-031** rewritten, **FR-048** added to forbid both failure modes explicitly, and a
User Story 2 acceptance scenario added for the procedure-heading case.

**Measured.** Extract length across the 25 `Vulnerable Products` statements: mean 584, max 1,511
characters, against a full-text max of 4,783. The rejected rule measured mean 368 / max 1,261 — it
was smaller precisely because it was dropping the content that mattered.

---

## Decision 6 — Retry, pacing and progress follow the clarified spec

**Decision.** One retry on transport failure only (FR-043); sequential requests with a small fixed
courtesy delay (FR-046); progress reported through a caller-supplied callback (FR-047).

**Rationale.** Each was settled in the clarification session; the design notes are:

- **Retry** applies to timeout, connection, TLS and proxy errors — and to a per-attempt timeout,
  which FR-039 classifies as a transport failure. It must **not** apply to an empty body, unreadable
  content, or an FR-020 identity mismatch, all of which are deterministic. Attempts cap at two, so
  the worst case per advisory is bounded and knowable.
- **Pacing** reuses the injectable `sleep`/`clock` seam `psirt.Client` already established, so tests
  assert the pacing without waiting. The interval is *not* the advisory API's ~2.1 s — that exists to
  satisfy a published per-minute quota this host does not have, and applying it would push 25
  retrievals past 50 s and breach FR-039.
- **Progress** mirrors `assessment.analyze`'s `on_progress` exactly: `csaf` reports through a
  callback the caller passes, so `csaf` itself prints nothing (FR-038) and `analyzer` owns the
  terminal output, as it already does for the per-check progress lines.

**Alternatives considered.** Concurrent retrieval (rejected: FR-046 forbids a burst, and threading
buys ~12 s against a 72 s assessment while adding a failure mode). Reusing the advisory API's pacing
interval (rejected on the FR-039 arithmetic above).

---

## Decision 7 — Detecting unavailability from content, not status (FR-027)

**Decision.** Classify from the body. A missing document is served as **HTTP 200 with a zero-length
body**, and `Content-Type` is `application/download;charset=UTF-8` rather than a JSON type — so
neither the status code nor the content type can detect absence.

**Rationale.** Verified directly: a request for `cisco-sa-does-not-exist-XXXX` returned HTTP 200,
0 bytes. This mirrors the divergence already recorded for the advisory API in
`specs/006-api-inventory-check/contracts/psirt-access.md`, where the documented and live response
shapes differ and the tool keys on status and `errorCode` rather than message text. The same
discipline applies here in reverse: the status is useless, so the body decides.

The five FR-044 causes map to distinguishable conditions:

| Cause | Detected by |
| --- | --- |
| Cisco could not be reached | transport error, or per-attempt timeout, after the FR-043 retry |
| Cisco published no content for the statement | zero-length body, or `document.notes` lacking that title |
| The document could not be read | body present but not parseable, or no `document` object |
| The document identified a different advisory | `document.tracking.id` ≠ the advisory asked for |
| The advisory was not reached before the run stopped | run ended early (FR-041) |

**Alternatives considered.** Treat a zero-length body as "no products affected" (rejected outright:
it is the precise failure FR-026 and Principle IV forbid). Trust `Content-Type` (rejected: it
declares a generic download for a JSON payload).

---

## Resolved unknowns

No `NEEDS CLARIFICATION` markers remain. All four network-behaviour questions were settled in the
clarification session before planning; the two design questions the plan owned — where retrieval
lives (Decision 1) and whether to honour FR-040 (Decision 2) — are resolved above with measurements
rather than preference.

One spec defect was found and corrected during Phase 0 (Decision 5). That is the substantive result
of this research: the requirement would have shipped a cell that hides the scope claim on at least
one advisory in the reference bundle.
