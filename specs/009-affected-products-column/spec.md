# Feature Specification: Affected Products Column in the Bundle-Scoped Report

**Feature Branch**: `009-affected-products-column`

**Created**: 2026-07-28

**Status**: Draft

**Input**: BRD-006 (`brds/006-affected-products-column.md`). In the bundle-scoped report, move each advisory's publication date out of its own column and into the Advisory column as a smaller labelled element beside the CVSS score; retitle the freed column **Affected Products** and fill it with Cisco's own published `Vulnerable Products` and `Products Confirmed Not Vulnerable` statements for that advisory, retrieved from the per-advisory machine-readable advisory document that Cisco's advisory API links to; retitle the third column **Your impacted devices** so it cannot be confused with the second. Render Cisco's text faithfully — only enumerated, individually tested normalisations — collapse long statements without hiding them from search or print, and state unavailability explicitly so a blank cell can never read as "no products affected". Verdicts, counts and the whole-fleet report are unchanged.

**Prerequisite met**: the constitution was amended to **3.3.0** on this branch — a new *Advisory scope statements* bullet admits the per-advisory advisory document for these two values only, `sec.cloudapps.cisco.com` is admitted for it under the existing unauthenticated / no-inventory-data bound, and *Scope selectors* is deliberately not relaxed.

## Clarifications

### Session 2026-07-28

- Q: When a scope-statement retrieval fails, should it be retried? → A: Retry once, transport failures only — timeouts and connection/TLS/proxy errors get one retry after a short delay; an empty body, unreadable content, or an identity mismatch is deterministic and is not retried.
- Q: When a scope statement is unavailable, how much should the report tell the reader? → A: A short reason per row, drawn from a fixed set of causes, so a local network problem is distinguishable from a Cisco-side change.
- Q: How should requests to Cisco's Security Center be paced during scope retrieval? → A: Sequentially, with a small fixed courtesy delay between requests — no published quota is relied on, and no burst is emitted against an endpoint whose allowance is unknown.
- Q: Should the run report progress while retrieving scope statements? → A: Yes, through the same caller-supplied progress mechanism the assessment already uses, so retrieval itself still prints nothing and stays headless.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Read Cisco's product scope in the advisory row (Priority: P1)

A security analyst reviewing a bundle report sees, for each advisory, what Cisco says the advisory applies to and which Cisco products Cisco has explicitly confirmed are *not* vulnerable — beside this tool's finding about their own fleet. The publication date moves into the Advisory column as a small labelled element next to the CVSS score, freeing its column for that scope text. The analyst no longer opens Cisco's website once per advisory to establish scope, and the archived report carries the scope the decision was made on.

**Why this priority**: This is the feature. Everything else refines how it behaves under stress. Shipping only this delivers the whole value — the analyst stops leaving the report to answer "does this even apply to us?" — and the report becomes self-contained evidence of scope rather than a finding whose basis lived in a browser tab.

**Independent Test**: Render a bundle report from recorded advisory documents and confirm each row shows both Cisco statements under their own headings, the relocated date in the Advisory column, the two retitled column headers, and no separate publication-date column. Fully testable with no credentials and no network access.

**Acceptance Scenarios**:

1. **Given** any advisory row, **When** the analyst reads the Advisory column, **Then** it shows the advisory's publication date as a smaller labelled element beside the CVSS score, and the table has no separate publication-date column.
2. **Given** the report's table headers, **When** the analyst reads them, **Then** the second column is titled `Affected Products` and the third is titled `Your impacted devices`.
3. **Given** any advisory row, **When** the analyst reads the Affected Products cell, **Then** it shows Cisco's `Vulnerable Products` statement under a visible heading, followed by Cisco's `Products Confirmed Not Vulnerable` statement under its own visible heading.
4. **Given** the advisory `cisco-sa-onprem-fmc-authbypass-5JPp45V2`, **When** the analyst reads its Affected Products cell, **Then** the rendered text is exactly: heading `Vulnerable Products`, then `This vulnerability affects Cisco Secure FMC Software, regardless of device configuration.`; heading `Products Confirmed Not Vulnerable`, then `Only products listed in the Vulnerable Products section of this advisory are known to be affected by this vulnerability.`, then `Cisco has confirmed that this vulnerability does not affect the following Cisco products:`, then `Cloud-Delivered FMC (cdFMC)`, `Secure Firewall Adaptive Security Appliance (ASA) Software`, `Secure Firewall Threat Defense (FTD) Software` and `Security Cloud Control (SCC), formerly Defense Orchestrator`, each on its own line.
5. **Given** an advisory in the bundle that impacts no inventory device, **When** the analyst reads its row, **Then** its Affected Products cell is populated exactly as a row with impact is.
6. **Given** an advisory whose statement contains sub-headings, per-product conditions and one-item-per-line product lists, **When** the analyst reads the cell, **Then** paragraph breaks are preserved, sub-headings are visually distinguishable from body text, and no list is run together into a paragraph.
7. **Given** a statement containing the characters `<`, `>` or `&` — CLI placeholders such as `<interface_name>` and interface paths such as `Devices > VPN > Remote Access` — **When** the report is opened in a browser, **Then** those characters are visible exactly as Cisco published them and no surrounding text has disappeared.
8. **Given** any advisory row, **When** the analyst reads the Affected Products cell, **Then** it is never silently blank: it either shows both statements or explicitly states that a statement was unavailable.
9. **Given** a run in which some or all scope retrievals fail, **When** the run completes, **Then** the report is still written and every device verdict, reason and count is identical to a run in which retrieval succeeded.
10. **Given** any run, **When** the requests it makes are inspected, **Then** no scope retrieval carried the API credentials, and none carried any inventory-derived value beyond the advisory identifier.
11. **Given** any run, **When** it completes, **Then** no retrieved advisory document was written to disk and no temporary folder was created for one.
12. **Given** a whole-fleet run with no bundle supplied, **When** the report is produced, **Then** it is unchanged by this feature.

---

### User Story 2 - Long scope statements stay readable (Priority: P2)

An analyst works down 25 rows. Most scope statements are short; several run to 21 paragraphs and nearly 5,000 characters with sub-headings, configuration checks and CLI output. Each cell shows enough to judge scope at a glance — every sub-heading with its opening paragraph, or the opening paragraph where there are no sub-headings — with a control revealing the rest. The full text is always physically in the file, so search, print and PDF export contain all of it.

**Why this priority**: Without it, one advisory's cell makes its row tall enough to push its neighbours off screen, and the practical result is that readers stop using the column. It refines User Story 1 rather than replacing it, so it can ship second — but the report is unpleasant to use until it does.

**Independent Test**: Render a report containing the longest known statement and confirm the visible extract, the disclosure control, that neighbouring rows remain readable and do not shift when one is expanded, and that a phrase appearing only in the collapsed portion is still present in the document.

**Acceptance Scenarios**:

1. **Given** a statement long enough to be collapsed, **When** the analyst reads the cell, **Then** the visible portion shows the statement's leading scope claim in full, followed by the title of every sub-heading it contains, and a control indicating that more text exists.
1b. **Given** a statement short enough to sit in a cell — including every `Products Confirmed Not Vulnerable` statement in the reference bundle — **When** the analyst reads it, **Then** it is shown in full with no disclosure control, so the products Cisco rules out are never hidden behind a click.
1a. **Given** a statement whose sub-headings name diagnostic procedures rather than products — and whose scope claim therefore sits above the first sub-heading — **When** the analyst reads the extract, **Then** the scope claim is visible and no procedure section's text is shown in its place.
2. **Given** the advisory with the longest scope statement in the bundle, **When** the report is scrolled, **Then** its row does not prevent neighbouring rows from being read.
3. **Given** a collapsed statement, **When** the analyst searches the report for a phrase that appears only in its collapsed portion, **Then** the phrase is found in the document.
4. **Given** a collapsed statement, **When** the report is printed or exported to PDF, **Then** no part of Cisco's text is absent from the output.
5. **Given** a collapsed statement, **When** the analyst expands it, **Then** no other row's columns change width or position.
6. **Given** the report's existing expand-all control, **When** it is used, **Then** these statements open along with the report's other disclosures.
7. **Given** the report rendered in greyscale or printed, **When** the analyst reads the column, **Then** every distinction it makes is legible without colour.

