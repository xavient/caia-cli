# Business Requirements Document (BRD): Bundle-Scoped Impact Reporting — Narrow the Assessment to a Cisco Event Response Bundle and Report per Advisory

## Document Control

| Field             | Value                                                        |
| ----------------- | ------------------------------------------------------------ |
| BRD ID            | BRD-005                                                      |
| Title             | Bundle-Scoped Impact Reporting (`caia` accepts a Cisco Event Response URL and reports per advisory) |
| Author            | Ali Bahaloo / TELUS Digital                                  |
| Status            | Draft                                                        |
| Version           | 0.1.0                                                        |
| Created           | 2026-07-28                                                   |
| Last updated      | 2026-07-28                                                   |
| Related documents | Repo: https://github.com/xavient/caia-cli · BRD-003 (Inventory-Driven Vulnerability Check via the Cisco PSIRT API): `brds/003-api-inventory-check.md` · BRD-004 (Decommission the FueliX AI Analyzer): `brds/004-decommission-fuelix-ai-analyzer.md` · Constitution: `.specify/memory/constitution.md` · Spec 006: `specs/006-api-inventory-check/spec.md` · PSIRT access contract: `specs/006-api-inventory-check/contracts/psirt-access.md` · HTML report contract: `specs/006-api-inventory-check/contracts/html-report.md` · Cisco PSIRT openVuln API: https://developer.cisco.com/docs/psirt/ · Example bundle: https://sec.cloudapps.cisco.com/security/center/viewErp.x?alertId=ERP-75736 |

## 1. Executive Summary

Cisco publishes its Secure Firewall vulnerabilities in **bundled publications** — a single Event Response page listing every advisory released that day (ERP-75736, 4 March 2026, lists 25 advisories covering 48 CVEs across ASA, FMC and FTD). The ops team's actual job is bounded by one of those bundles: *"this bundle dropped — what in our fleet does it hit, and what do we patch?"* The tool today answers a broader question the other way round: one row per firewall, listing everything Cisco says about it. This BRD adds a bundle-scoped mode — the user pastes an Event Response URL, the tool narrows the assessment to the advisories in that bundle, and the HTML report inverts to **one row per advisory in the bundle**, showing the advisory identifier as a link, its publication date, and the products it impacts. Devices the tool could not conclusively assess are carried into every row they could belong to and marked as unknown, never quietly counted as clean.

## 2. Business Context & Problem Statement

The inventory-driven check delivered by BRD-003 is accurate and authoritative, but it is oriented along the wrong axis for the work the ops team actually does.

- **The unit of work is an advisory, not a firewall.** A patch decision is made per advisory: it has a severity, a fix release, and a change window. The report today is one row per firewall with advisories nested underneath, so the thing an engineer must act on is the thing they have to reassemble by hand.
- **The bundle boundary is invisible.** Cisco's bundled publications are the trigger for the team's review cycle, and nothing in the tool knows a bundle exists. Measured against the current 70-row inventory, a full run reports **55 devices impacted by something**, spread across dozens of advisories published over several years. To answer *"what does ERP-75736 mean for us?"* someone must open the Event Response page, read 25 advisory titles, and then scan a 70-row report to work out which findings belong to the bundle and which are older noise. That reconciliation is manual, repeats on every bundle, and is exactly the kind of cross-referencing that silently drops a row.
- **The answer the team wants already exists in the data — it is just not rendered.** A trial run against ERP-75736 shows **24 of the 25 advisories touch at least one device**, with per-advisory impact ranging from 0 to 50 devices. That table is the deliverable. Producing it needs no new data source: the advisory identifier and publication date are already inside the payload the tool retrieves for every device today.
- **The undecided devices are the real hazard.** In the same run, **15 of 70 devices resolved to `Needs review`** — Cisco does not hold their release string, or does not list that release for their hardware. If a bundle-scoped report shows only positively-confirmed hits, those 15 devices vanish, and a row reading "3 impacted" is read as "the other 67 are fine." For 15 of them that is not a claim anyone made. Principle IV forbids it, and a per-advisory layout makes it much easier to commit than the per-device layout does.
- **The narrowing itself must be disclosed.** Filtering to a bundle deliberately suppresses findings — advisories that genuinely affect the fleet but were published in some other bundle. A report that hides that would read as a full fleet assessment while being a partial one. That is a new failure mode this feature creates, and it has to be designed out rather than discovered later.

