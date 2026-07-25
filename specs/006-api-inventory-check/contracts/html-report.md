# Output Contract: the `--api` HTML report

## File

| Property | Value |
| --- | --- |
| Location | `<output-dir>/` — default `./output` in the working folder |
| Name | `impact_report_<YYYYMMDD_HHMMSS>.html` |
| Collision | Append `_1`, `_2`, … so an existing report is never overwritten (FR-023) |
| Composition | **One file.** All CSS and JavaScript inlined; no external reference of any kind |

The naming and collision behaviour deliberately mirror the existing
`analysis_output_<timestamp>.xlsx` convention, and the distinct prefix makes the two modes'
outputs sort separately in the same folder.

## Why single-file is a requirement, not a preference

FR-030 requires the report to work after being emailed and when opened with no network. That
rules out any CDN-hosted stylesheet or table-sort library: those break offline, break behind a
restrictive corporate proxy, and rot when the CDN moves. Inlining also keeps Principle I
satisfied — the report needs no dependency beyond the standard library to produce.

## Structure

### 1. Run summary (top of document)

| Element | Requirement |
| --- | --- |
| Run date and time | FR-031 |
| Inventory file used | FR-031 |
| Devices assessed | FR-031 |
| Count per verdict — Impacted / Not impacted / Needs review | FR-031, SC-018 |
| Partial-run notice, when applicable, naming the cause | FR-016, SC-019 |

### 2. Coverage statements (adjacent to the summary, not footnoted)

Both are mandatory in every report (FR-032):

- Cisco's data holds no advisories published before its per-family cut-off dates (January 2022
  for ASA/FMC/FTD/FXOS), so an Impacted list is not exhaustive and a Not impacted verdict is
  narrower than it appears.
- A verdict reflects whether a release is *listed as affected*; it does not account for whether
  the vulnerable feature is enabled on the device. Impacted means "listed as affected", not
  "exploitable".

These sit with the summary because a reader who receives the report second-hand must not have
to hunt for them (US5).

### 3. Device table

One row per inventory row, exactly once (FR-024, SC-002). Columns:

| Column | Source |
| --- | --- |
| The inventory's own columns | Reproduced verbatim, unmodified |
| Verdict | Impacted / Not impacted / Needs review |
| Detail | Advisories (Impacted) · reason (Needs review) · empty (Not impacted) |

Requirements on the table:

- Filter by verdict (FR-029)
- Sort by the inventory's priority column (FR-029)
- Expand/collapse a device's advisory detail; collapsed rows stay readable at a glance (FR-029, US3 §3)
- The advisory list is never silently truncated — if it is long, it is collapsed, not cut (FR-025)
- All of the above works from the file alone, offline (FR-029, FR-030)

Verdicts are distinguishable without relying on colour alone, so the report survives being
printed or read by someone with a colour-vision deficiency.

### 4. Per-advisory detail

| Field | Requirement |
| --- | --- |
| Advisory identifier, linked to `publicationUrl` | FR-026 |
| Title | FR-026 |
| Severity | FR-026 |
| Release that first fixes it, when Cisco supplies one | FR-026 |
| CVE identifiers | FR-027 (SHOULD) |

The fixed release is the field an engineer acts on, so it is presented at least as prominently
as severity — not buried in a tooltip.

A missing fixed release is rendered as absent. It is never inferred.

### 5. Per-device reason (Needs review only)

Rendered from the reason kinds in `data-model.md`. The `release_not_on_platform` kind names the
platforms Cisco does list for that release (FR-012). Every reason must be actionable without
reference to the tool's internals (SC-004) — no bare HTTP status codes, no internal identifiers.

## Escaping: the load-bearing guarantee

Every value that originates from Cisco is escaped at the point of interpolation (FR-033).
This includes advisory titles, severities, CVE lists, platform names, reason detail, and
**especially** anything derived from an advisory `summary`.

This is not defensive boilerplate. All 103 distinct advisories returned during the spike
carried raw HTML in `summary` — including `<a>` anchors pointing wherever Cisco's CMS placed
them. Interpolating that unescaped into a file an analyst then opens in a browser would render
externally-authored markup inside a security tool's own output. Advisory summaries are either
escaped or tag-stripped; they are never passed through as markup.

The report's own inlined JavaScript must likewise not construct markup from Cisco-supplied
strings.

## Invariants

- No credential value, or fragment of one, appears anywhere in the file or its name (FR-049).
- No content requires a network fetch to render (FR-030).
- The file is self-consistent: the summary's counts equal the table's rows per verdict.
- An existing report is never modified or replaced (FR-023).

## Test-observable assertions

| Assertion | Maps to |
| --- | --- |
| File exists at the contracted name pattern after a run | FR-022 |
| Second run in the same second produces a second file; first is byte-identical | FR-023, US1 §7 |
| Row count equals usable inventory row count | FR-024, SC-002 |
| Summary counts per verdict equal the table's rows per verdict | FR-031 |
| Both coverage statements present in every generated report | FR-032, US5 §2–3 |
| An advisory `summary` containing `<script>` or `<a>` renders as text, with no live element in the DOM | FR-033 |
| No `http://` or `https://` reference to a stylesheet, script, or font in the file | FR-030 |
| Every Impacted device has ≥1 advisory with a `publicationUrl` link | FR-025, SC-005 |
| Every advisory with a Cisco-supplied fixed release displays it | FR-026, SC-006 |
| Every Needs review device has non-empty reason text | FR-028, SC-004 |
| A `release_not_on_platform` reason names at least one platform | FR-012, US2 §2 |
| No credential value present in the file | FR-049, SC-011 |
