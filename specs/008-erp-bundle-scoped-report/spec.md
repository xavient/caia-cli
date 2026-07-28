# Feature Specification: Bundle-Scoped Impact Reporting

**Feature Branch**: `008-erp-bundle-scoped-report`

**Created**: 2026-07-28

**Status**: Draft

**Input**: User description: "BRD-005 — Bundle-Scoped Impact Reporting: narrow the assessment to a Cisco Event Response bundle and report per advisory (`brds/005-erp-bundle-scoped-report.md`)"

## Clarifications

### Session 2026-07-28

- **Q: What is one "impacted product" — a device, a distinct affected release, or a hardware-and-release combination?** → **The device is the unit of count**, with a per-row rollup by affected release alongside it (FR-022, FR-022a). Decisive reason: FR-025's per-row accounting only closes against a device population. Releases cannot sum to one, because an undetermined device frequently has no release Cisco recognises and so could not be placed in a release-based denominator at all. Counting devices also keeps the bundle report commensurable with the whole-fleet report and the inventory itself, which are per device throughout. The release rollup preserves the "how many upgrade decisions" reading — e.g. *5 devices → 2 affected releases → all fixed by 7.4.4* — without making it the denominator.

- **Q: What population does each advisory row report against?** → **Per-row, scoped to the product families that advisory covers** (FR-025, FR-026), with the whole-run totals stated once separately (FR-026a). A single whole-inventory denominator was rejected: with 15 undetermined devices across 25 rows it produces roughly 375 undetermined markers, most of them meaningless — an ASA appliance flagged undetermined against an FMC-only advisory it cannot run — which trains a reader to disregard the very marker Principle IV depends on. Family scoping was found to need far less inference than first assumed: for any advisory Cisco returned for at least one device, the families follow from which family-scoped question returned it, and for an advisory impacting nothing the families come from its own published product list, which was verified to resolve cleanly. FR-027a unions both sources and fails open to every family, so scoping can only ever reduce noise, never suppress a device (FR-027b).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Review a bundled publication against the fleet (Priority: P1)

Cisco publishes its Secure Firewall vulnerabilities in bundled publications — one Event Response page listing every advisory released that day. An analyst runs the tool in the folder holding the inventory, is prompted for the bundle's URL, and pastes it. The tool reports which bundle it found and how many advisories it lists, assesses the inventory against Cisco's published data exactly as it does today, then writes an HTML report laid out **one row per advisory in the bundle** — each row naming the advisory, linking to it, giving its publication date, and listing the products it impacts along with the release that fixes each. Products the tool could not conclusively assess appear in the row too, visibly distinct and labelled as undetermined.

**Why this priority**: This is the feature. It converts an assessment the tool already produces into the shape the ops team's review cycle actually runs on, and it eliminates the manual cross-referencing that stands between a published bundle and a patch decision today. Every other story in this spec supports, hardens, or cleans up after it.

**Independent Test**: Run the tool in a folder containing a valid inventory, paste a real Event Response URL at the prompt, and confirm the resulting report contains one row per advisory the bundle lists, each carrying an advisory link, a publication date, the impacted products with their fixing releases, and any undetermined products marked as such. Delivers the whole value of the change on its own.

**Acceptance Scenarios**:

1. **Given** a valid Event Response URL listing 25 advisories and an inventory of 70 devices, **When** the run completes, **Then** the report contains exactly 25 advisory rows — one per advisory the bundle lists — including any that impact nothing.
2. **Given** an advisory the bundle lists that Cisco records as applying to 5 inventory devices across 2 affected releases, **When** the analyst reads that row, **Then** all 5 devices are named, the count of 5 devices and the rollup to 2 affected releases are both stated, and each device shows the release Cisco lists as first fixing that advisory.
3. **Given** an advisory row, **When** the analyst activates the advisory identifier, **Then** Cisco's published advisory opens in a new tab and the opened page has no access to the report.
4. **Given** any advisory row, **When** the analyst reads it, **Then** it shows that advisory's publication date exactly as Cisco publishes it.
5. **Given** a device whose assessment was undetermined, **When** it appears in an advisory row, **Then** it is visually distinct from impacted products, is labelled as undetermined in words as well as by colour, and is counted in neither the impacted nor the unaffected total.
6. **Given** an advisory the bundle lists that impacts no inventory device, **When** the analyst reads its row, **Then** the row is present, states that no inventory device is impacted, names the product families and population size it was evaluated against, and still shows how many devices were undetermined.
6a. **Given** an advisory covering only one product family, **When** the analyst reads its row, **Then** the row's population is limited to inventory devices of that family, and devices of other families appear in neither its impacted, unaffected, nor undetermined figures.
6b. **Given** an advisory whose covered families cannot be established from either Cisco's answers or its published product list, **When** the analyst reads its row, **Then** every undetermined device in the inventory appears in that row rather than being omitted.
7. **Given** the assessment found advisories affecting the inventory that the bundle does not list, **When** the analyst reads the report, **Then** the report states how many such findings the bundle filter excluded.
8. **Given** the same inventory and the same bundle, **When** the tool is run twice, **Then** the advisory rows appear in the same order both times.
9. **Given** a completed run, **When** the analyst opens the report with no network access, **Then** it renders completely, and no existing report was overwritten to produce it.

---

### User Story 2 - Run a bundle review unattended (Priority: P2)

A scheduled job, or an analyst working through several bundles in succession, supplies the Event Response URL up front instead of typing it at a prompt. The tool performs the same review with no interaction and exits with a status the caller can act on.

**Why this priority**: The project's CLI-first principle means a prompt cannot be the only way in — a capability reachable only by typing is not scriptable, and bundle reviews are exactly the recurring work a team wants scheduled. It is separable from Story 1, which is complete and useful interactively, but the product is not correct without it.

**Independent Test**: Invoke the tool with the bundle URL supplied up front and no terminal attached; confirm it never prompts, writes the same report Story 1 produces for the same inputs, and returns a success status. Then invoke it with an unresolvable URL and confirm a distinct non-zero status and no report.

**Acceptance Scenarios**:

1. **Given** the bundle URL is supplied up front, **When** the tool runs with no terminal attached, **Then** it never prompts and writes the same report the interactive path produces for the same inputs.
2. **Given** the bundle URL is supplied up front and the bundle cannot be resolved, **When** the tool runs, **Then** it exits with a non-zero status distinguishable from a successful run and writes no report.
3. **Given** no bundle URL is supplied and no terminal is attached, **When** the tool runs, **Then** it produces the whole-fleet report without prompting.

---

### User Story 3 - Skip the bundle and get today's report (Priority: P2)

A user who has no bundle to hand, or who wants the whole-fleet view, declines at the prompt and gets exactly the report the tool produces today.

**Why this priority**: Bundle scoping must be an addition, not a tax. Existing users and existing habits have to keep working unchanged, and preserving that is what makes this feature safe to ship. It is testable entirely on its own by comparing against pre-change behaviour.

**Independent Test**: Run the tool and decline at the bundle prompt; confirm the report produced is the whole-fleet report, with the same verdicts, reasons, and exit status as before this feature.

**Acceptance Scenarios**:

1. **Given** the user declines at the bundle prompt, **When** the run completes, **Then** the report is the whole-fleet report and its verdicts and reasons match what the tool produced for the same inputs before this feature.
2. **Given** the user declines at the bundle prompt, **When** the run completes, **Then** no request was made to any bundle page.
3. **Given** a run with no bundle, **When** it completes, **Then** the exit status matches the pre-change behaviour for the same outcome.

---

### User Story 4 - Undetermined devices are actionable, not just flagged (Priority: P2)