The cost of inaction is a review cycle where the authoritative data is present but the team still assembles the actual answer in a spreadsheet, once per bundle, with no record of what was left out.

## 3. Business Objectives & Goals

- **G1** — Let a user scope a run to one Cisco bundled publication by pasting its Event Response URL, with no manual transcription of advisory identifiers.
- **G2** — Deliver the report along the axis the work happens on: one row per advisory in the bundle, showing which products it impacts.
- **G3** — Make an advisory in the bundle that impacts nothing an explicit, visible result, so a clean outcome is evidence rather than an absence.
- **G4** — Guarantee that a device the tool could not conclusively assess is never rendered, counted, or summarised as unaffected in any bundle row.
- **G5** — Make the report state plainly what the bundle filter suppressed, so it can never be mistaken for a whole-fleet assessment.
- **G6** — Keep every displayed advisory fact sourced from Cisco's API, using the Event Response page only to learn *which advisories are in scope*.
- **G7** — Preserve today's behaviour for a user who does not supply a bundle: same verdicts, same whole-fleet report, same exit statuses.
- **G8** — Keep the mode usable unattended, so a bundle review can be scripted or scheduled rather than typed.

## 4. Stakeholders & Users

| Stakeholder / user | Role in this product | What they need from it |
| ------------------ | -------------------- | ---------------------- |
| Security / network analyst | Primary user | To paste the bundle link Cisco emailed them and get back the per-advisory impact table, without transcribing 25 identifiers |
| Firewall / patching engineer | Downstream actor | Per advisory: which devices, and the release that fixes it — the worklist for a change window |
| Team lead / security manager | Reviewer, reporting | A defensible per-advisory record of the bundle review, including what was undecided and what was out of scope |
| Inventory owner / CMDB steward | Indirectly accountable | To see which inventory rows caused an undecided result, and what to correct so the next bundle review is conclusive |
| IT / security review | Reviewer | Confidence that verdicts still come only from Cisco's API, that a scraped page cannot introduce a fact, and that no device identity leaves the machine |
| Maintainers | Owners | One assessment engine feeding two report shapes, with the verdict rules unchanged and untouched |
| Automation / scheduled job | Non-interactive consumer | A way to run a bundle review without a prompt |

## 5. Scope

### 5.1 In Scope

- Prompting for a Cisco Event Response URL as part of a normal run, after the inventory is located.
- Accepting the same URL non-interactively so a bundle review can be scripted.
- Resolving an Event Response URL to the set of advisory identifiers it publishes.
- Narrowing the completed assessment to the advisories in that bundle.
- A bundle-scoped HTML report laid out one row per advisory in the bundle, carrying: the advisory identifier as a link that opens in a new tab, the advisory's publication date, and the impacted products.
- Rendering products whose status for a given advisory could not be determined as visually distinct (yellow) and explicitly labelled as undetermined.
- Rendering advisories in the bundle that impact nothing as present-and-clean rows.
- Disclosing, in the report, how many findings the bundle filter suppressed.
- Retaining the current whole-fleet report for runs where no bundle is supplied.
- Failure handling for an unreachable, unrecognised, or empty Event Response page.

### 5.2 Out of Scope

