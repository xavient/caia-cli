# Implementation Plan: Affected Products Column in the Bundle-Scoped Report

**Branch**: `009-affected-products-column` | **Date**: 2026-07-28 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/009-affected-products-column/spec.md`

## Summary

Move each advisory's publication date into the Advisory column beside its CVSS score, retitle the
freed column **Affected Products** and fill it with Cisco's own `Vulnerable Products` and `Products
Confirmed Not Vulnerable` statements, and retitle the third column **Your impacted devices** so
Cisco's product scope cannot be mistaken for a finding about the reader's fleet.

The statements come from Cisco's per-advisory CSAF document, reached by following the `csafUrl` the
advisory API already returns in every record the report holds — so no URL is constructed and no
additional advisory-API request is made. A new shared-surface module `caia/csaf.py` owns retrieval and
the two permitted normalisations. Retrieval streams each response and stops once the top-level
`document` object parses, transferring **3.4%** of what a full read would cost (424 KB instead of 12.9
MB for the reference bundle). Every failure is non-fatal and renders as an explicit cause, never a
blank cell. Verdicts, counts and the whole-fleet report are untouched.

## Technical Context

**Language/Version**: Python 3.9+ (unchanged)

**Primary Dependencies**: None added. Standard library only for this feature — `urllib.request`,
`json`, `re`, `html`. Existing runtime set (`openpyxl`, `python-dotenv`) unchanged (FR-042).

**Storage**: N/A. Retrieved documents are held in memory for one run and never written to disk
(FR-025).

**Testing**: `unittest` (stdlib), run via `python -m unittest discover -s tests`. All new tests run
with no credentials and no network, from recorded fixtures — required by the constitution's Tests gate.

**Target Platform**: macOS, Windows, Linux — identical behaviour (FR-042).

**Project Type**: Single Python package that is both the `caia` CLI and an importable library.

**Performance Goals**: Scope retrieval adds ≤ ¼ of a run's elapsed time where retrievals succeed
without retry (FR-039). Measured: ~12 s of retrieval against a ~72 s assessment for a 70-device
inventory and a 25-advisory bundle. Advisory-API request count unchanged (FR-024).

**Constraints**: Each retrieval attempt time-bounded; at most two attempts per advisory (FR-043);
sequential with a fixed courtesy delay, never a burst (FR-046); ≤ 3.4% of document bytes transferred
(FR-040); report remains a single self-contained file rendering with no network (FR-036).

**Scale/Scope**: 25 advisories per bundle (reference), 70-device inventory. 42 KB of statement text
added to a report currently measured at 795 KB. Three modules modified (`bundle`, `bundle_report`,
`analyzer`), one added (`csaf`).

## Constitution Check

*GATE: evaluated against constitution **3.3.1** (both amendments enacted on this branch — 3.3.0 as
this feature's prerequisite, 3.3.1 to name `csaf` once Phase 0 chose it). Re-checked after Phase 1 —
see the gate outcome below.*

| Principle / constraint | Verdict | Basis |
| --- | --- | --- |
| **I. Standard-Library-First** | ✅ Pass | No new dependency. `urllib.request` + `json` for retrieval, `re` for normalisation, `html.escape` for rendering. The incremental read uses `json.JSONDecoder.raw_decode`, already in the stdlib (research Decision 2). |
| **II. Cross-Platform Parity** | ✅ Pass | No paths, no shell, no OS branch. Pure text and HTTP. |
| **III. CLI-First, Scriptable** | ✅ Pass | No new command, flag, or mode. The existing `--erp` path gains content. Nothing is reachable only interactively. |
| **IV. Conservative & Traceable Analysis** | ✅ Pass | The column cannot influence any verdict, count, population, family derivation, ordering, filter or sort (FR-011). An unavailable statement renders as an explicit cause and never as an absence (FR-026, FR-044) — the same discipline as an undetermined device never reading as unaffected. Text is rendered faithfully under exactly two enumerated normalisations (FR-012–FR-016). |
| **V. Secrets Hygiene & Data Locality** | ✅ Pass | Retrieval is unauthenticated (FR-022) and carries no inventory-derived data — not even the family/platform/release triple the advisory API is permitted (FR-023). No document reaches disk (FR-025). |
| **VI. Headless Shared Surface** | ✅ Pass | `csaf` is named in the enumeration as of **3.3.1**, enacted on this branch once Phase 0 chose a new module. The criterion already covered it in 3.3.0, so the amendment added no obligation. `csaf` must print nothing, prompt for nothing, consult no working folder, write no file, and not exit the process (FR-038); progress goes through a caller-supplied callback (FR-047). On the principle's error-versus-undecided clause — "a shared-surface function MUST report a failure to *reach* Cisco as an error rather than as a set of undecided verdicts" — `retrieve_many` returns `unreachable` causes rather than raising, and that is compliant rather than an exception. The clause protects verdicts, and a scope statement is not one: FR-011 forbids it from influencing any determination, so an unavailable statement cannot become an undecided verdict. The distinction the clause exists to preserve is preserved exactly, and more finely than raising would: `unreachable` ("we could not ask") and `no-content` ("we asked and Cisco published nothing") are separate causes a caller can act on differently, where an exception would collapse both into one signal. FR-029's non-fatal requirement is therefore not in tension with the clause — it is what lets the assessment's own verdicts survive a scope-retrieval failure untouched. |
| **Source of truth** | ✅ Pass | Every advisory fact — title, severity, score, CVEs, publication date, fixing release, affected platform — still comes from the advisory API. The document contributes two statements plus an identity check and a revision, and nothing else (contract table, FR-021). |
| **Scope selectors** | ✅ Pass | Untouched and not relied upon. The bundle page still supplies only membership and its own identity. |
| **Advisory scope statements** (new in 3.3.0) | ✅ Pass | This is the permission the feature exercises. Bounded to the two statements, located via the API-supplied pointer, identity cross-checked, API wins on disagreement, faithfully rendered under enumerated normalisations. |
| **Networking** | ✅ Pass | No new host. `sec.cloudapps.cisco.com` was admitted in 3.2.0 and extended to this resource in 3.3.0. Retrieval is time-bounded and cannot fail a run. |
| **Inputs/outputs** | ✅ Pass | Single self-contained file, never overwritten. All Cisco content escaped — and 3.3.0 records why that is a correctness rule: unescaped `<interface_name>` deletes the text after it. |
| **Consumers / released interface** | ⚠️ **Docs required** | `README.md`'s shared-surface table gains a `csaf.py` row, and its `erp.py` row ("the only module that talks to Cisco's Security Center") becomes false and must be corrected. `docs/index.html` mirrored. Same PR (Documentation gate). |
| **Tests gate** | ✅ Pass by design | One test per normalisation plus one asserting no other alteration occurs (FR-013) — required verbatim by 3.3.0. Headless property covered. All tests credential-free and network-free. |
| **Versioning gate** | ✅ Pass | Shared surface gains a module → MINOR product bump. `VERSION` **4.2.1 → 4.3.0**. |
| **Branching** | ✅ Pass | Feature branch `009-affected-products-column` off `main`; merges via PR. |

### Gate outcome

**Pass, with one mandatory in-PR obligation remaining.**

- ✅ **Constitution 3.3.1 — done.** `csaf` added to Principle VI's module enumeration and to the
  Consumers released-interface list. PATCH: the criterion already reached the module, so the amendment
  added no obligation and widened no bound. This discharged 3.3.0's only outstanding follow-up item.
- ⚠️ **`README.md` + `docs/index.html` — outstanding, by design.** The shared-surface table gains a
  `csaf.py` row, and its `erp.py` row ("the only module that talks to Cisco's Security Center") must
  be corrected. These belong to the commit that *adds* the module, not to the amendment: the
  Documentation gate forbids either document describing a capability the tool does not have, and
  `caia/csaf.py` does not exist yet. Both land in this same pull request.

Neither is a violation needing justification in Complexity Tracking.

Re-checked after Phase 1 design: no verdict changed. The design adds no dependency, no host, no
command, and no path by which the new column can reach a verdict.

## Project Structure

### Documentation (this feature)

```text
specs/009-affected-products-column/
├── plan.md                              # This file
├── research.md                          # Phase 0 — 7 decisions, all measured
├── data-model.md                        # Phase 1 — ScopeStatement, Block, AdvisoryScope, causes
├── quickstart.md                        # Phase 1 — validation guide
├── contracts/
│   ├── csaf-access.md                   # Phase 1 — external interface (new)
│   └── affected-products-column.md      # Phase 1 — report contract (amends spec 008's)
├── checklists/
│   └── requirements.md                  # From /speckit-specify + /speckit-clarify
└── tasks.md                             # Phase 2 — NOT created by /speckit-plan
```

### Source code (repository root)

```text
caia/
├── csaf.py            # NEW — shared surface. The only module that reads Cisco's published
│                      #   advisory documents. Retrieval (streamed, document-only, paced, one
│                      #   transport retry), classification into the five causes, the two
│                      #   normalisations, the Block model, and extract selection. Pure functions
│                      #   separated from I/O, mirroring erp.py's parse()/fetch() split.
├── bundle.py          # + Row.csaf_url property; + scope_targets() pure helper.
│                      #   Aggregation, families, populations and ordering UNCHANGED.
├── bundle_report.py   # Column titles; date relocated into column 1; Affected Products cell
│                      #   (headings, extract, <details>, unavailability notice, provenance line);
│                      #   header missing-count; revision appendix; CSS/JS.
├── analyzer.py        # Fetch scopes between the assessment and the report, reporting progress
│                      #   through the existing ui callbacks; pass scopes into the report.
├── erp.py             # UNCHANGED — deliberately. See research Decision 1.
├── psirt.py           # UNCHANGED — csafUrl is already in every record it returns.
├── assessment.py      # UNCHANGED.
├── matching.py        # UNCHANGED.
├── html_report.py     # UNCHANGED — whole-fleet report untouched (FR-037).
└── inventory.py       # UNCHANGED.

