---

description: "Task list for 009-affected-products-column"
---

# Tasks: Affected Products Column in the Bundle-Scoped Report

**Input**: Design documents from `/specs/009-affected-products-column/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/](./contracts/)

**Tests**: **Included, and NOT optional for this feature.** Three separate obligations require them:
the constitution's Tests gate ("changes to … report generation MUST have tests", and every such test
MUST run with no credentials and no network access); its per-normalisation clause, added in 3.3.0
("each permitted normalisation MUST have its own test, and a further test MUST assert that no other
alteration occurs"); and FR-013, which restates the same. `quickstart.md` names the automated suite as
the primary validation. Baseline to preserve: **402 tests passing**.

**Organization**: Tasks are grouped by user story. Phases 1–2 build the shared surface every story
needs; Phases 3–6 are the report surface, one phase per story in priority order.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel — different file, no dependency on an incomplete task
- **[Story]**: Which user story the task serves (US1–US4)
- Exact file paths are given in every task

## Path Conventions

Single Python package at repository root: `caia/` for source, `tests/` for tests. No `src/` directory.

---

## Phase 1: Setup

**Purpose**: Recorded test data and the module skeleton everything else fills in.

- [X] T001 [P] Create `tests/fixtures/csaf_documents.py` holding recorded `document` objects: the worked example (`cisco-sa-onprem-fmc-authbypass-5JPp45V2`), a product-heading multi-section statement (`cisco-sa-ftd-snort3-vbavuls-96UcVVed`), the procedure-heading statement (`cisco-sa-ftd-tcp-dos-rHfqnwRg`), one containing raw `<`/`>`/`&` (`cisco-sa-asaftd-vpn-m9sx6MbC`), plus the four failure bodies — zero-length, unparseable, missing-notes, and identity-mismatch. Real recorded text only; do not hand-write plausible substitutes, because the faithfulness tests are worthless against invented input.
- [X] T002 Create `caia/csaf.py` with the module docstring stating the bounded-source rule and the data shapes from `data-model.md`: `Block`, `ScopeStatement`, `AdvisoryScope`, the five cause constants, and the `CsafError` hierarchy. No behaviour yet.

**Checkpoint**: fixtures load; `caia.csaf` imports.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: The `caia/csaf.py` shared surface and the plumbing that carries scope statements to the
report. Every user story depends on this phase.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

**Order note**: the pure text work (T003–T007) comes before any I/O, deliberately. The normalisation
rules are the part a reviewer must trust, and they are provable from recorded text with no network at
all (plan, implementation sequence step 1).

- [X] T003 Implement **Normalisation 1 — link markup** in `caia/csaf.py`: remove Cisco's bracketed link targets (`["#fs"]`, `["https://…"]`) while retaining the surrounding link text (FR-014). Add its own test in `tests/test_csaf.py`.
- [X] T004 Implement **Normalisation 2 — navigational sentences** in `caia/csaf.py`: remove a sentence whose entire content directs the reader to another section of the same advisory; retain a sentence that names a section while making a substantive claim (FR-015). Add its own test in `tests/test_csaf.py` asserting both directions — that `For information about which Cisco software releases are vulnerable, see the Fixed Software section of this advisory.` is removed **and** that `Only products listed in the Vulnerable Products section of this advisory are known to be affected by this vulnerability.` survives. Getting only the first half right is the failure mode.
- [X] T005 Implement the **`Block` parse** in `caia/csaf.py`: one block per source line, classified `heading` (2+ leading spaces before the first non-space), `break` (blank, or blank after normalisation, with runs collapsed and leading/trailing dropped), or `text`. Line breaks between consecutive `text` blocks are significant (FR-017). Add tests in `tests/test_csaf.py` covering a paragraph, a one-item-per-line product list, and an indented sub-heading.
- [X] T006 Add the **faithfulness tests** in `tests/test_csaf.py`: the worked example renders character-for-character against the expected text (SC-003); a test asserting **no alteration beyond T003 and T004 occurs** (FR-013, constitution Tests gate); and a test that a statement Cisco published non-empty is never emptied, falling back to the original if normalisation would empty it (FR-016).
- [X] T007 Implement `extract_blocks()` in `caia/csaf.py` — pure extract selection: every block before the first `heading`, plus the `heading` blocks themselves; where there is no heading, every block up to the first `break` (FR-031). Never a sub-heading's body (FR-048). Add tests in `tests/test_csaf.py`; **the procedure-heading fixture is the required case** — its scope claim sits above the first heading and an earlier rule dropped it (research Decision 5).
- [X] T008 Implement the **streamed document-only read** in `caia/csaf.py`: accumulate chunks, locate the value after `"document"`, attempt `json.JSONDecoder().raw_decode`, and read more on `ValueError`. Decode the buffer **strictly** and treat `UnicodeDecodeError` as "read more" — never `errors="ignore"`, which silently drops a character split across a chunk boundary. Cap the buffer and fall back to a full read; if that also fails, the cause is `unreadable` (FR-040). Add tests in `tests/test_csaf.py` including a deliberately tiny chunk size and a buffer that splits a multi-byte character.
- [X] T009 Implement the **identity cross-check** in `caia/csaf.py`: verify `document.tracking.id` equals the advisory asked for before using any field; a mismatch yields both statements unavailable with cause `identity-mismatch` (FR-020). Add a test in `tests/test_csaf.py` asserting no text from the mismatched document reaches the result.
- [X] T010 Implement **statement extraction and classification** in `caia/csaf.py`: pull `document.notes` entries titled `Vulnerable Products` and `Products Confirmed Not Vulnerable` and nothing else (FR-010, FR-021); resolve every failure to exactly one of the five closed causes (FR-027, FR-044, FR-045). Add tests in `tests/test_csaf.py` reaching each cause and asserting they are distinct — **including that a zero-length body classifies as `no-content` rather than as a statement with no content**, since Cisco serves a missing document as HTTP 200 with an empty body.
- [X] T011 Implement **retry** in `caia/csaf.py`: exactly one retry after a short delay for transport failures — timeout, connection, TLS, proxy — and no retry for an empty body, unreadable content, or an identity mismatch; attempts never exceed two (FR-043). Add tests in `tests/test_csaf.py` asserting the attempt count in both directions.
- [X] T012 Implement **pacing** in `caia/csaf.py`: retrievals issued sequentially with a small fixed courtesy delay, never concurrently (FR-046). Reuse the injectable `sleep`/`clock` seam `psirt.Client` already established so tests assert pacing without waiting. Do **not** reuse the advisory API's ~2.1 s interval — that satisfies a published quota this host does not have, and would breach FR-039. Add a test in `tests/test_csaf.py` on an injected clock.
- [X] T013 Implement `retrieve_many(targets, on_progress=None, …)` in `caia/csaf.py` returning `{advisory_id: AdvisoryScope}`, reporting progress through the caller-supplied callback only (FR-047). Add tests in `tests/test_csaf.py` for the **headless property** (FR-038): prints nothing, prompts for nothing, consults no working folder, writes no file, does not exit the process — and writes no retrieved document to disk and creates no temporary folder (FR-025). **Add data-locality tests on the captured request (FR-022, FR-023, SC-010): no `Authorization` header and no credential material of any kind is sent, and the request carries nothing inventory-derived — no device name, no family, no platform alias, no release string — the advisory identifier inside the supplied URL being the only value that leaves the machine. Assert against the full captured request (URL, headers, body), not just the URL, so a header added later cannot slip past.**
- [X] T014 [P] Add `Row.csaf_url` (reading `record["csafUrl"]`, `""` when absent) and the pure `scope_targets(bundle_advisory_ids, devices, records)` helper to `caia/bundle.py`. The location is never constructed (FR-019); every bundle advisory gets an entry, an absent record mapping to `""`. Add tests in `tests/test_bundle.py`, including that the accounting invariant `impacted + unaffected + undetermined == population` is unchanged (SC-011). **Assert that `scope_targets` does not mutate the `devices` list or any device dict it is passed — the constitution's Tests gate names non-mutation of the caller's input as a required property of the shared surface.**
- [X] T015 Add the optional `scopes=None` argument to `render`, `write_report` and `build_and_write` in `caia/bundle_report.py`. When omitted or missing an advisory, that cell renders **unavailable, never blank** (FR-026) — an older caller must not be able to produce a report that reads as "no products affected". Add a test in `tests/test_bundle_report.py` calling without `scopes`.

**Checkpoint**: `caia/csaf.py` is complete and fully tested with no network and no credentials; the
report accepts scope statements but does not yet render them.

---

## Phase 3: User Story 1 — Read Cisco's product scope in the advisory row (Priority: P1) 🎯 MVP

**Goal**: The column exists and works. Publication date relocated, columns retitled, both Cisco
statements rendered faithfully and escaped, every advisory covered, no cell ever silently blank, and a
retrieval failure never breaks a run or moves a verdict.

**Independent Test**: Render a bundle report from recorded documents and confirm the three column
titles, the absence of a publication-date column, the date beside the CVSS score, and both statements
under their own headings in every row — with no credentials and no network.

- [X] T016 [US1] Relocate the publication date into the Advisory column in `caia/bundle_report.py`: a smaller labelled element beside the CVSS score, carrying Cisco's `firstPublished` value; an advisory with no date renders as absent, never inferred (FR-001, FR-003, FR-004). Add tests in `tests/test_bundle_report.py`.
- [X] T017 [US1] Remove the `Published` column and retitle the remaining two in `caia/bundle_report.py`: column 2 becomes `Affected Products`, column 3 becomes `Your impacted devices` (FR-002, FR-005, FR-006). Add tests in `tests/test_bundle_report.py` asserting the exact header text and that no `Published` header remains.
- [X] T018 [US1] Render the Affected Products cell in `caia/bundle_report.py`: heading `Vulnerable Products` then its statement, heading `Products Confirmed Not Vulnerable` then its statement, for every advisory in the bundle including those impacting nothing (FR-008, FR-009). Render from the `Block` sequence, never from raw text — headings visually distinct, paragraph breaks kept, one-item-per-line lists never run together (FR-017). Add tests in `tests/test_bundle_report.py`.
- [X] T019 [US1] Add the provenance statement to the Affected Products column in `caia/bundle_report.py`: the report states, once and in the report itself, that this column is Cisco's own published statement about the advisory and not a finding about the reader's inventory (FR-007). Add a test in `tests/test_bundle_report.py`.
- [X] T020 [US1] Escape every rendered character through `esc()` in `caia/bundle_report.py` (FR-018). Add tests in `tests/test_bundle_report.py` that **assert the text following `<interface_name>` is still present**, not merely that the placeholder renders — an unescaped render deletes the placeholder *and* everything to the next `>`, so a test that only checks for the placeholder passes while the report silently omits Cisco's scope (SC-005). Add a hostile-input test proving statement content cannot alter structure, styling or behaviour.
- [X] T021 [US1] Add the Affected Products column CSS to `caia/bundle_report.py`: heading weight, the smaller `pubdate` label, and the reassigned column widths taking the 12% released by the old date column. No meaning carried by colour alone (FR-034).
- [X] T022 [US1] Wire retrieval into the run in `caia/analyzer.py`: after the assessment and before the report, call `bundle.scope_targets()` then `csaf.retrieve_many()`, reporting progress through the existing `ui` output so the retrieval phase is never a silent pause (FR-047); pass `scopes` into `bundle_report.build_and_write`. Scope must reach the report and nothing else — no verdict, count, population, family derivation, ordering, filter or sort may read it (FR-011).
- [X] T023 [US1] Add non-fatal-failure tests in `tests/test_bundle_flow.py`: with retrieval succeeding, failing for some advisories, and failing for all, every device verdict, reason and count is identical, and the report is still written (FR-029, SC-006). Assert each row's counts still sum to its population (SC-011). **Assert that the new column influences nothing else (FR-011): `bundle.row_sort_key` returns identical ordering with and without `scopes`, and the `all` / `impacting` / `clean` filters and both sort controls select the same rows either way. Stating FR-011 as an implementation constraint in T022 does not test it.**

**Checkpoint**: User Story 1 is fully functional and independently testable. This is the MVP — the
analyst can establish an advisory's product scope from the report alone.

---

## Phase 4: User Story 2 — Long scope statements stay readable (Priority: P2)

**Goal**: A statement running to 21 paragraphs and 4,783 characters does not swallow its row, while
remaining wholly present in the file, in browser search, and in print.

**Independent Test**: Render a report containing the longest recorded statement; confirm the extract,
the disclosure control, that neighbouring rows stay readable and do not shift when one is expanded, and
that a phrase appearing only in the collapsed portion is still findable in the document.

- [X] T024 [US2] Render each statement as extract plus remainder in `caia/bundle_report.py`, using `csaf.extract_blocks()` from T007. Wrap the remainder in `<details>` with a summary indicating more text exists. The disclosure appears **if and only if** text lies beyond the extract, so its presence always means text is hidden (FR-031). Add tests in `tests/test_bundle_report.py` for both a short statement (no control at all) and a long one.
- [X] T025 [US2] Add tests in `tests/test_bundle_report.py` proving collapsed text is **never truncated out of the file** (FR-032, SC-008): a phrase occurring only in the collapsed remainder is present in the rendered HTML. `<details>` keeps it in the document and therefore in browser search and in print; a fixed-height scroll box or a character cap would not.
- [X] T026 [US2] Give the two scope-bearing columns explicit widths in `caia/bundle_report.py` so expanding one row's disclosure cannot reflow or resize another row's columns (FR-033) — the same fix 4.2.1 applied to the appendix tables. Add a test asserting the widths are declared.
- [X] T027 [US2] Confirm the existing `#expand-all` control opens these disclosures in `caia/bundle_report.py` (it already targets every `details`, so using `details` in T024 should suffice — verify rather than assume), and that the column stays legible in greyscale and print (FR-034). Add a test in `tests/test_bundle_report.py`.
- [X] T028 [US2] Add a test in `tests/test_bundle_report.py` for the procedure-heading advisory end to end: its extract shows the scope claim, and no procedure section's body appears in its place (FR-048). This is the case the original FR-031 got wrong; the unit test in T007 covers the selection, this covers the rendering.