- **Changing any verdict rule.** Release normalisation, model-to-platform mapping, and the `Impacted` / `Not impacted` / `Needs review` decision table are untouched. This feature filters and re-renders an assessment; it does not produce one.
- **Treating the Event Response page as a source of advisory facts.** Titles, severities, CVEs, scores and dates come from Cisco's API even when the page also shows them. The page contributes a list of identifiers and nothing else.
- **More than one bundle per run.** One bundle, one report.
- **Arbitrary Cisco URLs.** Individual advisory pages, security bulletins, and non-Cisco vulnerability feeds are not accepted inputs. A single-advisory mode is a plausible successor feature, not this one.
- **CVE-level rows.** Rows are per advisory; an advisory's CVEs are shown within its row. A bundle where several advisories share a CVE is not decomposed.
- **Remediation tracking.** No state is carried between runs — no "patched since last bundle", no ticket integration, no history. Each report is a point-in-time record.
- **Caching the bundle offline.** The Event Response page is fetched per run. Snapshotting bundles for air-gapped use is not included.
- **Removing or restyling the existing whole-fleet report.** It remains the output when no bundle is supplied. Whether the bundle report eventually replaces it is an open question (§13), not a commitment here.
- **Inferring which advisories *should* have been in a bundle.** The bundle's membership is whatever Cisco publishes on that page.

## 6. User Journeys *(feeds the spec's prioritized user stories)*

### Journey 1 — Review a bundled publication against the fleet (Priority: P1)

- **Actor:** Security / network analyst
- **Trigger:** Cisco publishes a bundled publication; the analyst has the Event Response link.
- **Outcome / value:** One HTML report, one row per advisory in that bundle, showing exactly which products each advisory impacts and which could not be determined — the whole bundle review in a single artifact, with no manual cross-referencing.
- **Flow:**
  1. The analyst runs the tool in the folder holding the inventory.
  2. The tool locates the inventory as it does today, and prompts for an Event Response URL.
  3. The analyst pastes the URL.
  4. The tool confirms what it found — the bundle's identifier, title, and the number of advisories it lists — before doing any work against the inventory.
  5. The tool assesses the inventory against Cisco's data as it does today, reporting progress.
  6. The tool narrows the result to the bundle's advisories and writes the report.
  7. The analyst opens the report: one row per bundle advisory, ordered deterministically, each row showing the advisory identifier as a link, its publication date, the products impacted, and the products whose status is undetermined.
- **Acceptance:**
  - **Given** a valid Event Response URL listing 25 advisories and an inventory of 70 devices, **When** the run completes, **Then** the report contains exactly 25 advisory rows — one per advisory in the bundle, including any that impact nothing.
  - **Given** an advisory in the bundle that Cisco lists against 5 inventory devices, **When** the analyst reads that row, **Then** all 5 devices are named, and the release that first fixes the advisory is shown for each.
  - **Given** an advisory row, **When** the analyst clicks the advisory identifier, **Then** Cisco's published advisory opens in a new tab.
  - **Given** any advisory row, **When** the analyst reads it, **Then** it shows the advisory's publication date as published by Cisco.
  - **Given** a device the tool could not conclusively assess, **When** it appears in an advisory row, **Then** it is visually distinct (yellow) and labelled as undetermined, and it is not included in any count of impacted or unaffected products.
  - **Given** the assessment found advisories affecting the fleet that are not in the bundle, **When** the analyst reads the report, **Then** the report states how many such findings were suppressed by the bundle filter.
  - **Given** an advisory in the bundle that impacts no inventory device, **When** the analyst reads its row, **Then** the row is present and states that nothing in the inventory is impacted, alongside the count of devices whose status was undetermined.

### Journey 2 — Undecided devices are actionable, not just flagged (Priority: P2)

- **Actor:** Inventory owner / CMDB steward
- **Trigger:** A bundle report shows devices with undetermined status.
- **Outcome / value:** A named list of those devices with the reason each could not be assessed, so the underlying inventory data can be corrected and the next bundle review comes back conclusive.
- **Flow:**
  1. The steward opens the bundle report.
  2. A dedicated section lists every device whose assessment was undetermined, exactly once.
  3. Each entry gives the device, its recorded hardware and release, and the reason — for example that Cisco does not hold that release string, or does not list it for that hardware.
  4. The steward corrects the inventory and the next run resolves those devices.
- **Acceptance:**
  - **Given** 15 devices with an undetermined assessment, **When** the steward opens the report, **Then** all 15 are listed once each with a human-readable reason.
  - **Given** a device whose recorded release Cisco does not list for its hardware, **When** the steward reads its entry, **Then** the entry shows both what the inventory recorded and what Cisco was asked, so the field to correct is evident.

