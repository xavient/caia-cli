---

description: "Task list for Bundle-Scoped Impact Reporting"
---

# Tasks: Bundle-Scoped Impact Reporting

**Input**: Design documents from `/specs/008-erp-bundle-scoped-report/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md),
[data-model.md](./data-model.md), [contracts/](./contracts/), [quickstart.md](./quickstart.md)

**Tests**: Included, and **not optional** for this feature. The constitution's Development Workflow
gate requires tests for "the logic behind every verdict — inventory loading and column matching,
release normalization, platform and release catalogue handling, verdict assignment, and report
generation", requires that analysis-flow changes "be covered by tests that run with no credentials
and no network access", and separately requires the shared surface's headless property to be tested.
This feature adds verdict-adjacent logic and two shared-surface modules, so all three clauses apply.

**Constitution amendment**: **applied** (3.1.0 → 3.2.0) on this branch, matching the precedent of
spec 006 (`cb6938a`) and spec 007 (`e043d41`), where each feature's amendment travelled in that
feature's own pull request. Phase 0 below is complete; implementation may begin.

**Organization**: Tasks are grouped by user story so each story can be implemented and tested
independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1–US5)
- Include exact file paths in descriptions

## Path Conventions

Single project. Package at `caia/`, tests at `tests/`, both at the repository root.

---

## Phase 0: Constitution Amendment (Blocking Prerequisite) ✅ COMPLETE

**Purpose**: The constitution designated a new external endpoint a *reviewed* change, and named its
shared surface's four modules explicitly. Both had to change before any code could contact a bundle
page.

Applied on this branch, per the precedent of spec 006 (`cb6938a`, "plan and design artifacts; amend
constitution to 2.2.0") and spec 007 (`e043d41`) — in both cases the amendment travelled in the
feature's own pull request rather than a standalone one. The one standalone constitution commit,
`73de536`, was a *retroactive* amendment documenting Principle VI after product 4.1.0 had shipped,
so it is not the precedent for a feature-driven change.

- [X] T001 Amend `.specify/memory/constitution.md`, bumping **3.1.0 → 3.2.0** (MINOR) with a Sync Impact Report and `Last Amended` set to 2026-07-28. Four changes, per [research Decision 9](./research.md): (a) **Networking** — `sec.cloudapps.cisco.com` admitted as an endpoint the analyzer itself contacts, scoped to resolving a bundle to its advisory identifiers and the bundle's own identity, with the request explicitly unauthenticated and forbidden from carrying **any** inventory-derived data — a stricter bound than the advisory API's, which may carry the derived family/platform/release triple; (b) **Scope selectors** — a new constraint bullet granting a narrow, enumerated permission rather than relaxing "No scraped or cached-as-authoritative alternatives": a bundle page MAY supply which advisories are in scope and the bundle's own identity, and MUST NOT supply any advisory fact, with each forbidden field named, disagreement resolved in the API's favour, and a page yielding no advisory treated as an error rather than an empty scope; (c) **Principle VI** — shared surface extended from four modules to six, adding `erp` and `bundle`, with `bundle_report` added to the terminal-side list and the public contract extended to name bundle resolution and covered-family derivation; (d) **Consumers** — the released interface now enumerates all six modules.
- [X] T002 Verify the amendment's internal consistency in `.specify/memory/constitution.md`: version footer reads 3.2.0, the Sync Impact Report records the rationale and template alignment as prior amendments do, the superseded 3.1.0 report is retained for history, and no stale four-module reference to the shared surface remains anywhere in the document.

**Checkpoint**: ✅ The constitution permits the endpoint and names the six-module surface. Implementation may begin.

> The README and `docs/index.html` shared-surface updates the Documentation gate requires are **not**
> amendment debt — they are tasks T051 and T052, due in this same pull request alongside the code.

---

## Phase 1: Setup & Baseline

**Purpose**: A known-green starting point and the offline fixture every parsing test depends on.

- [X] T003 Establish a green baseline over `tests/`: run `python -m unittest discover -s tests` from the repo root and confirm the suite passes. **Note**: a bare `python3` on a machine without the runtime dependencies importable reports 210 tests with 3 `openpyxl` errors — under-running by 62 tests. Use `uv run --with openpyxl --with python-dotenv python -m unittest discover -s tests` if that occurs. The verified baseline is **272 tests, OK**.
- [X] T004 [P] Commit canned bundle-page markup to `tests/fixtures/erp_pages.py` reproducing the structure verified against `https://sec.cloudapps.cisco.com/security/center/viewErp.x?alertId=ERP-75736` (observed 181,576 bytes, 25 advisory identifiers, `Doc ID: ERP-75736`, `First Published: 2026 March 4 16:00 GMT`, `Version: 1.0`). Every parsing test uses this fixture so the suite needs no network, per the constitution's Tests gate. **Deviation from the letter of this task**: hand-authored builders rather than a raw ~180 KB capture, following the precedent of `tests/fixtures/psirt_responses.py`, which cans verified *shapes* rather than vendoring Cisco's page. The properties the parser depends on are reproduced exactly.
- [X] T005 [P] Add a hostile-markup fixture to `tests/fixtures/erp_pages.py` (`hostile_page()`): a bundle page whose title and advisory link text contain `<script>`, an `onerror` attribute, and a `javascript:` URL, used to prove FR-012's escaping. Also include one advisory identifier appearing **only** in prose (not in an `href`), which the parser must NOT treat as in-scope.
- [X] T006 [P] Confirm no new runtime dependency is required: `pyproject.toml` is unchanged, and the feature uses only `urllib.request`, `html.parser`, `html.escape`, `re`, `datetime` and `pathlib` from the standard library (Constitution I, plan.md Technical Context).

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: The two shared-surface modules. Every user story consumes them.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

