# Phase 1 Data Model: Bundle-Scoped Impact Reporting

**Feature**: 008-erp-bundle-scoped-report · **Date**: 2026-07-28

Nothing here redefines an existing entity. The per-device assessment result produced by spec 006 is
consumed unchanged; this feature adds a bundle, a per-advisory aggregation over that result, and the
rules governing both.

---

## 1. Bundle

The resolved scope of a run. Produced by `erp.py` from a bundle page; never persisted.

| Field | Source | Notes |
| --- | --- | --- |
| `bundle_id` | page `Doc ID`, cross-checked against the URL's `alertId` | e.g. `ERP-75736`. Disagreement is a resolution failure |
| `title` | page document title | Untrusted text (FR-012) |
| `published` | page `First Published` | The bundle's own date, distinct from any advisory's |
| `version` | page `Version` | e.g. `1.0`. Recorded so a revised bundle is visible |
| `url` | the submitted URL, normalised | Linked from the report (FR-031) |
| `advisory_ids` | `href` attributes of advisory links | Ordered, **deduplicated** (FR-014) |

### Validation

| Rule | On failure | Requirement |
| --- | --- | --- |
| URL is a Cisco Event Response address | reject before any network request; exit `2` | FR-004, FR-010 |
| A bare `ERP-#####` is accepted and expanded | — | FR-005 |
| Page is reachable within the fetch timeout | connectivity failure; exit `1`; no report | FR-010, FR-013 |
| `advisory_ids` is non-empty | explicit "no advisories identified"; exit `1`; no report | FR-010, FR-011 |
| page `Doc ID` equals the URL's `alertId` | resolution failure | Decision 2 |

A `Bundle` never reaches the report unless every rule passes. There is no partially-valid bundle.

---

## 2. Covered family set

The product families one advisory applies to. Determines a row's population, and **only** that.

```
covered(advisory) = families_answering(advisory) ∪ families_named(advisory)
                    ─── or, if both are empty ───
                    every queryable family
```

| Source | Derivation | Authority |
| --- | --- | --- |
| `families_answering` | families whose family-scoped question returned this advisory | Cisco's own answer — no inference |
| `families_named` | firewall families recognised in the advisory's `productNames` | Cisco's published product list |

### Invariants (FR-027b)

1. Narrowing may only reduce which rows an **undetermined** device appears in.
2. It can never exclude a device Cisco positively listed as impacted.
3. It can never move a device into *confirmed unaffected*.
4. An empty derivation widens to every family; it never empties a population.

Invariants 2 and 3 hold structurally, because impacted and unaffected are read from the device's own
assessment, never from the family set. The family set is consulted for one purpose only: deciding
whether an undetermined device belongs in a given row.

---

## 3. Bundle advisory row

One row of the report. Exactly one per advisory in `Bundle.advisory_ids` (FR-017, FR-019).

| Field | Source | Requirement |
| --- | --- | --- |
| `advisory_id` | `advisoryId` | FR-020 |
| `url` | `publicationUrl` | FR-020 |
| `published` | `firstPublished` | FR-021 |
| `title` | `advisoryTitle` | untrusted text |
| `severity` | `sir` | FR-029 ordering |
| `cvss` | `cvssBaseScore` | supplementary |
| `cves` | `cves` | shown in-row, never as its own row |
| `covered_families` | §2 | FR-026 |
| `population` | inventory devices whose family ∈ `covered_families` | FR-025, FR-026 |
| `impacted` | devices in `population` whose assessment lists this advisory | FR-022 |
| `unaffected` | devices in `population` with a positive not-impacted verdict | FR-025 |
| `undetermined` | devices in `population` whose assessment reached no conclusion | FR-024, FR-027 |
| `release_rollup` | `impacted` grouped by affected release | FR-022a |

Every advisory field comes from Cisco's API — for rows with at least one impacted device, from the
payload already retrieved; otherwise from a per-advisory lookup (research Decision 4). No field is
ever taken from the bundle page (FR-007, FR-008).