---

### User Story 3 - An unavailable scope statement says so (Priority: P2)

Cisco's document for one advisory cannot be retrieved, comes back empty, cannot be read, or turns out to describe a different advisory. That row states plainly that the scope statement was unavailable, keeps its link to Cisco so the analyst can check at source, and the report header reports how many advisories are affected — so a reader sees the gap without auditing every row.

**Why this priority**: This is the safety property, and it is the same class of error as an undetermined device reading as unaffected. User Story 1 already forbids a silently blank cell; this story is the full treatment — the wording, the retained link, and the aggregate count — which is what makes the gap visible to a manager reading the report weeks later.

**Independent Test**: Simulate each failure mode — unreachable, empty body, unreadable content, identity mismatch — and confirm the per-row wording, the retained advisory link, the header count, and that the run completes with unchanged verdicts.

**Acceptance Scenarios**:

1. **Given** an advisory whose scope statements cannot be retrieved, **When** the analyst reads its row, **Then** the cell states that Cisco's product-scope statement was unavailable, names which of the five causes applied in a few readable words, and says nothing a reader could take to mean that no products are affected.
2. **Given** the same row, **When** the analyst reads it, **Then** the advisory identifier is still a link to Cisco's published advisory so the scope can be checked at source.
3. **Given** one or more advisories missing their scope statements, **When** the analyst reads the report header, **Then** it states how many.
4. **Given** every advisory's scope statement retrieved successfully, **When** the analyst reads the report header, **Then** it states that count as zero rather than omitting it.
5. **Given** a retrieved document that identifies a different advisory than the row it was fetched for, **When** the run processes it, **Then** it is rejected and the row is treated as unavailable rather than showing another advisory's scope.
6. **Given** a retrieval that returns a success status with a zero-length body, **When** the run processes it, **Then** it is treated as unavailable rather than as a statement with no content.
7. **Given** every scope retrieval fails, **When** the run completes, **Then** the report is written with all fleet findings intact and the failure is reported, rather than rendering as a table of empty cells.
8. **Given** a retrieval that fails with a transport error and would succeed on a second attempt, **When** the run retries it once, **Then** the statement is shown normally and the row is not marked unavailable.
9. **Given** a retrieval that returns an empty body, unreadable content, or a document identifying a different advisory, **When** the run processes it, **Then** it is not retried, and the statement is marked unavailable after a single attempt.

---

### User Story 4 - The scope's provenance is auditable from the report (Priority: P3)

A reviewer, months later, needs to establish where the scope text came from and which version of the advisory it reflects. The report records enough about each retrieved document to identify the revision read, so two reports that disagree can be told apart, and so the claim "this is Cisco's own text" is checkable rather than asserted.

**Why this priority**: The integrity invariants themselves are enforced in User Story 1; what this adds is the written record. Valuable for audit and for reconciling reports across a Cisco revision, but the feature is correct and usable without it.

**Independent Test**: Render a report from documents with known revision identifiers and confirm the report states them, and that a reader can tell which revision each statement came from.

**Acceptance Scenarios**:

1. **Given** a rendered report, **When** the reviewer reads it, **Then** it records, for each advisory whose scope was retrieved, enough to identify the revision of the document that was read.
2. **Given** two reports produced either side of a Cisco revision to the same advisory, **When** the reviewer compares them, **Then** the recorded revision distinguishes which is which.
3. **Given** a rendered statement, **When** the reviewer compares it word for word against Cisco's published statement, **Then** every difference is attributable to a normalisation enumerated in this specification.

---

### Edge Cases