The bundle report carries a section naming every device whose assessment was undetermined, exactly once, with what the inventory recorded, what was asked of Cisco, and why no conclusion was reached — so the inventory data causing the gap can be corrected and the next bundle review comes back conclusive.

**Why this priority**: Story 1 already prevents an undetermined device from being read as clean, which is the safety requirement. This story makes those devices *fixable* rather than merely visible, converting a recurring caveat into a one-time data cleanup. Valuable and independently testable, but the product is safe without it.

**Independent Test**: Run a bundle review against an inventory containing releases Cisco does not hold and releases Cisco does not list for the recorded hardware; confirm every such device appears once in a dedicated section with both the recorded values and a human-readable reason.

**Acceptance Scenarios**:

1. **Given** 15 devices whose assessment was undetermined, **When** the analyst opens the report, **Then** all 15 are listed once each with a human-readable reason.
2. **Given** a device whose recorded release Cisco does not list for its recorded hardware, **When** the reader inspects its entry, **Then** the entry shows both what the inventory recorded and what was asked of Cisco, so the field to correct is evident.
3. **Given** a device that appears in this section, **When** the reader looks for it in the advisory rows, **Then** it appears there as undetermined and nowhere as unaffected.

---

### User Story 5 - Recover from a bad bundle link (Priority: P3)

A mistyped, stale, or non-bundle URL, or an unreachable Cisco site, produces a clear statement of which failure occurred and a chance to correct it — never a silently empty or misleading report.

**Why this priority**: The earlier stories make the happy path correct and safe. This one protects against a wasted run and, more importantly, against the failure mode where a bundle resolves to nothing and an empty report reads as good news. It is a quality-of-transition story rather than a capability.

**Independent Test**: Submit in turn a URL that is not a Cisco Event Response address, a bundle URL while the site is unreachable, and a reachable page containing no advisories; confirm each produces a distinct message, that the first is rejected before any network request, and that none produces a report.

**Acceptance Scenarios**:

1. **Given** a URL that is not a Cisco Event Response address, **When** it is submitted, **Then** the tool rejects it before making any network request, names the expected form, and offers another attempt.
2. **Given** Cisco's site cannot be reached, **When** the tool tries to resolve the bundle, **Then** the message identifies the failure as connectivity rather than a bad link, and no report is written.
3. **Given** a reachable page from which no advisory can be identified, **When** the tool reports it, **Then** it says so explicitly, writes no report, and does not proceed with an empty bundle.
4. **Given** any of these failures at the interactive prompt, **When** the user declines to retry, **Then** the tool falls back to the whole-fleet report rather than exiting with no output.

---

### Edge Cases

- **A bundle listing an advisory for a product family absent from the inventory.** Its row must be present and must make the population it was evaluated against explicit, so a zero does not read as reassurance about products never assessed.
- **A bundle whose advisories predate Cisco's data coverage** (Cisco holds ASA, FMC, FTD and FXOS vulnerability data only from January 2022 onward). The resulting silence must not be presented as a clean result.
- **A bundle page revised since the analyst received the link**, so it now lists a different set of advisories. The report must describe the bundle as resolved at run time.
- **A bundle listing a single advisory**, and a bundle listing far more than 25. Both must render, and the second must not be truncated.
- **An advisory listed twice on one bundle page.** It must produce exactly one report row.
- **Every device in the inventory undetermined.** Every advisory row must show zero impacted and zero unaffected with the whole population undetermined, and the report must not read as a clean bill of health.
- **No device in the inventory belonging to any family the bundle names.** The report must still be produced, with every row explicit about the empty population.
- **A run that stops part-way** because Cisco became unreachable or rejected the credentials after the assessment began. Every answer already obtained must be kept, the report must say the run was partial and why, and unreached devices must be undetermined.
- **An advisory for which Cisco supplies no fixing release.** It must render as explicitly absent — never inferred, and never blank in a way that reads as "none needed".
- **Bundle page content containing markup, script, or styling.** It must not be able to alter the report's structure, styling, or behaviour.
- **A bundle identifier submitted instead of a full URL.** Accepted, per FR-005.
- **An inventory with no rows, or none in a queryable family.** The failure must be the existing inventory failure, not a new bundle-specific one.