tests/
├── test_csaf.py                    # NEW — normalisation (one test per rule + a no-other-change
│                                   #   test), extract, incremental read, classification, retry,
│                                   #   pacing, identity, headless property.
├── fixtures/csaf_documents.py      # NEW — recorded `document` objects: worked example,
│                                   #   product-heading multi-section, procedure-heading
│                                   #   (cisco-sa-ftd-tcp-dos-rHfqnwRg), raw <>& case, and the
│                                   #   four failure bodies.
├── test_bundle.py                  # + csaf_url, scope_targets, accounting invariant unchanged.
├── test_bundle_report.py           # + column titles, date position, cell structure, escaping
│                                   #   (asserting trailing text survives), unavailability.
└── test_bundle_flow.py             # + verdicts identical across retrieval success/partial/total
                                    #   failure; no disk writes; progress reported.

.specify/memory/constitution.md      # DONE — 3.3.0 → 3.3.1 (Principle VI + Consumers enumerations)
README.md                            # shared-surface table: + csaf.py, correct erp.py
docs/index.html                      # mirrored
VERSION                              # 4.2.1 → 4.3.0
```

**Structure Decision**: single package, no new layer. The feature slots into the existing
one-module-per-external-concern shape — `psirt` for the advisory API, `erp` for the bundle page, and
now `csaf` for published advisory documents. Research Decision 1 records why neither existing module
was extended: `erp.py` is deliberately built with no route to supplying advisory facts, and `psirt.py`
owns the credentials FR-022 forbids this request from carrying.

### Data flow

```text
assessment.analyze()             → devices (each Impacted device's advisories carry csafUrl)
analyzer.fetch_missing_records() → records for zero-impact advisories (also carry csafUrl)
bundle.build_rows()              → rows                                    [pure, unchanged]
bundle.scope_targets()           → {advisory_id: csaf_url}                 [pure, NEW]
csaf.retrieve_many(targets, on_progress=…)
                                 → {advisory_id: AdvisoryScope}            [NEW, headless]
bundle_report.build_and_write(…, scopes=…)
                                 → report                                  [renders, never fetches]
```

The seam is `scopes` as an optional argument. Omitted, every cell renders unavailable rather than
blank — an older caller cannot produce a report that reads as "no products affected".

## Implementation sequence

Ordered so each step is independently verifiable and the risky work is proven before anything depends
on it.

| # | Step | Proves |
| --- | --- | --- |
| 1 | `csaf` pure core: `Block` model, the two normalisations, extract selection | Worked example matches character for character (SC-003); FR-013's per-normalisation tests exist before any I/O |
| 2 | `csaf` retrieval: streamed document-only read, strict decode, cap + fallback | FR-040's 3.4% claim; the mid-character trap is closed |
| 3 | `csaf` classification, retry, pacing | The five causes are distinct and reachable; two-attempt cap; pacing asserted on an injected clock |
| 4 | `bundle.Row.csaf_url` + `scope_targets()` | Every bundle advisory has a target; accounting invariant untouched |
| 5 | `bundle_report` columns and cell rendering | Column titles, date relocation, headings, extract, disclosure, escaping-with-trailing-text |
| 6 | `bundle_report` unavailability, header count, revision appendix | Never blank; zero stated; provenance recorded |
| 7 | `analyzer` wiring + progress | Verdicts identical across success/partial/total retrieval failure; no silent pause |
| 8 | README, docs, VERSION (constitution 3.3.1 already enacted) | Documentation and versioning gates |

Step 1 before step 2 is deliberate: the normalisation rules are the part a reviewer must trust, and
they are provable from recorded text with no network at all.

## Risks carried into implementation

| Risk | Mitigation in this plan |
| --- | --- |
| An escaping bug deletes text invisibly — a test that only checks the placeholder *appears* would miss it | Tests must assert the text **after** `<interface_name>` survives, not merely that the placeholder renders (quickstart §2) |
| The incremental read corrupts text at a chunk boundary | Strict decode; `UnicodeDecodeError` → read more (contract, research Decision 2). Unexercised by the current sample, which is exactly why it is a written rule |
| `document` is not the first key in some future advisory | Buffer cap plus fallback to a full read; failing that, cause `unreadable`. Verified first-key in 25 of 25 today |
| A new failure mode renders as a blank cell | The cause set is closed (FR-045); anything unclassifiable is `unreadable`, never omitted |
| Scope text leaks into a determination during later maintenance | FR-011 as a requirement, `AdvisoryScope` keyed by advisory and never by device, and no parsed product list to tempt inference |
| Expanding a disclosure reflows neighbouring rows | Explicit widths on the two scope-bearing columns — the same fix 4.2.1 applied to the appendix tables |

## Complexity Tracking

> No constitutional violations require justification. The two ⚠️ items in the Constitution Check are
> recorded in-PR obligations — a PATCH amendment and a documentation update — not deviations.
