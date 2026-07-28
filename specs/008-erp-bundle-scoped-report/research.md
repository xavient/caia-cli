# Phase 0 Research: Bundle-Scoped Impact Reporting

**Feature**: 008-erp-bundle-scoped-report · **Date**: 2026-07-28

Every observation below was taken against the live sources on 2026-07-28 using ERP-75736 and the
70-row reference inventory. Where a finding contradicts an assumption a reader might reasonably
hold, that is called out, because those are the findings that shaped the design.

---

## Decision 1 — Resolve the bundle page with the standard-library HTML parser, matching on `href`

**Decision**: Fetch the bundle page with `urllib.request`, feed it to an `html.parser.HTMLParser`
subclass, and collect advisory identifiers from `href` attributes of anchor elements matching
`CiscoSecurityAdvisory/(cisco-sa-…)`. The same single parse pass also accumulates the page's text,
which Decision 2 needs.

**Rationale**: Measured both candidate approaches against the live page (181,576 bytes, HTTP 200
in 0.54 s):

| Approach | Result |
| --- | --- |
| Lexical scan of the whole document | 25 unique identifiers |
| `HTMLParser`, `href` attributes only | 25 unique identifiers |

They agree exactly, and no identifier appeared in the page's text but not in a link. The parser is
chosen anyway for two reasons that matter beyond this one page: it cannot be fooled by an advisory
identifier mentioned in prose (which would silently widen the bundle's scope, violating FR-007's
"scope only" boundary), and it yields the bundle's own metadata in the same pass instead of
requiring a second regex over raw markup.

`html.parser` is standard library, so Principle I is satisfied with no new dependency.

**Alternatives considered**:
- *Lexical scan over raw markup* — equally accurate here, fewer lines, but scope-widening on any
  page that names an advisory in prose. Rejected: the failure is silent and enlarges scope.
- *A third-party HTML parser* — no capability the standard library lacks. Rejected under
  Principle I.
- *Driving a real browser* — the earlier `curl` timeout suggested the page might need one. It does
  not: `urllib` fetched it in 0.54 s on the first attempt, both with and without a browser
  user-agent. Rejected as unnecessary and impossible under Principle I.

---

## Decision 2 — Take the bundle's own identity from the page; take nothing else

**Decision**: Extract four values from the page — `Doc ID` (`ERP-75736`), the document title,
`First Published` (`2026 March 4 16:00 GMT`), and `Version` (`1.0`). Cross-check the extracted
`Doc ID` against the `alertId` in the submitted URL and treat disagreement as a resolution failure.
Take **no** advisory fact from the page, even though the page displays advisory titles, CVE
identifiers, severities, and CVSS scores in its table.

**Rationale**: FR-031 requires the report to identify the bundle it covers, and Cisco publishes no
API equivalent (Decision 3), so the page is the only source. This is permissible because the
bundle's identity is not an advisory fact — it is the identity of the scope selector. The
distinction is exactly what keeps the constitution's "no scraped or cached-as-authoritative
alternatives" rule intact: the page contributes *which advisories are in scope* and *what that
scope is called*; every fact about an advisory comes from Cisco's API.

All four values extract cleanly, and the URL's `alertId` agreed with the page's `Doc ID`. The
cross-check is cheap and catches a redirect to a different or generic page — a case that would
otherwise produce a confidently-labelled report about the wrong bundle.

**Alternatives considered**:
- *Take advisory titles and severities from the page too, saving requests* — rejected outright.
  Two sources for the same fact will eventually disagree, and the page is not the authority. It
  would also make FR-008 untestable.
- *Derive the bundle title from the URL alone, parsing nothing* — leaves the report unable to name
  the bundle in human terms. Rejected: a report an analyst files needs to say which publication it
  covers.

---

## Decision 3 — There is no bundle endpoint; the page fetch is unavoidable

**Decision**: Accept a page fetch as the only way to resolve a bundle, and record
`sec.cloudapps.cisco.com` as a new endpoint requiring a constitution amendment (Decision 9).