### Bundle page access — `caia/erp.py` (new, shared surface)

- [X] T007 Create `caia/erp.py` with a module docstring stating its role — the only module that talks to Cisco's Security Center, standard library only, and that the page is a **scope selector** that may never supply an advisory fact (FR-007, [contracts/erp-access.md](./contracts/erp-access.md)). Define the error types: a not-a-bundle-address error, an unreachable error, and a no-advisories-found error, mirroring `psirt.py`'s error taxonomy so callers can distinguish the three outcomes (FR-010).
- [X] T008 Add URL validation and normalisation to `caia/erp.py`: accept the form Cisco publishes, accept a bare `ERP-#####` and expand it to the canonical URL, and reject anything that is not a Cisco Event Response address **before any network request is made** (FR-004, FR-005). Rejection raises the not-a-bundle-address error and names the expected form.
- [X] T009 Add the paced, time-bounded fetch to `caia/erp.py`: `urllib.request` with an `Accept: text/html` header, a timeout well below the API client's 45 s, and an injectable opener so tests need no network. The request carries **only** the bundle identifier — no inventory-derived data of any kind (FR-013, FR-037, Constitution V). A transport failure or timeout raises the unreachable error, never returns an empty bundle (FR-040).
- [X] T010 Add the advisory-identifier parser to `caia/erp.py` as an `html.parser.HTMLParser` subclass that collects `CiscoSecurityAdvisory/(cisco-sa-[A-Za-z0-9._-]+)` from **`href` attributes only**, preserving document order and deduplicating (FR-006, FR-014). Matching on `href` rather than document text is required, not stylistic: an identifier mentioned in prose would silently widen scope, and scope is the only thing this page is trusted for (research Decision 1).
- [X] T011 Extend the same parse pass in `caia/erp.py` to accumulate page text and extract the bundle's own identity — `Doc ID`, document title, `First Published`, `Version` — and cross-check the extracted `Doc ID` against the `alertId` in the submitted URL, treating disagreement as a resolution failure (FR-031, research Decision 2). Take **nothing else**: the page also displays advisory titles, CVEs, severities and CVSS scores, all of which must be ignored in favour of the API (FR-007).
- [X] T012 Add the `Bundle` result type and the top-level resolve function to `caia/erp.py`, returning `bundle_id`, `title`, `published`, `version`, `url` and the ordered, deduplicated `advisory_ids` per [data-model.md §1](./data-model.md). An empty identifier list raises the no-advisories-found error — an empty bundle is an error, never an empty report (FR-010, FR-011). The function prints nothing, prompts for nothing, writes nothing, and never exits the process (FR-039).
- [X] T013 [P] Create `tests/test_erp.py` covering, all offline against the Phase 1 fixtures: 25 identifiers extracted from `erp_page.html`; duplicates collapsing to one (FR-014); the prose-only identifier in the hostile fixture **excluded**; bundle identity extracted correctly; `Doc ID`/`alertId` agreement and a forced mismatch; each of the three failure outcomes raising its own error type (FR-010); a bare `ERP-#####` expanding; a non-Cisco URL rejected with **no opener call at all** (FR-004); and that resolution never returns a `Bundle` with zero identifiers.