### Journey 3 — Run a bundle review unattended (Priority: P2)

- **Actor:** Automation / scheduled job, or an analyst reviewing several bundles in succession
- **Trigger:** A scheduled review, or a batch of bundles to work through.
- **Outcome / value:** The same bundle-scoped report with no interactive prompt, so the review can be scripted.
- **Flow:**
  1. The job invokes the tool with the Event Response URL supplied up front.
  2. The tool performs the same run as Journey 1 without prompting.
  3. The report is written and the exit status reflects the outcome.
- **Acceptance:**
  - **Given** the URL is supplied up front, **When** the tool runs with no terminal attached, **Then** it never prompts and writes the same report Journey 1 produces.
  - **Given** the supplied URL cannot be resolved to a bundle, **When** the tool runs unattended, **Then** it fails with a distinct, non-zero exit status and writes no report.

### Journey 4 — Skip the bundle and get today's report (Priority: P2)

- **Actor:** Existing user
- **Trigger:** A run where the user wants the whole-fleet view, or has no bundle to hand.
- **Outcome / value:** Existing behaviour, unchanged — no new obligation imposed on users who do not need bundle scoping.
- **Flow:**
  1. The user runs the tool.
  2. At the Event Response prompt, the user declines.
  3. The tool produces today's whole-fleet report.
- **Acceptance:**
  - **Given** the user declines at the prompt, **When** the run completes, **Then** the report is the current whole-fleet report, with the same verdicts and reasons as before this feature.
  - **Given** no bundle is supplied non-interactively, **When** the tool runs, **Then** it behaves exactly as it does today.

### Journey 5 — Recover from a bad bundle link (Priority: P3)

- **Actor:** Security / network analyst
- **Trigger:** A mistyped, stale, or non-bundle URL, or Cisco's site being unreachable.
- **Outcome / value:** A clear statement of what went wrong and what to do, without losing the run or producing a misleading report.
- **Flow:**
  1. The analyst pastes a URL that cannot be resolved to a bundle.
  2. The tool says which of the distinguishable failures occurred — not a Cisco URL, page unreachable, page reachable but no advisories found — and re-prompts.
  3. The analyst corrects the URL, or declines and gets the whole-fleet report.
- **Acceptance:**
  - **Given** a URL that is not a Cisco Event Response address, **When** it is submitted, **Then** the tool rejects it before making any network request and re-prompts.
  - **Given** Cisco's site cannot be reached, **When** the tool tries to resolve the bundle, **Then** it says the failure is connectivity and not a bad link, and no partial or empty bundle report is written.
  - **Given** a reachable page from which no advisory identifiers can be extracted, **When** the tool reports it, **Then** it says so explicitly rather than proceeding with an empty bundle, and writes no report.

## 7. Business Requirements