## Requirements *(mandatory)*

### Functional Requirements

#### Bundle input

- **FR-001**: The tool MUST prompt for a Cisco Event Response URL during a normal run, after the inventory has been located and before any request concerning the inventory is made.
- **FR-002**: The tool MUST accept the bundle URL supplied up front, and MUST NOT prompt at all when it is supplied that way.
- **FR-003**: Users MUST be able to decline at the prompt, and the tool MUST then produce the whole-fleet report with behaviour identical to the pre-change product.
- **FR-004**: The tool MUST validate that a submitted value is a Cisco Event Response address before making any network request, and MUST reject anything else with a message naming the expected form.
- **FR-005**: The tool MUST accept the URL in the form Cisco publishes it, and SHOULD additionally accept a bare bundle identifier such as `ERP-75736`.

#### Resolving the bundle

- **FR-006**: The tool MUST resolve an Event Response URL to the complete set of advisories that bundle publishes, identified by advisory identifier.
- **FR-007**: The tool MUST use the bundle page **only** to determine which advisories are in scope. It MUST NOT take any advisory fact — title, severity, score, CVE identifier, publication date, fixing release, or affected product — from that page, even when the page displays it.
- **FR-008**: The tool MUST source every advisory fact it displays from Cisco's advisory data, including for advisories in the bundle that impact no inventory device.
- **FR-009**: The tool MUST report what it resolved — bundle identifier, bundle title, and advisory count — before beginning work concerning the inventory, so a wrong link is caught before a run is spent on it.
- **FR-010**: The tool MUST distinguish and report differently these three outcomes: the value is not a bundle address; Cisco could not be reached; the page was reached but no advisory could be identified from it.
- **FR-011**: The tool MUST NOT write a bundle report when the bundle could not be resolved, and MUST exit with a non-zero status a caller can distinguish from a successful run.
- **FR-012**: The tool MUST treat everything retrieved from the bundle page as untrusted input that cannot alter the report's structure, styling, or behaviour, and cannot become executable content.
- **FR-013**: Resolving a bundle MUST be time-bounded, so an unresponsive page fails before the run's expensive work begins rather than stalling it.
- **FR-014**: An advisory appearing more than once on a bundle page MUST yield exactly one advisory in the resolved set.

#### Filtering and scope disclosure

- **FR-015**: The tool MUST assess the inventory using the existing rules, then narrow the result to the bundle's advisories. Narrowing MUST NOT change any device's verdict.
- **FR-016**: The tool MUST report how many distinct advisories affecting the inventory were excluded by the bundle filter, so the report cannot be mistaken for a whole-fleet assessment.
- **FR-017**: The tool MUST produce a row for every advisory the bundle lists, including advisories that impact no inventory device.
- **FR-018**: The tool MUST NOT add an advisory to the report that the bundle does not list, regardless of whether it affects the inventory.

#### Report layout