- **A statement that normalisation would empty.** If removing navigational sentences and link markup would leave a statement Cisco published as non-empty with nothing in it, the original text is shown instead — never an empty cell and never an unavailable one.
- **A statement Cisco published as genuinely empty.** Treated as unavailable, not as "no products affected".
- **A document that is retrievable but not readable** — truncated, malformed, or not the expected structure. Treated as unavailable; never partially rendered.
- **A document missing one of the two statements but carrying the other.** The present statement is shown; only the absent one is marked unavailable.
- **An advisory whose document is very large.** Each attempt is time-bounded; exceeding the bound counts as a transport failure, so it is retried once and then left unavailable, and it does not delay the rest of the run.
- **A transport failure that recurs on the retry.** The statement is marked unavailable with the unreachable cause after two attempts; no third attempt is made and the run continues.
- **A bundle in which every advisory impacts nothing.** Every row still carries scope statements — a zero-impact bundle is the case where Cisco's scope is most decision-relevant.
- **A run that stops early.** Every answer already obtained is kept, the report says it was partial, and advisories not reached have their statements marked unavailable rather than blank.
- **An advisory whose publication date Cisco does not state.** The Advisory column shows the date as absent, exactly as the current report does, rather than inventing one.
- **A statement containing text that resembles markup.** Rendered as visible text; it cannot alter the report's structure, styling, or behaviour, and cannot execute.
- **Cisco changes the document structure so the statements stop appearing.** Every row reports unavailable and the header count reflects it, so the change surfaces as a visible gap rather than silence.

## Requirements *(mandatory)*

### Functional Requirements

*Identifiers are grouped thematically, not positionally. FR-043–FR-048 were added by clarification and planning and sit in the thematic group they belong to, so document order runs …FR-038, FR-047, FR-039… — search by identifier rather than scanning to the end.*

**Publication date relocation**

- **FR-001**: The bundle-scoped report MUST show each advisory's publication date inside the Advisory column, as a smaller labelled element positioned beside the CVSS score.
- **FR-002**: The report MUST NOT retain a separate publication-date column; the width it held is reassigned to the Affected Products column.
- **FR-003**: The relocated date MUST remain the value Cisco published. Where it is presented more compactly than Cisco's raw value, the full value MUST remain available within the report, and no part of it may be misstated.
- **FR-004**: An advisory for which Cisco states no publication date MUST render as having none, matching the current report's treatment, never as an inferred date.

**Column identity**

- **FR-005**: The second column MUST be titled `Affected Products`.
- **FR-006**: The third column MUST be titled `Your impacted devices`, so that Cisco's product scope and the reader's own fleet cannot be confused.
- **FR-007**: The Affected Products column MUST NOT be presented as this tool's assessment of the reader's fleet. The report MUST state, in the report itself, that the column's content is Cisco's own published statement about the advisory rather than a finding about the reader's inventory — so its provenance needs no external documentation to establish.

**Content of the column**

- **FR-008**: Each advisory row MUST show Cisco's `Vulnerable Products` statement and Cisco's `Products Confirmed Not Vulnerable` statement for that advisory, each under its own visible heading, `Vulnerable Products` first.
- **FR-009**: Both statements MUST be shown for every advisory in the bundle, including advisories that impact no inventory device.
- **FR-010**: The column MUST NOT show any other statement from Cisco's document — not the summary, details, workarounds, fixed-software list, vulnerability policy, exploitation notice, source, or legal disclaimer.
- **FR-011**: The content of this column MUST NOT influence any verdict, device count, row population, covered-family derivation, row ordering, filter, or sort. It is context for a reader, never an input to a determination.

**Faithful rendering**

- **FR-012**: The statements MUST be rendered in Cisco's own words. The product MUST NOT summarise, paraphrase, translate, reorder, or generate any part of them.
- **FR-013**: Every alteration the product makes to Cisco's text MUST be one of the normalisations enumerated in FR-014 and FR-015. No other alteration is permitted. Each normalisation MUST have its own test, and a further test MUST assert that no other alteration occurs.
- **FR-014**: **Normalisation 1 — link markup.** Cisco's bracketed link targets, of the forms `["#fs"]` and `["https://…"]`, MUST be removed, retaining the surrounding link text.
- **FR-015**: **Normalisation 2 — navigational sentences.** A sentence whose entire content directs the reader to another section of the same advisory — for example `For information about which Cisco software releases are vulnerable, see the Fixed Software section of this advisory.` — MUST be removed, because that section is not present in the report. A sentence that names another section while making a substantive claim MUST be retained, notably `Only products listed in the Vulnerable Products section of this advisory are known to be affected by this vulnerability.`
- **FR-016**: Normalisation MUST NOT be able to empty a statement Cisco published as non-empty. Where it would, the original text MUST be shown instead.
- **FR-017**: The rendering MUST preserve the structure Cisco encodes in the text: paragraph breaks, sub-headings, and lists written one item per line. Sub-headings MUST remain visually distinguishable from body text, and a list MUST NOT be run together into a paragraph.
- **FR-018**: Retrieved content MUST be treated as untrusted text that cannot alter the report's structure, styling, or behaviour, and cannot become executable content. Characters a browser would otherwise interpret MUST render visibly, with no loss of surrounding text.