| ID    | Requirement                          | Priority |
| ----- | ------------------------------------ | -------- |
| **Bundle input** | | |
| BR-01 | The product MUST prompt for a Cisco Event Response URL during a normal run, after the inventory is located and before any request about the inventory is made. | P1 |
| BR-02 | The product MUST accept the same URL supplied up front so a bundle review needs no prompt, and MUST NOT prompt at all when it is supplied that way. | P2 |
| BR-03 | The product MUST allow the user to decline the prompt, and MUST then produce the current whole-fleet report with behaviour identical to today. | P2 |
| BR-04 | The product MUST validate that a submitted URL is a Cisco Event Response address before making any network request, and MUST reject anything else with a message naming the expected form. | P1 |
| BR-05 | The product MUST accept the URL in the form Cisco publishes it, and SHOULD additionally accept a bare bundle identifier (e.g. `ERP-75736`). | P3 |
| **Resolving the bundle** | | |
| BR-06 | The product MUST resolve an Event Response URL to the complete set of advisory identifiers that bundle publishes. | P1 |
| BR-07 | The product MUST use the Event Response page **only** to determine which advisories are in scope. It MUST NOT take any advisory fact — title, severity, score, CVE, date, fix release, or affected product — from that page. | P1 |
| BR-08 | The product MUST source every advisory fact it displays from Cisco's advisory API, including for advisories in the bundle that impact no inventory device. | P1 |
| BR-09 | The product MUST confirm what it resolved — bundle identifier, bundle title, and advisory count — before beginning work against the inventory, so a wrong link is caught before the run is spent. | P2 |
| BR-10 | The product MUST distinguish, and report differently, these outcomes: the URL is not a bundle address; Cisco could not be reached; the page was reached but yielded no advisory identifiers. | P1 |
| BR-11 | The product MUST NOT write a bundle report when the bundle could not be resolved, and MUST exit with a non-zero status that a script can distinguish from a successful run. | P1 |
| BR-12 | The product MUST treat everything retrieved from the Event Response page as untrusted input that cannot alter the report's structure, styling, or behaviour, and cannot become executable content. | P1 |
| **Filtering** | | |
| BR-13 | The product MUST assess the inventory using the existing rules, then narrow the result to the bundle's advisories. The narrowing MUST NOT change any device's verdict. | P1 |
| BR-14 | The product MUST report how many distinct advisories affecting the inventory were suppressed by the bundle filter, so the report cannot be mistaken for a whole-fleet assessment. | P1 |
| BR-15 | The product MUST produce a row for every advisory in the bundle, including advisories that impact no inventory device. | P1 |
| **Report layout** | | |
| BR-16 | The report MUST be laid out one row per advisory in the bundle. | P1 |
| BR-17 | Each row MUST show the advisory identifier as a link to Cisco's published advisory that opens in a new tab without granting the opened page access to the report. | P1 |
| BR-18 | Each row MUST show the advisory's publication date as published by Cisco. | P1 |
| BR-19 | Each row MUST name every inventory product Cisco lists as impacted by that advisory. | P1 |
| BR-20 | Each row MUST show, for each impacted product, the release Cisco lists as first fixing that advisory; a fix release Cisco does not supply MUST be shown as absent, never inferred. | P1 |
| BR-21 | Each row MUST render products whose status for that advisory could not be determined in a visually distinct way (yellow) and MUST label them as undetermined rather than leaving colour to carry the meaning alone. | P1 |
| BR-22 | Each row MUST account for every in-scope device exactly once across impacted, confirmed unaffected, and undetermined, so the row's numbers can be checked against the inventory size. | P1 |
| BR-23 | An undetermined device MUST appear in every bundle row whose advisory could apply to it, and MUST NOT be omitted from a row merely because its status there is unknown. Where the advisory's applicability to that device cannot be established, the product MUST include it rather than omit it. | P1 |
| BR-24 | The report MUST NOT present, count, or summarise an undetermined device as unaffected anywhere, including in totals, headline figures, and per-row counts. | P1 |
| BR-25 | The report MUST order advisory rows deterministically, so two runs over the same inputs produce the same document order. | P1 |
| BR-26 | The report MUST list every undetermined device once, with the hardware and release the inventory recorded, what was asked of Cisco, and a human-readable reason. | P2 |
| BR-27 | The report MUST identify the bundle it covers — identifier, title, and Cisco's publication date — and link to the Event Response page. | P2 |
| BR-28 | The report MUST remain a single self-contained file that renders with no network access, and MUST NOT overwrite an existing report. | P1 |
| BR-29 | The report SHOULD let a reader filter and sort the advisory rows, at least by severity and by number of impacted products. | P3 |
| BR-30 | The report SHOULD provide a per-device cross-reference so a reader can go from a device to every bundle advisory affecting it. | P3 |
| **Cross-cutting** | | |
| BR-31 | Resolving a bundle MUST NOT transmit any inventory-derived data. Nothing about any device may be sent to the Event Response page. | P1 |
| BR-32 | A run that stops early MUST keep every answer already obtained, report that it was partial and why, and leave unreached devices undetermined — matching today's behaviour. | P1 |
| BR-33 | The capability MUST be usable without a terminal: bundle resolution and filtering MUST NOT prompt, print, or exit the process. Prompting and report writing remain terminal concerns. | P1 |
| BR-34 | The added network cost of a bundle-scoped run MUST stay within Cisco's published quotas, and SHOULD add no more requests than the number of bundle advisories that impact nothing. | P2 |