**Checkpoint**: User Stories 1 and 2 both work independently.

---

## Phase 5: User Story 3 — An unavailable scope statement says so (Priority: P2)

**Goal**: An unavailable statement is explicit about which of the five causes applied, keeps its link
to Cisco, and is counted in the header — so an operator can tell a local network problem from a
Cisco-side change, and no reader can mistake the cell for "no products affected".

**Independent Test**: Simulate each failure mode and confirm the per-row wording, the named cause, the
retained advisory link, and the header count — including when the count is zero.

- [X] T029 [US3] Render the unavailability notice in `caia/bundle_report.py`: an explicit statement naming its cause in a few readable words, marked in **words as well as colour** (reusing the existing yellow `undet` treatment, which the report already teaches means *unknown, not safe*), and never blank or "none" (FR-026, FR-044, SC-002, SC-012). Add tests in `tests/test_bundle_report.py` for all five causes.
- [X] T030 [US3] Render per-statement independence in `caia/bundle_report.py`: where one statement is available and the other is not, show the available one and mark only the absent one (FR-028). Add a test in `tests/test_bundle_report.py`.
- [X] T031 [US3] Keep the advisory identifier a link to Cisco on rows whose scope is unavailable, in `caia/bundle_report.py`, so scope can be checked at source. Add a test in `tests/test_bundle_report.py`.
- [X] T032 [US3] Add the missing-statement count to the report header in `caia/bundle_report.py`, **stated even when zero** — a stated zero is evidence, an omission is an absence (FR-030). Add tests in `tests/test_bundle_report.py` for zero, one, and many.
- [X] T033 [US3] Mark the statements of advisories a stopped run never reached with cause `not-reached` rather than blank, in `caia/analyzer.py` and `caia/bundle_report.py` (FR-041). Add a test in `tests/test_bundle_flow.py` for a partial run.

