# Implementation Plan: Bundle-Scoped Impact Reporting

**Branch**: `008-erp-bundle-scoped-report` | **Date**: 2026-07-28 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/008-erp-bundle-scoped-report/spec.md`

## Summary

Cisco publishes Secure Firewall vulnerabilities in bundled publications — one Event Response page
listing every advisory released that day. This feature lets a user scope a run to one such bundle by
pasting its URL, and inverts the report from one row per device to **one row per advisory in the
bundle**, each carrying the advisory identifier as a link, its publication date, and the products it
impacts with their fixing releases.

The technical approach adds no new data source. The advisory identifier and publication date are
already inside the payload the tool retrieves per device, so filtering an assessment to a bundle
costs zero additional requests; only advisories that impact nothing need an individual lookup (1 of
25 for the reference bundle). Cisco publishes no bundle endpoint, so the bundle's membership is read
from its published page — which contributes *scope only*, never an advisory fact.

The design's load-bearing constraint is Principle IV. A device whose assessment reached no conclusion
has no advisory list at all, so its status against any specific advisory is genuinely unknown: it can
neither be asserted as impacted nor excluded as clean. Every report decision follows from that.

## Technical Context

**Language/Version**: Python 3.9+ (matches `requires-python` in `pyproject.toml`)

**Primary Dependencies**: None new. Standard library only — `urllib.request` (bundle page fetch),
`html.parser` (bundle page parsing, new to this project), `html.escape` (report rendering), `re`
(identifier and metadata extraction), `datetime`/`pathlib` (report naming). Existing runtime
dependencies (`openpyxl`, `python-dotenv`) are untouched.

**Storage**: None added. A resolved bundle lives in memory for one run and is never persisted — no
bundle cache, no history, no state between runs. The only file written is the report.

**Testing**: `unittest` + `unittest.mock` (existing suite under `tests/`; baseline **272 tests, OK**).
Bundle parsing, family derivation, and row building are pure or injectable, so all of it is covered
with no credentials and no network — required by the constitution's Tests gate. New:
`tests/test_erp.py`, `tests/test_bundle.py`, `tests/test_bundle_report.py`; extended:
`tests/test_cli.py` (`--erp` parsing, prompt suppression, exit codes), `tests/test_analyzer.py`
(prompt and decline paths). A committed fixture of the reference bundle page keeps parsing tests
offline.

**Target Platform**: macOS, Windows, Linux (Constitution II).

**Project Type**: Single-project CLI (installed as the `caia` console script), and an importable
library whose shared surface is a released interface (Principle VI).

**Performance Goals**: Bounded by Cisco's quota, as before. The bundle page fetch is measured at
**0.54 s**. The assessment is unchanged: 70 devices → 27 questions → 32 requests ≈ 72 s. Zero-impact
metadata adds one request per such advisory at the existing ~2.1 s pacing — 1 request for the
reference bundle, worst case the bundle size (~53 s if a bundle touches nothing). Total added cost
in the measured case: **~3 s on a 72 s run**, well inside SC-008's 25% bound.

**Constraints**: An undetermined device must never appear as unaffected in any row, count, or summary
(Principle IV, the feature's safety property); the bundle page may supply scope and the bundle's own
identity but no advisory fact; no new runtime dependency (Principle I); bundle resolution must
transmit no inventory-derived data (Principle V); resolution and filtering must be headless
(Principle VI); the report must remain a single offline-capable file that is never overwritten; all
page- and API-supplied content escaped at interpolation; the whole-fleet report unchanged.

**Scale/Scope**: 3 new modules (`erp.py`, `bundle.py`, `bundle_report.py`; ~700–900 lines, majority
in the renderer), 3 modified modules (`cli.py`, `analyzer.py`, and the README shared-surface table),
3 new test modules + 2 extended, 1 committed page fixture, docs updates in `README.md` and
`docs/index.html`, a `VERSION` bump to 4.2.0, and a constitution amendment. No new directories
beyond `specs/`.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Evaluated against the Cisco Advisory Impact Analyzer Constitution **v3.2.0**, which was amended as a
prerequisite of this feature (see [Constitution amendment (applied)](#constitution-amendment-applied)
below). All gates now pass unconditionally.

- **I. Standard-Library-First & Minimal Dependencies** — PASS. No new runtime dependency. The bundle
  page is fetched with `urllib` and parsed with `html.parser`, both standard library. A third-party
  HTML parser was considered and rejected: the standard parser extracted all 25 identifiers from the
  live page, so nothing is missing that would justify a dependency (research Decision 1). Driving a
  real browser was also considered and rejected as unnecessary — `urllib` fetched the page in 0.54 s
  on first attempt, despite an earlier `curl` timeout suggesting otherwise.

- **II. Cross-Platform Parity** — PASS. Fetching and parsing are platform-neutral; report paths reuse
  the existing `pathlib` logic; no new per-user path is introduced. Nothing in this feature touches
  terminal handling, which is where platform divergence has previously threatened this principle.

- **III. CLI-First, Scriptable Interface** — PASS. `--erp` makes the capability fully flag-driven, so
  a bundle review needs no human input and can be scheduled; the prompt is the interactive
  convenience, not the only route in. Exit codes reuse the existing vocabulary — `2` for a value that
  is not a bundle address, `1` for unreachable or empty, `130` on interrupt (research Decision 13) —
  so no new code has to be learned. Every refusal states which of the three failures occurred and
  what to do (FR-010).

- **IV. Conservative & Traceable Analysis (NON-NEGOTIABLE)** — PASS, and as with spec 006 this
  principle drove the design rather than merely permitting it.
  - *Insufficient data must not be a guess*: an undetermined device is carried into every row whose
    advisory covers its family, rendered yellow **and** labelled in words, and excluded from every
    count of impacted and unaffected (FR-024, FR-027, FR-028). The reference inventory makes the
    stakes concrete — one row reads 0 impacted, 17 unaffected, **11 undetermined** out of 28.
  - *Never presented as unaffected*: the per-row accounting invariant
    (`impacted + unaffected + undetermined == population`) is directly assertable for every row, so
    a device silently dropped from a row is a test failure rather than a reading error (FR-025).
  - *Traceable to official Cisco source data*: every advisory fact comes from the API, including for
    advisories that impact nothing; the bundle page contributes only which advisories are in scope
    and the bundle's own identity (FR-007, FR-008). Each row links to Cisco's published advisory.
  - *Fail closed*: family derivation unions two sources and **fails open to every family** when both
    are empty, so its worst outcome is a noisier report, never a suppressed device. FR-027b states
    the invariant: derivation may only narrow which rows an *undetermined* device appears in, and can
    never suppress an impacted device or manufacture an unaffected one (research Decision 5).
  - A single whole-inventory population was the first candidate and was **rejected on this
    principle's own grounds**: ~375 undetermined markers across 25 rows, most of them meaningless,
    trains a reader to skip the marker the principle depends on.

- **V. Secrets Hygiene & Data Locality** — PASS. The bundle page request is unauthenticated and
  carries **only** the bundle identifier the user supplied — no inventory-derived data of any kind
  (FR-037). The PSIRT credentials are not sent to this host. The existing disclosure bound to Cisco's
  API (family, platform, release — never a firewall name) is unchanged and not widened. The report
  lands in the already-ignored `output/`, and keeping the `impact_report_` filename prefix means
  `.gitignore`'s existing rule still matches it (research Decision 10).

- **VI. Headless Shared Surface** — PASS, with an amendment required to keep the principle's own text
  accurate. Bundle resolution and filtering print nothing, prompt for nothing, consult no working
  folder, write no file, and never exit the process; prompting, confirmation output, and report
  writing stay in the terminal program (FR-039). A failure to *reach* Cisco raises rather than
  returning an empty bundle or a set of undetermined verdicts, preserving the "could not ask" vs
  "asked and could not decide" distinction the principle requires (FR-040). Two new modules join the
  shared surface — `erp` and `bundle` — because the ERP parse and the family derivation are exactly
  the fragile, safety-bearing logic a second consumer would otherwise reimplement, and a second,
  divergent answer about which advisories are in scope is the harm this principle exists to prevent
  (research Decision 7). Principle VI names its four modules explicitly, so extending the surface is
  an amendment, not an implementation detail.

- **Technology & Data Constraints** — PASS (as amended). Two clauses were implicated:
  - *Networking*: the analyzer today contacts only `apix.cisco.com` and `id.cisco.com`, and the
    constraint states that "adding any further external endpoint the analyzer itself contacts remains
    a reviewed change". `sec.cloudapps.cisco.com` is such an endpoint. The review is this section;
    the amendment records the outcome.
  - *Source of truth*: "No scraped or cached-as-authoritative alternatives." This feature reads a
    published page, so the boundary must be made explicit rather than left to interpretation — the
    page is a **scope selector**, contributing which advisories are in scope and the bundle's own
    identity, and is forbidden from supplying any advisory fact. That is a narrowing clause, not a
    relaxation: it grants exactly what the feature needs and explicitly closes the door on the
    page becoming an authority. The page displays advisory titles, CVEs, severities and scores, all
    of which the tool must ignore in favour of the API (`contracts/erp-access.md`).
  - *Inputs/outputs*: no change needed. The report keeps the recorded `impact_report_*.html` pattern.

- **Development Workflow & Quality Gates** — PASS (obligations captured as tasks). Bundle parsing,
  family derivation, row building and rendering are all verdict-adjacent logic and therefore *must*
  have tests; all of it is pure or injectable, so the suite runs with no credentials and no network,
  as the gate requires. Principle VI's headless property gets its own tests (prints nothing, does not
  exit, does not mutate the caller's inventory, raises when Cisco is unreachable). The README
  shared-surface table must be updated in the same pull request, since two modules join the surface.
  `README.md` and `docs/index.html` must both document the bundle flow, mirrored in one PR. `VERSION`
  moves to 4.2.0 — MINOR, because the shared surface gains and nothing incompatible changes (research
  Decision 8). Work proceeds on `008-erp-bundle-scoped-report` off `main` and merges via pull request.

### Constitution amendment (applied)

Applied on this branch as one edit to `.specify/memory/constitution.md`, bumping **3.1.0 → 3.2.0**
(MINOR: a new constraint bullet plus materially expanded guidance and an extended surface list, with
no principle removed or redefined and no existing permission widened), with a Sync Impact Report and
`Last Amended` set to 2026-07-28. Four changes:

1. **Networking** — `sec.cloudapps.cisco.com` admitted as an endpoint the analyzer itself contacts,
   scoped to resolving a bundle to its advisory identifiers and the bundle's own identity. The
   request is explicitly unauthenticated and forbidden from carrying **any** inventory-derived
   data — a stricter bound than the advisory API's, which may carry the derived
   family/platform/release triple.
2. **Scope selectors** — a **new** constraint bullet, rather than a relaxation of "No scraped or
   cached-as-authoritative alternatives". It grants a narrow, enumerated permission: a bundle page
   MAY supply which advisories are in scope and the bundle's own identity, and MUST NOT supply any
   advisory fact — title, severity, score, CVE, affected product, fixing release, or an advisory's
   publication date, every one of which the page actually displays. Disagreement between page and
   API resolves in the API's favour without exception, and a page yielding no advisory is an error
   rather than an empty scope, because an empty result rendered as a report reads as an all-clear.
   This *narrows* the tool's latitude while unblocking the feature.
3. **Principle VI** — shared surface extended from four modules to six, adding `erp` and `bundle`;
   `bundle_report` added to the terminal-side list beside `html_report`; and the surface's public
   contract extended to name bundle resolution and covered-family derivation.
4. **Consumers** — the released interface now enumerates all six modules.

Precedent is exact, and it is the feature-branch pattern: spec 006 amended 2.1.0 → 2.2.0 to admit
`apix.cisco.com` and `id.cisco.com` in commit `cb6938a` — *"plan and design artifacts; amend
constitution to 2.2.0"* — on its own feature branch, reaching `main` through that feature's pull
request (#9). Spec 007 did the same in `e043d41` (#12). The one standalone constitution commit,
`73de536` (#15), was a **retroactive** amendment documenting Principle VI after product 4.1.0 had
already shipped, so it is not the precedent for a feature-driven change.

**Sequencing**: applied before the first implementation task, on this branch, and it reaches `main`
in this feature's pull request. Reviewing the governance change alongside the code it authorises is
what the two prior features did, and it keeps the amendment's justification in front of the reviewer
rather than in a separate PR they may have approved weeks earlier.

**Result (pre-Phase 0)**: PASS. The amendment has been applied, so no gate is conditional and no
principle is violated. Complexity Tracking is empty.

**Re-check (post-Phase 1 design)**: PASS, with three design decisions strengthening the gates rather
than weakening them.

1. *Principle IV*: family derivation was designed to **fail open** (research Decision 5), and the
   per-row accounting invariant (data-model.md §3) converts the principle from a reviewer's judgement
   into a mechanical test over every row. The design also rejected its own first candidate — a single
   whole-inventory population — specifically because ~375 mostly-meaningless undetermined markers
   would devalue the signal the principle rests on. That is the principle constraining the design,
   which is what it is for.
2. *Principle I*: the final design adds no dependency, and Decision 1 chose the standard-library
   parser over an equally-accurate lexical scan for a reason grounded in this feature's threat model
   rather than in style — a prose mention of an advisory identifier would silently widen scope, and
   scope is the one thing the page is trusted for.
3. *Principle VI*: the module split (`erp` = I/O, `bundle` = pure, `bundle_report` = rendering)
   reproduces the existing `psirt`/`matching`/`html_report` roles exactly, so the headless boundary
   needs no new reasoning. Putting the filter in `matching.py` was considered and rejected to avoid
   blurring a currently-crisp per-device boundary with per-advisory aggregation.

With the amendment applied there are no outstanding prerequisites; the remaining gate obligations
(tests for the new logic, the README shared-surface table, mirrored README/`docs/index.html` updates,
the `VERSION` bump) are ordinary tasks. Complexity Tracking remains empty.

## Project Structure

### Documentation (this feature)

```text
specs/008-erp-bundle-scoped-report/
├── plan.md              # This file (/speckit-plan command output)
├── research.md          # Phase 0 output — 15 decisions, all unknowns resolved
├── data-model.md        # Phase 1 output — Bundle, rows, the accounting invariant
├── quickstart.md        # Phase 1 output — 8 validation scenarios
├── contracts/           # Phase 1 output
│   ├── erp-access.md        # the bundle page: what may and may not be taken from it
│   ├── bundle-report.md     # the per-advisory report layout
│   └── bundle-run-cli.md    # the command-line surface and exit codes
├── checklists/
│   └── requirements.md  # spec quality checklist (16/16)
└── tasks.md             # Phase 2 output (/speckit-tasks — NOT created by /speckit-plan)
```

### Source Code (repository root)

```text
caia/
├── erp.py              # NEW · shared surface · the only module that talks to Cisco's
│                       #   Security Center: fetch + parse a bundle page into a Bundle
├── bundle.py           # NEW · shared surface · pure: family derivation, filtering an
│                       #   assessment to a bundle, building per-advisory rows
├── bundle_report.py    # NEW · renders the bundle-scoped HTML report
├── assessment.py       # unchanged · shared surface
├── matching.py         # unchanged · shared surface
├── psirt.py            # unchanged · shared surface
├── inventory.py        # unchanged · shared surface
├── cli.py              # MODIFIED · --erp option, exit codes
├── analyzer.py         # MODIFIED · bundle prompt, confirmation, report selection
├── html_report.py      # unchanged · the whole-fleet layout
├── config.py           # unchanged
├── ui.py               # unchanged
└── version.py          # unchanged