### The accounting invariant (FR-025)

```
len(impacted) + len(unaffected) + len(undetermined) == len(population)
```

This must hold for **every** row and is the report's own self-check. It is why the device is the
unit of count: a release-based denominator cannot close, because an undetermined device frequently
has no release Cisco recognises and so cannot be placed in one.

### Release rollup (FR-022a)

Presentation only, derived from `impacted`, and never a denominator:

```
5 devices · 2 affected releases (7.4.2.3, 7.4.2.4) · fixed in 7.4.4
```

---

## 4. Impacted product entry

| Field | Source | Notes |
| --- | --- | --- |
| `name` | inventory | As the inventory names it, so a reader can match their records |
| `model`, `release` | inventory | The recorded values |
| `first_fix` | `platforms[].firstFixes[].name` for this advisory | Absent renders as explicitly absent, never inferred (FR-023) |

---

## 5. Undetermined product entry

| Field | Source | Notes |
| --- | --- | --- |
| `name`, `model`, `release` | inventory | The recorded values |
| `reason` | the existing reason kind and detail | Rendered in the report's undetermined section (FR-030) |

Reason kinds are reused unchanged from spec 006 — `release_unknown`, `release_not_on_platform`,
`model_unmapped`, `field_missing`, `family_unsupported`, `check_incomplete`. This feature adds none.

Rendering rules: visually distinct using yellow **and** labelled in words, so meaning never depends
on colour (FR-024); counted in neither impacted nor unaffected, anywhere, including totals (FR-028).

---

## 6. Run totals

Stated once, independent of any row's population (FR-026a).

| Field | Notes |
| --- | --- |
| `devices_assessed` | every inventory row |
| `devices_undetermined` | across the whole run |
| `questions_asked` | distinct questions put to Cisco |
| `suppressed_advisories` | distinct advisories affecting the inventory that the bundle does not list (FR-016) |
| `partial_cause` | present when the run stopped early (FR-038) |

`suppressed_advisories` is a count, not an itemisation — it exists so the report cannot be mistaken
for a whole-fleet assessment, not to smuggle the whole-fleet result back in.

---

## 7. Worked example — ERP-75736 against the reference inventory

70 devices (37 FTD, 28 ASA, 5 FMC), 27 questions, 32 requests, 15 undetermined.

| Row | Covered | Population | Impacted | Unaffected | Undetermined | Sums |
| --- | --- | --- | --- | --- | --- | --- |
| `cisco-sa-onprem-fmc-authbypass-5JPp45V2` | FMC | 5 | 5 | 0 | 0 | ✅ 5 |
| `cisco-sa-asa-dos-FCvLD6vR` | ASA | 28 | 0 | 17 | 11 | ✅ 28 |
| `cisco-sa-ftd-snort3ssl-FBEKYXpH` | FTD | 37 | 11 | 22 | 4 | ✅ 37 |
| `cisco-sa-asaftd-ikev2-dos-eBueGdEG` | ASA, FTD | 65 | 50 | 0 | 15 | ✅ 65 |

The critical FMC row demonstrates the counting decision: **5 devices**, rolled up as **2 affected
releases** (7.4.2.3 ×3, 7.4.2.4 ×2), all fixed in **7.4.4**.

The ASA row demonstrates why undetermined devices cannot be dropped: 0 impacted, but 11 of 28
devices were never conclusively assessed. Rendered as "no impact" alone it would read as an all-clear
for 11 devices nobody assessed.

Under the rejected whole-inventory population, every row above would read `70`, and all 15
undetermined devices would appear in all 25 rows — about 375 markers, of which the FMC row's 15
would be nonsense, since an ASA appliance cannot run FMC software.

---

## 8. State transitions

None. A bundle is resolved, used, and discarded within one run; no bundle state, cache, or history
persists between runs. The per-device verdict lifecycle is unchanged from spec 006.