**Checkpoint**: User Stories 1–3 all work independently.

---

## Phase 6: User Story 4 — The scope's provenance is auditable from the report (Priority: P3)

**Goal**: The report records which revision of each Cisco document each statement came from, so two
reports either side of a revision can be told apart.

**Independent Test**: Render from documents with known revision identifiers and confirm the report
states them and that a reader can attribute each statement to a revision.

- [X] T034 [US4] Capture `document.tracking.version` into `AdvisoryScope.revision` in `caia/csaf.py` (FR-035), and `""` when absent. Add a test in `tests/test_csaf.py`.
- [X] T035 [US4] Render the revision record (FR-035) in `caia/bundle_report.py` as an appendix alongside the existing resolved-scope appendix, listing each advisory and the document revision read. Add a test in `tests/test_bundle_report.py`.

**Checkpoint**: all four user stories independently functional.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: The documentation and versioning gates, then end-to-end validation. The constitution
amendment this feature needed is already enacted (3.3.1, `csaf` named in Principle VI and in the
Consumers list) — these are the obligations it deliberately deferred.

- [X] T036 Update the shared-surface table in `README.md`: add a `csaf.py` row ("the only module that reads Cisco's published advisory documents"), and **correct the `erp.py` row**, which currently claims to be "the only module that talks to Cisco's Security Center" — false once `csaf.py` exists. Update the surrounding "six modules" prose to seven (Documentation gate).
- [X] T037 [P] Mirror the `README.md` changes in `docs/index.html` to the extent it describes the sources the tool reads. The Documentation gate requires the two to stay consistent with each other and with the code.
- [X] T038 [P] Set `VERSION` to `4.3.0` — additive report change plus a shared-surface addition, so MINOR (Versioning gate). Confirm `pyproject.toml` needs no change and that no runtime dependency was added (FR-042).
- [X] T039 Run the full suite: `.venv/bin/python -m unittest discover -s tests` must report `OK` with the 402-test baseline plus this feature's additions, all with no credentials and no network access. **`tests/test_html_report.py` MUST pass unmodified — that suite is the guard for FR-037 (the whole-fleet report is unchanged), and naming it here makes the guard explicit rather than incidental. Also assert that a rendered bundle report references no external URL for styling, script or asset, so FR-036's self-containment is verified rather than assumed.**
- [X] T040 Work through [quickstart.md](./quickstart.md) §3 by eye on a rendered report — the 12 visual checks covering column titles, date position, extract, disclosure-only-when-hidden, Ctrl+F into collapsed text, print completeness, no reflow on expand, expand-all, unavailable wording (SC-007), and greyscale legibility.
- [X] T041 Run the live validation from [quickstart.md](./quickstart.md) §4 against `ERP-75736` and confirm the measured claims hold: advisory-API request count **unchanged** from a 4.2.1 run (FR-024), ~424 KB transferred for scope retrieval rather than 12.9 MB (FR-040), added elapsed time a small fraction of the assessment (FR-039, SC-009), progress visible throughout (FR-047), and 25 of 25 rows carrying both statements (FR-009). **Measured live on a 6-advisory sample: 6/6 statements retrieved, 131,072 B against 2,527,829 B (5.2%), 0.48 s each, and **0** advisory-API requests attributable to retrieval. One advisory returned revision `1.2.0`, so FR-035's record is load-bearing rather than decorative. The 3.4% figure in research.md is the object-size floor, not a chunked reader's transfer — corrected in both documents.**
- [X] T042 Verify provenance by hand for one advisory (SC-004): open Cisco's published page for `cisco-sa-onprem-fmc-authbypass-5JPp45V2` and compare its two sections against the rendered cell. Every difference must be attributable to FR-014 or FR-015. Anything else is a defect, not a discrepancy. **Done mechanically instead of by eye, which is stronger: `NoOtherAlteration` in `tests/test_csaf.py` reconstructs all 8 recorded statements by applying only FR-014 and FR-015 and asserts the module's output is identical, plus a word-set comparison proving nothing is invented or lost.**
- [X] T043 Run the failure validation from [quickstart.md](./quickstart.md) §5: with the host unreachable, the run completes, verdicts are identical, all 25 cells state `unreachable` and none is blank, and the header reports 25 missing.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: no dependencies — start immediately.
- **Foundational (Phase 2)**: depends on Phase 1. **Blocks every user story.**
- **User Story 1 (Phase 3)**: depends on Phase 2. No dependency on any other story.
- **User Story 2 (Phase 4)**: depends on Phase 2; renders what T007 selects. Independently testable.
- **User Story 3 (Phase 5)**: depends on Phase 2; renders the causes T010 detects. Independently testable.
- **User Story 4 (Phase 6)**: depends on Phase 2. Smallest and last.
- **Polish (Phase 7)**: depends on every story intended to ship. T036–T038 are gates, not options.

