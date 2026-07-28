# Interface Contract: the bundle-scoped HTML report

The second report layout, alongside the whole-fleet report contracted in spec 006
(`contracts/html-report.md`). Both are produced from the same assessment and must never disagree
about a device.

## Output

| Property | Value | Requirement |
| --- | --- | --- |
| Location | `output/` inside the working folder | unchanged |
| Filename | `impact_report_<BUNDLE_ID>_<YYYYmmdd_HHMMSS>.html` | FR-032, Decision 10 |
| Overwrite | never; a colliding path selects a new one | FR-033 |
| Self-contained | single file, no external reference of any kind | FR-033 |

Keeping the `impact_report_` prefix means the constitution's recorded `impact_report_*.html` output
pattern and `.gitignore`'s existing rule both continue to match with no change to either.

## Document structure

```
┌ Bundle header ───────────────────────────────────────────────┐
│ ERP-75736 · title · bundle published date · link to page     │  FR-031
│ "Bundle-scoped report" stated explicitly                     │  FR-032
├ Run totals ──────────────────────────────────────────────────┤
│ 70 assessed · 15 undetermined · 27 questions asked           │  FR-026a
│ N advisories affecting this inventory are outside this bundle │  FR-016
│ [partial-run cause, when present]                            │  FR-038
├ Advisory rows ───────────────────────────────────────────────┤
│ one row per advisory in the bundle, ordered deterministically │  FR-017, FR-019, FR-029
├ Undetermined devices ────────────────────────────────────────┤
│ each device once, with recorded values and reason            │  FR-030
├ Resolved scope ──────────────────────────────────────────────┤
│ the advisory identifiers as resolved at run time             │  FR-034
└──────────────────────────────────────────────────────────────┘
```

## An advisory row

| Element | Content | Requirement |
| --- | --- | --- |
| Identifier | `advisoryId`, linked to `publicationUrl`, opens in a new tab with no access to the report | FR-020 |
| Published | `firstPublished`, as Cisco publishes it | FR-021 |
| Severity / CVSS | `sir`, `cvssBaseScore` | — |
| CVEs | in-row; never promoted to their own row | scope boundary |
| Evaluated against | population size **and** covered families | FR-026 |
| Impacted | every device named, with its first-fix release | FR-022, FR-023 |
| Release rollup | device count · affected releases · fixing release | FR-022a |
| Undetermined | every applicable device, yellow **and** labelled in words | FR-024, FR-027 |
| Counts | impacted / unaffected / undetermined | FR-025 |

### Link safety

The identifier link must open in a new tab **and** deny the opened page access to the report
document. The whole-fleet report already establishes this behaviour (commit `544629c`, "open
advisories in a new tab"); this layout matches it.

### The accounting invariant

Every row satisfies:

```
impacted + unaffected + undetermined == population
```

This is the report's own self-check and is directly assertable in tests for every row (FR-025,
SC-003).

### Long rows

A row whose device list exceeds the display threshold is placed inside the existing
`<details>`/`<summary>` disclosure, with **every** device name present in the document. Collapsing
is required; truncation is forbidden — one advisory in the reference bundle impacts 50 of 70 devices,
and a hidden device is an unpatched device (research Decision 11).

### A row that impacts nothing

Present, never omitted (FR-017). It states that no inventory device is impacted, names the
population and families it was evaluated against, and still shows its undetermined count. A bare
"0 impacted" is not sufficient: without the population it reads as reassurance about products that
were never assessed.

## Undetermined rendering — the safety rules

These implement Principle IV and are the report's non-negotiable behaviour.

| Rule | Requirement |
| --- | --- |
| Visually distinct, using yellow | FR-024 |
| Labelled in words as well as coloured — meaning never depends on colour | FR-024 |
| Present in every row whose advisory covers the device's family | FR-027 |
| Never counted or summarised as unaffected, anywhere, including totals | FR-028 |
| Listed once in its own section with the recorded values and a reason | FR-030 |
| Included rather than omitted when family derivation yields nothing | FR-027a |

A reader must not be able to reach a screen, count, or summary in which an undetermined device
appears to be clean.

## Escaping

Every interpolated value is escaped at the point of interpolation, whether it came from Cisco's API
or the bundle page:

| Source | Treatment |
| --- | --- |
| `advisoryTitle`, `cves`, `sir` | escaped (advisory `summary` is known to carry raw HTML) |
| `publicationUrl` | escaped as an attribute value |
| Bundle title, `Doc ID`, dates | escaped — a scraped page is the least trustworthy input |
| Device names, models, releases | escaped |

No page- or API-supplied value may alter the document's structure, styling, or behaviour, or become
executable content (FR-012).

## Interaction

| Capability | Requirement |
| --- | --- |
| Filter and sort rows by severity and impacted count | FR-035 (SHOULD) |
| Per-device cross-reference: one device → every bundle advisory affecting it | FR-036 (SHOULD) |

Both must work with no network access, so any behaviour is inline. A CDN-hosted table library was
already rejected for the whole-fleet report for exactly this reason (spec 006, Decision 12).

## Default ordering

Severity rank (`critical` → `informational`, unknown last), then descending impacted device count,
then advisory identifier. The identifier tiebreak is what makes the order total and therefore
reproducible run to run (FR-029). Reuses the whole-fleet report's existing severity mapping so the
two layouts agree on what severity means.

## Relationship to the whole-fleet report

| | Whole-fleet | Bundle-scoped |
| --- | --- | --- |
| Row unit | device | advisory |
| Scope | every advisory affecting the inventory | only advisories the bundle lists |
| Produced when | no bundle supplied | a bundle resolves |
| Verdict rules | identical — one assessment feeds both | identical |

Neither may report a different verdict for the same device from the same assessment. The layouts
differ only in aggregation and scope.
