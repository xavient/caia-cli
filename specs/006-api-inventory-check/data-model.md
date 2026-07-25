# Phase 1 Data Model: Inventory-Driven Vulnerability Check via the Cisco PSIRT API

Nothing here is persisted. Every entity is derived in memory during a run and rendered into
the report; the only file written is the report itself. Credentials are the sole exception —
they are read from existing per-user storage, never written by a run.

---

## Entities

### Device (derived, one per inventory row)

The unit the report is organised around. Produced by the existing inventory loader, extended
with the fields this feature derives.

| Field | Source | Notes |
| --- | --- | --- |
| `name` | inventory | Firewall name; reproduced verbatim in the report |
| `model` | inventory | Raw model string, e.g. `ASA 5506`, `Cisco Firepower 3130 Threat Defense` |
| `family` | inventory | Firewall type folded as today (`ASAv` → `ASA`) |
| `raw_version` | inventory | Release exactly as recorded, e.g. `9.16(4)67` |
| `priority` | inventory | Used for sorting in the report; not part of any verdict |
| `os_type` | derived | Lower-cased family used to address Cisco, e.g. `asa`, `ftd`, `fmc` |
| `release` | derived | Normalised release (research Decision 6), e.g. `9.16.4.67` |
| `platform_alias` | derived | Mapped alias (Decision 7), or `None` for platform-less families, or unset when unmappable |
| `verdict` | derived | Exactly one of the three values below |
| `reason` | derived | Present if and only if `verdict` is Needs review |
| `advisories` | derived | Non-empty if and only if `verdict` is Impacted |

**Invariants.**
- Every inventory row yields exactly one Device, and every Device carries exactly one verdict (FR-007, SC-002).
- `advisories` non-empty ⟺ `verdict == Impacted` (FR-008, FR-025).
- `reason` present ⟺ `verdict == Needs review` (FR-028, SC-004).
- Original inventory columns are never rewritten, only annotated (FR-024).

---

### Check (derived, one per distinct query)

The deduplication unit — what Cisco is actually asked about. Many Devices map to one Check.

| Field | Notes |
| --- | --- |
| `os_type` | Cisco family identifier |
| `platform_alias` | The alias, or `None` for families that take no platform |
| `release` | Normalised release |
| `outcome` | The classified result (see the outcome table below) |
| `advisories` | Advisories returned, if any |
| `devices` | Back-reference to every Device sharing this Check |

**Invariants.**
- Identity is the tuple `(os_type, platform_alias, release)`; Cisco is asked at most once per identity (FR-020, SC-008).
- Every Device with a mappable platform and a non-empty release belongs to exactly one Check.
- A Device that cannot produce a Check identity (unmappable model, missing field, unsupported family) never reaches the API and is resolved locally to Needs review.

---

### Verdict (enumeration)

| Value | Meaning | Precondition |
| --- | --- | --- |
| `Impacted` | Cisco lists ≥1 advisory for this release on this platform | 200 with a non-empty advisory list |
| `Not impacted` | Cisco confirmed the device is clean | 404 `NO_DATA_FOUND` **and** both confirmations of Decision 4 |
| `Needs review` | No trustworthy verdict; asserts nothing about safety | everything else |

`Not impacted` is the only verdict that requires positive confirmation of two independent
facts. Every failure mode in the system resolves toward `Needs review`, never toward
`Not impacted` (FR-010, SC-003).

---

### Reason (derived, attached to Needs review)

The reason is a closed set of kinds, so it can be tested exhaustively and — later — filtered
on. Each carries the detail a reader needs to act.

| Kind | Detail carried | Reader's next step |
| --- | --- | --- |
| `release_unknown` | The release as recorded *and* as normalised | Correct the inventory, or accept that Cisco has purged an end-of-support train |
| `release_not_on_platform` | The platforms Cisco *does* list for that release (FR-012) | Decide whether the model or the release is wrong |
| `model_unmapped` | The raw model string | Add the model, or note Cisco has no alias for that platform yet |
| `field_missing` | Which field was blank (model or release) | Fill in the inventory |
| `family_unsupported` | The family as recorded | Out of this mode's coverage; use the advisory-driven mode |
| `check_incomplete` | That the check did not complete | Re-run; possibly transient |

**Invariant.** A reason is human-readable without reference to the tool's source or its
authors (SC-004) — no bare status codes, no internal identifiers.

---

### Advisory (from Cisco, per Check)

| Field | Cisco source | Used for |
| --- | --- | --- |
| `advisory_id` | `advisoryId` | Row label; link text |
| `title` | `advisoryTitle` | Description (escaped) |
| `severity` | `sir` | Severity display and ordering |
| `cvss` | `cvssBaseScore` | Supplementary (FR-027 neighbourhood) |
| `cves` | `cves` | CVE identifiers (FR-027) |
| `url` | `publicationUrl` | Link to Cisco's published advisory (FR-026) |
| `first_fix` | `platforms[].firstFixes[].name` | The remediation target (FR-026) |