**Retrieval and source integrity**

- **FR-019**: Both statements MUST be obtained from Cisco's per-advisory published machine-readable advisory document, located by following the pointer Cisco's advisory API returns for that advisory. The product MUST NOT construct that location from a pattern of its own.
- **FR-020**: The product MUST verify that the retrieved document identifies the advisory it was fetched for before using any part of it, and MUST treat a mismatch as unavailable.
- **FR-021**: No value from the retrieved document other than the two statements and the identity and revision fields FR-020 and FR-035 require may be used — not a title, severity, score, CVE identifier, publication date, fixing release, affected platform, or product tree. Every such fact MUST continue to come from the advisory API.
- **FR-022**: Retrieval MUST be unauthenticated: it MUST NOT carry the API credentials.
- **FR-023**: Retrieval MUST carry no inventory-derived data whatsoever — not a device name, and not the family, platform or release triple the advisory API is permitted. The only value sent is the advisory identifier.
- **FR-024**: Retrieval MUST NOT consume the Cisco advisory API's request quota, and MUST NOT change the number of advisory-API requests a bundle review makes.
- **FR-046**: Retrievals MUST be issued sequentially, separated by a fixed courtesy delay of **at least 150 ms and no more than 250 ms**, and MUST NOT be issued as a concurrent burst. Cisco publishes no request allowance for this host, so the product MUST NOT rely on one. The upper bound is set by FR-039: at 25 advisories, a 250 ms delay costs ~6 s of pacing on top of ~9 s of requests, or ~21% of a 72 s assessment, while a 400 ms delay would reach ~26% and breach the one-quarter budget.
- **FR-025**: The product MUST NOT write any retrieved document to disk, and MUST NOT create a temporary folder for one.
- **FR-043**: A retrieval that fails at the transport level — timeout, connection, TLS, or proxy error — MUST be retried exactly once after a delay of at least the FR-046 courtesy interval. A retrieval that completes but yields an empty body, unreadable content, or a document failing FR-020 MUST NOT be retried, because each of those outcomes is deterministic and a second attempt would fail identically. Total attempts per advisory MUST therefore never exceed two.

**Unavailability**

- **FR-026**: A statement that cannot be retrieved, arrives empty, cannot be read, or fails FR-020 MUST render as explicitly unavailable. It MUST NOT render as blank, as "none", or in any form a reader could take to mean that Cisco affects no products.
- **FR-044**: An unavailable statement MUST name its cause in the row, in a few words, drawn from a fixed set covering: Cisco could not be reached; Cisco published no content for the statement; the document could not be read; the document identified a different advisory; the advisory was not reached before the run stopped. The cause MUST be stated in language a reader can act on, so that a local connectivity problem is distinguishable from a change on Cisco's side.
- **FR-045**: The set of causes in FR-044 MUST be closed: every unavailable statement MUST resolve to exactly one of them, and no cause may be reported that is not in the set.
- **FR-027**: Unavailability MUST be detected from the retrieved content, not from the transport status alone: a missing document is served as a success with a zero-length body, and the content type declares a generic download rather than structured data.
- **FR-028**: Where one statement is available and the other is not, the available one MUST be shown and only the absent one marked unavailable.
- **FR-029**: A retrieval failure MUST NOT fail the run, change any verdict, reduce any count, or prevent the report from being written. Every fleet finding MUST be identical to a run in which retrieval succeeded.
- **FR-030**: The report MUST state how many advisories are missing their scope statements, including when that number is zero.

**Layout and accessibility**

