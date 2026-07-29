# Data Model: Affected Products Column

**Feature**: 009-affected-products-column · **Date**: 2026-07-28

Everything here is held in memory for one run and never persisted (FR-025). No storage, no schema,
no migration.

---

## `ScopeStatement`

One of the two values shown in the Affected Products column for one advisory. Produced by `csaf`,
consumed by `bundle_report`.

| Field | Type | Notes |
| --- | --- | --- |
| `title` | str | `"Vulnerable Products"` or `"Products Confirmed Not Vulnerable"`. Cisco's own title, used as the rendered heading (FR-008). |
| `blocks` | tuple of `Block` | The normalised statement, structure preserved (FR-017). Empty when `unavailable` is set. |
| `unavailable` | str or `""` | One of the five FR-044 cause keys, or `""` when the statement is present. |

**Invariants**

- Exactly one of `blocks` (non-empty) or `unavailable` (non-empty) is set. A statement is never both
  present and unavailable, and never neither — this is what makes FR-026's "never silently blank"
  structural rather than a rendering convention.
- `blocks` is never empty when `unavailable` is `""`: FR-016 requires falling back to the
  un-normalised text rather than yielding nothing.
- Carries no verdict, no device, and no count. Nothing downstream may read it to decide anything
  (FR-011).

---

## `Block`

One line of a statement, classified. The unit that makes FR-017 testable without rendering HTML.

| Field | Type | Notes |
| --- | --- | --- |
| `kind` | str | `"heading"`, `"text"`, or `"break"`. |
| `text` | str | The normalised line. Empty for `"break"`. |

**Derivation**

- `"heading"` — source line began with two or more spaces before its first non-space character. The
  only sub-heading signal the format has (research Decision 4).
- `"break"` — a source line that is blank, or became blank after normalisation. Consecutive breaks
  collapse to one; leading and trailing breaks are dropped.
- `"text"` — everything else. Line breaks between consecutive `"text"` blocks are significant: they
  distinguish a one-item-per-line product list from a wrapped paragraph, and FR-017 forbids running
  them together.

**Extract selection (FR-031, FR-048)** is a pure function over `blocks`, returning the subset shown
before disclosure:

- Every block before the first `"heading"` — the scope claim and any conditions listed with it.
- The `"heading"` blocks themselves, as an outline of the statement's sections.
- Where there is no `"heading"` at all: every block up to the first `"break"`.

Sub-heading *bodies* are never in the extract. Research Decision 5 records why: sub-headings name
products in some advisories and diagnostic procedures in others, so a heading's opening paragraph
cannot be assumed to describe scope.

---

## `AdvisoryScope`

The pair of statements for one advisory, plus what is needed to prove where they came from.

| Field | Type | Notes |
| --- | --- | --- |
| `advisory_id` | str | The advisory these belong to. |
| `vulnerable` | `ScopeStatement` | Cisco's `Vulnerable Products`. Rendered first (FR-008). |
| `not_vulnerable` | `ScopeStatement` | Cisco's `Products Confirmed Not Vulnerable`. |
| `revision` | str | `document.tracking.version`, or `""`. The FR-035 audit record. |

**Invariants**

- Both statements are always present as objects; either may be `unavailable` independently (FR-028).
- `advisory_id` was verified against `document.tracking.id` before any field was used (FR-020). A
  mismatch yields an `AdvisoryScope` whose statements are both unavailable with the
  `identity-mismatch` cause — never one carrying another advisory's text.

**Relationships.** One per advisory in the bundle, keyed by advisory identifier. Never keyed by
device: scope is a property of the advisory, and coupling it to a device would invite exactly the
inference FR-011 forbids.

---

## Unavailability causes

A closed set of five (FR-045). Every unavailable statement resolves to exactly one.

| Cause | Meaning | Detected by |
| --- | --- | --- |
| `unreachable` | Cisco could not be reached | Transport error or per-attempt timeout, after the FR-043 retry |
| `no-content` | Cisco published no content for this statement | Zero-length body, or `document.notes` carries no entry with that title |
| `unreadable` | The document could not be read | Body present but unparseable, or no `document` object within the buffer cap |
| `identity-mismatch` | The document described a different advisory | `document.tracking.id` ≠ the advisory asked for |
| `not-reached` | The run stopped before this advisory | Run ended early (FR-041) |

Each maps to one short reader-facing sentence in the report (FR-044). The set is closed so that a
new failure mode cannot silently render as a blank cell — an unclassifiable failure must be reported
as `unreadable`, not omitted.

---

## Changes to existing entities

### `bundle.Row` — two additions, no behaviour change

| Addition | Type | Notes |
| --- | --- | --- |
| `csaf_url` | property → str | Reads `record["csafUrl"]`, or `""`. Present in 100% of records measured (research Decision 3). The document location is never constructed (FR-019). |
| `published` | *unchanged* | Still `record["firstPublished"]`. Only its rendered *position* moves (FR-001); the value does not change. |

`population`, `impacted`, `unaffected`, `undetermined`, `release_rollup()`, `fix_for()`,
`first_fix()`, `accounts()` and `row_sort_key()` are **untouched**. The accounting invariant
`impacted + unaffected + undetermined == population` continues to hold and is unaffected by scope
(SC-011).

### `bundle` module — one new pure function

`scope_targets(bundle_advisory_ids, devices, records) -> {advisory_id: csaf_url}`

Lets the terminal layer learn every document location before rendering, without `bundle_report`
performing network I/O. Pure, and returns an entry for every bundle advisory — an advisory whose
record is missing maps to `""`, which resolves to the `no-content` cause rather than being dropped.

### Report inputs — one new optional argument

`bundle_report.render`, `write_report` and `build_and_write` each gain
`scopes=None` — a `{advisory_id: AdvisoryScope}` mapping. When omitted, every cell renders as
unavailable rather than blank, so an older caller cannot produce a report that reads as "no products
affected".

---

## What is deliberately not modelled

- **No device relationship.** Scope statements attach to advisories only. A join to devices would
  create the path FR-011 forbids.
- **No parsed product list.** Cisco's prose is not decomposed into product entities. Parsing it into
  structured products would make it usable for inference, which §5.2 of BRD-006 and FR-011 exclude —
  and would require interpreting text this feature is required to render, not understand.
- **No cross-run state.** No cache, no revision history, no "changed since last run".
- **No `Details`, `Summary`, or any other Cisco statement.** FR-010 and FR-021 restrict the document
  to the two statements plus the identity and revision fields.