## 8. Success Metrics & Measurable Outcomes

- **SC-01** — An analyst can go from a pasted Event Response URL to a complete per-advisory impact report in one command, with no manual transcription of advisory identifiers and no cross-referencing by hand.
- **SC-02** — For a bundle of 25 advisories, the report contains 25 advisory rows; the count matches the bundle page exactly, with no advisory missing and none invented.
- **SC-03** — Every advisory row's product counts sum to the number of in-scope devices, so the report is internally checkable against the inventory.
- **SC-04** — No device with an undetermined assessment appears as unaffected anywhere in the report; each is reachable from every row it could belong to and is listed once with a reason.
- **SC-05** — Every advisory fact rendered in the report is present in Cisco's API response for that advisory; none originates from the Event Response page.
- **SC-06** — A user who declines the bundle prompt gets a report byte-for-byte equivalent in content to the one produced before this feature.
- **SC-07** — Each of the three bundle-resolution failures — not a bundle address, unreachable, no advisories found — produces a distinct message, and none produces a report.
- **SC-08** — A bundle review of a 70-device inventory completes within roughly the time a whole-fleet run takes today, and stays within Cisco's per-minute and per-day quotas.
- **SC-09** — The report states the number of suppressed out-of-bundle findings, and a reader can tell from the report alone that it is bundle-scoped rather than whole-fleet.

## 9. Assumptions

Each of these was verified against the live sources on 2026-07-28 using ERP-75736 and the current 70-row inventory, rather than assumed from documentation.

- **The bundle's advisory list is machine-readable from the Event Response page.** The page returns HTTP 200 in under a second and yields exactly its 25 advisory identifiers by extracting them from the advisory links in its table. The identifiers are **not** present in the page's visible text — only in the links — so text extraction alone is insufficient.
- **The advisory identifier and publication date are already in the data the tool retrieves.** Every advisory object returned for a device carries `advisoryId`, `advisoryTitle`, `sir`, `cvssBaseScore`, `cves`, `publicationUrl`, `firstPublished`, and the per-platform first-fix release. Filtering an assessment to a bundle therefore costs no additional requests, and the publication date needs no separate lookup for any advisory that impacts at least one device.
- **Advisories in the bundle that impact nothing need their own lookup.** Such an advisory never appears in any device's result, so its title and publication date must be fetched individually. In ERP-75736 that is 1 advisory of 25; the worst case is the bundle size.
- **There is no bundle endpoint in Cisco's API.** A request for the bundle by identifier returns HTTP 404. Resolving a bundle to its advisories requires reading the published page. A date-window query over Cisco's API returns a superset of a bundle's advisories (27 for ERP-75736's publication date, including 2 unrelated same-day publications), which is a viable cross-check but not a substitute for the bundle's actual membership.
- **A device with an undetermined assessment has no advisory list at all.** Cisco was never able to answer for it, so its status against any specific advisory is genuinely unknown — it cannot be placed in an advisory row as a fact, and it cannot be excluded as clean. This is the structural reason BR-21 through BR-24 exist.
- **Bundle-scoped runs assess the whole inventory.** Narrowing the assessment itself to the families a bundle names would be an optimisation, but it depends on interpreting Cisco's product-name strings, and a family named only in an advisory's prose would be missed. The safe default is to assess the whole inventory and filter afterwards; a whole-inventory run over 70 devices costs 32 requests and about 72 seconds, so the optimisation buys little.
- **Bundle membership is stable enough to fetch per run.** Event Response pages are versioned and revised occasionally; fetching per run means a revision is picked up without a tool release.
- **Products in a row are identified the way the inventory names them**, so a reader can match a row back to their own records.

## 10. Constraints

