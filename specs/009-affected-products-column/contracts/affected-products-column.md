# Report Contract: the Affected Products column

Amends `specs/008-erp-bundle-scoped-report/contracts/bundle-report.md`. Everything not stated here is
unchanged — the whole-fleet report is untouched (FR-037), and so are every verdict, count, population,
release rollup and first-fix release (FR-011).

## Table shape

| # | Before (4.2.1) | After | Requirement |
| --- | --- | --- | --- |
| 1 | `Advisory` — severity, CVSS, id, title, CVEs | `Advisory` — **+ publication date beside the CVSS score** | FR-001 |
| 2 | `Published` — the date, `white-space: nowrap` | **`Affected Products`** — Cisco's two scope statements | FR-002, FR-004, FR-005 |
| 3 | `Impacted products` | **`Your impacted devices`** | FR-006 |

Column 3's rename is not cosmetic. `Affected Products` (Cisco's stated scope) and
`Impacted products` (this reader's fleet) are near-synonyms for very different things, and the risk
being removed is a reader concluding they are covered — or exposed — on the strength of Cisco's
generic scope (FR-007).

### Widths

`c-adv` stays at 30%. The 12% released by the old date column goes to Affected Products. Column 3
keeps its share. The advisory table is **not** `table-fixed` today; FR-033 requires that expanding one
row cannot reflow another, so the two scope-bearing columns need explicit widths — the same reason the
appendix tables were made fixed in 4.2.1.

## Column 1 — the relocated date

```html
<span class="sev sev-critical">CRITICAL</span>
<span class="cvss">CVSS 10.0</span>
<span class="pubdate">published 2026-03-04T16:00:00</span>
```

- Cisco's `firstPublished` value, unchanged (FR-003). Presenting it more compactly is permitted only
  while the full value stays available in the report.
- Smaller than the CVSS score, and visually subordinate to it.
- An advisory with no publication date renders as absent, never inferred (FR-004).
- **No `Published` column remains** (FR-002).

## Column 2 — Affected Products

Per advisory, in this order (FR-008):

1. Heading `Vulnerable Products`, then its statement.
2. Heading `Products Confirmed Not Vulnerable`, then its statement.

Populated for **every** advisory in the bundle, including those that impact nothing (FR-009) — a
zero-impact row is where Cisco's scope matters most.

### Provenance line

The column states, once, that its content is Cisco's own published statement about the advisory and
not a finding about the reader's inventory (FR-007). It is a statement in the report, not an inference
the reader is expected to draw from the column title.

### Structure

Rendered from the `Block` sequence in `data-model.md`, never from raw text:

| Block | Rendering | Requirement |
| --- | --- | --- |
| `heading` | Visually distinct from body text — weight or size, not colour alone | FR-017, FR-034 |
| `text` | A line; consecutive lines keep their breaks | FR-017 |
| `break` | Paragraph separation | FR-017 |

A one-item-per-line product list MUST NOT be run together into a paragraph. This is load-bearing:
Cisco's not-vulnerable lists are line-separated with no blank lines, so collapsing whitespace turns
four named products into one sentence.

### Extract and disclosure

```html
<div class="scope">
  <div class="scope-head">Vulnerable Products</div>
  <div class="scope-extract">…scope claim, then sub-heading titles…</div>
  <details class="scope-more"><summary>show full statement</summary>…remainder…</details>
</div>
```

- A statement rendering to **900 characters or fewer is shown whole**, with no disclosure at all.
  Drawn from the measured distribution: `Vulnerable Products` runs 217–4,783 characters (median
  1,016), `Products Confirmed Not Vulnerable` 218–818 — so every not-vulnerable statement renders in
  full, keeping Cisco's list of ruled-out products visible, while long multi-section scope statements
  collapse (FR-031).
- Above the threshold, extract = all text before the first sub-heading, plus every sub-heading
  **title** (FR-031).
- The disclosure appears **if and only if** text lies beyond the extract, so its presence always means
  text is hidden (FR-031).
- Sub-heading *bodies* are never in the extract. Sub-headings name products in some advisories and
  diagnostic procedures in others, so a heading's opening paragraph cannot be assumed to state scope
  (FR-048, research Decision 5).
- Collapsed, **never truncated**: the remainder stays in the document, findable by browser search, and
  present in print and PDF export (FR-032). `<details>` satisfies this; a fixed-height scroll box or a
  character cap would not.
- The existing `#expand-all` control opens these along with the report's other disclosures (FR-034) —
  it already targets every `details`, so no change is needed beyond using `details`.

### Escaping

Every rendered character passes through `esc()` (FR-018). This is **correctness**, not only safety:
7 of 25 statements contain raw `<`, `>` or `&` in CLI placeholders (`<interface_name>`) and interface
paths (`Devices > VPN > Remote Access`). Unescaped, a browser treats `<interface_name>` as an unknown
tag and deletes it *and the text up to the next `>`* — the report would silently omit part of Cisco's
scope with no visible sign.

## Unavailability

An unavailable statement renders as an explicit notice naming its cause, never blank and never "none"
(FR-026, FR-044):

```html
<div class="scope-unavail">
  <span class="unavail-mark">▲</span> Cisco's product-scope statement could not be retrieved —
  <em>Cisco could not be reached.</em> Whether this advisory affects other products is unknown.
</div>
```

- One of the five closed causes (FR-045); see `data-model.md`.
- Marked in **words as well as colour**, matching how undetermined devices are already treated —
  the report must survive greyscale, print, and a reader with a colour-vision deficiency (FR-034).
- The advisory identifier remains a link to Cisco, so scope can be checked at source (US3-2).
- Where one statement is available and the other is not, only the absent one carries the notice
  (FR-028).
- Reusing the existing `.undet` yellow treatment is deliberate: the report already teaches the reader
  that yellow-plus-words means *unknown, not safe*, and unavailable scope is the same claim.

## Header

Two additions to the existing fact list:

| Fact | Content | Requirement |
| --- | --- | --- |
| Scope statements missing | The count, **stated even when zero** | FR-030 |
| — | Per-advisory document revisions, in the auditability appendix | FR-035 |

A stated zero is evidence; an omitted zero is an absence. This matches the choice already made for
suppressed out-of-bundle advisories in 4.2.0.

## Invariants preserved

| Invariant | Status |
| --- | --- |
| `impacted + unaffected + undetermined == population` per row | Unchanged (SC-011) |
| Undetermined devices never counted or rendered as unaffected | Unchanged |
| Deterministic row order | Unchanged — scope never affects `row_sort_key` (FR-011) |
| Filters and sorts (`all` / `impacting` / `clean`, severity, most-devices) | Unchanged — scope is not a filter or sort key (FR-011) |
| Single self-contained file, no network at render time | Unchanged (FR-036) |
| Reports never overwritten | Unchanged (FR-036) |
| Whole-fleet report | Untouched (FR-037) |

## Size

42 KB of normalised statement text for a 25-advisory bundle, against a current report measured at
795 KB. Self-containment is not at risk.
