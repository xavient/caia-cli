# Specification Quality Checklist: Affected Products Column in the Bundle-Scoped Report

**Purpose**: Validate specification completeness and quality before proceeding to planning
**Created**: 2026-07-28
**Feature**: [spec.md](../spec.md)

## Content Quality

- [x] No implementation details (languages, frameworks, APIs)
- [x] Focused on user value and business needs
- [x] Written for non-technical stakeholders
- [x] All mandatory sections completed

## Requirement Completeness

- [x] No [NEEDS CLARIFICATION] markers remain
- [x] Requirements are testable and unambiguous
- [x] Success criteria are measurable
- [x] Success criteria are technology-agnostic (no implementation details)
- [x] All acceptance scenarios are defined
- [x] Edge cases are identified
- [x] Scope is clearly bounded
- [x] Dependencies and assumptions identified

## Feature Readiness

- [x] All functional requirements have clear acceptance criteria
- [x] User scenarios cover primary flows
- [x] Feature meets measurable outcomes defined in Success Criteria
- [x] No implementation details leak into specification

## Notes

All items pass, before and after the clarification session (16/16 → 16/16). No item
changed state and there were no regressions.

Zero `[NEEDS CLARIFICATION]` markers: BRD-006 resolved the three user-facing decisions
(navigational-sentence removal, extract-plus-disclosure presentation, and the two column
titles) before this specification was written, and its remaining open questions had
defensible defaults, each recorded in the spec's Assumptions section rather than deferred.

### Clarification session 2026-07-28

Four gaps were found that the BRD had not addressed — all in the *how retrieval behaves
over a network* area, which the BRD treated only as a cost question. Five new requirements
and one new success criterion were added; the spec grew from 42 to 47 requirements and
from 11 to 12 measurable outcomes.

1. **Retry policy** (FR-043) — retry once on transport failures only. The measured
   "missing document" case is a success with an empty body, which is deterministic, so
   retrying it is waste. Attempts are capped at two.
2. **Unavailability detail** (FR-044, FR-045, SC-012) — a short per-row cause from a
   closed set of five, so an operator can separate a local network problem from a
   Cisco-side change. The `Unavailability` entity was tightened to match.
3. **Request pacing** (FR-046) — sequential with a small courtesy delay. Cisco publishes
   no request allowance for this host, so the product must not assume one; a throttled
   burst would mass-mark statements unavailable, making pacing a correctness concern
   rather than a timing one.
4. **Progress reporting** (FR-047) — reported through the caller-supplied mechanism the
   assessment already uses, so retrieval stays headless under FR-038 while the user does
   not face ~12 s of silence that reads as a hang.

**Contradiction found and repaired during the consistency pass.** Adding the retry made
FR-039 self-inconsistent: it bounded time "per advisory" while FR-043 permitted two
attempts, and its one-quarter aggregate target became unachievable on a degraded network.
FR-039 now bounds each *attempt*, relies on FR-043's cap of two for the per-advisory
worst case, and scopes the one-quarter target to runs that succeed without retry — while
still requiring a degraded run to complete and write its report. SC-009 was scoped to
match, and two edge cases were added for the large-document and recurring-failure paths.

### Issues found and fixed during validation (iteration 1)

Five requirements were written in language that could not have failed a test, plus one
leak of internal structure. All were corrected before the checklist was marked complete:

1. **FR-007** said the column's provenance "MUST be evident from the report itself" —
   an unfalsifiable claim about a reader's impression. Rewritten to require the report to
   *state* that the column carries Cisco's own statement rather than a finding about the
   reader's inventory.
2. **FR-031** triggered the disclosure control when a statement was "long enough to
   dominate its row" — an undefined threshold. Rewritten to remove the threshold entirely:
   every statement renders as extract plus remainder, and the control appears if and only
   if text lies beyond the extract. The presence of the control now *means* text is hidden,
   which is directly observable.
3. **FR-039** required that retrieval "SHOULD not materially lengthen a run". Quantified to
   no more than one quarter of total elapsed time, grounded in the measured 12 s of
   retrieval against a 72 s assessment.
4. **FR-040** said "substantially more data than the statements require". Rewritten as a
   concrete prohibition on transferring whole documents, with the measured 13–24 KB opening
   portion as the reference point.
5. **SC-009** inherited "a small fraction" from FR-039; aligned to the same one-quarter bound.
6. **Dependencies** named an internal module. Reworded to describe the documentation that
   becomes inaccurate without naming internal structure.

### Judgement calls worth surfacing at planning

- **"Cisco's advisory API" appears throughout.** This is an external vendor system and the
  governing constraint in the constitution, not this product's implementation, so it is
  treated as problem domain rather than an implementation detail.
- **FR-014's literal markup forms** (`["#fs"]`) and **FR-015's literal sentence** are source
  data shapes, quoted because the normalisations are unusable as requirements without them
  and because the constitution's Tests gate demands a test per normalisation.
- **SC-007** ("a reader can distinguish unavailable from no-products-affected") is
  qualitative. Retained deliberately: it is the feature's central safety property, it is
  verifiable by inspecting the rendered wording, and reducing it to a numeric proxy would
  weaken it.
- **FR-039 and FR-040 have no Given/When/Then scenario.** Both are performance and cost
  bounds carried by SC-009 instead; expressing them as user-story acceptance would be
  artificial.