### Pure bundle logic — `caia/bundle.py` (new, shared surface)

- [X] T014 Create `caia/bundle.py` with a module docstring stating that it is side-effect free and does no I/O, mirroring `matching.py`, and that it owns the FR-027b safety invariant. Add the covered-family derivation per [data-model.md §2](./data-model.md): the union of the families whose family-scoped question returned the advisory and the firewall families recognised in the advisory's `productNames`, **failing open to every queryable family** when both are empty (FR-027a, research Decision 5).
- [X] T015 Enforce the FR-027b invariants in `caia/bundle.py`: family derivation may only narrow which rows an *undetermined* device appears in; it can never exclude a device Cisco positively listed as impacted, and can never move a device into confirmed-unaffected. Read impacted and unaffected from the device's own assessment, never from the family set, so invariants 2 and 3 hold structurally rather than by check.
- [X] T016 Add the filter to `caia/bundle.py`: narrow a completed assessment to a bundle's advisory identifiers, matching on `advisoryId`. It MUST NOT change any device's verdict, and MUST NOT admit an advisory the bundle does not list, however it affects the inventory (FR-015, FR-018).
- [X] T017 Add row construction to `caia/bundle.py` per [data-model.md §3](./data-model.md): one row per advisory in the bundle including advisories that impact nothing (FR-017, FR-019); each row's population is the inventory devices whose family is in the covered set (FR-025); each device lands in exactly one of impacted, confirmed unaffected, or undetermined (FR-025, FR-027). Assert the accounting invariant `impacted + unaffected + undetermined == population` internally so a dropped device fails loudly rather than rendering as clean.
- [X] T018 Add the release rollup to `caia/bundle.py`: group a row's impacted devices by affected release, yielding the device count, the distinct affected releases, and the fixing release (FR-022a). This is presentation data derived from `impacted` and is **never** a denominator — the device is the unit of count, because a release-based denominator cannot close the T017 invariant (research Decision 8 rationale, spec Clarifications).
- [X] T019 Add run totals to `caia/bundle.py` per [data-model.md §6](./data-model.md): devices assessed, devices undetermined, questions asked, and the count of distinct advisories affecting the inventory that the bundle does **not** list (FR-016, FR-026a). The suppressed figure is a count, not an itemisation — it exists so the report cannot be mistaken for a whole-fleet assessment.
- [X] T020 Add deterministic ordering to `caia/bundle.py`: severity rank first (reusing the `_SEVERITY_ORDER` mapping already in `caia/html_report.py` so both layouts agree on what severity means), then descending impacted device count, then advisory identifier as a total tiebreak (FR-029, research Decision 6).
- [X] T021 [P] Create `tests/test_bundle.py` covering: family derivation from each source alone, from the union, and the fail-open case (FR-027a); all four FR-027b invariants, including an attempt to narrow away an impacted device; the accounting invariant asserted for **every** row of a table-driven fixture; zero-impact rows present with a stated population; the release rollup; suppressed-advisory counting; and ordering stability across two builds from shuffled input (FR-029).