**Rationale**: `GET /security/advisories/v2/eventresponse/ERP-75736` returns **HTTP 404**. Cisco's
advisory API exposes advisories by identifier, CVE, product, OS version, severity, and publication
date, but has no concept of an Event Response bundle.

**Alternatives considered**:
- *Reconstruct the bundle from a publication-date window* — `GET /all/firstpublished?startDate=
  2026-03-04&endDate=2026-03-05` returns 27 advisories: all 25 the bundle lists, plus
  `cisco-sa-clamav-css-Fn4QSZ` and `cisco-sa-webex-xss-TZFTbbwN`, which are same-day publications
  belonging to no firewall bundle. So the date window is a **superset**, not the bundle. Using it
  as the scope would silently import advisories Cisco did not bundle, and it needs the bundle's
  publication date, which itself comes from the page. Rejected as a substitute; see Decision 4 for
  why it was also rejected as a cross-check.
- *Ask the user to paste the advisory identifiers* — defeats the feature's whole purpose (SC-001).

---

## Decision 4 — Fetch metadata individually for advisories that impact nothing

**Decision**: After filtering, for each bundle advisory that appears in no device's result, issue
one `GET /advisory/{advisoryId}`. Do not use a date-window query.

**Rationale**: An advisory that impacts nothing is never returned by any device-scoped question, so
the report has no title, severity, or publication date for it — yet FR-017 requires its row. The
per-advisory lookup is exact, needs no date semantics, and is naturally bounded: measured at **1 of
25** for ERP-75736, worst case the bundle size. At the existing ~2.1 s pacing that is 2 s typically
and about 53 s in the pathological case where a bundle touches nothing at all.

Every advisory that *does* impact at least one device already carries `advisoryId`,
`advisoryTitle`, `sir`, `cvssBaseScore`, `cves`, `publicationUrl`, `firstPublished`,
`productNames`, and `platforms[].firstFixes[]` in the payload the tool retrieves today — verified
directly. So the common case costs **zero** additional requests, and the publication date FR-021
requires needs no lookup at all for those rows.

**Alternatives considered**:
- *One date-window request covering the whole bundle* — one request instead of N, but it returns a
  superset that must then be filtered back to the bundle, and it requires trusting that every
  advisory in a bundle shares the bundle's publication date. A re-published advisory carried into a
  later bundle would break that. Rejected: more moving parts, a date-semantics assumption, and no
  saving in the common case (where N is 0 or 1).
- *Using it as a parse-regression cross-check* (deliberated in the spec) — **rejected**. It cannot
  distinguish "the page parse missed an advisory" from "the bundle legitimately excludes a same-day
  publication", which is precisely the ambiguity the two extra advisories demonstrate. A check that
  cannot fail cleanly is worse than none; FR-009's advisory count shown to the user before the run
  is the honest check, because a human recognises 24-instead-of-25 immediately.

---

## Decision 5 — Derive an advisory's covered families from two sources, union, fail open

**Decision**: The families an advisory covers are the union of:

1. the families of inventory devices for which Cisco returned that advisory, and
2. the firewall families named in the advisory's own `productNames`.

If neither source yields a family, treat the advisory as covering **every** queryable family.

**Rationale**: FR-025's per-row population depends on this, and getting it wrong in the narrowing
direction would suppress an undetermined device — the exact Principle IV failure the feature
exists to prevent.

Source 1 is authoritative and free: the tool asks Cisco per family, so an advisory returned by the
`fmc` question is one Cisco applies to FMC. No inference. Derived across the reference bundle it
produced clean, unsurprising sets — `[FMC]`, `[ASA, FTD]`, `[FTD]`, `[ASA]`, `[FMC, FTD]`.

Source 1 alone is insufficient, because an advisory can cover a family that happens to have no
impacted device in *this* inventory. Source 2 closes that gap and is present in the payload already
retrieved (`productNames`), so it also costs nothing. Verified on two advisories:

| Advisory | `productNames` entries | Firewall families named |
| --- | --- | --- |
| `cisco-sa-ftdfmc-dir-trav-wERgjhWq` | 117 | `FMC`, `FTD` — matches its title |
| `cisco-sa-snort3-multi-dos-XFWkWSwz` | 59 | `FTD` — correctly ignoring the non-firewall products it also lists (Cyber Vision, UTD SNORT IPS Engine) |