- **FR-019**: The report MUST be laid out one row per advisory in the bundle.
- **FR-020**: Each row MUST show the advisory identifier as a link to Cisco's published advisory that opens in a new tab without granting the opened page access to the report.
- **FR-021**: Each row MUST show the advisory's publication date as published by Cisco.
- **FR-022**: Each row MUST name every inventory device Cisco records as impacted by that advisory, and MUST state how many there are. **The device is the unit of count** throughout the report.
- **FR-022a**: Each row MUST additionally roll its impacted devices up by affected release, showing how many distinct releases are affected and which, so a reader sees both the size of the work (devices) and the size of the decision (releases) without doing arithmetic.
- **FR-023**: Each row MUST show, for each impacted product, the release Cisco lists as first fixing that advisory; a fixing release Cisco does not supply MUST render as explicitly absent, never inferred and never blank.
- **FR-024**: Each row MUST render products whose status for that advisory could not be determined in a visually distinct way, using yellow, and MUST additionally label them as undetermined in words so the meaning never depends on colour alone.
- **FR-025**: Each row MUST account for every device in that row's evaluated population exactly once across impacted, confirmed unaffected, and undetermined, so the row's figures can be checked against the population size. **A row's evaluated population is the inventory devices belonging to the product families that advisory covers**, determined per FR-027a.
- **FR-026**: Each row MUST state the size and the product families of the population it was evaluated against, so a row showing no impact cannot be read as reassurance about products that were never assessed.
- **FR-026a**: The report MUST additionally state, once, the totals for the whole run — how many inventory devices were assessed, how many reached no conclusion, and how many questions were put to Cisco — so the run as a whole is auditable independently of any single row's population.
- **FR-027**: An undetermined device MUST appear in every bundle row whose advisory covers its product family, and MUST NOT be omitted from a row merely because its status there is unknown.
- **FR-027a**: The product families an advisory covers MUST be derived as the union of two sources: the families of the inventory devices for which Cisco returned that advisory, and the product families Cisco names in that advisory's own published product list. Where neither source yields a family, the tool MUST treat the advisory as covering **every** queryable family, so an undetermined device is included rather than omitted.
- **FR-027b**: Family derivation MUST NOT be able to turn an undetermined device into an unaffected one, nor exclude a device Cisco positively listed as impacted. It may only narrow which rows an *undetermined* device appears in.
- **FR-028**: The report MUST NOT present, count, or summarise an undetermined device as unaffected anywhere — including in per-row figures, headline totals, and any summary.
- **FR-029**: The report MUST order advisory rows deterministically, so two runs over identical inputs produce identical document order.
- **FR-030**: The report MUST list every undetermined device once, giving the hardware and release the inventory recorded, what was asked of Cisco, and a human-readable reason.
- **FR-031**: The report MUST identify the bundle it covers — identifier, title, and the bundle's own publication date — and link to the bundle page.
- **FR-032**: The report MUST state that it is bundle-scoped, distinguishably from the whole-fleet report, so the two cannot be confused once filed or emailed.
- **FR-033**: The report MUST remain a single self-contained file that renders with no network access, and MUST NOT overwrite an existing report.
- **FR-034**: The report SHOULD record the set of advisory identifiers as resolved at run time, so a reader can audit the scope the report claims.
- **FR-035**: The report SHOULD allow a reader to filter and sort advisory rows, at least by severity and by number of impacted products.
- **FR-036**: The report SHOULD provide a per-device cross-reference, so a reader can go from one device to every bundle advisory affecting it.

#### Cross-cutting

- **FR-037**: Resolving a bundle MUST transmit no inventory-derived data. Nothing about any device may be sent to the bundle page.
- **FR-038**: A run that stops early MUST keep every answer already obtained, report that it was partial and why, and leave unreached devices undetermined — matching the existing behaviour.
- **FR-039**: Bundle resolution and filtering MUST be usable without a terminal: they MUST NOT print, prompt, consult the working folder, write a file, or exit the process. Prompting, progress output, and report writing remain the terminal program's responsibility.
- **FR-040**: A failure to *reach* Cisco during bundle resolution MUST surface as an error, never as an empty bundle or a set of undetermined verdicts, so a caller can tell "we could not ask" from "we asked and could not decide".
- **FR-041**: A bundle-scoped run MUST stay within Cisco's published request quotas, and SHOULD add no more requests to a whole-fleet run than the number of bundle advisories that impact nothing.
- **FR-042**: Behaviour MUST be identical on macOS, Windows, and Linux.

### Key Entities

