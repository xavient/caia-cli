# Specification Quality Checklist: Bundle-Scoped Impact Reporting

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

- Items marked incomplete require spec updates before `/speckit-clarify` or `/speckit-plan`

### Iteration 1 — 2026-07-28

Two [NEEDS CLARIFICATION] markers remain, both raised deliberately rather than guessed. Each
changes numbers a reader acts on, and each has more than one defensible reading:

1. **FR-022 — the counting unit for "impacted products."** Device, distinct affected release, or
   hardware-model-and-release combination. Against the current inventory `CVE-2026-20079` yields
   5, 2, and 3 respectively. The originating request described the expected answer as "2
   products", which points away from the per-device reading a naive implementation would take —
   so this cannot be defaulted safely.
2. **FR-025 — the evaluated population per row.** Every queryable inventory device, or only
   devices in the families an advisory names. This sets the denominator behind FR-025 and FR-026
   and interacts with FR-027's undetermined-device scoping.

Both are scope-level decisions under the prioritisation rule (scope > security/privacy > UX >
technical), which is why they were kept as markers rather than resolved by assumption.

Fixes applied in this iteration:

- **Scope bounding.** Eight explicit scope boundaries added to Assumptions, following the house
  convention in specs 006 and 007 of stating boundaries inline rather than in a separate section.
- **SC-008 made measurable.** "Within roughly the time a whole-fleet run takes today" replaced
  with a bounded comparison (no more than 25% added elapsed time), so it can be verified.
- **FR-022 strengthened** to require the count to be stated, not merely the products listed.

### Iteration 2 — 2026-07-28

Both clarifications answered and folded in; **all 16 items now pass**. Recorded in the spec's
Clarifications section with the reasoning, and propagated to every dependent requirement rather
than only to the two that carried the markers:

- **Counting unit = device**, with a per-row rollup by affected release (FR-022, FR-022a). The
  decisive constraint was FR-025: a release-based denominator cannot close, because an
  undetermined device often has no release Cisco recognises and could not be placed in one.
- **Row population = family-scoped**, whole-run totals stated once (FR-025, FR-026, FR-026a).
  A single whole-inventory denominator was rejected on safety grounds, not readability: ~375
  undetermined markers across 25 rows, most of them meaningless, would train readers to
  disregard the marker Principle IV depends on.
- **FR-027a/FR-027b added** to pin down family derivation — union of the families Cisco returned
  the advisory for and those in its published product list, failing open to every family. FR-027b
  makes the direction of the safety guarantee explicit: scoping may only narrow which rows an
  *undetermined* device appears in, never suppress an impacted device or manufacture an
  unaffected one. This replaced what had been deferred to planning, since leaving it open would
  have let the plan choose an unsafe narrowing.
- **Dependent sections realigned**: two new acceptance scenarios for family scoping and one for
  the fail-open case, a new Covered family set entity, FR-026a's run totals reflected in SC-003,
  and the row-population item removed from Deferred to planning.
- **One item newly deferred**: how a row with many impacted devices is presented without
  truncation. One advisory in the reference bundle impacts 50 of 70 devices, and FR-033's
  self-containment rules out loading anything on demand.

### Constitutional notes carried to planning

Not checklist items, but recorded here so the plan's Constitution Check cannot miss them:

- Fetching a bundle page adds `sec.cloudapps.cisco.com` as an endpoint the analyzer itself
  contacts. Technology & Data Constraints designate that a reviewed change, requiring a
  constitution amendment **before implementation** — the same gate spec 006 passed through for
  the advisory API hosts. **Resolved**: amendment applied 2026-07-28, constitution 3.1.0 → 3.2.0,
  on this feature branch as specs 006 (`cb6938a`) and 007 (`e043d41`) both did.
- Principle IV is the binding constraint on the report layout: FR-024 through FR-028 exist
  because a device whose assessment is undetermined has no advisory list at all, so it can
  neither be asserted as impacted nor excluded as clean.
- Principle VI requires bundle resolution and filtering to be headless (FR-039, FR-040); the
  prompt and report writing stay in the terminal program.
- Principle V bounds what may leave the machine: bundle resolution transmits no inventory-derived
  data (FR-037).