### Advisory metadata for zero-impact rows — `caia/psirt.py`

- [X] T022 Add `get_advisory(advisory_id)` to the client in `caia/psirt.py`, returning the advisory record from `GET /advisory/{advisoryId}` through the existing paced, token-refreshing `_get` path. Needed only for bundle advisories that impact nothing, since those appear in no device's result and so have no title or publication date available — measured at 1 of 25 for the reference bundle, worst case the bundle size (FR-008, FR-017, research Decision 4).
- [X] T023 [P] Extend `tests/test_psirt.py`: `get_advisory` returns the record on a 200, surfaces an auth failure as the existing auth error, surfaces a transport failure as the existing unreachable error, and is subject to the same pacing as every other request (FR-041).

### Headless property — the constitution's Tests gate

- [X] T024 [P] Add headless-property tests to `tests/test_erp.py` and `tests/test_bundle.py`, as the constitution's Tests gate requires of every shared-surface module: neither prints anything (assert nothing reaches stdout/stderr), neither exits the process, neither mutates the caller's inventory list or device dicts, and `erp` raises rather than returning an empty bundle when the page cannot be reached (FR-039, FR-040, Principle VI).

**Checkpoint**: Bundle resolution and per-advisory aggregation are complete, tested offline, and headless. User story work can begin.

---

## Phase 3: User Story 1 - Review a bundled publication against the fleet (Priority: P1) 🎯 MVP

**Goal**: Paste a bundle URL, get one HTML report with one row per advisory in that bundle — each
row naming the advisory, linking to it, giving its publication date, and listing the products it
impacts, with undetermined products visibly marked.

**Independent Test**: Run the tool in a folder with a valid inventory, paste the reference bundle URL
at the prompt, and confirm the report contains 25 advisory rows carrying links, publication dates,
impacted products with fixing releases, and marked undetermined products.

### Implementation for User Story 1