- **Bundle**: The set of advisories one Cisco Event Response page publishes. Carries an identifier (`ERP-#####`), a title, its own publication date, and the resolved set of advisory identifiers. Resolved fresh on every run; never persisted between runs.
- **Bundle advisory row**: One advisory in the bundle as presented in the report. Carries the advisory identifier and its link, the advisory's publication date, its severity and score, its CVE identifiers, the product families it covers, three device groupings — impacted, confirmed unaffected, undetermined — the size of the population it was evaluated against, and the rollup of its impacted devices by affected release.
- **Covered family set**: The product families one advisory applies to, as the union of the families Cisco returned that advisory for and the families named in its published product list. Determines a row's population. Fails open to every queryable family, and can only narrow which rows an *undetermined* device appears in — never suppress an impacted device or create an unaffected one.
- **Impacted product entry**: One device within an advisory row that Cisco records as affected. Carries the device as the inventory names it, its hardware and release, and the release Cisco lists as first fixing that advisory.
- **Undetermined product entry**: One device within an advisory row whose status for that advisory could not be established, because the device's own assessment reached no conclusion. Carries the device as the inventory names it, and is never resolvable to impacted or unaffected without new data.
- **Suppressed finding**: An advisory affecting the inventory that the bundle does not list, and which is therefore absent from the report. Counted and disclosed, not itemised.
- **Assessment result**: The existing per-device outcome — verdict, reason, and the advisories Cisco returned — produced unchanged by this feature and consumed by the filter. Not redefined here.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An analyst goes from a pasted Event Response URL to a complete per-advisory impact report in a single command, transcribing no advisory identifiers and cross-referencing nothing by hand.
- **SC-002**: For a bundle listing 25 advisories, the report contains exactly 25 advisory rows; the set matches the bundle page exactly, with none missing and none invented.
- **SC-003**: Every advisory row's impacted, unaffected, and undetermined figures sum to that row's stated population, for every row, so the report is internally checkable; and the whole-run totals are stated once so the run is auditable independently of any row.
- **SC-004**: No device with an undetermined assessment appears as unaffected anywhere in the report; each is present in every row it could belong to, and listed once with a reason.
- **SC-005**: Every advisory fact rendered in the report is present in Cisco's advisory data for that advisory; none originates from the bundle page.
- **SC-006**: A user who declines the bundle prompt receives a report equivalent in content to the one the tool produced before this feature, for the same inputs.
- **SC-007**: Each of the three bundle-resolution failures produces a distinct message, and none produces a report.
- **SC-008**: A bundle review of a 70-device inventory adds no more than 25% to the elapsed time of a whole-fleet run over the same inventory, and stays inside Cisco's per-minute and per-day request quotas.
- **SC-009**: A reader can tell from the report alone that it is bundle-scoped rather than whole-fleet, and can see how many findings the bundle filter excluded.
- **SC-010**: The report opens and renders completely with no network access, and no run overwrites an earlier report.

## Assumptions

The first five were verified against the live sources on 2026-07-28, using ERP-75736 and the current 70-row inventory, rather than assumed from documentation.