- **Constitution IV (Conservative & Traceable Analysis, non-negotiable).** Every verdict must remain traceable to Cisco's published API data. The bundle page may contribute scope only — never a fact, and never a verdict. An undetermined device must never be presented as unaffected. This constrains the report layout directly and is the source of BR-07, BR-08, and BR-21 through BR-24.
- **Constitution: "No scraped or cached-as-authoritative alternatives."** Reading the Event Response page is permitted here only because it supplies a *set of identifiers to filter by*, and every fact displayed is independently retrieved from the API. The spec must make that boundary explicit and testable, not merely intended.
- **Constitution: Networking.** The analyzer today contacts only `apix.cisco.com` and `id.cisco.com`. Fetching an Event Response page adds `sec.cloudapps.cisco.com` as an endpoint the analyzer itself contacts, which the constitution designates a reviewed change. **This BRD requires a constitution amendment before implementation** — the same gate BRD-003 passed through for the API hosts.
- **Constitution V (Secrets Hygiene & Data Locality).** Bundle resolution must send no inventory-derived data. The existing bound — only family, platform, and release may leave the machine — is unchanged and must not be widened.
- **Constitution VI (Headless Shared Surface).** Bundle resolution and filtering must be callable without a terminal: no printing, prompting, working-folder access, file writing, or process exit. The prompt, the confirmation, and the report belong to the terminal layer. A failure to *reach* Cisco must surface as an error, not as a set of undecided verdicts.
- **Constitution I (Standard-Library-First).** No new runtime dependency for fetching or parsing the Event Response page.
- **Constitution II (Cross-Platform Parity)** and **III (CLI-First, Scriptable)**. Identical behaviour on macOS, Windows, and Linux; and because the prompt cannot be the only route in, the non-interactive path (BR-02) is a constitutional requirement rather than a convenience.
- **Report constraints carry over.** Single self-contained file, renders with no network access, never overwritten, and all Cisco-supplied content treated as untrusted text. Content from the Event Response page inherits the same treatment.
- **Cisco's quotas** — 5 requests/second, 30/minute, 5,000/day — and the existing pacing continue to apply.
- **Coverage inherited from Cisco.** The API holds ASA, FMC, FTD and FXOS data only from January 2022 onward. A bundle predating that window cannot be answered, and the report must not present the resulting silence as a clean result.

## 11. Dependencies

- **Cisco PSIRT openVuln API** (`apix.cisco.com`, `id.cisco.com`) — input; the sole source of every advisory fact and every verdict. Unchanged by this feature.
- **Cisco Security Center Event Response pages** (`sec.cloudapps.cisco.com`) — input; supplies the set of advisory identifiers in a bundle. New endpoint; see §10.
- **The existing assessment capability** (BRD-003 / spec 006) — input; produces the per-device result this feature filters. Must be reused, not reimplemented.
- **The existing HTML report capability** — this feature adds a second layout alongside it; both must keep the self-containment and escaping guarantees.
- **The user's inventory workbook** — input, unchanged in format.
- **Cisco PSIRT API credentials** — input, unchanged; the tool must still refuse to run without them.
- **The project constitution** — must be amended for the new endpoint before implementation; output of that amendment gates this work.

## 12. Risks & Mitigations

| Risk   | Impact | Likelihood | Mitigation |
| ------ | ------ | ---------- | ---------- |
| An undetermined device is read as unaffected in a per-advisory row — the layout invites it far more than the per-device layout does | H | M | BR-21 through BR-24: undetermined devices carried into every row they could belong to, labelled in words as well as colour, excluded from every count of impacted or unaffected, and each row's numbers made to sum to the in-scope device count so an omission is visible |
| A bundle-scoped report is mistaken for a whole-fleet assessment, and out-of-bundle exposure goes unpatched | H | M | BR-14 and BR-27: the report names the bundle it covers and states how many findings the filter suppressed |
| Cisco changes the Event Response page's markup and bundle resolution silently returns fewer advisories, or none | H | M | BR-09 confirms the resolved advisory count to the user before the run; BR-10 and BR-11 make an empty result an explicit failure that writes no report, never a silently empty bundle |
| Colour alone conveys the undetermined state, failing print, greyscale, and colour-blind readers | M | H | BR-21 requires an explicit label alongside the colour |
| An advisory in the bundle affects a product family absent from the inventory, and its zero-impact row is read as reassurance about products the tool never assessed | M | M | BR-22's per-row accounting makes the in-scope device population explicit for every row |
| A bundle predates Cisco's data coverage, so nothing can be answered and silence looks clean | M | L | §10 records the coverage boundary; the spec must require it to be surfaced rather than absorbed |
| The added lookups for zero-impact advisories push a large bundle toward the quota | L | L | BR-34 bounds the additional requests at the bundle's advisory count; measured worst case is far inside the daily quota |
| The bundle page is reachable but slow, stalling a run before any useful work | L | M | Bundle resolution happens before the inventory work (BR-01) and must be time-bounded, so a stall fails fast and cheaply |
| Two report layouts diverge in their treatment of undetermined devices | M | M | BR-33 keeps one assessment feeding both layouts; the verdict rules stay in one place per Constitution VI |