- [X] T025 [US1] Create `caia/bundle_report.py` with the document skeleton and output path selection: reuse `html_report.py`'s existing `FILENAME_PREFIX = "impact_report_"` and never-overwrite path logic, writing `impact_report_<BUNDLE_ID>_<YYYYmmdd_HHMMSS>.html` so the constitution's recorded `impact_report_*.html` pattern and `.gitignore`'s existing rule both still match (FR-032, FR-033, research Decision 10). Single self-contained file, no external reference of any kind.
- [X] T026 [US1] Render the bundle header and run totals in `caia/bundle_report.py`: bundle identifier, title, the bundle's own publication date, a link to the bundle page, and an explicit statement that this is a bundle-scoped report (FR-031, FR-032); then devices assessed, devices undetermined, questions asked, and the suppressed out-of-bundle advisory count (FR-016, FR-026a).
- [X] T027 [US1] Render advisory rows in `caia/bundle_report.py`: the identifier linked to `publicationUrl`, opening in a new tab **and** denying the opened page access to the report document, matching the behaviour the whole-fleet report already established in commit `544629c` (FR-020); the publication date as Cisco publishes it (FR-021); severity, CVSS, and the advisory's CVEs shown in-row and never promoted to their own row.
- [X] T028 [US1] Render each row's impacted devices in `caia/bundle_report.py`, naming every device as the inventory names it, with the release Cisco lists as first fixing that advisory. A fixing release Cisco does not supply renders as **explicitly absent**, never inferred and never blank in a way that reads as "none needed" (FR-022, FR-023).
- [X] T029 [US1] Render the release rollup in `caia/bundle_report.py` alongside each row's device count, e.g. `5 devices · 2 affected releases (7.4.2.3, 7.4.2.4) · fixed in 7.4.4`, so a reader sees the size of the work and the size of the decision without arithmetic (FR-022a).
- [X] T030 [US1] Render undetermined devices within each row in `caia/bundle_report.py`: visually distinct using **yellow**, and additionally **labelled in words** so the meaning survives greyscale, print, and colour-blind readers (FR-024). They must appear in every row whose advisory covers their family (FR-027) and must be counted in neither the impacted nor the unaffected total, anywhere, including headline figures (FR-028).
- [X] T031 [US1] Render each row's population and counts in `caia/bundle_report.py`: the population size **and** the covered product families, plus the impacted / unaffected / undetermined figures (FR-025, FR-026). A row that impacts nothing is present and states its population and families — a bare "0 impacted" without them reads as reassurance about products never assessed (FR-017).
- [X] T032 [US1] Collapse long device lists in `caia/bundle_report.py` using the existing `<details>`/`<summary>` disclosure pattern already used for devices with many advisories, with **every** device name present in the document. Collapsing is required; truncating is forbidden — one advisory in the reference bundle impacts 50 of 70 devices, and a hidden device is an unpatched device (research Decision 11).
- [X] T033 [US1] Escape every interpolated value in `caia/bundle_report.py` at the point of interpolation, whether it came from Cisco's API or the bundle page — advisory titles, CVEs, URLs as attribute values, device names, models, releases, and the bundle title and dates. A scraped page is the least trustworthy input in the system and inherits the strictest treatment (FR-012, research Decision 14).
- [X] T034 [US1] Render the resolved-scope section in `caia/bundle_report.py`, recording the advisory identifiers as resolved at run time so a reader can audit the scope the report claims (FR-034).
- [X] T035 [US1] Wire the flow in `caia/analyzer.py`: after the inventory is located and **before** any advisory request, prompt for a bundle URL; on resolution, report the bundle identifier, title and advisory count so a wrong link is caught before the run is spent (FR-001, FR-009); then run the existing assessment unchanged, fetch metadata for zero-impact bundle advisories, build rows, and write the bundle report. All prompting, progress output and file writing stay here, never in the shared surface (FR-039).
- [X] T036 [P] [US1] Create `tests/test_bundle_report.py` covering: exactly 25 rows for a 25-advisory bundle (FR-017, SC-002); the accounting invariant asserted for every rendered row (FR-025, SC-003); a zero-impact row present with its population; undetermined devices rendered yellow **and** labelled, and absent from every count of impacted/unaffected (FR-024, FR-028); escaping of the hostile fixture's title and link text, with no executable content in the output (FR-012); a 50-device row collapsed with all 50 names present (research Decision 11); advisory links opening in a new tab with no access to the document (FR-020); a missing fixing release rendered as explicitly absent (FR-023); and the file containing no external resource reference (FR-033).
- [X] T037 [US1] Validate the written `output/impact_report_ERP-75736_*.html` against [quickstart.md](./quickstart.md) Scenario 1, with real credentials and the reference bundle: 25 rows, 24 with at least one impacted device, 1 with none, the FMC critical row showing 5 devices / 2 releases / fixed in 7.4.4, run totals of 70 assessed / 15 undetermined / 27 questions, and a non-zero suppressed count.

**Checkpoint**: User Story 1 is fully functional and independently testable. This is the MVP.

---

## Phase 4: User Story 2 - Run a bundle review unattended (Priority: P2)

**Goal**: Supply the bundle up front so a review can be scheduled or scripted, with exit codes a caller can act on.

**Independent Test**: Invoke with the bundle supplied up front and no terminal attached; confirm no prompt, the same report as US1, and exit 0. Then invoke with an unresolvable bundle and confirm a distinct non-zero exit and no report.

### Implementation for User Story 2

