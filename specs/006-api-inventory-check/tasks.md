---

description: "Task list for spec 006 — inventory-driven vulnerability check via the Cisco PSIRT API"
---

# Tasks: Inventory-Driven Vulnerability Check via the Cisco PSIRT API

**Input**: Design documents from `/specs/006-api-inventory-check/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/](./contracts/), [quickstart.md](./quickstart.md)

**Tests**: Included, and **not optional** for this feature. The constitution's Development Workflow gate requires that "changes to CSAF/ERP parsing or *inventory matching* MUST add or update tests covering the new behavior" — this feature is entirely inventory matching. `plan.md` commits to `tests/test_matching.py`, `tests/test_psirt.py`, `tests/test_html_report.py` plus extensions to `tests/test_config.py` and `tests/test_cli.py`, and `quickstart.md` names the automated suite as the primary validation.

**Constitution amendment**: already applied (2.1.0 → 2.2.0, commit `cb6938a`). It is **not** a task below.

**Organization**: Tasks are grouped by user story. The safety-critical logic lives in one pure, I/O-free module (`matching.py`) so all ten rows of the [outcome table](./data-model.md#check-outcome--verdict-state-map) are provable by unit test with no network. US1 is a genuinely shippable MVP; each later story is an independently testable increment on top of it.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel — a different file from other concurrent tasks, with no dependency on incomplete work
- **[Story]**: Which user story the task belongs to (US1–US5)
- Exact file paths are given in every task

## Path Conventions

Single-project CLI. Package is `cisco_advisory_impact_agent/`, tests are `tests/`, both at the repository root — per [plan.md § Project Structure](./plan.md#source-code-repository-root).

---

## Phase 1: Setup

**Purpose**: Establish a clean baseline and the fixtures every later phase tests against

- [X] T001 Establish a green baseline: run `python -m unittest discover -s tests` from the repo root (the command CI uses; pytest is not a project dependency) and confirm the existing suite passes. Confirm no new runtime dependency is required (standard library only, per plan.md Technical Context and Constitution I).
- [X] T002 [P] Add `impact_report_*.html` to `.gitignore` beside the existing `analysis_output_*.xlsx` entry. `/output/` is already ignored, but the explicit pattern also covers reports written elsewhere via `--output-dir` (Constitution V requires generated reports stay out of the repo).
- [X] T003 [P] Create `tests/fixtures/__init__.py` and `tests/fixtures/inventory.py` exposing a helper that builds an in-memory/temp-dir `.xlsx` inventory covering every verdict path required by [quickstart.md § Fixture inventory](./quickstart.md#fixture-inventory): one row per reason kind, one FMC row, one parenthetical-shorthand release, one `/ASDM`-annotated release, one `-nn` build-suffix release, and two rows sharing a family/platform/release so deduplication is observable.
- [X] T004 [P] Create `tests/fixtures/psirt_responses.py` with canned payloads copied from the spike-verified shapes in [contracts/psirt-access.md](./contracts/psirt-access.md): a token response; `/platforms` for `asa` and `ftd`; `/OS_version/OS_data` for `asa`, `ftd` and `fmc` (the `fmc` rows **must omit** `platform_name` entirely, per research Decision 8); and the four `/OSType` outcomes — `200` with advisories (including `platforms[].firstFixes` and a `summary` containing raw HTML), `404 NO_DATA_FOUND`, `406 INVALID_ASA_VERSION`, and `429`.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: The pure matching layer, the API client, credential storage, and CLI wiring. Every user story depends on these.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

### Pure matching layer — `cisco_advisory_impact_agent/matching.py` (new)

- [X] T005 [P] Create `cisco_advisory_impact_agent/matching.py` with `normalize_release(raw)`: apply research Decision 6's three ordered steps — drop any trailing companion-product annotation after `/`, rewrite `(n)` as `.n.`, strip a trailing `-nn` build suffix — then collapse repeated dots and trim. Must map `9.16(4)67`→`9.16.4.67`, `9.20(4)`→`9.20.4`, `9.20(4)7/ASDM 7.22.1`→`9.20.4.7`, `7.4.2.1-30`→`7.4.2.1`.
- [X] T006 Add `platform_alias_for(model, family)` to `cisco_advisory_impact_agent/matching.py`: ordered pattern rules per the research Decision 7 table, returning `None` for platform-less families (FMC) and a distinct "unmapped" signal otherwise. Must be family-aware — the same 5500-X hardware is `ASA5500X` under ASA and `ASA5500` under FTD.
- [X] T007 Add catalogue index builders to `cisco_advisory_impact_agent/matching.py`: `index_platforms(rows)` → alias→display-name, and `index_releases(rows)` → release→set of platform names, grouping `/OS_version/OS_data` rows on `nos_version`. Must tolerate rows with **no** `platform_name` key (FMC) rather than raising. Include the documented alias↔catalogue-name equivalence set for the known `FPRNGFW` mismatch (research Decision 5) as a noise-reducing optimisation only — never as a correctness dependency.
- [X] T008 Add `Verdict` and `ReasonKind` constants plus `classify(device, catalogues, api_outcome)` to `cisco_advisory_impact_agent/matching.py`, implementing all ten rows of the [outcome table](./data-model.md#check-outcome--verdict-state-map) in order. Rows 1–3 resolve locally with no request. Every unhandled or ambiguous path must fail **closed** to `Needs review`; `Not impacted` is reachable only via row 8, requiring rows 5–7 to have been ruled out (Constitution IV positive-confirmation rule, FR-009, FR-010).
- [X] T009 [P] Add `tests/test_matching.py`: table-driven cases for `normalize_release` (every transform in T005 plus idempotence and already-canonical input), `platform_alias_for` (all 22 real-inventory models from the research Decision 7 table, the ASA/FTD asymmetry, an unmappable model, and FMC→`None`), the catalogue indexers (including the FMC no-`platform_name` shape), and **one case per row of the outcome table**. Add an explicit regression asserting that an unreconcilable platform name yields `Needs review` and never `Not impacted`.

### API client — `cisco_advisory_impact_agent/psirt.py` (new)

- [X] T010 [P] Create `cisco_advisory_impact_agent/psirt.py` with error types (`PsirtAuthError` for rejected credentials, `PsirtUnreachableError` for transport failure — the two must be distinguishable per FR-043) and `fetch_token(client_id, client_secret)` performing the form-encoded client-credentials POST to `https://id.cisco.com/oauth2/default/v1/token` and returning the bearer token. Exception messages must never include any part of a credential (FR-049) — Cisco's error body is surfaced without echoing request parameters.
- [X] T011 Add paced request plumbing to `cisco_advisory_impact_agent/psirt.py`: an `Outcome` result type and a `_get(path, params)` helper that spaces requests at no more than one per ~2.1 s (research Decision 10, the binding 30/min quota), re-fetches the token **once** on an authentication failure mid-run (Decision 2), and classifies the response by status and `errorCode` — never by message text — into `HAS_ADVISORIES` / `NO_DATA` / `INVALID_VERSION` / `INCOMPLETE`, mapping `429` and any unexpected status to `INCOMPLETE`.
- [X] T012 Add the three endpoint functions to `cisco_advisory_impact_agent/psirt.py`: `get_platforms(os_type)`, `get_os_data(os_type)` and `get_advisories(os_type, release, platform_alias=None)`. `platform_alias` must be **omitted** from the query for families that do not accept it (`fmc`, `ios`, `iosxe`, `aci`) per Decision 8.
- [X] T013 [P] Add `tests/test_psirt.py` using `tests/fixtures/psirt_responses.py` with `urllib.request.urlopen` patched: status→`Outcome` classification for all four canned outcomes plus `429`; pacing enforced (assert the sleep interval, with time patched — no real waiting); token fetched once per run and re-fetched exactly once on an auth failure; `platform_alias` omitted for FMC; and no credential fragment present in any raised exception's text.