tests/
├── test_erp.py             # NEW · page parsing, cross-check, hostile markup, failures
├── test_bundle.py          # NEW · family derivation, FR-027b invariants, row accounting
├── test_bundle_report.py   # NEW · escaping, collapse-not-truncate, ordering, undetermined
├── test_cli.py             # EXTENDED · --erp parsing, prompt suppression, exit codes
├── test_analyzer.py        # EXTENDED · prompt, decline path, report selection
└── fixtures/
    └── erp_page.html       # NEW · committed copy of the reference bundle page

README.md                   # MODIFIED · bundle flow + shared-surface table (6 modules)
docs/index.html             # MODIFIED · mirrored, per the Documentation gate
VERSION                     # MODIFIED · 4.1.0 → 4.2.0
.specify/memory/constitution.md  # MODIFIED · 3.1.0 → 3.2.0 (applied — Phase 0 prerequisite)
```

**Structure Decision**: Single-project CLI, unchanged. The three new modules take the three roles the
package already uses — I/O, pure logic, rendering — mirroring `psirt.py`, `matching.py` and
`html_report.py` respectively, so the Principle VI boundary needs no new reasoning. `erp.py` and
`bundle.py` join the shared surface; `bundle_report.py` stays outside it, as `html_report.py` does.
No new directories are created beyond this feature's `specs/` folder and the test fixture.

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

No Constitution Check violations — this section is intentionally empty. The one conditional item
(a new external endpoint, plus extending Principle VI's named surface) is a constraint that
explicitly gates on review rather than a violation; the review is recorded in the Constitution Check
above and the required amendment is carried as a blocking prerequisite task.