- [X] T038 [US2] Add `--erp URL|ERP-#####` to the parser in `caia/cli.py`, documented in `--help` alongside the existing options, and thread it to `analyzer.run()`. When supplied it suppresses the prompt entirely (FR-002, FR-005). Principle III makes this a constitutional requirement, not a convenience: a capability reachable only by typing is not scriptable.
- [X] T039 [US2] Implement the exit-code mapping in `caia/cli.py` and `caia/analyzer.py`, reusing the existing vocabulary rather than adding to it (research Decision 13): `2` when the `--erp` value is not a bundle address (the existing argument-error convention), `1` when the page is unreachable, yields no advisory, or fails the `Doc ID` cross-check (the existing run-failure convention), `130` on interrupt. **No report is written on any non-zero bundle-resolution outcome** (FR-011).
- [X] T040 [US2] Ensure a non-interactive run with no bundle supplied produces the whole-fleet report without prompting, in `caia/analyzer.py` (FR-002).
- [X] T041 [P] [US2] Extend `tests/test_cli.py`: `--erp` parses in both URL and bare-identifier forms; it appears in `--help`; supplying it suppresses the prompt; each of the three resolution failures yields its documented exit code; no report file is produced on any of them (FR-011); and `--erp` composes with `--inventory`, `--sheet` and `--output-dir`.

**Checkpoint**: Bundle reviews can be scheduled. US1 and US2 both work independently.

---

## Phase 5: User Story 3 - Skip the bundle and get today's report (Priority: P2)

**Goal**: Existing users and existing habits keep working unchanged — bundle scoping is an addition, not a tax.

**Independent Test**: Run the tool and decline at the bundle prompt; confirm the whole-fleet report, with verdicts and reasons matching the pre-change product for the same inputs.

### Implementation for User Story 3

- [X] T042 [US3] Implement the decline path in `caia/analyzer.py`: an empty response at the bundle prompt selects the existing whole-fleet report and makes **no request to `sec.cloudapps.cisco.com`** (FR-003).
- [X] T043 [P] [US3] Extend `tests/test_analyzer.py` with an equivalence test: for a fixed inventory and fixed Cisco responses, the report produced via the decline path is equivalent in content to the one the pre-change code produced — same verdicts, same reasons, same rows (FR-003, SC-006). Assert the ERP opener is never called on this path.
- [X] T044 [P] [US3] Extend `tests/test_analyzer.py` to confirm the exit status on the decline path matches the pre-change behaviour for the same outcome, including the all-`Needs review` and partial-run cases.

**Checkpoint**: Users who do not want bundle scoping are unaffected. US1–US3 all work independently.

---

## Phase 6: User Story 4 - Undetermined devices are actionable (Priority: P2)

**Goal**: Turn a recurring caveat into a one-time inventory cleanup by naming every undetermined device with the reason it could not be assessed.

**Independent Test**: Run against an inventory containing releases Cisco does not hold and releases Cisco does not list for the recorded hardware; confirm every such device appears once with the recorded values and a human-readable reason.

### Implementation for User Story 4

- [X] T045 [US4] Render the undetermined-devices section in `caia/bundle_report.py`: every undetermined device listed **once**, with the hardware and release the inventory recorded, what was asked of Cisco, and a human-readable reason drawn from the existing reason kinds (FR-030). Showing both the recorded value and the value asked for is what makes the field to correct evident — the difference is usually the answer.
- [X] T046 [P] [US4] Extend `tests/test_bundle_report.py`: all 15 undetermined devices from the reference assessment listed once each with a reason; a `release_not_on_platform` device showing both recorded and queried values; and every device in this section also present as undetermined in its applicable advisory rows and **nowhere** as unaffected (FR-028, FR-030).

**Checkpoint**: The inventory data causing undetermined verdicts is now actionable.

---

## Phase 7: User Story 5 - Recover from a bad bundle link (Priority: P3)

**Goal**: A mistyped, stale, or non-bundle URL, or an unreachable site, produces a clear statement of which failure occurred and a chance to correct it — never a silently empty report.

**Independent Test**: Submit in turn a non-Event-Response URL, a bundle URL with the host unreachable, and a reachable page with no advisories; confirm three distinct messages, that the first makes no network request, and that none produces a report.

### Implementation for User Story 5