### Credential storage — `cisco_advisory_impact_agent/config.py`

- [X] T014 Add `CISCO_CLIENT_ID` and `CISCO_CLIENT_SECRET` to `cisco_advisory_impact_agent/config.py`: define the key constants, add them to `KEYS` so `save()` persists them, and update the comment header written by `save()` to name the new keys and note that environment variables override them. Ensure `resolve()` treats a whitespace-only value as absent (FR-047).
- [X] T015 [P] Extend `tests/test_config.py`: the two new keys round-trip through `save()`/`load_file()`; `resolve()` honours environment precedence over the file for both; whitespace-only values resolve as absent; and the written file's permissions match the existing config file's (Constitution V).

### CLI wiring — `cisco_advisory_impact_agent/cli.py`

- [X] T016 [P] Add the `--api` mode flag to `build_parser()` in `cisco_advisory_impact_agent/cli.py`, with help text sitting beside `--url`, stating it checks the inventory against Cisco's published advisory data and needs no URL.
- [X] T017 Route `--api` in `cisco_advisory_impact_agent/cli.py`: within `cmd_run(args)`, dispatch to `analyzer.run_api(args)` when `args.api` is set, leaving the existing advisory-driven path untouched when it is not (FR-002). `run_api` itself is implemented in US1 (T018). Confirm the existing mode-precedence chain in `_dispatch()` (version → update → uninstall → config → run) is unchanged.