- **FR-031**: A statement whose rendered length does not exceed a **stated character threshold** MUST be shown in full, with no disclosure control. A longer statement MUST be rendered as a visible extract plus a control that reveals the remainder and indicates that more text exists. The extract MUST comprise (a) all text preceding the statement's first sub-heading — the scope claim itself, including any conditions listed with it — and (b) the title of every sub-heading, as an outline of the sections the statement contains. Where a long statement has no sub-heading, the extract is its opening paragraph. A statement wholly contained in its extract MUST NOT carry a disclosure control, so the presence of the control always means text is hidden. The threshold MUST be a stated number, not a judgement, and MUST be set so that no `Products Confirmed Not Vulnerable` statement in the reference bundle is collapsed — that statement opens with boilerplate in 25 of 25 advisories and the products Cisco rules out follow it, so collapsing it would show the least useful sentence and hide the list.
- **FR-048**: The extract MUST NOT omit the statement's leading scope claim, and MUST NOT present the content of one sub-heading as though it were the whole statement. Sub-headings are not reliably product names — across the reference bundle they name products in some advisories and diagnostic procedures in others — so the extract MUST NOT assume that a sub-heading's opening paragraph describes the advisory's scope.
- **FR-032**: No part of Cisco's text may be truncated out of the file. Collapsed text MUST remain present in the document, findable by the reader's search, and present when the report is printed or exported.
- **FR-033**: Expanding one row's statement MUST NOT reflow or resize any other row's columns.
- **FR-034**: The report's existing expand-all control MUST also open these statements, and the column MUST remain legible in greyscale and in print, with no meaning carried by colour alone.

**Auditability**

- **FR-035**: The report SHOULD record, for each advisory whose scope was retrieved, enough about the retrieved document to identify the revision that was read.

**Cross-cutting**

- **FR-036**: The report MUST remain a single self-contained file that renders with no network access, and MUST NOT overwrite an existing report.
- **FR-037**: The whole-fleet report MUST be unchanged by this feature.
- **FR-038**: Scope retrieval and normalisation MUST be usable without a terminal: they MUST NOT print, prompt, consult the current working folder, write a file, or exit the process.
- **FR-047**: A run MUST report progress while retrieving scope statements, so the retrieval phase is never a silent pause. It MUST do so by reporting to a progress mechanism the caller supplies — the same route the assessment already uses — so that retrieval itself still satisfies FR-038 and a caller with no terminal can ignore it.
- **FR-039**: Each retrieval attempt MUST be time-bounded, and an attempt that exceeds its bound MUST be treated as a transport failure (see FR-043). Because FR-043 caps attempts at two, the worst-case time any single advisory can consume MUST be bounded and knowable. Across a bundle in which retrievals succeed without retry, the added retrieval SHOULD increase a run's total elapsed time by no more than one quarter; a run degraded enough to retry repeatedly MAY exceed that, and MUST still complete and write its report.
- **FR-040**: The product SHOULD NOT transfer an entire advisory document where the two statements can be obtained from its opening portion. Measured reference: the portion carrying them is the first 13–24 KB of documents that run up to 1.8 MB.
- **FR-041**: A run that stops early MUST keep every answer already obtained, report that it was partial, and mark the statements of advisories it did not reach as unavailable rather than blank.
- **FR-042**: The capability MUST add no new runtime dependency, and MUST behave identically on macOS, Windows and Linux.

### Key Entities