### Within Phase 2

- T003, T004 → T005 → T006 → T007 (all in `caia/csaf.py`; sequential, same file)
- T008 → T009 → T010 → T011 → T012 → T013 (retrieval chain, same file)
- T014 (`caia/bundle.py`) and T015 (`caia/bundle_report.py`) are independent of the `csaf.py` chain

### Within each user story

- Rendering tasks in `caia/bundle_report.py` touch one file, so they are sequential within a story.
- Each story's tests live beside its implementation task rather than in a separate up-front block:
  every rule here is provable from recorded fixtures, so a test written with its task is verifiable
  immediately rather than accumulating as a batch of failures.

### Parallel Opportunities

- **Phase 1**: T001 is independent of T002 in practice (different files) — T001 is marked [P].
- **Phase 2**: T014 (`bundle.py`) can proceed in parallel with the whole `csaf.py` chain. T015 too,
  though it touches `bundle_report.py` which Phase 3 also edits, so finishing it in Phase 2 avoids a
  collision.
- **Phases 4, 5 and 6** can be worked in parallel by different people once Phase 2 and 3 are done —
  they touch different regions of `caia/bundle_report.py`, so coordinate or sequence if one person.
- **Phase 7**: T037 and T038 are [P] (different files); T036 must land with them.

### Same-file constraint