- [X] T047 [US5] Implement interactive recovery in `caia/analyzer.py`: distinguish and report the three failures separately — not a bundle address, Cisco unreachable, page reachable but no advisory identified — then re-prompt (FR-010). The connectivity message must identify the failure as connectivity rather than a bad link, so a proxy outage is not mistaken for a typo.
- [X] T048 [US5] Implement the fallback in `caia/analyzer.py`: declining to retry after a failed attempt produces the whole-fleet report rather than exiting with no output (spec US5 §4).
- [X] T049 [P] [US5] Extend `tests/test_analyzer.py`: each of the three failures produces its own distinguishable message and re-prompts; the not-a-bundle-address case makes **no** network request at all (FR-004); no report is written on any failure (FR-011); and declining after a failure falls back to the whole-fleet report.

**Checkpoint**: All five user stories are independently functional.

---

## Phase 8: Polish & Cross-Cutting Concerns

- [X] T050 Implement partial-run handling for the bundle layout in `caia/analyzer.py` and `caia/bundle_report.py`: when Cisco becomes unreachable or rejects the token *after* the assessment begins, keep every answer already obtained, leave unreached devices undetermined, still write the report, state that the run was partial and why, and exit `0` (FR-038). A bundle-resolution failure is **not** a partial run — it happens before any answer exists.
- [X] T051 [P] Update `README.md`: document the bundle flow and `--erp`, and update the shared-surface table from four modules to **six**, adding `erp` and `bundle`. The constitution's Documentation gate requires the table stay accurate in the same pull request that changes the surface.
- [X] T052 [P] Update `docs/index.html` to describe the bundle capability, mirroring `README.md`. The Documentation gate requires a change in one to be mirrored in the other within the same pull request, and forbids either describing a capability the tool lacks.
- [X] T053 [P] Verify cross-platform parity (FR-042): confirm nothing in `caia/erp.py`, `caia/bundle.py` or `caia/bundle_report.py` assumes an OS, path separator or shell, and that report paths go through `pathlib` as the existing report does (Constitution II).
- [X] T054 Verify the request budget of the run driven by `caia/analyzer.py` against [quickstart.md](./quickstart.md) and SC-008: a 70-device bundle run adds the page fetch (~0.54 s measured) plus one metadata request per zero-impact advisory to the existing 32-request, ~72 s sweep — about 3 s added in the measured case, inside the 25% bound. Confirm the run stays within Cisco's per-minute and per-day quotas (FR-041).
- [X] T055 Verify determinism per [quickstart.md](./quickstart.md) Scenario 8: two runs over the same bundle and inventory produce two `output/impact_report_ERP-75736_*.html` files with identical advisory-row order, differing only in timestamp and generation metadata (FR-029).
- [X] T056 [P] Add filter and sort controls to `caia/bundle_report.py` so a reader can reorder advisory rows by at least severity and number of impacted products (FR-035, SHOULD). Any behaviour must be inline — a CDN-hosted table library was already rejected for the whole-fleet report because it breaks the offline requirement (spec 006, Decision 12).
- [X] T057 [P] Add a per-device cross-reference to `caia/bundle_report.py` so a reader can go from one device to every bundle advisory affecting it (FR-036, SHOULD). This is the inverse of the row view and closes the loop for an engineer working device-by-device rather than advisory-by-advisory.
- [X] T058 Run the full suite over `tests/` — `python -m unittest discover -s tests` from the repo root — and confirm every test passes — existing plus new, from the 272-test baseline. The existing suite passing is a constitutional merge gate.
- [X] T059 Bump `VERSION` from `4.1.0` to `4.2.0` — MINOR, because the shared surface **gains** `erp` and `bundle` and nothing incompatible changes (research Decision 8, Constitution Versioning gate). The git tag is pushed only after the pull request merges, per the runbook in `CONTRIBUTING.md`.
- [X] T060 Walk all 8 scenarios in `specs/008-erp-bundle-scoped-report/quickstart.md` end to end against the reference bundle and inventory, confirming each stated number. Scenario 2 is the one to re-run after any report change: a row reading "0 impacted" without its 11 undetermined devices is this feature's worst failure mode.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 0 (Constitution amendment)**: no dependencies, and **blocks everything**. ✅ Complete — applied on this branch, and reaches `main` in this feature's pull request.
- **Phase 1 (Setup)**: depends on Phase 0. ✅ Unblocked.
- **Phase 2 (Foundational)**: depends on Phase 1 — **blocks all user stories**.
- **Phases 3–7 (User Stories)**: all depend on Phase 2. US1 is the MVP; US2–US5 may then proceed in parallel or in priority order.
- **Phase 8 (Polish)**: depends on all desired user stories being complete.