- **Scope statement**: One of the two values shown in the Affected Products column for an advisory — Cisco's `Vulnerable Products` statement or its `Products Confirmed Not Vulnerable` statement. Carries its heading, its text as normalised for display, and its availability. Belongs to exactly one advisory. Never carries a verdict and never participates in a count.
- **Advisory scope document**: Cisco's per-advisory published machine-readable advisory document, as retrieved for one advisory. Contributes only the two scope statements, its own advisory identity for the FR-020 cross-check, and its revision identity for FR-035. Held in memory for the duration of a run and never persisted.
- **Normalisation**: One permitted, individually tested alteration to Cisco's text. Exactly two exist (FR-014, FR-015). The set is closed: anything not enumerated is a defect.
- **Unavailability**: The reason a scope statement could not be shown, drawn from a closed set of five causes — Cisco unreachable, no content published, document unreadable, document identified a different advisory, advisory not reached before the run stopped. Every unavailable statement resolves to exactly one. Rendered in the row as a short readable cause (FR-044), never as an absence and never as a blank.
- **Advisory row**: The existing per-advisory row of the bundle-scoped report. Gains the two scope statements and the relocated publication date; its population, its impacted / unaffected / undetermined groupings, its release rollup and its first-fix release are unchanged.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An analyst can establish an advisory's product scope and its explicitly not-vulnerable products from the report alone — zero visits to Cisco's website per advisory, down from one per advisory, or 25 per review of the reference bundle.
- **SC-002**: For every advisory in a bundle, each of the two statements is either shown or explicitly marked unavailable. No cell is silently blank, in any run.
- **SC-003**: For the worked example advisory, the rendered cell matches the expected text character for character.
- **SC-004**: Every difference between a rendered statement and Cisco's published statement is attributable to one of the two enumerated normalisations; a reviewer sampling advisories finds no unexplained alteration.
- **SC-005**: Every advisory whose statements contain `<`, `>` or `&` renders those characters visibly and loses no surrounding text.
- **SC-006**: Every device verdict, reason and count in a bundle report is identical to one produced before this feature — including when scope retrieval fails for some or all advisories.
- **SC-007**: A reader with no knowledge of the tool's internals can distinguish "the scope statement was unavailable" from "Cisco affects no products".
- **SC-008**: A phrase appearing only in a collapsed statement is findable by searching the report, and a printed report contains every statement in full.
- **SC-009**: A review of a 25-advisory bundle remains practical: the number of requests made to Cisco's advisory API is unchanged, and — where retrievals succeed without retry — the run's total elapsed time grows by no more than one quarter.
- **SC-012**: Every unavailable statement reports exactly one cause from the closed set, and an operator can tell from the report alone whether the cause was on their side of the network or Cisco's.
- **SC-010**: No scope retrieval carries a credential or any inventory-derived value beyond the advisory identifier, and no retrieved document reaches disk.
- **SC-011**: Every row's impacted, unaffected and undetermined counts continue to sum to its population, unchanged by the new column.

## Assumptions

Verified against live Cisco sources on 2026-07-28 across 29 advisories — the 25 of the reference bundle ERP-75736 plus 4 published between April 2024 and March 2026 from outside it. Recorded because the specification depends on them; the requirements above still handle the cases these observations do not guarantee.

- **Both statements exist for every advisory.** All 29 documents carry a `Vulnerable Products` and a `Products Confirmed Not Vulnerable` statement under exactly those titles. FR-026 still requires the absent case to be handled, because a universal observation is not a guarantee.
- **The document's location is published by the API.** Every advisory record the tool already retrieves carries a pointer to its machine-readable document, present in 100% of records checked. The pointer is therefore already in hand for every advisory that impacts something, and arrives with the individual advisory lookup the report already performs for every advisory that impacts nothing — so FR-019 costs no additional advisory-API request.
- **Retrieval does not touch the advisory-API quota.** The documents are served unauthenticated from Cisco's Security Center, not from the quota-limited advisory API.
- **The two normalisations reproduce the required output.** Applied to the worked example they reproduce the expected text exactly. Across the reference bundle they separate cleanly: 31 sentences are purely navigational and removed; 25 substantive sentences that merely name a section are retained. Applied to all 25 advisories no statement is emptied — which is why FR-016 is a guard rather than a routine path.
- **The short form is the minority.** A two-paragraph statement occurs in only 6 of 25 advisories; the rest run to between 3 and 21 paragraphs, the longest at 4,783 characters with sub-headings, per-product conditions, configuration procedures and CLI output. FR-031 is written for that case, not the worked example.
- **Structure is carried by whitespace, not markup.** Paragraphs are separated by blank lines, lists are one item per line, sub-headings are marked only by leading indentation (13 of 25), line endings are uniform and there are no tabs. Naive whitespace collapsing destroys all three, hence FR-017.
- **The text is not markup but is hostile to unescaped rendering.** No document contains real markup tags, but 7 of 25 contain raw `<`, `>` or `&` in CLI placeholders and interface paths. Rendered unescaped, a browser silently swallows the placeholder and the text after it, so FR-018 is a correctness requirement and not only a safety one.
- **A missing document is served as a success.** An unknown advisory identifier returns a success status with a zero-length body, and the content type declares a generic download rather than structured data — so neither signal detects absence, hence FR-027.
- **The documents are large and the useful part is small.** Per advisory they measure 20 KB to 1.8 MB, totalling 12.9 MB for the reference bundle, against 42 KB of text actually rendered. Cisco serves them uncompressed with no entity tag or cache directive, so neither compression nor conditional requests reduce this. The statements sit in the first 13–24 KB of every document examined, which is what makes FR-040 achievable rather than aspirational.
- **Retrieval is fast in absolute terms.** Individual retrievals completed in 0.24–0.79 seconds; all 25 in about 12 seconds sequentially, against an assessment of roughly 72 seconds for a 70-device inventory.
- **The report can carry the text comfortably.** 42 KB added against a current report measured at 795 KB; FR-036's self-containment is not at risk.
- **Documents are revised after publication**, each carrying its own revision identity — the basis for FR-035.