The fail-open rule makes the whole derivation safe by construction: the worst outcome of a failed
derivation is a noisier report, never a suppressed device. FR-027b states the invariant directly —
family derivation may only narrow which rows an *undetermined* device appears in, and can never
suppress an impacted device or manufacture an unaffected one.

**Alternatives considered**:
- *A single whole-inventory population for every row* — needs no derivation at all and was the
  first recommendation. Rejected on safety grounds, not readability: with 15 undetermined devices
  across 25 rows it emits roughly **375** undetermined markers, the large majority meaningless (an
  ASA appliance marked undetermined against an FMC-only advisory it cannot run). A marker that
  appears everywhere is a marker readers learn to skip, which erodes the very signal Principle IV
  depends on. Retained instead as the run-level total, FR-026a.
- *`productNames` only* — discards the authoritative source in favour of string interpretation.
  Rejected.
- *Mapping families from advisory title keywords* — guessing from prose. Rejected under
  Principle IV.

---

## Decision 6 — Order rows by severity, then impacted device count, then identifier

**Decision**: Sort by Cisco's severity rank, then by descending count of impacted devices, then by
advisory identifier. Reuse the existing `_SEVERITY_ORDER` mapping
(`critical` 0, `high` 1, `medium` 2, `low` 3, `informational` 4, unknown 9).

**Rationale**: Puts the most urgent, widest-reaching work first, which is the order a change window
is planned in. The identifier tiebreak makes the order total, satisfying FR-029's determinism
requirement — without it, two advisories of equal severity and equal reach could order arbitrarily
between runs. Reusing the existing mapping keeps the two report layouts consistent about what
"severity" means.

**Alternatives considered**:
- *Bundle-page order* — more directly auditable against Cisco's publication, but buries a critical
  advisory below a medium one. Rejected for the default; FR-035's sort controls let a reader reach
  any order they want.
- *Impacted count first* — an advisory hitting 50 devices at medium severity would outrank a
  critical hitting 5. Rejected: severity is the stronger signal.

---

## Decision 7 — Three new modules, two of them joining the shared surface

**Decision**:

| Module | Role | Shared surface |
| --- | --- | --- |
| `caia/erp.py` | the only module that talks to Cisco's Security Center: fetch and parse a bundle page into a `Bundle` | ✅ |
| `caia/bundle.py` | pure: family derivation, filtering an assessment to a bundle, building rows | ✅ |
| `caia/bundle_report.py` | render the bundle-scoped HTML report | ✖ |

**Rationale**: This mirrors the split the package already uses and that Principle VI codifies —
`psirt` performs I/O, `matching` is pure and owns the safety property, `html_report` renders. Each
new module takes exactly one of those roles, so nothing new has to be reasoned about.

`erp.py` and `bundle.py` belong *in* the shared surface. The ERP parse and the family derivation
are precisely the fragile, safety-bearing logic that a second consumer would otherwise
reimplement — and a second, divergent answer about which advisories are in scope is the same class
of harm Principle VI exists to prevent. `bundle_report.py` stays outside it, like `html_report.py`.

Filtering was considered for `matching.py`, which already owns the verdict rules. Rejected:
`matching` is cohesive around *per-device* verdicts, and this logic aggregates *per advisory*.
Adding it there would blur a boundary that is currently crisp.

**Alternatives considered**:
- *One `bundle.py` doing fetch, parse, filter, and render* — fewer files, but mixes I/O with pure
  logic and so makes the pure part untestable without mocking a network call. Rejected: the
  existing `psirt`/`matching` separation exists for exactly this reason.
- *Keeping both new modules out of the shared surface* — avoids amending Principle VI's module
  list, but leaves a second consumer to reimplement the ERP parse. Rejected as the wrong trade.

---

## Decision 8 — Product version 4.2.0 (MINOR)

**Decision**: Bump `VERSION` 4.1.0 → **4.2.0**.