### User Story Dependencies

- **US1 (P1)**: after Phase 2. No dependency on any other story.
- **US2 (P2)**: after Phase 2. Independent of US1's renderer, though it exercises it.
- **US3 (P2)**: after US1's prompt exists (T035), since the decline path is a branch of it.
- **US4 (P2)**: after Phase 2. Touches `bundle_report.py`, so sequence with US1's rendering tasks to avoid editing the same file concurrently.
- **US5 (P3)**: after US1's prompt exists (T035).

### Within Each Phase

- Tests and implementation for a story may be written in either order, but a story is not complete until its tests pass without credentials or network access (constitution Tests gate).
- In Phase 2, `erp.py` (T007–T013) and `bundle.py` (T014–T021) are independent of each other and can proceed in parallel.
- Row construction (T017) must precede the rollup (T018) and ordering (T020), which read its output.
- Family derivation (T014, T015) must precede row construction (T017), which uses it to scope populations.

### Parallel Opportunities

- Phase 1: T004, T005, T006 in parallel.
- Phase 2: the `erp.py` chain and the `bundle.py` chain in parallel; T013, T021, T023, T024 in parallel once their subjects exist.
- Phase 8: T051, T052, T053 in parallel — different files.
- US2 and US4 can be worked concurrently with US1 by a second developer, provided `bundle_report.py` edits are sequenced.

---

## Parallel Example: Phase 2

```bash
# Two independent module chains, one developer each:
Developer A: T007 → T008 → T009 → T010 → T011 → T012   # caia/erp.py
Developer B: T014 → T015 → T016 → T017 → T018 → T019 → T020   # caia/bundle.py

# Then the test modules together:
Task: "tests/test_erp.py — parsing, identity, failures (T013)"
Task: "tests/test_bundle.py — derivation, invariants, accounting (T021)"
Task: "tests/test_psirt.py — get_advisory (T023)"
Task: "headless-property tests for both new modules (T024)"
```

---

## Implementation Strategy

### MVP First (User Story 1 only)

1. Phase 0 — amend the constitution. ✅ **Done**; it was the gate on everything below.
2. Phase 1 — green baseline and the offline fixtures.
3. Phase 2 — `erp.py` and `bundle.py`, both tested and headless. **Blocks everything.**
4. Phase 3 — User Story 1.
5. **STOP and VALIDATE**: quickstart Scenarios 1, 2 and 3. Scenario 2 is the safety check.
6. Demo if ready.

### Incremental Delivery

1. Phase 0 + 1 + 2 → foundation ready.
2. US1 → the bundle report exists (MVP).
3. US2 → schedulable.
4. US3 → existing behaviour provably preserved.
5. US4 → undetermined devices actionable.
6. US5 → failures recoverable.
7. Phase 8 → docs, version, cross-cutting verification.

Each story adds value without breaking the ones before it.

---

## Notes

- **[P]** = different files, no dependencies on incomplete tasks.
- **[Story]** labels map tasks to spec.md's user stories for traceability.
- Phase 0 is unusual and deliberate: it is the only phase that happens off this branch.
- The load-bearing property throughout: a device whose assessment reached no conclusion has **no
  advisory list at all**, so it can neither be asserted as impacted nor excluded as clean. T017's
  accounting invariant and T015's FR-027b invariants are what make that mechanical rather than a
  matter of reviewer vigilance.
- Commit after each task or logical group; stop at any checkpoint to validate a story independently.
- Avoid: taking any advisory fact from the bundle page (T011), letting family derivation narrow away
  a device (T015), and truncating a long row instead of collapsing it (T032).