- **A bundle's advisory list is machine-readable from its page.** The page responds quickly and yields exactly the advisories it lists, via the advisory links in its table. The identifiers are **not** present in the page's visible text, so reading the text alone is insufficient.
- **The advisory identifier and publication date are already in the data the tool retrieves per device.** Filtering an assessment to a bundle therefore costs no additional requests, and the publication date needs no separate lookup for any advisory that impacts at least one device.
- **An advisory in the bundle that impacts nothing needs its own lookup.** Such an advisory appears in no device's result, so its title and publication date must be retrieved individually. Measured at 1 of 25 for ERP-75736; the worst case is the bundle size.
- **Cisco publishes no bundle endpoint.** Resolving a bundle to its advisories requires reading the published page; there is no equivalent in Cisco's advisory data.
- **A device whose assessment is undetermined has no advisory list at all.** Cisco never answered for it, so its status against any specific advisory is genuinely unknown: it cannot be placed in an advisory row as a fact, and it cannot be excluded as clean. This is the structural reason FR-024 through FR-028 exist, and the single most important constraint in the feature.
- **A bundle-scoped run assesses the whole inventory and filters afterwards.** Narrowing the assessment itself to the families a bundle names would be an optimisation, but it would depend on interpreting Cisco's product naming, and a family named only in an advisory's prose would be missed. A whole-inventory run over 70 devices costs about 32 requests and 72 seconds, so the optimisation buys little against the risk.
- **Both report layouts coexist.** The whole-fleet report remains the output when no bundle is supplied (FR-003). Whether the bundle layout eventually replaces it is deliberately not decided here; if it ever does, that is a breaking change to the product's primary output.
- **Default row order is severity first, then number of impacted products, with the advisory identifier as a final tiebreak** — chosen to put the most urgent, widest-reaching work first while satisfying the determinism FR-029 requires. Bundle-page order remains an alternative the plan may revisit.
- **Bundle membership is re-resolved on every run**, so a revised bundle page is picked up without a tool release, and no bundle state is cached between runs.
- **Products are identified in the report the way the inventory names them**, so a reader can match a row back to their own records.
- **The existing inventory format, credential handling, verdict vocabulary, and reason kinds are unchanged** by this feature.

Scope boundaries adopted here, each of which a reader might otherwise assume is included:

- **One bundle per run.** Reviewing several bundles in one report is not included.
- **Only Event Response bundle addresses are accepted inputs.** Individual advisory pages, security bulletins, and non-Cisco vulnerability feeds are not. Answering "does this one advisory affect us?" for a single advisory or CVE uses the same mechanism and is the natural successor feature, but is out of scope here.
- **Rows are per advisory, never per CVE.** An advisory's CVE identifiers appear within its row; a bundle where several advisories share a CVE is not decomposed.
- **No verdict rule changes.** Release normalisation, model-to-platform mapping, and the verdict decision table are untouched; this feature filters and re-renders an assessment rather than producing one.
- **No state between runs.** No record of what was patched since the last bundle, no ticket integration, no history. Each report is a point-in-time record.
- **No offline bundle cache.** The bundle page is resolved per run; snapshotting bundles for air-gapped use is not included.
- **The existing whole-fleet report is neither removed nor restyled.**
- **Which advisories *should* have been in a bundle is not inferred.** A bundle's membership is whatever Cisco publishes on that page at run time.

### Dependencies

- **Cisco's PSIRT advisory data and its platform and release catalogues** — input; the sole source of every advisory fact and every verdict. Unchanged by this feature.
- **Cisco Security Center Event Response pages** — input; supply the set of advisories in a bundle. **New external endpoint.** The project's constraints treat any additional endpoint the analyzer itself contacts as a reviewed change, so the planning phase must record it, and the required amendment, before implementation — the same gate the advisory API endpoints passed through for spec 006.
- **The existing assessment capability** (spec 006) — input; produces the per-device result this feature filters. Reused, never reimplemented.
- **The existing report capability** — this feature adds a second layout alongside it; both must keep the self-containment and untrusted-content guarantees.
- **The user's inventory workbook** — input, unchanged in format.
- **Cisco API credentials** — input, unchanged; the tool must still refuse to run without them.

### Deferred to planning

- Whether to cross-check the resolved bundle against Cisco's advisory data by publication date. It would return a superset of a bundle's advisories and could catch a page-parsing regression by disagreeing, at the cost of one request and some complexity.
- Whether the version bump is MINOR or MAJOR, which follows from the coexistence decision above and from whether the shared surface gains or changes.
- How a row with many impacted devices is presented without truncating it — one advisory in the reference bundle impacts 50 of 70 devices, and FR-033's self-containment rules out loading anything on demand.
