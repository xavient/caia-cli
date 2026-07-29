# Business Requirements Document (BRD): Affected Products in the Bundle Report — Show Cisco's Own Vulnerable / Not-Vulnerable Product Statements Beside Each Advisory

## Document Control

| Field             | Value                                                        |
| ----------------- | ------------------------------------------------------------ |
| BRD ID            | BRD-006                                                      |
| Title             | Affected Products column in the bundle-scoped report (publication date relocated; the freed column carries Cisco's own product-scope statements) |
| Author            | Ali Bahaloo / TELUS Digital                                  |
| Status            | Draft                                                        |
| Version           | 0.1.0                                                        |
| Created           | 2026-07-28                                                   |
| Last updated      | 2026-07-28                                                   |
| Related documents | Repo: https://github.com/xavient/caia-cli · BRD-005 (Bundle-Scoped Impact Reporting): `brds/005-erp-bundle-scoped-report.md` · BRD-004 (Decommission the FueliX AI Analyzer, which removed CSAF retrieval): `brds/004-decommission-fuelix-ai-analyzer.md` · Constitution 3.2.0: `.specify/memory/constitution.md` · Spec 008: `specs/008-erp-bundle-scoped-report/spec.md` · Bundle report contract: `specs/008-erp-bundle-scoped-report/contracts/bundle-report.md` · PSIRT access contract: `specs/006-api-inventory-check/contracts/psirt-access.md` · Spec 007 plan (recorded CSAF retrieval as removed): `specs/007-decommission-ai-analyzer/plan.md` · Reference bundle: https://sec.cloudapps.cisco.com/security/center/viewErp.x?alertId=ERP-75736 · Worked example: https://sec.cloudapps.cisco.com/security/center/content/CiscoSecurityAdvisory/cisco-sa-onprem-fmc-authbypass-5JPp45V2 |

## 1. Executive Summary

The bundle-scoped report answers *"which of our firewalls does this advisory hit?"* but never states **what Cisco says the advisory applies to in the first place**. An analyst reading a row showing five impacted FMCs cannot tell from the report whether the advisory covers FMC alone or also ASA and FTD, nor which Cisco products are explicitly confirmed *not* vulnerable — so the report's own scope has to be checked by opening Cisco's page in another tab, once per advisory, 25 times per bundle. This BRD relocates the `Published` date into the Advisory column as a small inline label and repurposes the freed column as **Affected Products**, carrying Cisco's own `Vulnerable Products` and `Products Confirmed Not Vulnerable` statements for that advisory. The result puts Cisco's stated scope directly beside this tool's fleet verdict, so a reader can see in one row both what Cisco claims and what it means for their inventory.

## 2. Business Context & Problem Statement

The bundle report delivered by BRD-005 is correct along the axis it chose, but its rows are missing the context that makes a verdict interpretable.

- **The report shows impact without stating scope.** A row reads *"5 devices · 2 affected releases (7.4.2.3, 7.4.2.4) · fixed in 7.4.6"*. It does not say that Cisco scoped this advisory to Secure FMC Software regardless of configuration, or that Cisco explicitly confirmed cdFMC, ASA, FTD and Security Cloud Control are unaffected. Both statements are published, both are decision-relevant, and neither is in the report.
- **The gap is filled by hand, per advisory.** To establish scope today an analyst opens the advisory page in a browser and reads two sections. For the reference bundle ERP-75736 that is 25 page loads per review cycle, and it is precisely the manual cross-referencing BRD-005 set out to eliminate. Worse, it happens *outside* the archived artifact: the report a manager reads six weeks later carries no record of the scope the analyst checked.
- **Scope is the most common source of a wrong conclusion.** Several advisories in the reference bundle are conditional — the vulnerability applies only when Snort 3 is enabled, only when an SSL or decryption policy is deployed, only when remote-access VPN is configured. Measured across the 25 advisories in ERP-75736, **13 carry multi-section product scopes** with per-product conditions and configuration checks. A reader who sees only "5 devices impacted" has no way to know a condition exists, and the natural failure is to patch on a schedule that was never necessary — or to dismiss a row that was.
- **The "confirmed not vulnerable" list is load-bearing in the opposite direction.** It is the one place Cisco positively rules products out, which is exactly the kind of positive confirmation Principle IV privileges. Its absence means the report can never help a reader who asks "what about the products the tool didn't assess?" — the question a zero-impact row invites.
- **A column is already being spent on something cheap.** `Published` occupies 12% of the table width and `white-space: nowrap`, to render one 19-character timestamp. It belongs beside the CVSS score in the Advisory column, where the reader is already looking at that advisory's identity; the width it holds is better spent on scope.

The cost of inaction is a report that is authoritative about impact and silent about applicability, while the applicability data sits in a machine-readable document Cisco's own API already links to from every advisory record the tool holds.

## 3. Business Objectives & Goals

- **G1** — Put Cisco's own statement of which products an advisory applies to, and which it does not, in the same row as this tool's fleet verdict.
- **G2** — Free the column the publication date currently occupies without losing the date, by moving it into the advisory's own identity block.
- **G3** — Keep every displayed fact traceable to a Cisco-published document, reached by following a pointer Cisco's API supplies rather than a URL the tool invents.
- **G4** — Render Cisco's text faithfully: no summarisation, no paraphrase, and no removal beyond a short, named, testable list of normalisations.
- **G5** — Make an advisory whose product-scope statements could not be retrieved say so, and never let that silence read as "no products affected".
- **G6** — Keep long scope statements from overwhelming the table, without ever hiding text from the file, from search, or from print.
- **G7** — Leave verdicts, counts, and the whole-fleet report untouched. This feature adds context to a row; it does not decide anything.
- **G8** — Hold the added retrieval within a cost and time budget that keeps a bundle review as practical as it is today.

## 4. Stakeholders & Users

| Stakeholder / user | Role in this product | What they need from it |
| ------------------ | -------------------- | ---------------------- |
| Security / network analyst | Primary user | To judge, from the row alone, whether an advisory's stated scope and conditions actually apply to their deployment — without opening Cisco's page |
| Firewall / patching engineer | Downstream actor | The conditions attached to a product's vulnerability, so a change window is justified by more than a release-number match |
| Team lead / security manager | Reviewer, reporting | An archived artifact that records Cisco's stated scope alongside the fleet finding, so a decision can be defended months later |
| Auditor / IT & security review | Reviewer | Confidence that the scope text is Cisco's own words from a Cisco-published document, that the tool did not paraphrase it, and that no inventory detail was sent to obtain it |
| Maintainers | Owners | One retrieval path for advisory facts, a named and tested normalisation rule, and a constitution that actually permits what the code does |

## 5. Scope

### 5.1 In Scope

- Relocating the advisory publication date from its own column into the Advisory column, as a smaller labelled element beside the CVSS score.
- Renaming the freed column to **Affected Products**.
- Renaming the third column so it cannot be confused with the second — it describes the reader's own fleet, not Cisco's product scope.
- Retrieving, per advisory in the bundle, Cisco's published `Vulnerable Products` and `Products Confirmed Not Vulnerable` statements.
- Rendering both statements in the Affected Products column, each under its own labelled heading, in Cisco's own words.
- A named, enumerated set of normalisations applied to that text — and nothing beyond them.
- Preserving the structure Cisco encodes in the text: paragraph breaks, sub-headings, and line-per-item lists.
- Showing an opening extract with the remainder behind a disclosure control, so long statements do not dominate the table while remaining wholly present in the file.
- Failure handling for a scope statement that cannot be retrieved, is empty, is unparseable, or belongs to a different advisory.
- The constitution amendment that admits the new source (see §10) — a prerequisite, not an optional follow-on.

### 5.2 Out of Scope

- **Changing any verdict, count, or reason.** Impacted / not impacted / undetermined, the per-row accounting invariant, the release rollup and the first-fix release are untouched. Nothing in the new column may influence any of them.
- **Using the new source to decide anything.** The product-scope text is context for a human reader. It MUST NOT be parsed to infer applicability, narrow a row's population, derive covered product families, or override the family derivation BRD-005 established.
- **The whole-fleet report.** It has no per-advisory rows and no publication-date column; it is unchanged by this feature.
- **The other statements in the same Cisco document.** `Summary`, `Details`, `Workarounds`, `Fixed Software`, `Vulnerability Policy`, `Exploitation and Public Announcements`, `Source` and `Legal Disclaimer` are all present and all out of scope. Only the two named statements are shown.
- **Per-CVE scope.** Rows remain per advisory; an advisory covering several CVEs shows the advisory's scope statements once.
- **Summarising, shortening, translating, or AI-processing Cisco's text.** The product decommissioned its AI analyzer in BRD-004 and this feature does not reintroduce any form of generated prose.
- **Rendering Cisco's HTML.** The statements are handled as text, never as markup to be interpreted.
- **Caching scope statements between runs.** Each run retrieves what it renders; no offline or air-gapped snapshot capability is added.
- **A new command, option, or mode.** This changes what an existing report contains, not how a run is invoked.
- **Reintroducing the retired practice of saving advisory documents to disk.** BRD-004 removed the download-and-retain behaviour and the options that governed it; nothing here brings back on-disk advisory files or a temporary working folder.

## 6. User Journeys *(feeds the spec's prioritized user stories)*

### Journey 1 — Judge an advisory's scope from the row (Priority: P1)

- **Actor:** Security / network analyst
- **Trigger:** A bundle report is open; a row shows impacted devices, or shows none.
- **Outcome / value:** Cisco's stated scope and its explicit not-vulnerable list, read in place, so the analyst can tell whether the finding applies to their deployment without leaving the report.
- **Flow:**
  1. The analyst reads an advisory row.
  2. The Advisory column shows severity, CVSS score, and the publication date as a small labelled element beside it, then the advisory identifier, title and CVEs.
  3. The **Affected Products** column shows Cisco's `Vulnerable Products` statement under a heading, then Cisco's `Products Confirmed Not Vulnerable` statement under its own heading.
  4. Where a statement is long, an opening extract is shown with a control to reveal the rest.
  5. The third column, unambiguously labelled as the reader's own fleet, shows the impacted devices and fixing releases exactly as it does today.
- **Acceptance:**
  - **Given** any advisory row, **When** the analyst reads the Advisory column, **Then** it shows the publication date Cisco published, labelled, beside the CVSS score — and no separate publication-date column exists.
  - **Given** any advisory row, **When** the analyst reads the Affected Products column, **Then** it contains Cisco's `Vulnerable Products` text and Cisco's `Products Confirmed Not Vulnerable` text, each under its own visible heading, in that order.
  - **Given** `cisco-sa-onprem-fmc-authbypass-5JPp45V2`, **When** the analyst reads its Affected Products cell, **Then** it reads exactly: `Vulnerable Products:` / `This vulnerability affects Cisco Secure FMC Software, regardless of device configuration.` / `Products Confirmed Not Vulnerable:` / `Only products listed in the Vulnerable Products section of this advisory are known to be affected by this vulnerability.` / `Cisco has confirmed that this vulnerability does not affect the following Cisco products:` / and the four named products, each on its own line.
  - **Given** an advisory whose scope statement contains sub-headings and per-product conditions, **When** the analyst expands it, **Then** the sub-headings are visually distinguishable from body text and the line-per-item lists are not run together into a paragraph.
  - **Given** the second and third columns side by side, **When** the analyst reads their headers, **Then** one is unmistakably Cisco's product scope and the other unmistakably the reader's own fleet.
  - **Given** an advisory that impacts no inventory device, **When** the analyst reads its row, **Then** its Affected Products cell is populated exactly as a row with impact is — a zero-impact row is not a reason to omit scope.

### Journey 2 — Keep the scope statement from swallowing the table (Priority: P2)

- **Actor:** Security / network analyst working through 25 rows
- **Trigger:** An advisory whose `Vulnerable Products` statement runs to 21 paragraphs and 4,783 characters.
- **Outcome / value:** A table that stays scannable row to row, with the full text one click away and always physically present in the file.
- **Flow:**
  1. The analyst scrolls the table; every row occupies a comparable height.
  2. A long statement shows its opening extract and a control stating that more text exists.
  3. The analyst expands the one row they care about; the rows above and below do not shift sideways.
  4. The report's existing expand-all control also opens these.
- **Acceptance:**
  - **Given** the advisory with the longest scope statement in the bundle, **When** the report is scrolled, **Then** its row does not prevent neighbouring rows from being read.
  - **Given** a collapsed statement, **When** the analyst searches the report for a phrase that appears only in its hidden portion, **Then** the phrase is found in the document.
  - **Given** a collapsed statement, **When** the report is printed or converted to PDF, **Then** no part of Cisco's text is absent from the output.
  - **Given** a collapsed statement, **When** the analyst expands it, **Then** no other row's columns change width or position.
  - **Given** the report's expand-all control, **When** it is used, **Then** these statements open with the rest.

### Journey 3 — An unavailable scope statement says so (Priority: P2)

- **Actor:** Security / network analyst, or a manager reading the archived report
- **Trigger:** Cisco's document for one advisory cannot be retrieved, comes back empty, or cannot be read.
- **Outcome / value:** A row that is explicit that the scope is unknown, so an empty cell is never mistaken for "Cisco says nothing is affected".
- **Flow:**
  1. The run cannot obtain one advisory's scope statements.
  2. The run continues; every other row is complete, and the fleet verdicts are unaffected.
  3. That row's Affected Products cell states that Cisco's product-scope statement could not be retrieved, and links to the advisory.
  4. The report states how many advisories were affected, so the reader can see the gap without auditing 25 rows.
- **Acceptance:**
  - **Given** an advisory whose scope statements cannot be retrieved, **When** the analyst reads its row, **Then** the cell says the statement was unavailable and does not imply that no products are affected.
  - **Given** the same row, **When** the analyst reads it, **Then** the advisory link is still present so the scope can be checked at source.
  - **Given** one or more such advisories, **When** the analyst reads the report header, **Then** it states how many advisories are missing their scope statement.
  - **Given** every scope retrieval fails, **When** the run completes, **Then** the report is still written with all fleet verdicts intact, and the failure is reported rather than rendered as 25 empty cells.
  - **Given** a retrieval failure, **When** the run completes, **Then** no device's verdict, reason, or count differs from a run in which retrieval succeeded.

### Journey 4 — The scope text is Cisco's, and provably so (Priority: P2)

- **Actor:** Auditor / IT & security reviewer
- **Trigger:** A review of what the report asserts and where each assertion came from.
- **Outcome / value:** Confidence that the scope text is a faithful rendering of a Cisco-published document, with every alteration named in advance.
- **Flow:**
  1. The reviewer compares a rendered cell against Cisco's published advisory.
  2. The text matches Cisco's, differing only by the normalisations the specification enumerates.
  3. The reviewer confirms the tool followed a Cisco-supplied pointer rather than a constructed URL, and that no inventory detail was sent to obtain it.
- **Acceptance:**
  - **Given** any rendered scope statement, **When** it is compared word for word with Cisco's published statement, **Then** every difference is attributable to a normalisation named in the specification.
  - **Given** a scope statement containing the characters `<`, `>` or `&` — measured in 7 of the 25 advisories in the reference bundle, in CLI placeholders such as `<interface_name>` and interface paths such as `Devices > VPN > Remote Access` — **When** the report is rendered in a browser, **Then** those characters are visible exactly as Cisco published them and none of the surrounding text has disappeared.
  - **Given** any scope statement, **When** the report is opened, **Then** nothing in Cisco's text has altered the report's structure, styling, or behaviour, and no content from it executes.
  - **Given** a retrieved document that identifies a different advisory than the row it was fetched for, **When** the run processes it, **Then** it is rejected and the row is treated as unavailable rather than showing another advisory's scope.
  - **Given** any scope retrieval, **When** the request is inspected, **Then** it carries no API credential and nothing derived from the inventory beyond the advisory identifier.

## 7. Business Requirements

| ID    | Requirement                          | Priority |
| ----- | ------------------------------------ | -------- |
| **Publication date relocation** | | |
| BR-01 | The report MUST show each advisory's publication date within the Advisory column, as a smaller labelled element positioned beside the CVSS score. | P1 |
| BR-02 | The report MUST NOT retain a separate publication-date column; the width it held is reassigned to the Affected Products column. | P1 |
| BR-03 | The relocated date MUST remain the value Cisco published. It MAY be presented more compactly than the raw value, provided no part of it is misstated and the reader is not led to believe a different instant. | P1 |
| **The Affected Products column** | | |
| BR-04 | The second column MUST be titled **Affected Products**. | P1 |
| BR-05 | The third column MUST be retitled so that it unambiguously describes the reader's own fleet and cannot be confused with BR-04's column. | P1 |
| BR-06 | Each advisory row MUST show Cisco's `Vulnerable Products` statement and Cisco's `Products Confirmed Not Vulnerable` statement for that advisory, each under its own visible heading, `Vulnerable Products` first. | P1 |
| BR-07 | Both statements MUST be shown for **every** advisory in the bundle, including advisories that impact no inventory device. | P1 |
| BR-08 | The column MUST NOT show any other statement from Cisco's document, and MUST NOT show the advisory summary, details, workarounds, fixed-software list, policy, or legal text. | P1 |
| BR-09 | The content of this column MUST NOT influence any verdict, count, population, covered-family derivation, row ordering, filter, or sort. It is context for a reader, never an input to a determination. | P1 |
| BR-10 | The column MUST NOT be presented as this tool's assessment of the reader's fleet. Its provenance — Cisco's own statement about the advisory — MUST be evident from the report without reference to external documentation. | P1 |
| **Faithful rendering** | | |
| BR-11 | The statements MUST be rendered in Cisco's own words. The product MUST NOT summarise, paraphrase, translate, reorder, or generate any part of them. | P1 |
| BR-12 | Every alteration the product makes to Cisco's text MUST be one of a short, enumerated, individually testable set of normalisations declared in the specification. No other alteration is permitted. | P1 |
| BR-13 | The normalisations MUST include removing the bracketed link targets Cisco embeds in the text (`["#fs"]`, `["https://…"]`) while retaining the surrounding link text — observed in all 25 advisories of the reference bundle. | P1 |
| BR-14 | The normalisations MUST include removing a sentence whose entire content is a direction to read another section of the same advisory (for example "For information about which Cisco software releases are vulnerable, see the Fixed Software section of this advisory."), because that section is not present in the report. A sentence that merely *names* another section while making a substantive claim MUST be retained — notably "Only products listed in the Vulnerable Products section of this advisory are known to be affected by this vulnerability." | P1 |
| BR-15 | The rendering MUST preserve the structure Cisco encodes in the text: paragraph breaks, sub-headings, and lists written one item per line. Sub-headings MUST remain visually distinguishable from body text, and a list MUST NOT be run together into a paragraph. | P1 |
| BR-16 | Applying the normalisations MUST NOT be able to empty a statement that Cisco published as non-empty. If it would, the original MUST be shown instead. | P2 |
| **Retrieval & source integrity** | | |
| BR-17 | The product MUST obtain both statements from the Cisco-published document for that advisory, located by following the pointer Cisco's advisory API supplies for it, and MUST NOT construct that location from a pattern of its own. | P1 |
| BR-18 | The product MUST verify that the retrieved document identifies the advisory it was fetched for, and MUST treat a mismatch as unavailable rather than render another advisory's scope. | P1 |
| BR-19 | Retrieval MUST be unauthenticated: it MUST NOT carry the API credentials. | P1 |
| BR-20 | Retrieval MUST carry no inventory-derived data whatsoever — not a device name, and not the family, platform or release triple the advisory API is permitted. The only value sent is the advisory identifier. | P1 |
| BR-21 | Retrieved content MUST be treated as untrusted text that cannot alter the report's structure, styling, or behaviour, and cannot become executable content. | P1 |
| BR-22 | The product MUST NOT write any retrieved document to disk, nor create a temporary folder for one. | P1 |
| BR-23 | The product SHOULD record, in the report, enough about each retrieved document for a reader to identify the revision it read, since Cisco revises advisories after publication. | P3 |
| **Failure handling** | | |
| BR-24 | A statement that cannot be retrieved, arrives empty, cannot be read, or fails BR-18 MUST render as explicitly unavailable. It MUST NOT render as blank, as "none", or in any form a reader could take to mean that Cisco affects no products. | P1 |
| BR-25 | The product MUST NOT rely on the transport status code alone to detect unavailability: a missing document is served as a success with a zero-length body, and the content type declares a download rather than structured data. Emptiness and unreadability MUST be detected from the content itself. | P1 |
| BR-26 | A retrieval failure MUST NOT fail the run, change any verdict, reduce any count, or prevent the report from being written. Every fleet finding MUST be identical to a run in which retrieval succeeded. | P1 |
| BR-27 | The report MUST state how many advisories are missing their scope statements, so a reader can see the gap without inspecting every row. | P2 |
| **Layout & accessibility** | | |
| BR-28 | Where a statement is long, the report MUST show an opening extract with a control revealing the remainder, and the control MUST make clear that more text exists. | P1 |
| BR-29 | No part of Cisco's text may be truncated out of the file. Collapsed text MUST remain present in the document, findable by the reader's search, and present when the report is printed or exported. | P1 |
| BR-30 | Expanding one row's statement MUST NOT reflow or resize any other row's columns. | P2 |
| BR-31 | The report's existing expand-all control MUST also open these statements, and the column MUST remain legible in greyscale and in print, with no meaning carried by colour alone. | P2 |
| **Cross-cutting** | | |
| BR-32 | The report MUST remain a single self-contained file that renders with no network access, and MUST NOT be overwritten. | P1 |
| BR-33 | The whole-fleet report MUST be unchanged by this feature. | P1 |
| BR-34 | Scope retrieval MUST be usable without a terminal: it MUST NOT print, prompt, consult the working folder, write a file, or exit the process. | P1 |
| BR-35 | Scope retrieval MUST be time-bounded per advisory and MUST NOT consume the Cisco advisory API's request quota. A bundle review MUST remain practical: the added retrieval SHOULD not materially lengthen a run relative to the assessment it accompanies. | P2 |
| BR-36 | The product SHOULD avoid transferring substantially more data than the statements require, given that the full documents measure 262 times the text actually rendered (§9). | P2 |
| BR-37 | A run that stops early MUST keep every answer already obtained and report that it was partial, matching today's behaviour. | P1 |

## 8. Success Metrics & Measurable Outcomes

- **SC-01** — An analyst can establish an advisory's product scope and its explicitly not-vulnerable products from the report alone, with zero visits to Cisco's website per advisory (from 25 per bundle review today).
- **SC-02** — For every advisory in a bundle, both statements are present or explicitly marked unavailable; no cell is silently blank.
- **SC-03** — For the worked example, the rendered cell matches the expected text character for character.
- **SC-04** — Every difference between a rendered statement and Cisco's published statement is attributable to an enumerated normalisation; a reviewer sampling advisories finds no unexplained alteration.
- **SC-05** — Advisories containing `<`, `>` or `&` render those characters visibly and lose no surrounding text — verified against the 7 of 25 in the reference bundle that contain them.
- **SC-06** — Every fleet verdict, reason, and count in a bundle report is identical to one produced before this feature, including when scope retrieval fails for some or all advisories.
- **SC-07** — Unavailability is distinguishable from "no products affected" by a reader with no knowledge of the tool's internals.
- **SC-08** — A reader can search the report for a phrase appearing only in a collapsed statement and find it, and a printed report contains every statement in full.
- **SC-09** — A 25-advisory bundle review remains practical: added wall-clock time stays a small fraction of the assessment it accompanies, and the Cisco advisory API request count is unchanged.
- **SC-10** — No scope retrieval carries a credential or any inventory-derived value beyond the advisory identifier, verifiable from the requests the run makes.

## 9. Assumptions

Each was verified against live Cisco sources on 2026-07-28, using the 25 advisories of ERP-75736 plus 4 advisories published between April 2024 and March 2026 from outside that bundle — 29 documents in total.

- **Both statements exist for every advisory.** All 29 documents carry a `Vulnerable Products` statement and a `Products Confirmed Not Vulnerable` statement, under exactly those titles. Seven further statements are also always present (`Summary`, `Workarounds`, `Fixed Software`, `Vulnerability Policy`, `Exploitation and Public Announcements`, `Source`, `Legal Disclaimer`) and one is intermittent (`Details`, in 8 of 25). This supports the originating request's assertion that the values can be safely assumed present — while BR-24 still requires the absent case to be handled, because a universal observation is not a guarantee.
- **The location is published by the API, not derived.** Every advisory record the tool already retrieves carries a pointer to its machine-readable document — present in 100% of records checked (6 of 6 from a device-scoped question, 28 of 28 from another, and 1 of 1 from a direct lookup), and always at a predictable address. Following the supplied pointer rather than constructing one is what makes BR-17 satisfiable at no additional API cost: **the pointer is already in hand for every advisory that impacts something, and arrives with the individual lookup the report already performs for every advisory that impacts nothing.**
- **Retrieval does not touch the API quota.** The documents are served from Cisco's Security Center, unauthenticated, not from the quota-limited advisory API. A bundle review's advisory-API request count is therefore unchanged, and the existing pacing is unaffected.
- **The originating request's expected output is reproducible by a two-rule normalisation.** Removing sentences whose whole content directs the reader to another section of the same advisory, then removing the bracketed link targets, reproduces the requested output for the worked example exactly. Across the reference bundle the two rules separate cleanly: 31 sentences are pure directions ("For information about which … see the Fixed Software section of this advisory.", 30 occurrences; "For more information, see the Fixed Software section of this advisory.", 1) and 25 are substantive statements that merely name a section ("Only products listed in the Vulnerable Products section …"). Applied to all 25 advisories, no statement is emptied.
- **The simple case is the minority.** The two-paragraph shape shown in the originating request occurs in only 6 of 25 advisories. The rest run to between 3 and 21 paragraphs; the longest `Vulnerable Products` statement is 4,783 characters and contains sub-headings, per-product conditions, product lists, configuration-check procedures and CLI output. Presentation must be designed for that case, not the worked example. This is the whole basis of BR-28 through BR-31.
- **Structure is carried by whitespace, not markup.** Paragraphs are separated by blank lines, lists are one item per line, and sub-headings are marked only by leading indentation (present in 13 of 25). Line endings are `\r\n` throughout, with no bare newlines and no tabs. Naive whitespace collapsing destroys all three, which is why BR-15 states them explicitly.
- **The text is not markup, but it is hostile to unescaped rendering.** No document contains real HTML tags, but 7 of 25 contain raw `<`, `>` or `&` — CLI placeholders (`<interface_name>`, `<IPv4_address>`) and interface paths (`Devices > VPN > Remote Access`, `Access Control > SSL`). Rendered unescaped, a browser silently swallows `<interface_name>` and everything up to the next `>`, so escaping is load-bearing for correctness here, not only for safety.
- **A missing document is a success, not an error.** An unknown advisory identifier returns a success status with a **zero-length body**, and the content type declares a generic download rather than structured data. Neither signal can be used to detect absence — hence BR-25. This mirrors the divergence already recorded for the advisory API, where the documented and live response shapes differ.
- **The documents are large and the useful part is small.** Per advisory they measure 20 KB to 1.8 MB; the 25 in the reference bundle total 12.9 MB. The text actually rendered totals 49 KB before normalisation and 42 KB after — **262 times less than what a full retrieval transfers.** Cisco serves them uncompressed, with no entity tag, modification date, or cache directive, so neither compression nor conditional requests reduce this. The statements do sit at the very start of each document: the section containing them occupies only the first 13–24 KB of every file examined, which is what makes BR-36 achievable rather than aspirational.
- **Retrieval is fast in absolute terms.** Individual retrievals completed in 0.24–0.79 seconds; all 25 completed in about 12 seconds sequentially with a courtesy delay. Against an assessment that takes roughly 72 seconds for a 70-device inventory, the added time is material but not disqualifying — and BR-36 would reduce it further.
- **The report can carry the text comfortably.** 42 KB of added text against a current whole-fleet report of 795 KB; self-containment (BR-32) is not at risk.
- **Documents are revised after publication.** Each carries its own revision identifier and status. Retrieving per run means a revision is picked up with no tool release, which is also why BR-23 asks for the revision to be recorded.

## 10. Constraints

- **Constitution 3.2.0, Networking — amendment required.** `sec.cloudapps.cisco.com` is admitted today only for "a published bundle page, read solely to resolve a bundle to its advisory identifiers and its own identity". Retrieving advisory documents from that host exceeds "solely", so the bullet MUST be amended before implementation. The amendment MUST preserve the stricter bound the host already carries: unauthenticated, and carrying no inventory-derived data at all (BR-19, BR-20).
- **Constitution 3.2.0, Source of truth — amendment required.** The bullet names only "Cisco's PSIRT openVuln advisory API" and ends "No scraped or cached-as-authoritative alternatives." The document this feature reads is neither scraped nor cached — it is a structured document Cisco publishes and Cisco's own API links to from every advisory record — but it is not named, and a governance document should not be satisfied on that technicality. It MUST be admitted explicitly, and the admission SHOULD be bounded to the fields actually displayed.
- **Constitution 3.2.0, Scope selectors — must not be weakened.** That bullet forbids a *bundle page* from supplying "any advisory fact … not a title, severity, score, CVE identifier, affected product, fixing release, or publication date of an advisory". This feature displays a form of affected-product information, so the amendment MUST make plain that the new permission attaches to Cisco's per-advisory published document reached via the API's own pointer, and does **not** relax what the bundle page may supply. Every fact BRD-005 sources from the API — title, severity, score, CVEs, publication date, fixing release — MUST continue to come from the API.
- **This partially reverses a decommission, and must be reviewed as such.** BRD-004 / spec 007 deliberately removed the retrieval of Cisco advisory documents, and spec 007's plan recorded "ERP pages and CSAF JSON are no longer fetched" as its evidence of compliance with the Source of truth constraint. Reintroducing that retrieval — for a different purpose, with no on-disk retention (BR-22) and no AI processing (BR-11) — is an explicit, reviewed reversal, not an oversight to be discovered later.
- **Constitution IV (Conservative & Traceable Analysis, non-negotiable).** The tool must not invent advisory facts. Rendering Cisco's text faithfully satisfies this; paraphrasing or summarising it would not. An unavailable statement must not read as an absence of affected products (BR-24), for the same reason an undetermined device must not read as unaffected.
- **Constitution V (Secrets Hygiene & Data Locality).** The existing bound is unchanged and must not widen. Retrieval sends an advisory identifier and nothing else.
- **Constitution VI (Headless Shared Surface).** Retrieval and normalisation determine what a report asserts about a Cisco advisory, so they belong on the shared surface and MUST be callable with no terminal (BR-34). If the surface gains a module or a public function, the README shared-surface table and `docs/index.html` MUST be updated in the same pull request, and the addition MUST drive the version bump. The README currently describes `erp.py` as "the only module that talks to Cisco's Security Center"; that sentence becomes inaccurate and must be corrected.
- **Constitution I (Standard-Library-First).** No new runtime dependency for retrieving, reading, or normalising the documents.
- **Constitution II / III.** Identical behaviour on macOS, Windows and Linux; no capability reachable only through an interactive prompt.
- **Report constraints carry over.** Single self-contained file, renders with no network access, never overwritten, all Cisco-supplied content treated as untrusted text.
- **Bandwidth is a real constraint, not a theoretical one.** 12.9 MB per bundle review over a corporate proxy is the naive cost of this feature (§9). Cisco offers neither compression nor conditional requests, so the only lever is transferring less.
- **Versioning.** An additive report change plus a shared-surface addition is a MINOR product bump: `4.2.1` → `4.3.0`. The constitution amendment is a MINOR bump of its own: `3.2.0` → `3.3.0`.

## 11. Dependencies

- **Cisco's per-advisory published document** (`sec.cloudapps.cisco.com`) — input; the sole source of the two statements. New resource on an already-admitted host; see §10.
- **Cisco PSIRT openVuln API** (`apix.cisco.com`, `id.cisco.com`) — input; supplies the pointer to that document and remains the sole source of every other advisory fact. Unchanged.
- **The existing bundle resolution and assessment** (BRD-005 / spec 008) — input; produces the rows this feature adds a column to. Reused, not modified.
- **The existing bundle report** — the surface being changed; its self-containment and escaping guarantees carry over.
- **The project constitution** — MUST be amended for the new source before implementation; that amendment gates this work.
- **README.md and docs/index.html** — outputs; must be updated in the same pull request if the shared surface changes (Documentation gate).

## 12. Risks & Mitigations

| Risk   | Impact | Likelihood | Mitigation |
| ------ | ------ | ---------- | ---------- |
| An unavailable statement renders as an empty cell and is read as "Cisco says nothing is affected" — the same class of error as an undetermined device reading as unaffected | H | M | BR-24 and BR-25: unavailability stated in words, detected from content rather than status code, and never rendered as blank or "none"; BR-27 surfaces the count in the header |
| A reader takes the Affected Products column as this tool's assessment of *their* fleet, and concludes they are covered — or exposed — on the strength of Cisco's generic scope | H | M | BR-05 retitles the adjacent column to name the reader's own fleet explicitly; BR-10 requires the column's provenance to be evident from the report itself |
| Unescaped `<interface_name>` or `Devices > VPN` silently deletes surrounding text in the browser, so the report quietly omits part of Cisco's scope statement | H | M | BR-21 plus SC-05, verified against the 7 of 25 advisories that contain these characters — a measured test case, not a generic escaping claim |
| Normalisation removes something substantive; a security advisory has been silently edited | H | M | BR-12 caps alterations to an enumerated, individually testable list; BR-14 draws the line at sentences that are *purely* navigational, validated to keep all 25 substantive "Only products listed…" sentences and drop all 31 pure directions; BR-16 forbids emptying a non-empty statement |
| A 4,783-character cell makes the table unusable, and a reader stops reading the column at all | M | H | BR-28 through BR-31: opening extract plus disclosure, no reflow, print- and search-complete, and the existing expand-all control |
| Collapsed text is treated as absent by a reader who prints the report or searches it | M | M | BR-29 and SC-08: collapsed, never truncated — the text stays in the file, in search, and in print |
| 12.9 MB per review stalls or fails behind a corporate proxy, or a slow retrieval delays a run that has already spent its budget | M | M | BR-35 time-bounds each retrieval and BR-26 makes a failure non-fatal; BR-36 targets transferring only the portion needed, which §9 measures at 13–24 KB per advisory |
| Cisco changes its document structure and the statements silently stop appearing | M | M | BR-24 makes absence explicit per row and BR-27 aggregates it into the header, so a structural change surfaces as a visible gap rather than 25 quietly empty cells |
| Whitespace-based structure is collapsed and a per-product condition list becomes an unreadable paragraph, causing a condition to be missed | M | M | BR-15 states paragraphs, sub-headings and one-item-per-line lists as explicit requirements, with Journey 1 acceptance covering them |
| A revised advisory changes its scope statement and two reports disagree with no way to tell which is current | L | M | BR-23 records the revision read; retrieval per run means the current revision is always the one shown |
| The new source is used, over time, to infer applicability — turning context into a second, divergent authority over verdicts | M | L | BR-09 forbids it as a requirement rather than a convention; §5.2 names it out of scope explicitly |
| The constitution amendment is treated as paperwork and the Scope selectors permission is widened in passing | M | L | §10 states which bullets change and which must not; the amendment must name the new source narrowly and leave the bundle-page prohibition intact |

## 13. Open Questions

- **Should the relocated publication date keep its time component?** Cisco publishes `2026-03-04T16:00:00`; as an inline label beside a CVSS score that is long, and every advisory in a bundle shares the same publication instant. Showing the date alone is more readable and loses information that is arguably not decision-relevant — but it is still trimming a Cisco-published value, which BR-03 permits only if nothing is misstated. Worth settling explicitly.
- **Should external links inside the statements become real links?** Sixteen bracketed targets across the reference bundle point at cisco.com and snort.org documentation. BR-13 strips the bracket markup and keeps the link text, so the reference survives but is not clickable. Rendering them as links would be more useful and is precedented (the advisory identifier is already a link), but it means emitting URLs that came from a document rather than from the API.
- **How much of a long statement should the opening extract show?** The first paragraph is the obvious candidate, but 13 of 25 advisories open with a sub-heading whose first paragraph is scoped to one product of several — so a first-paragraph extract can misrepresent a multi-product scope. Showing every sub-heading with its opening line may be the better default.
- **Should the header state the count of advisories missing scope statements even when it is zero?** BR-27 requires the count; stating it as zero is evidence rather than an absence, which is the pattern BRD-005 chose for zero-impact rows.
- **Should `Details` be shown when present?** It appears in 8 of 25 advisories and often carries the technical conditions under which the vulnerability is exploitable. Out of scope here, but it is the most likely next request from the same reader.
- **Is transferring only the needed portion of each document worth the complexity?** §9 shows the statements sit in the first 13–24 KB of files up to 1.8 MB, so the saving is roughly 98%. Whether that justifies a more careful retrieval than reading the whole document is a design judgement BR-36 states as a SHOULD rather than a MUST.
- **Should a bundle-wide view of the not-vulnerable products be offered?** Across a bundle, the union of products Cisco explicitly rules out is a useful answer to "what about everything we didn't assess?" — but it risks reading as an all-clear for products the tool never examined.

## 14. Glossary

| Term   | Definition   |
| ------ | ------------ |
| Advisory | A single Cisco Security Advisory, identified by a `cisco-sa-…` identifier, covering one or more CVEs. |
| Bundle / Event Response (ERP) page | Cisco's practice of publishing many Secure Firewall advisories together, announced on one page identified as `ERP-#####`. The unit of scope for the report this BRD changes. |
| Bundle-scoped report | The report layout introduced by BRD-005: one row per advisory in the bundle. The only report this feature changes. |
| Whole-fleet report | The report layout with one row per inventory device. Unchanged by this feature. |
| Vulnerable Products | Cisco's own published statement of which products an advisory applies to, and under what conditions. The first value the new column shows. |
| Products Confirmed Not Vulnerable | Cisco's own published statement of which products the advisory does *not* affect. The second value the new column shows, and one of the few places Cisco rules a product out positively. |
| Affected Products | The new column title. Cisco's stated product scope for the advisory — **not** a statement about the reader's inventory. |
| Scope statement | Either of the two values above, as rendered in the report. |
| Normalisation | One of the enumerated, individually testable alterations the product is permitted to make to Cisco's text (BR-12). Anything not enumerated is forbidden. |
| Navigational sentence | A sentence whose entire content directs the reader to another section of the same advisory. Removed by BR-14, because the section it points to is not in the report. |
| Unavailable | A scope statement that could not be retrieved, arrived empty, could not be read, or belonged to a different advisory. Stated in words, and never rendered as an absence of affected products (BR-24). |
| Impacted | Cisco positively listed the advisory as applying to a device's software release on its hardware platform. Unchanged by this feature. |
| Undetermined / Needs review | The tool could not conclusively assess a device. Never presented as unaffected. Unchanged by this feature. |
| Shared surface | The modules that produce a verdict or determine the scope one is produced for, which must remain callable without a terminal (Constitution VI). |