## 13. Open Questions

- **What is the counting unit for "impacted products"?** A trial run shows `CVE-2026-20079` impacting **5 devices**, which sit on **2 distinct affected releases** and **3 model/release combinations**. The originating request described this case as "2 products", suggesting distinct release rather than device is the intended unit. The report should probably lead with the device count and roll up by release beneath it — but this needs settling explicitly, because it changes every number in the report.
- **Does the bundle report eventually replace the whole-fleet report, or stand alongside it permanently?** BR-03 keeps both for now. If it replaces it, that is a breaking change to the product's primary output and should drive a MAJOR version bump; if it stands alongside, the shared surface only gains and a MINOR bump suffices.
- **How should advisory rows be ordered by default?** Severity first, then impacted count, is the obvious candidate; bundle-page order is the alternative and is arguably more auditable against Cisco's own publication. BR-25 requires only that the order be deterministic.
- **Should a bundle row distinguish "no devices of this family in the inventory" from "devices of this family were checked and are clean"?** Both currently render as zero impacted, and they mean very different things to a reader.
- **Should the date-window cross-check be used?** A date-window query over Cisco's API returns a superset of a bundle's advisories and could flag a page-parsing regression by disagreeing with the scraped list. Worth one request, or unnecessary complexity?
- **Should a resolved bundle be recorded in the report as raw evidence** — the identifier list as resolved — so a reader can audit the scope the report claims?
- **Is a single-advisory mode wanted next?** The same mechanism answers "does this one advisory affect us?" for a single identifier or CVE. Out of scope here, but it is the natural successor and may influence how the input is modelled.

## 14. Glossary

| Term   | Definition   |
| ------ | ------------ |
| Advisory | A single Cisco Security Advisory, identified by a `cisco-sa-…` identifier, covering one or more CVEs. |
| Bundled publication | Cisco's practice of releasing many Secure Firewall advisories on one date, announced together on a single page. |
| Event Response (ERP) page | The Cisco Security Center page announcing a bundled publication and listing the advisories it contains. Identified as `ERP-#####`. |
| Bundle | Within this document, the set of advisories one Event Response page publishes. The unit of scope this feature introduces. |
| Bundle-scoped report | The new report layout: one row per advisory in the bundle. |
| Whole-fleet report | The existing report layout: one row per inventory device. |
| Impacted | Cisco positively listed the advisory as applying to that device's software release on its hardware platform. |
| Not impacted / confirmed unaffected | Cisco confirmed both that it recognises the release and that the release runs on that hardware, and returned no advisory. Only ever a positive confirmation. |
| Undetermined / Needs review | The tool could not conclusively assess the device — the release is unknown to Cisco, is not listed for that hardware, a required field is missing, or the request could not be completed. Never presented as unaffected. |
| First fix | The release Cisco lists as first resolving a given advisory on a given platform. The field an engineer acts on. |
| In-scope device | An inventory device belonging to a product family the tool can query, and therefore counted in a bundle row's accounting. |
| Suppressed finding | An advisory affecting the inventory that is not in the reviewed bundle, and is therefore absent from the bundle-scoped report. |
| Shared surface | The modules that produce a verdict and must remain callable without a terminal (Constitution VI). |