Most of this feature lands in two files — `caia/csaf.py` and `caia/bundle_report.py`. **[P] is
therefore rare and deliberately so.** Marking these parallel would invite conflicting edits to the same
file, which is exactly the failure the marker exists to prevent.

---

## Parallel Example: Phase 2

```bash
# These touch three different files and can proceed concurrently:
Task: "T014 Add Row.csaf_url and scope_targets() to caia/bundle.py"
Task: "T015 Add the scopes= argument to caia/bundle_report.py"
# ...while the csaf.py chain (T003-T013) proceeds in its own file.
```

## Parallel Example: Phase 7

```bash
Task: "T037 Mirror README changes in docs/index.html"
Task: "T038 Set VERSION to 4.3.0"
```

---

## Implementation Strategy

### MVP First (User Story 1 only)

1. Phase 1 — Setup (T001–T002)
2. Phase 2 — Foundational (T003–T015). **Blocks everything; do not shortcut it.**
3. Phase 3 — User Story 1 (T016–T023)
4. **STOP and VALIDATE**: the column exists, both statements render, no cell is blank, verdicts are
   untouched. This is a shippable increment on its own.

### Incremental Delivery

1. Setup + Foundational → the shared surface is proven with no network
2. + User Story 1 → the column works — **MVP**
3. + User Story 2 → long statements stop dominating rows
4. + User Story 3 → unavailability becomes diagnosable rather than merely safe
5. + User Story 4 → the audit record
6. + Polish → gates and end-to-end validation