**Observed guarantees** (from the spike, 561 advisory-platform pairs across 103 distinct
advisories): every returned platform entry had `vulnerabilityState == "vulnerable"` and every
one carried a `firstFixes` entry. Cisco also scopes the response to the queried platform —
querying `ftd`/`FWL3100` returned only "Cisco Secure Firewall 3100 Series" platform entries.
So a returned advisory needs no further filtering to be considered applicable.

**Invariants.**
- Every field is treated as untrusted text; none may alter report structure or behaviour (FR-033).
- `url` is rendered as a link but its value is still escaped as an attribute.
- A missing `first_fix` is rendered as absent, never as a guess.

---

### PlatformCatalogue (from Cisco, per family, per run)

Maps alias → display name for one family. Retrieved from `/platforms`; not persisted
(Decision 11).

| Use | Requirement |
| --- | --- |
| Validate a locally-mapped alias before querying | FR-019 |
| Detect a platform Cisco has not yet aliased | Decision 9 |

Absent for families that take no platform (`fmc`).

---

### ReleaseCatalogue (from Cisco, per family, per run)

The set of releases Cisco recognises, and for platform-bearing families the platforms each
release runs on. Retrieved from `/OS_version/OS_data`.

| Use | Requirement |
| --- | --- |
| Distinguish "release unknown" from "release clean" | FR-011, Decision 4 |
| Name the platforms a release *does* run on | FR-012 |

**Shape warning.** Rows are **not** uniform across families: `asa` and `ftd` rows carry
`nos_version`, `nos_type` and `platform_name`; `fmc` rows carry only `nos_version` and
`nos_type`, with no `platform_name` key at all. Any consumer must tolerate its absence
(Decision 8).

---

### RunSummary (derived, rendered once)

| Field | Requirement |
| --- | --- |
| Run date and time | FR-031 |
| Inventory file used | FR-031 |
| Devices assessed | FR-031 |
| Count per verdict | FR-031, SC-018 |
| Partial-run flag and cause | FR-016, SC-019 |
| Coverage statements | FR-032 |

---

### CiscoCredentials (read-only during a run)

| Field | Storage | Handling |
| --- | --- | --- |
| Client identifier | Per-user config, or environment | Not a secret; echoed at its prompt (FR-037) |
| Client secret | Per-user config, or environment | Never displayed, logged, or written anywhere but the config file (FR-049) |

Resolution order is the project's existing one: environment, then per-user config file
(FR-046). Empty or whitespace-only is treated as absent (FR-047).

---

## Check outcome → Verdict state map

The complete decision table. Read top to bottom; the first matching row wins.

| # | Condition | Verdict | Reason kind |
| --- | --- | --- | --- |
| 1 | Model or release blank in the inventory | Needs review | `field_missing` |
| 2 | Family not one this mode can query | Needs review | `family_unsupported` |
| 3 | Model maps to no alias, or to an alias absent from the live platform catalogue | Needs review | `model_unmapped` |
| 4 | API responded 200 with ≥1 advisory | **Impacted** | — |
| 5 | API responded 406 `INVALID_<FAMILY>_VERSION` | Needs review | `release_unknown` |
| 6 | API responded 404 `NO_DATA_FOUND`, and the release is **absent** from the release catalogue | Needs review | `release_unknown` |
| 7 | API responded 404 `NO_DATA_FOUND`, release present, but the platform is **not** confirmed for that release | Needs review | `release_not_on_platform` |
| 8 | API responded 404 `NO_DATA_FOUND`, release present, platform confirmed | **Not impacted** | — |
| 9 | Authentication rejected, quota exhausted, transport failure, or unparseable body | Needs review | `check_incomplete` |
| 10 | Any response not covered above | Needs review | `check_incomplete` |

**Notes on the table.**

- Rows 1–3 are resolved locally and consume no request.
- Row 6 exists because a `404` can be returned for a release Cisco does not hold at all, so
  the catalogue is consulted even after a "successful" negative answer.
- Row 7 is where the platform-name reconciliation of Decision 5 applies. If the alias cannot
  be reconciled to a catalogue platform name, the condition is *not* confirmed and this row
  matches — failing closed into Needs review rather than falling through to row 8.
- Row 8 is the only path to `Not impacted`, and it requires rows 5, 6 and 7 to have all been
  ruled out.
- Row 9 covers the partial-run case: remaining devices take this outcome and the RunSummary
  is flagged partial (FR-016).

## Run outcome → exit status

| Outcome | Report written | Exit |
| --- | --- | --- |
| Run completed; any mix of verdicts, including all Needs review | yes | 0 (FR-053) |
| Run completed partially (Cisco unreachable or quota reached mid-run) | yes, flagged partial | 0 |
| Cisco credentials unavailable | no | non-zero (FR-048) |
| Credentials rejected at run start | no | non-zero (FR-014) |
| Inventory unusable or empty | no | non-zero (FR-055) |
| Output folder unwritable | no | non-zero (FR-054) |
| `--api` combined with the advisory-driven mode | no | non-zero (FR-003) |
| Interrupted by the operator | no | 130 (FR-052, Principle III) |