**Rationale**: The shared surface *gains* two modules and gains no incompatible change; the
existing surface contract (`analyze`, `load_catalogues`, `families_in`, `describe_check`, the
verdict vocabulary, the `psirt` client and its error types, `load_inventory`, the device record
shape) is untouched. The whole-fleet report and every existing command-line behaviour are
unchanged, and a user who supplies no bundle sees no difference. Under the constitution's
versioning gate — "MINOR for an addition, MAJOR for an incompatible change" — that is MINOR.

MAJOR would be correct only if the bundle layout replaced the whole-fleet report. It does not
(FR-003), which is what keeps this bump small.

---

## Decision 9 — Constitution amendment 3.1.0 → 3.2.0 (MINOR), applied before implementation

**Decision**: Amend `.specify/memory/constitution.md` in one edit before any implementation task
begins. **Applied on this branch on 2026-07-28.** Three clauses:

1. **Networking** — add `sec.cloudapps.cisco.com` as an endpoint the analyzer itself contacts,
   scoped to resolving a bundle to its advisory identifiers and the bundle's own identity, and
   record that the request carries no inventory-derived data.
2. **Source of truth** — record the boundary explicitly: a published bundle page may supply *which
   advisories are in scope* and the bundle's own identity, and MUST NOT supply any advisory fact.
   This is what keeps "no scraped or cached-as-authoritative alternatives" true rather than merely
   technically survived: the page is a scope selector, never an authority.
3. **Principle VI** — extend the named shared surface from four modules to six, adding `erp` and
   `bundle`, and mirror the addition in the Technology & Data Constraints "Consumers" bullet.

**Rationale**: The constitution's Networking bullet states that "adding any further external
endpoint the analyzer itself contacts remains a reviewed change", and Principle VI names its four
modules explicitly, so adding to the surface is an amendment rather than an implementation detail.
A new section and materially expanded guidance with no principle removed or redefined is MINOR.