Defaults adopted where BRD-006 left a question open, so this specification does not have to ask:

- **The publication date keeps Cisco's value.** FR-003 permits a more compact presentation only while the full value remains available in the report, rather than trimming the time component outright.
- **External links inside the statements are not made clickable.** FR-014 removes the bracket markup and keeps the link text, so the reference survives as text. Emitting URLs that originate from a document rather than from the API is deliberately avoided.
- **The collapsed extract shows every sub-heading with its opening paragraph.** A first-paragraph-only extract would misrepresent the 13 of 25 advisories whose scope spans several products, by showing one product's condition as though it were the whole scope.
- **The count of advisories missing scope statements is stated even when zero** (FR-030), matching the existing report's treatment of a zero-impact advisory: a stated zero is evidence, an omission is an absence.
- **Cisco's `Details` statement is not shown**, though it is present in 8 of 25 advisories and often carries exploitability conditions. Out of scope for this feature.
- **No bundle-wide aggregate of not-vulnerable products is produced.** A union across a bundle risks reading as an all-clear for products the tool never assessed.

## Dependencies

- **Cisco's per-advisory published advisory document** — input; the sole source of the two statements. A new resource on a host already admitted for bundle resolution.
- **Cisco PSIRT openVuln advisory API** — input; supplies the pointer to that document and remains the sole source of every other advisory fact. Unchanged by this feature.
- **The existing bundle resolution, assessment and per-advisory row construction** — input; produce the rows this feature adds a column to. Reused, not modified.
- **The existing bundle-scoped report** — the surface being changed; its self-containment, escaping and never-overwrite guarantees carry over.
- **Constitution 3.3.0** — satisfied on this branch. The *Advisory scope statements* bullet is the permission this feature depends on; its faithful-rendering obligation is the source of FR-012 through FR-016, and the Tests gate's per-normalisation requirement is the source of FR-013.
- **`README.md` and `docs/index.html`** — outputs. Both describe the sources the tool reads, and `README.md` states that exactly one part of the tool contacts Cisco's Security Center — a description this feature makes inaccurate. Both must be corrected in the same pull request (Documentation gate). Should the change extend the set of components the constitution names as reusable without a terminal, that list must be extended in the same pull request.

## Out of Scope

- Changing any verdict, reason, count, row population, release rollup, or first-fix release.
- Parsing the new source to infer applicability, narrow a row's population, or derive an advisory's covered product families.
- The whole-fleet report, which has neither per-advisory rows nor a publication-date column.
- Cisco's other published statements: summary, details, workarounds, fixed software, vulnerability policy, exploitation notice, source, legal disclaimer.
- Per-CVE scope. Rows remain per advisory.
- Summarising, shortening, translating, or otherwise generating prose from Cisco's text.
- Interpreting Cisco's text as markup to be rendered.
- Caching scope statements between runs, or any offline or air-gapped snapshot.
- A new command, option, or mode. This changes what an existing report contains, not how a run is invoked.
- Writing retrieved advisory documents to disk, or creating a temporary folder for them.