**Checkpoint**: The matching rules are unit-tested with no network, the API client classifies every response shape, credentials persist, and `caia --api` parses and routes.

---

## Phase 3: User Story 1 - Assess the whole inventory in one command (Priority: P1) 🎯 MVP

**Goal**: `caia --api` loads the inventory, asks Cisco once per distinct check, assigns every device one of three verdicts — never calling an unanswerable device safe — and writes one timestamped self-contained HTML report.

**Independent Test**: With `psirt` mocked from `tests/fixtures/psirt_responses.py`, run `analyzer.run_api` against the fixture inventory: assert a report file is created, every inventory row appears exactly once with exactly one verdict, a `200`-with-advisories check yields Impacted, the unanswerable fixture rows yield Needs review and **never** Not impacted, and N rows sharing a check produce exactly one request.

### Implementation for User Story 1

- [X] T018 [US1] Implement `run_api(args)` in `cisco_advisory_impact_agent/analyzer.py`: preconditions in the order given by [contracts/api-run-cli.md](./contracts/api-run-cli.md#preconditions-in-order) → acquire token → fetch catalogues for each family present → collapse to checks → query paced → `matching.classify` each device → write the report → print its path. Reuse the existing `resolve_inventory()`, `inv.load_inventory()`, `ensure_dirs()` and `default_output_dir()` rather than duplicating them. Make no call to `fuelix` (FR-005).
- [X] T019 [US1] Add the mutual-exclusion guard to `cisco_advisory_impact_agent/cli.py`: `--api` supplied together with `--url` reports an actionable message naming both flags, makes **no** request to Cisco or the AI service, and returns non-zero (FR-003, US1 AS10). `--api` must never prompt for a URL.
- [X] T020 [US1] Add the credential precondition to `run_api` in `cisco_advisory_impact_agent/analyzer.py`: resolve both Cisco values via `config.resolve()`; if either is absent, name which one, direct the user to `caia --config`, make no request, and return non-zero (FR-048). Do **not** require or read the AI service key (FR-005, FR-036).
- [X] T021 [US1] Add check deduplication to `cisco_advisory_impact_agent/matching.py`: `build_checks(devices)` grouping devices by `(os_type, platform_alias, release)` and returning both the distinct checks and the device back-references, so one answer serves every device sharing it (FR-020, SC-008). Devices that cannot form a check identity are returned separately for local resolution.
- [X] T022 [US1] Create `cisco_advisory_impact_agent/html_report.py` with `write_report(devices, summary, output_dir)`: emit a single self-contained file named `impact_report_<YYYYMMDD_HHMMSS>.html`, appending `_1`, `_2`, … on collision so an existing report is never overwritten (FR-022, FR-023). Render the inventory's original columns verbatim plus a verdict column. Escape **every** Cisco-supplied value with `html.escape` at the point of interpolation (FR-033) — all 103 advisories in the spike carried raw HTML in `summary`. Inline all CSS; reference no external resource (FR-030).
- [X] T023 [US1] Add progress reporting to `run_api` in `cisco_advisory_impact_agent/analyzer.py` via the existing `ui` helpers: devices loaded, distinct checks to perform, and advancement through them (FR-051). A full-inventory run takes minutes (research Decision 10), so it must not appear stalled. Never emit a credential value (FR-049).
- [X] T024 [P] [US1] Create `tests/test_html_report.py`: filename matches the contracted pattern; a second write in the same second produces a second file and leaves the first byte-identical; row count equals the fixture's usable row count; an advisory `title`/`summary` containing `<script>alert(1)</script>` and an `<a href>` renders as visible text with no live element; and the file contains no `http://`/`https://` reference to a stylesheet, script or font.
- [X] T025 [P] [US1] Extend `tests/test_cli.py`: `--api` parses; `--api --url ...` exits non-zero with zero requests issued; a missing client secret exits non-zero with a message naming it and `caia --config`, having issued zero requests; and a run with valid Cisco credentials but **no** AI key proceeds.
- [X] T026 [P] [US1] Create `tests/test_api_flow.py` exercising `analyzer.run_api` with `psirt` patched from the fixtures: every fixture row appears exactly once with exactly one verdict; a `200` check yields Impacted with its advisories attached; deduplication issues exactly one request for the shared-check rows; a run where every device is Needs review still writes a report and exits 0 (FR-053); and no fixture row that is unanswerable is ever labelled Not impacted (SC-003 — treat this assertion as the story's gate).

**Checkpoint**: `caia --api` produces a trustworthy three-verdict report end to end — MVP shippable and independently testable.

---

## Phase 4: User Story 2 - Know exactly why a device could not be assessed (Priority: P1)

**Goal**: Every Needs review device carries a specific, correctable reason — and where a release exists but not for that model, the report names the models it *does* run on.

**Independent Test**: Run against the fixture inventory's unanswerable rows and assert each yields its distinct reason kind with actionable text, and that the `release_not_on_platform` case names at least one platform Cisco does list.

### Implementation for User Story 2

- [X] T027 [US2] Extend `classify()` in `cisco_advisory_impact_agent/matching.py` to attach a structured reason to every Needs review verdict, carrying the detail each kind requires per the [Reason table](./data-model.md#reason-derived-attached-to-needs-review): the raw *and* normalised release for `release_unknown`; the platforms Cisco does list for `release_not_on_platform` (FR-012); the raw model for `model_unmapped`; the field name for `field_missing`; the family for `family_unsupported`.
- [X] T028 [US2] Render reasons in `cisco_advisory_impact_agent/html_report.py`: one readable sentence per reason kind, escaped, with no bare HTTP status codes and no internal identifiers (SC-004). A device whose check did not complete must read as inconclusive, never as clean.
- [X] T029 [P] [US2] Extend `tests/test_matching.py` and `tests/test_api_flow.py` with the real-inventory-derived cases from [quickstart.md § Scenario B](./quickstart.md#scenario-b--negatives-are-earned-not-assumed-us2--p1): ASA `9.14(4)24` → `release_unknown`; ASA 5515 @ `9.18(4)22` → `release_not_on_platform` naming ≥1 platform; ISA-3000 @ FTD `7.4.0` → `release_not_on_platform`; an unrecognised model → `model_unmapped`; a blank release → `field_missing` naming the field. Assert every reason string is non-empty and contains no status code.

**Checkpoint**: Needs review is an actionable data-quality worklist rather than undifferentiated noise.

---

## Phase 5: User Story 3 - Act on the findings without leaving the report (Priority: P2)

**Goal**: The report is a worklist — filter to Impacted, sort by priority, expand a device, see severity and the release that fixes each advisory, click through to Cisco. All from the file alone, offline.

**Independent Test**: Open a generated report with no network connection; filter by verdict, sort by priority, expand a device with many advisories, and confirm each advisory shows identifier, title, severity and fixed release with the identifier linked.

### Implementation for User Story 3

- [X] T030 [US3] Render per-advisory detail in `cisco_advisory_impact_agent/html_report.py`: identifier linked to `publicationUrl` (value escaped as an attribute), title, severity, and the release that first fixes it from `platforms[].firstFixes[].name` — presented at least as prominently as severity, since it is the field an engineer acts on. A missing fixed release renders as absent, never inferred (FR-026).
- [X] T031 [US3] Add CVE identifiers to the advisory detail in `cisco_advisory_impact_agent/html_report.py` (FR-027).
- [X] T032 [US3] Add inline vanilla JavaScript to `cisco_advisory_impact_agent/html_report.py` for filter-by-verdict and sort-by-priority (FR-029). No framework, no CDN reference — the report must work offline and after being emailed (FR-030). The script must not construct markup from Cisco-supplied strings (FR-033).
- [X] T033 [US3] Add expand/collapse of a device's advisory detail in `cisco_advisory_impact_agent/html_report.py`: collapsed rows stay readable at a glance and the full list is never silently truncated — the spike saw one device with 82 advisories (FR-025, FR-029). Distinguish verdicts without relying on colour alone, so the report survives printing and colour-vision deficiency.
- [X] T034 [P] [US3] Extend `tests/test_html_report.py`: every Impacted device has ≥1 advisory carrying a `publicationUrl` link; every advisory with a Cisco-supplied fixed release displays it; CVE identifiers render; filter and sort controls are present; a device with 80+ advisories is collapsed rather than truncated (assert all identifiers are in the document); and the file still contains no external resource reference.

**Checkpoint**: The report is actionable without a spreadsheet tool or a Cisco site search.

---

## Phase 6: User Story 4 - Set up and validate Cisco API access once (Priority: P2)

**Goal**: One `caia --config` pass captures everything, shows the identifier and hides the secret, confirms the captured length so a truncated paste is obvious, and tells the user plainly whether Cisco accepts the credentials — distinguishing a rejection from an unreachable Cisco.

**Independent Test**: Run `config.run_config()` with prompts and the token request patched: assert both Cisco prompts appear, the identifier echoes and the secret does not, the length confirmation appears without revealing the value, and each of the three verification outcomes produces its distinct behaviour.

### Implementation for User Story 4

- [X] T035 [US4] Make every prompt in `run_config()` skippable in `cisco_advisory_impact_agent/config.py`: **remove the existing retry loop that rejects an empty AI service key** (currently `while not api_key:`) so an `--api`-only user is not forced to invent one (FR-035, FR-036). This is a deliberate behaviour change, recorded in [contracts/config-cli.md](./contracts/config-cli.md#what-changes) — not a regression. Keep the "a value is already saved, press Enter to keep" convention for every credential.
- [X] T036 [US4] Add a secret-length confirmation helper to `cisco_advisory_impact_agent/ui.py` that reports how many characters were captured without revealing any of them, and use it after each hidden prompt in `config.py` (FR-038, SC-017). Per-keystroke masking is deliberately **not** implemented — the existing non-echoing `ask_secret` is FR-039's documented fallback (research Decision 13, Constitution II).
- [X] T037 [US4] Add the two Cisco prompts to `run_config()` in `cisco_advisory_impact_agent/config.py`: the client identifier via the **visible** `ui.ask` (it is an identifier, not a secret) and the client secret via the **hidden** `ui.ask_secret` followed by the T036 confirmation (FR-037).
- [X] T038 [US4] Add verification to `run_config()` in `cisco_advisory_impact_agent/config.py`: when — and only when — both Cisco values are available for the session, call `psirt.fetch_token()` (FR-044) and branch on the three outcomes per [contracts/config-cli.md](./contracts/config-cli.md#verification) — accepted → state plainly that they are valid and save; rejected (`PsirtAuthError`) → surface Cisco's reason, offer re-entry, do not silently save; unreachable (`PsirtUnreachableError`) → say so **distinctly** from a rejection and offer to save unverified with a warning, so a proxy outage never blocks setup (FR-041–FR-043). In a non-interactive session a rejection reports and exits non-zero rather than looping. No message may contain any credential fragment (FR-049).
- [X] T039 [P] [US4] Extend `tests/test_config.py`: both Cisco prompts appear; the identifier is echoed and the secret is not; the length confirmation states the count and contains no fragment of the value; empty input with a saved value leaves it unchanged; each of the three verification outcomes behaves per contract (including that "unreachable" still permits saving); skipped Cisco prompts issue zero requests; an empty AI key completes the flow; and no credential fragment appears in any emitted message across all three outcomes.

**Checkpoint**: A new user goes from credentials in hand to a validated configuration in one command.

---

## Phase 7: User Story 5 - Judge how far to trust a report you did not run (Priority: P3)

**Goal**: The report states its own provenance and limits, so a second-hand reader can calibrate before acting.

**Independent Test**: Open a generated report and confirm, without reading a single device row, that it carries the run timestamp, inventory filename, device count, per-verdict counts and both coverage statements.

### Implementation for User Story 5

- [X] T040 [US5] Build the run summary in `cisco_advisory_impact_agent/analyzer.py` (`run_api`) and render it at the top of the report in `cisco_advisory_impact_agent/html_report.py`: run date and time, inventory file used, devices assessed, and a count for each verdict — with the Needs review count visible in the summary rather than only discoverable row by row (FR-031, US5 AS4).
- [X] T041 [US5] Add the partial-run notice to the summary in `cisco_advisory_impact_agent/html_report.py`, naming the cause, whenever some devices could not be assessed because Cisco became unreachable or the quota was reached mid-run (FR-016, SC-019). A partial run must never present as complete.
- [X] T042 [US5] Render both coverage statements adjacent to the summary in `cisco_advisory_impact_agent/html_report.py` — not footnoted (FR-032): that Cisco's data holds no advisories published before its per-family cut-offs (January 2022 for ASA/FMC/FTD/FXOS), and that a verdict does not account for whether a vulnerable feature is enabled, so Impacted means "listed as affected" and not "exploitable".
- [X] T043 [P] [US5] Extend `tests/test_html_report.py`: the summary's per-verdict counts equal the table's rows per verdict; the run timestamp, inventory filename and device count are present; both coverage statements appear in every generated report; and a partial run renders its notice while a complete run does not.

**Checkpoint**: All five user stories are independently functional.

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: Cross-cutting behaviour, the Documentation quality gate, and end-to-end validation

- [X] T044 Implement the partial-run and interrupt paths in `cisco_advisory_impact_agent/analyzer.py`: when Cisco becomes unreachable or the quota is reached mid-run, keep the verdicts already obtained, resolve the remainder to Needs review (`check_incomplete`), flag the summary partial, still write the report and exit 0 (FR-016); on `KeyboardInterrupt`, stop promptly, write no report, and exit `130` (FR-052, Constitution III).
- [X] T045 Implement `--dry-run` for `--api` in `cisco_advisory_impact_agent/analyzer.py`: resolve every device to the check that *would* be made — family, platform alias, normalised release — print them, contact Cisco not at all, write no report, exit 0 (FR-006). This is the constitution's cheap-verification quality gate for this mode.
- [X] T046 [P] Extend `tests/test_api_flow.py` for the cross-cutting paths: a mid-run failure yields a written report with the partial flag and exit 0; `KeyboardInterrupt` yields exit `130` with no report; `--dry-run` issues zero requests and writes no report; an unwritable output folder reports the attempted path and exits non-zero (FR-054); and an inventory with no usable rows exits non-zero without writing an empty report (FR-055).
- [X] T047 [P] Update `README.md`: add the `--api` mode beside the existing usage, list the Cisco API credentials among the prerequisites with `caia --config` as the way to supply them (FR-057), explain that `--api` produces an HTML report while the default mode produces a spreadsheet and why the two answer different questions (FR-056), and state the January 2022 coverage cut-off so expectations are set before the first run.
- [X] T048 [P] Mirror the same additions in `docs/index.html` — the Documentation quality gate requires the README and the landing page to stay consistent with each other and with the code, within the same pull request.
- [X] T049 Run the full suite `python -m unittest discover -s tests` from the repo root and confirm every test passes (existing plus new). The existing suite passing is a constitutional merge gate.
- [X] T050 Execute the [quickstart.md](./quickstart.md) validation: the automated suite, the `--dry-run` offline flow check, and live Scenarios A–K against real credentials. Treat **Scenario B as the gate** — if any unanswerable device is labelled Not impacted, the feature is not done regardless of what else works. Note any scenario that could not be exercised and why.
- [X] T051 Bump `VERSION` per semantic versioning (new user-facing capability → MINOR) and confirm the value is consistent with the release runbook in `CONTRIBUTING.md`. The tag is pushed only after the pull request merges (Constitution, Versioning & releases).

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately.
- **Foundational (Phase 2)**: Depends on Setup (fixtures T003–T004 are what its tests run against). **Blocks all user stories.**
- **User Stories (Phases 3–7)**: All depend on Foundational. US1 must land before US2/US3/US5 can be observed end to end (they extend its report and its classification), but each remains independently *testable* through its own assertions.
- **Polish (Phase 8)**: Depends on the user stories being complete.

### User Story Dependencies

- **US1 (P1)** — Depends only on Foundational. The MVP.
- **US2 (P1)** — Extends `classify()` and the report's reason rendering from US1. Independently testable via its own reason-kind assertions.
- **US3 (P2)** — Extends the report's advisory rendering and interactivity from US1. Independent of US2, US4, US5.
- **US4 (P2)** — Touches only `config.py` and `ui.py`. **Genuinely independent** of US1–US3 and can be built in parallel with them; US1 runs from environment variables until it lands.
- **US5 (P3)** — Adds the summary block to the report. Independent of US2–US4.

### Within Each Story

- Implementation before its tests in the same file; tests in *different* files are marked `[P]` and can be written concurrently.
- `matching.py` changes before the `analyzer.py`/`html_report.py` changes that consume them.
- Story complete and checkpointed before moving to the next priority.

### Parallel Opportunities

Foundational splits into four independent file streams that can run concurrently:

- `matching.py` — T005 → T006 → T007 → T008 (same file, so sequential among themselves)
- `psirt.py` — T010 → T011 → T012
- `config.py` — T014
- `cli.py` — T016 → T017

Their test files (T009, T013, T015) are separate files and parallel with each other and with the streams above.

In Setup, T002/T003/T004 are three different files — fully parallel.

US4 is the only story that can be developed fully in parallel with another story, because it shares no file with US1/US2/US3/US5.

---

## Parallel Example: Foundational Phase

```bash
# Four file streams, one developer each (or one developer, four branches of attention):
Stream A: T005 → T006 → T007 → T008   # cisco_advisory_impact_agent/matching.py
Stream B: T010 → T011 → T012          # cisco_advisory_impact_agent/psirt.py
Stream C: T014                        # cisco_advisory_impact_agent/config.py
Stream D: T016 → T017                 # cisco_advisory_impact_agent/cli.py

# Then the three test files, all parallel:
Task: "Add tests/test_matching.py"    # T009
Task: "Add tests/test_psirt.py"       # T013
Task: "Extend tests/test_config.py"   # T015
```

## Parallel Example: User Story 1

```bash
# After T018–T023 land, the three test files are independent:
Task: "Create tests/test_html_report.py"   # T024
Task: "Extend tests/test_cli.py"           # T025
Task: "Create tests/test_api_flow.py"      # T026
```

---

## Implementation Strategy

### MVP First (User Stories 1 + 2)

1. Phase 1: Setup
2. Phase 2: Foundational — **critical, blocks everything**
3. Phase 3: US1 — the run and the three-verdict report
4. Phase 4: US2 — specific reasons on every Needs review device
5. **STOP and VALIDATE**: run quickstart Scenarios A, B and C

US2 is included in the MVP rather than deferred. US1 alone is safe — it never labels an unanswerable device Not impacted — but on the real inventory it would leave 15 of 70 rows carrying an undifferentiated "Needs review", which reads as noise and gets ignored. US2 is what turns those rows into a correctable worklist, and it is a small increment on top of US1.

### Incremental Delivery

1. Setup + Foundational → matching rules proven by unit test with no network
2. + US1 → trustworthy verdicts and a report (shippable)
3. + US2 → actionable reasons (**MVP**)
4. + US3 → the report becomes a worklist
5. + US4 → guided credential setup with validation
6. + US5 → provenance and coverage disclosure
7. + Polish → docs, cross-cutting paths, full validation

### Parallel Team Strategy

With two developers: both complete Setup + Foundational together (splitting the `matching.py` and `psirt.py` streams). Then developer A takes US1 → US2 → US3 → US5 (all touch the report and the classifier), while developer B takes US4 in parallel (only `config.py` and `ui.py`) followed by the Polish documentation tasks.

---

## Notes

- `[P]` = different file from other concurrent tasks, no dependency on incomplete work.
- The constitution amendment this feature required is **already applied** (2.2.0, commit `cb6938a`) and is deliberately absent from the task list.
- Every task that changes matching or verdict logic must land with its tests in the same commit — that is a constitutional merge gate, not a preference.
- The single assertion that matters most across the whole feature: **no unanswerable device is ever labelled Not impacted** (SC-003, Constitution IV). It appears in T009, T026 and T029, and it is the quickstart gate in T050.
- Commit after each task or logical group; stop at any checkpoint to validate a story independently.