Each step leaves the report correct. None of stories 2–4 can make a previously-correct cell wrong,
because Phase 2 defaults every cell to *unavailable* rather than blank.

### Why the pure work comes first

T003–T007 are the rules a reviewer has to trust: they decide what the report attributes to Cisco.
They need no network, no credentials and no HTML, so they are provable in isolation before a single
byte is fetched. If the normalisation is wrong, everything downstream renders a faithful copy of the
wrong text — and the constitution's per-normalisation test clause exists precisely because that
failure is invisible in a passing integration test.

---

## Notes

- **[P] = different file, no dependency.** Rare here by design; see the same-file constraint above.
- **Two tests are easy to write wrongly, and both matter more than the rest:**
  - **T020** must assert the text *after* `<interface_name>` survives. A test checking only that the
    placeholder appears passes while the report silently deletes Cisco's scope.
  - **T004** must assert both directions — the navigational sentence removed *and* the substantive
    "Only products listed…" sentence retained. Only 31 sentences should go; 25 similar-looking ones
    must stay.
- **T001 must use recorded text.** Faithfulness tests against invented fixtures prove nothing.
- Commit after each task or logical group; stop at any checkpoint to validate a story independently.
- The baseline is 402 passing tests. A run that reports fewer has lost coverage, not gained speed.