The precedent is exact, and it is the **feature-branch** pattern: spec 006 amended 2.1.0 → 2.2.0 to
admit `apix.cisco.com` and `id.cisco.com` in commit `cb6938a` — *"plan and design artifacts; amend
constitution to 2.2.0"* — on its own feature branch, reaching `main` via that feature's pull request
(#9). Spec 007 did the same in `e043d41` (#12). The one standalone constitution commit, `73de536`
(#15), was a **retroactive** amendment documenting Principle VI after product 4.1.0 had already
shipped, and is therefore not the precedent for a feature-driven change.

**Alternatives considered**:
- *Route the bundle fetch through something already permitted* — nothing permitted serves the page;
  the API returns 404 for bundles (Decision 3). Not available.
- *Amend after implementation* — the constitution designates it a **reviewed** change, so the review
  precedes the work. Done as Phase 0, before any implementation task.
- *Amend on a standalone `chore/` branch* — considered, and rejected once the history was checked:
  both prior feature-driven amendments travelled in their feature's own pull request, which keeps the
  amendment's justification in front of the reviewer alongside the code it authorises rather than in a
  separate PR approved earlier and in isolation.
- *Treat the page as a "source of truth" alongside the API* — would weaken Principle IV by admitting
  a scraped authority. Rejected in favour of the narrower scope-selector clause, which grants
  exactly what the feature needs and nothing more.

---

## Decision 10 — Report filename keeps the existing prefix and embeds the bundle identifier

**Decision**: Write `impact_report_ERP-75736_<YYYYmmdd_HHMMSS>.html`, reusing the existing
`FILENAME_PREFIX = "impact_report_"` and the existing never-overwrite path selection.

**Rationale**: FR-032 requires the two layouts be distinguishable "once filed or emailed", which
makes the filename part of the requirement rather than only the document body. Embedding the
bundle identifier satisfies that while keeping the `impact_report_*.html` shape, so the
constitution's Inputs/outputs bullet and `.gitignore`'s existing `impact_report_*.html` rule both
continue to match with no change to either. The existing timestamped, collision-avoiding path
logic is reused unchanged, preserving FR-033's never-overwrite guarantee.

**Alternatives considered**:
- *A new `bundle_report_*.html` prefix* — clearer at a glance, but falls outside both the
  constitution's recorded output pattern and `.gitignore`, so it would need a second amendment
  clause and risks committing a generated report. Rejected for a worse cost/benefit.
- *Same filename, distinguished only inside the document* — fails "once filed or emailed".

---

## Decision 11 — Collapse long device lists with the existing disclosure pattern

**Decision**: Render a row's device list inside the existing `<details>`/`<summary>` disclosure
when it exceeds a threshold, with **every** device name present in the document.

**Rationale**: One advisory in the reference bundle impacts 50 of 70 devices, and FR-033's
self-containment forbids loading anything on demand — so the choice is collapse or truncate, and
truncation would hide devices that need patching. The report already solves exactly this problem
for the inverse case (a device with 80+ advisories) using `<details>`, and its test suite already
asserts that collapsing never truncates. Reusing the pattern keeps one behaviour, one style, and
one test strategy.

---

## Decision 12 — Resolve the bundle before the inventory work, with a short timeout

**Decision**: Resolve the bundle immediately after the inventory is located and before the first
Cisco advisory request, with a fetch timeout well below the API client's 45 s.

**Rationale**: FR-001 and FR-009 already require resolution to precede the run so a wrong link is
caught before minutes are spent. A short bound makes that promise real: measured at 0.54 s, so a
generous ceiling still fails fast. This also means a bundle failure costs the user nothing —
no requests spent, no partial state.

---

## Decision 13 — Reuse the existing exit-code vocabulary

**Decision**: Map the three bundle-resolution failures onto codes the tool already uses:

| Outcome | Code | Consistent with |
| --- | --- | --- |
| Value is not a bundle address (bad input) | `2` | existing argument-error convention (`cli.py`) |
| Cisco unreachable, or page yields no advisory | `1` | existing run-failure convention (`analyzer.py`) |
| Interrupt during resolution | `130` | Principle III |

**Rationale**: FR-011 requires a non-zero status a caller can distinguish from success; Principle III
requires meaningful codes. A malformed URL is a bad argument and a failed fetch is a failed run, so
the existing two codes already carry the right meanings. Inventing a third would add vocabulary
callers must learn for no gain.

---

## Decision 14 — Escape everything the page supplies, at interpolation

**Decision**: Treat the bundle title, and every other page-derived value, as untrusted text escaped
where it is interpolated into the report — the same treatment advisory content already receives.

**Rationale**: FR-012 requires it, and the existing report already assumes Cisco-supplied content
is hostile (every advisory observed during spec 006's spike carried raw HTML in `summary`, and the
report's tests assert that a `<script>` in an advisory title cannot execute). A scraped page is a
strictly less trustworthy input than an API response, so it inherits the stricter treatment without
argument.

---

## Decision 15 — Assess the whole inventory, then filter

**Decision**: Run the existing assessment across the entire inventory and narrow afterwards. Do not
restrict the assessment to the families the bundle names.

**Rationale**: Narrowing before the assessment would cut requests — an FMC-only bundle would need 3
rather than 32 — but it makes the *set of questions asked* depend on interpreting Cisco's product
naming. A family named only in an advisory's prose would go unasked, and an unasked device is
indistinguishable in the output from a device Cisco could not answer for. Filtering after keeps
family derivation confined to *presentation* scoping (Decision 5), where the fail-open rule makes a
mistake merely noisy.

The cost is small and measured: 70 devices collapse to 27 distinct questions, 32 requests, 72 s.
FR-041's budget is met with the whole-inventory sweep plus at most one request per zero-impact
advisory.

**Alternatives considered**:
- *Narrow the assessment by bundle families* — rejected above. Worth revisiting only if a future
  inventory makes the sweep genuinely expensive, and then only with the family set treated as
  authoritative rather than derived.

---

## Resolved unknowns

Everything the spec deferred to planning is now decided:

| Deferred item | Resolved by |
| --- | --- |
| Whether to cross-check the bundle by publication date | Decision 4 — no; the check cannot fail cleanly |
| MINOR or MAJOR version bump | Decision 8 — MINOR, 4.2.0 |
| How a row with many impacted devices avoids truncation | Decision 11 — existing `<details>` disclosure |

No `NEEDS CLARIFICATION` items remain.
