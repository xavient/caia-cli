# Feature Specification: Inventory-Driven Vulnerability Check via the Cisco PSIRT API

**Feature Branch**: `006-api-inventory-check`

**Created**: 2026-07-25

**Status**: Draft

**Input**: BRD-003 — `brds/003-api-inventory-check.md` (Inventory-Driven Vulnerability Check via the Cisco PSIRT API, `caia --api`)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Assess the whole inventory in one command (Priority: P1)

An analyst has their firewall inventory in the folder they are working in and Cisco API access already available. They run the tool with the `--api` option and nothing else. The tool loads the inventory, asks Cisco which published advisories apply to each device's software release on that device's hardware model, and writes a single timestamped HTML report naming every firewall they own alongside a verdict of Impacted, Not impacted, or Needs review. No advisory link is required and no AI service is involved.

Critically, a device is only ever called Not impacted when Cisco positively confirms both that it recognises the release and that the release runs on that model. Anything else is Needs review, never a claim of safety.

**Why this priority**: This is the entire point of the feature and the minimum viable slice — it turns an exercise nobody performs (checking a thousand devices by hand in a web form) into one command. It carries the safety rule for negatives because a version of this that could report an unanswerable device as safe would be more dangerous than no report at all, so that rule cannot be deferred to a later slice.

**Independent Test**: Run the tool with `--api` against a fixture inventory containing devices known to be affected, devices known to be clean, and devices whose release or model Cisco does not recognise. Confirm a report is produced, every inventory row appears exactly once with exactly one verdict, affected devices list their advisories, and no unanswerable device is labelled Not impacted.

**Acceptance Scenarios**:

1. **Given** a valid inventory and available Cisco API access, **When** the analyst runs the tool with `--api`, **Then** a new timestamped HTML report is created in the output folder and its location is reported to the analyst.
2. **Given** a completed run, **When** the report is opened, **Then** every row of the source inventory appears exactly once, retains its original columns, and carries exactly one verdict.
3. **Given** Cisco returns one or more advisories for a device's release on its model, **When** the verdict is assigned, **Then** the device is Impacted and those advisories are listed against it.
4. **Given** Cisco confirms both the release and the model and returns no applicable advisories, **When** the verdict is assigned, **Then** and only then is the device Not impacted.
5. **Given** Cisco does not recognise a device's release, or does not list that release as running on that device's model, **When** the verdict is assigned, **Then** the device is Needs review and never Not impacted.
6. **Given** a request to Cisco fails or returns an answer the tool cannot interpret, **When** the verdict is assigned, **Then** the device is Needs review and never Not impacted.
7. **Given** a report already exists in the output folder, **When** a new run writes its report, **Then** the existing report is left intact and the new report is written alongside it.
8. **Given** many devices share the same product family, model and release, **When** the run executes, **Then** Cisco is asked once for that combination and the answer is applied to every device sharing it.
9. **Given** the analyst runs the tool without `--api`, **When** it executes, **Then** the existing advisory-driven behaviour and its spreadsheet report are unchanged.
10. **Given** the analyst supplies both `--api` and an advisory URL, **When** the tool starts, **Then** it reports that the two modes are mutually exclusive and makes no requests.

---

### User Story 2 - Know exactly why a device could not be assessed (Priority: P1)

An analyst reads the report to decide what needs no action, and an inventory owner reads it to find what to correct. Every Needs review device states, in plain language, which situation applies: Cisco does not recognise the release at all; Cisco recognises the release but does not list it for that model; the model could not be identified as a Cisco hardware platform; a required inventory field is missing; the product family cannot be checked; or the check did not complete. Where Cisco does list the release for other models, those models are named, so the reader can see immediately whether the inventory records the wrong model or the wrong release.

**Why this priority**: A feasibility check against the real inventory found 15 of 70 rows unanswerable — end-of-support releases Cisco has purged, and model/release pairings Cisco never shipped. A bare "Needs review" on a fifth of the fleet is noise that gets ignored; a specific, correctable reason turns the same rows into an actionable data-quality worklist, and is what makes the verdict trustworthy rather than merely cautious.

**Independent Test**: Run against a fixture inventory containing one device of each unanswerable kind. Confirm each is Needs review, each carries a distinct reason naming its situation, and the release-not-listed case names the models Cisco does list for that release.

**Acceptance Scenarios**:

1. **Given** a device whose release Cisco does not recognise at all, **When** the report is read, **Then** it states that Cisco does not recognise that release, and shows the release as recorded in the inventory.
2. **Given** a device whose release Cisco recognises but does not list for that device's model, **When** the report is read, **Then** it says so and names the models Cisco does list for that release.
3. **Given** a device whose model cannot be identified as a Cisco hardware platform, **When** the report is read, **Then** it states that the model could not be identified.
4. **Given** a device whose check did not complete, **When** the report is read, **Then** it states that the check did not complete for that device.
5. **Given** a release recorded in operational shorthand rather than Cisco's canonical form, **When** it is checked, **Then** it is reconciled to Cisco's equivalent release and assessed, not reported as unrecognised.
6. **Given** any Needs review device, **When** the report is read, **Then** its reason is understandable without consulting the tool's authors or its source code.

---

### User Story 3 - Act on the findings without leaving the report (Priority: P2)

A patching engineer opens the report and narrows it to what matters — Impacted devices, highest priority first. For any device they expand its advisories and see, for each, how severe it is and which release fixes it. The advisory identifier links straight to Cisco's published advisory. All of this works from the file alone, including on a machine with no network access and after the file has been emailed on.

**Why this priority**: Without this the report is a list of problems rather than a worklist. It is P2 because the verdicts themselves (P1) already carry the safety-critical information; this slice is what makes acting on them efficient rather than manual.

**Independent Test**: Open a report produced from a fixture run on a machine with no network connection. Filter to Impacted, sort by the inventory's priority column, expand a device with many advisories, and confirm each advisory shows severity and fixed release and that its identifier is a link to Cisco.

**Acceptance Scenarios**:

1. **Given** the report is open, **When** the reader filters by verdict, **Then** only devices with that verdict remain visible.
2. **Given** the report is open, **When** the reader sorts by the inventory's priority column, **Then** the rows reorder accordingly.
3. **Given** a device with many advisories, **When** its detail is collapsed, **Then** the device's row remains readable at a glance, and expanding it reveals the full advisory list.
4. **Given** a listed advisory, **When** the reader looks at it, **Then** its identifier, title and severity are shown, its identifier links to Cisco's published advisory, and the release that first fixes it is shown whenever Cisco supplies one.
5. **Given** the report file has been copied or emailed to another machine with no network access, **When** it is opened, **Then** its layout, filtering, sorting and expanding all still work.

---

### User Story 4 - Set up and validate Cisco API access once (Priority: P2)

An analyst runs the tool's configuration command. In one linear pass it prompts for everything the tool uses, including the two Cisco API values. The client identifier is shown as they paste it; the client secret is not displayed, and immediately after entry the tool confirms that a value was captured and how many characters it held, so a truncated paste is obvious. Any prompt can be skipped by someone who does not need it. Once both Cisco values are in hand, the tool checks them against Cisco and says plainly whether they work — and if Cisco cannot be reached at all, it says that instead of calling them invalid, and lets them be saved unverified. Later runs from any folder find them without re-entry.

**Why this priority**: Setup is a precondition for the feature, but it is P2 because a run can be exercised with Cisco access supplied through the environment, so the primary slice can be built and tested before the guided flow exists. Validating at setup rather than mid-run is what keeps a bad paste from being discovered as a failed run against a thousand devices.

**Independent Test**: Run the configuration command with no Cisco values saved. Confirm both are prompted, the identifier echoes and the secret does not, the length confirmation appears, correct values report as valid, deliberately wrong values report Cisco's reason and offer re-entry, and an unreachable Cisco reports distinctly and permits saving unverified.

**Acceptance Scenarios**:

1. **Given** the analyst runs the configuration command, **When** the flow runs, **Then** it prompts for the Cisco client identifier and the Cisco client secret alongside the settings it already collects, and saves them to the per-user configuration.
2. **Given** the analyst is prompted for the client identifier, **When** they paste it, **Then** it is displayed as entered; **and given** they are prompted for the client secret, **When** they paste it, **Then** it is not displayed in readable form.
3. **Given** a secret has just been entered, **When** the prompt completes, **Then** the tool confirms a value was captured and how many characters it contained, without revealing the value.
4. **Given** a Cisco value is already saved, **When** the analyst is prompted for it, **Then** the tool indicates a value exists and an empty response leaves it unchanged.
5. **Given** both Cisco values are available, **When** Cisco accepts them, **Then** the tool states plainly that the credentials are valid.
6. **Given** both Cisco values are available, **When** Cisco rejects them, **Then** the tool reports the reason Cisco gave, offers to enter them again, and does not silently save the rejected values.
7. **Given** both Cisco values are available, **When** Cisco cannot be reached at all, **Then** the tool distinguishes this from a rejection and lets the analyst save the values unverified with a clear warning.
8. **Given** the analyst skipped the Cisco prompts, **When** the flow completes, **Then** no verification request is made to Cisco.
9. **Given** verification succeeds, fails, or cannot run, **When** any message is shown, **Then** it contains no part of either credential value.
10. **Given** Cisco values were saved by the configuration command, **When** the analyst runs `--api` from a different folder, **Then** the run proceeds without re-entering them.
11. **Given** the analyst uses only the advisory-driven mode, **When** they run the configuration command, **Then** they can complete it without supplying Cisco values, and that mode still runs.
12. **Given** the analyst uses only `--api`, **When** they run it, **Then** it does not require the AI service key to be configured.
13. **Given** no Cisco values are available, **When** the analyst runs `--api`, **Then** the tool refuses to run, names what is missing, directs them to the configuration command, and makes no requests to Cisco.
14. **Given** the saved values are rejected by Cisco, **When** a run starts, **Then** the tool reports an authentication problem distinctly from "no advisories apply" and produces no verdicts.

---

### User Story 5 - Judge how far to trust a report you did not run (Priority: P3)

A team lead receives a report second-hand. Before acting on it they can see when it ran, which inventory file it came from, how many devices were assessed, and the count for each verdict — including how many could not be assessed at all. The same summary states the known limits of the underlying Cisco data: that it holds no advisories published before Cisco's per-family cut-off dates, and that a verdict reflects whether a release is listed as affected, not whether a vulnerable feature is switched on.

**Why this priority**: It prevents the most likely misuse of the report — treating it as a complete and exploitability-aware picture. It is P3 because the report is still correct without it; this slice makes it correctly *interpreted*.

**Independent Test**: Open a report from a fixture run and confirm the summary carries the run timestamp, the inventory filename, the device count, a count per verdict, and both coverage statements — without reading any device row.

**Acceptance Scenarios**:

1. **Given** any report, **When** it is opened, **Then** it shows the run date and time, the inventory file used, the number of devices assessed, and a count for each verdict.
2. **Given** any report, **When** it is read, **Then** it states that the underlying Cisco data excludes advisories published before Cisco's per-family cut-off dates.
3. **Given** any report, **When** it is read, **Then** it states that a verdict does not account for whether a vulnerable feature is enabled on the device.
4. **Given** a report containing Needs review devices, **When** it is read, **Then** their count is visible in the summary rather than only discoverable row by row.

---

### Edge Cases

- **A release genuinely absent from Cisco's catalogue while a shorter form of it exists.** The tool does not substitute a different release than the device runs; the device is Needs review. A verdict obtained by asking about a release the device is not running would be a guess.
- **A model that maps to no Cisco hardware platform.** The device is Needs review; the tool does not fall back to a platform-agnostic question whose answer could apply to hardware the device is not.
- **A product family the mode cannot check.** Every device in that family is Needs review with that stated reason; the run still completes for the rest.
- **An inventory row with a blank or missing release, or a blank model.** Needs review, naming the missing field.
- **An empty inventory, or one with no usable rows.** The run stops with an actionable message rather than producing an empty report.
- **Every device ends as Needs review.** The run is a success — a report was produced — and the summary makes the wholly inconclusive result obvious. Exit status reflects whether the run completed, not what the verdicts were.
- **Cisco becomes unreachable partway through a run.** Devices already answered keep their verdicts; the remainder are Needs review stating the check did not complete, and the report discloses that the run was partial.
- **Cisco's request quota is reached mid-run.** Treated as an incomplete check: remaining devices are Needs review and the report says the run was cut short.
- **Cisco returns a response shape the tool does not recognise.** Needs review rather than a guessed verdict.
- **A device impacted by a very large number of advisories.** The device's row stays readable and the full list remains reachable; the report does not silently truncate it.
- **Two runs completing within the same second.** Both reports survive; neither overwrites the other.
- **The output folder does not exist or cannot be written.** The tool reports the problem and the path it attempted, rather than losing the run's results silently.
- **The analyst interrupts a long run.** The tool stops promptly and signals interruption through its exit status.
- **A credential present but empty, or carrying surrounding whitespace.** Treated as not supplied rather than sent to Cisco as-is.
- **Advisory text from Cisco containing markup or scripting.** Rendered as text; it cannot alter the report's structure or behaviour.

## Requirements *(mandatory)*

### Functional Requirements

**Mode and invocation**

- **FR-001**: The tool MUST provide an `--api` option that assesses the loaded inventory against Cisco's published advisory data per device, requiring no advisory or Event Response URL.
- **FR-002**: The tool MUST leave the existing advisory-driven mode, including its spreadsheet report, unchanged in behaviour and output when `--api` is not supplied.
- **FR-003**: The tool MUST treat `--api` and the advisory-driven mode as mutually exclusive, reporting an actionable message and making no requests when both are requested in one invocation.
- **FR-004**: The `--api` mode MUST honour the tool's existing inventory-selection and output-location options, so a run can be fully flag-driven without interactive input.
- **FR-005**: The `--api` mode MUST make no call to the AI service and MUST NOT require the AI service credential.
- **FR-006**: The tool SHOULD offer a way to exercise an `--api` run without contacting Cisco — resolving each device to the check that would be made and reporting it — so the flow can be verified cheaply and offline.

**Verdict assignment and integrity**

- **FR-007**: The tool MUST assign every row of the inventory exactly one verdict from: Impacted, Not impacted, Needs review.
- **FR-008**: The tool MUST classify a device Impacted only when Cisco returns at least one advisory applying to that device's release on that device's hardware platform.
- **FR-009**: The tool MUST classify a device Not impacted only when Cisco positively confirms both that it recognises the release and that it lists that release for the device's hardware platform, and returns no applicable advisories.
- **FR-010**: The tool MUST classify a device Needs review whenever a trustworthy verdict cannot be established, and MUST NOT classify such a device Not impacted.
- **FR-011**: The tool MUST distinguish, in the reason recorded for a Needs review device, at least these situations: the release is not in Cisco's catalogue; the release is in the catalogue but not listed for that platform; the model could not be identified as a Cisco platform; a required inventory field is missing; the product family cannot be checked; and the check did not complete.
- **FR-012**: When a release is not listed for a device's platform, the tool MUST name the platforms Cisco does list for that release.
- **FR-013**: The tool MUST NOT substitute a different release, or a platform-agnostic question, in place of the device's actual release and platform in order to obtain a verdict.
- **FR-014**: The tool MUST distinguish an authentication, connectivity, or quota failure from a "no advisories apply" answer, and MUST NOT derive any Not impacted verdict from a failed or incomplete exchange.
- **FR-015**: The tool MUST treat a response it cannot interpret as Needs review rather than inferring a verdict from it.
- **FR-016**: When a run cannot assess every device, the tool MUST still produce a report for the devices it did assess, mark the remainder Needs review, and disclose in the report that the run was partial.

**Reconciling the inventory with Cisco's data**

- **FR-017**: The tool MUST reconcile inventory release strings recorded in operational shorthand with Cisco's canonical release identifiers, including releases carrying a companion-product annotation or a build suffix.
- **FR-018**: The tool MUST determine each device's Cisco hardware platform from its inventory model.
- **FR-019**: The tool MUST obtain, from Cisco at run time rather than from a fixed built-in list, the set of valid hardware platforms per product family and the set of releases Cisco recognises together with the platforms each runs on.
- **FR-020**: The tool MUST ask Cisco once per distinct combination of product family, hardware platform and release, and apply that answer to every device sharing the combination.
- **FR-021**: The tool MUST continue to tolerate minor variation in the inventory's column headings, as it does today.

**Report content and behaviour**

- **FR-022**: The tool MUST produce exactly one self-contained report per run, readable in a web browser, written to the tool's output folder with a timestamped name.
- **FR-023**: The tool MUST never overwrite an existing report, including when two runs complete within the same second.
- **FR-024**: The report MUST list every analysed device exactly once, retaining the inventory's original columns, alongside its verdict.
- **FR-025**: The report MUST list, for each Impacted device, the advisories that justify the verdict, and MUST NOT silently truncate that list.
- **FR-026**: The report MUST show, for each listed advisory, its identifier, its title, its severity, and a link to Cisco's published advisory, and MUST show the release that first fixes it whenever Cisco supplies one.
- **FR-027**: The report SHOULD show the CVE identifiers Cisco associates with each listed advisory.
- **FR-028**: The report MUST state, for each Needs review device, the reason it could not be assessed.
- **FR-029**: The report MUST let a reader filter by verdict, sort by the inventory's priority column, and expand or collapse a device's advisory detail, using the file alone with no external tool and no network access.
- **FR-030**: The report MUST render and remain fully functional after being copied or emailed to another machine, and when opened with no network connectivity.
- **FR-031**: The report MUST state the run date and time, the inventory file used, the number of devices assessed, and a count for each verdict.
- **FR-032**: The report MUST state that the underlying Cisco data excludes advisories published before Cisco's per-family cut-off dates, and that a verdict does not account for whether a vulnerable feature is enabled.
- **FR-033**: The tool MUST render all content received from Cisco as text, such that it cannot alter the report's structure, styling, or behaviour.

**Credentials and configuration**

- **FR-034**: The configuration command MUST prompt for the Cisco client identifier and the Cisco client secret alongside the settings it already collects, in a single linear pass.
- **FR-035**: The configuration command MUST allow any individual prompt to be skipped, and MUST NOT require a value for a mode the user does not use.
- **FR-036**: Each mode MUST require only its own credentials: `--api` MUST NOT require the AI service key, and the advisory-driven mode MUST NOT require Cisco credentials.
- **FR-037**: The configuration command MUST display the Cisco client identifier as it is entered, and MUST NOT display the Cisco client secret in readable form.
- **FR-038**: The configuration command MUST confirm, immediately after a secret is entered, that a value was captured and how many characters it contained, without revealing the value.
- **FR-039**: The configuration command SHOULD give visible feedback while a secret is being entered where the terminal supports it, and MUST fall back to a non-displaying prompt where it does not.
- **FR-040**: The configuration command MUST indicate when a Cisco value is already saved, and MUST leave it unchanged when the user submits an empty response.
- **FR-041**: The configuration command MUST verify the Cisco credentials with Cisco before completing, and MUST state plainly whether they are valid.
- **FR-042**: When Cisco rejects the credentials, the configuration command MUST report the reason Cisco gave, MUST offer to enter them again, and MUST NOT silently save the rejected values.
- **FR-043**: When Cisco cannot be reached to verify, the configuration command MUST distinguish this from a rejection and MUST allow the values to be saved unverified with a clear warning, so a network or proxy outage never prevents configuration.
- **FR-044**: The configuration command MUST attempt verification only when both Cisco values are available for the session, and MUST make no request to Cisco when those prompts were skipped.
- **FR-045**: The tool MUST store the Cisco credentials in the same per-user configuration it already uses, with the same protection, so later runs from any folder find them without re-entry.
- **FR-046**: The tool MUST continue to honour Cisco credentials supplied through the environment, taking precedence over saved values.
- **FR-047**: The tool MUST treat an empty or whitespace-only credential as not supplied.
- **FR-048**: The tool MUST refuse to start an `--api` run when Cisco credentials are unavailable, naming what is missing, directing the user to the configuration command, and making no requests to Cisco.
- **FR-049**: The tool MUST NOT display, log, or write any part of a credential value — in the report, in printed output, in an error or warning message, or in any filename it creates.

**Run behaviour, pacing and outcome**

- **FR-050**: The tool MUST operate within Cisco's published request quotas for a full-inventory run, pacing its own requests rather than relying on the user to throttle.
- **FR-051**: The tool MUST report progress during a run so a full-inventory run does not appear stalled.
- **FR-052**: The tool MUST signal the outcome of a run through its exit status, distinguishing a completed run from a failure, and MUST signal interruption distinctly when the analyst stops a run.
- **FR-053**: The tool MUST treat a run in which every device ends as Needs review as a completed run rather than a failure, provided a report was written.
- **FR-054**: The tool MUST report an actionable message, naming the path it attempted, when the output folder cannot be created or written.
- **FR-055**: The tool MUST stop with an actionable message, rather than producing an empty report, when the inventory has no usable rows.

**Documentation**

- **FR-056**: The documentation MUST explain that `--api` produces a browser-readable report while the default mode produces a spreadsheet, and why the two modes answer different questions.
- **FR-057**: The documentation MUST list the Cisco API credentials among the prerequisites a new user obtains before first use, and MUST show the configuration command as the way to supply them.

### Key Entities

- **Device**: One row of the user's inventory. Carries a name, a model, a product family, a software release, and a priority. Every device receives exactly one verdict and, where applicable, a reason.
- **Check**: A distinct combination of product family, hardware platform and release, derived from one or more devices. The unit Cisco is actually asked about, so identical devices cost one question rather than many.
- **Verdict**: One of Impacted, Not impacted, or Needs review. Not impacted asserts that Cisco confirmed the device is clean; Needs review asserts nothing about safety and always carries a reason.
- **Reason**: The plain-language explanation attached to a Needs review verdict, identifying which situation applies and, where relevant, the platforms Cisco does list for the release.
- **Advisory**: A published Cisco security notice associated with a Check. Carries an identifier, a title, a severity, CVE identifiers, a link to its published page, and the release that first fixes it.
- **Platform catalogue**: The set of hardware platforms Cisco recognises per product family, retrieved at run time, used to map an inventory model to something Cisco can be asked about.
- **Release catalogue**: The set of releases Cisco recognises together with the platforms each runs on, retrieved at run time, used to tell an unrecognised release apart from a release that never shipped on that model.
- **Report**: The single self-contained per-run artifact. Carries the run summary, the coverage statements, and one entry per device with its verdict, reason and advisories.
- **Cisco credentials**: A client identifier and a client secret, held in the per-user configuration or the environment, used only to obtain access to Cisco's advisory data and never surfaced in output.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An analyst can assess the entire firewall inventory with a single command and no advisory link, producing one report.
- **SC-002**: 100% of inventory rows appear in the report exactly once with exactly one verdict; no row is silently dropped.
- **SC-003**: 0% of devices whose release or model Cisco does not recognise are reported as Not impacted.
- **SC-004**: 100% of Needs review devices carry a reason identifying which situation applies, understandable without consulting the tool's authors.
- **SC-005**: 100% of Impacted devices list at least one advisory, and every listed advisory carries a working link to its published Cisco page.
- **SC-006**: Every listed advisory for which Cisco supplies a fixed release shows that release, so an engineer obtains the remediation target without a further lookup.
- **SC-007**: A run against an inventory of approximately 1,000 devices completes within Cisco's request quotas and produces a complete report.
- **SC-008**: An inventory of approximately 1,000 devices results in substantially fewer questions to Cisco than it has rows, because identical devices are asked about once.
- **SC-009**: Repeated runs never overwrite an earlier report; each run leaves a distinct, durable file.
- **SC-010**: A report renders, filters, sorts and expands correctly when opened with no network access and after being copied to another machine.
- **SC-011**: No credential value appears in any report, printed output, message, or filename, across successful, failed and interrupted runs.
- **SC-012**: A run started without Cisco credentials, or with credentials Cisco rejects, produces a clear diagnostic and no verdicts.
- **SC-013**: A new user can go from having their Cisco credentials in hand to a completed `--api` run using only the configuration command and the run command, without creating a file or setting an environment variable.
- **SC-014**: A user of only one mode can configure and run that mode without supplying the other mode's credentials.
- **SC-015**: A wrong, truncated, or expired Cisco credential is detected during configuration rather than on a later run, and the user is told why.
- **SC-016**: Configuration remains completable when Cisco cannot be reached, with the unverified state disclosed rather than the setup being blocked.
- **SC-017**: After entering the client secret, a user can tell from the confirmation alone whether their paste landed intact, without the value being displayed.
- **SC-018**: Every report states its coverage limits, so a reader who did not run it can judge how far to trust it.
- **SC-019**: A partial run is never presented as complete: the report discloses that some devices were not assessed.
- **SC-020**: Running the tool without `--api` produces the same result it did before this feature existed.

## Assumptions

- **Credential source.** Because the tool is installed as a command run from arbitrary working folders, the interactive configuration command is in practice the only credential path a user exercises. A working-folder environment file is an automation convenience this feature does not rely on; environment variables remain honoured but are not the expected route.
- **Credential ownership.** Each user obtains their own Cisco API client identifier and secret from Cisco's developer portal, exactly as each user already obtains their own AI service key. The tool does not provision or share them.
- **Inventory shape.** The inventory keeps its current form: one row per firewall with a name, model, product family, software release and priority, in a user-provided spreadsheet located in the working folder.
- **Families covered first.** The product families present in the inventory today — ASA, FTD and FMC — are the families this mode must handle. Devices in any family the mode cannot check become Needs review with that reason, so the run still completes; extending coverage to further families Cisco supports is a later increment.
- **No release substitution.** When a device's release is absent from Cisco's catalogue, the tool does not fall back to asking about a shorter or nearby release. This follows the project's non-negotiable conservative-analysis principle: a verdict obtained by asking about a release the device is not running would be a guess. The device is Needs review instead — honest, but it will produce Needs review rows for end-of-support releases Cisco has purged.
- **No platform-agnostic fallback.** Likewise, a model that maps to no Cisco platform is Needs review rather than being asked about without a platform, since a platform-agnostic answer could reflect hardware the device is not.
- **Catalogues fetched per run.** The platform and release catalogues are retrieved fresh on each run rather than cached between runs, so a newly published release is never missed. Their cost is a small fixed number of questions independent of inventory size.
- **Identical devices share a verdict.** Devices with the same product family, platform and release receive the same answer, so one question serves many devices and a large inventory collapses to far fewer questions than rows.
- **Cisco is the authority.** Cisco's published data decides whether a release on a platform is affected. The tool reports that answer and does not second-guess it, which also means the mode inherits Cisco's coverage cut-offs.
- **Impacted is not exploitability.** An Impacted verdict means the release on that platform is listed as affected. Whether the vulnerable feature is switched on is not knowable from the inventory and is out of scope; the report says so.
- **Report is opened by the user.** The tool writes a file and reports its location; it does not launch a browser or host the report. Reports accumulate in the output folder as they do today.
- **Verdict vocabulary.** This mode uses Needs review for an undecidable device, whereas the existing mode's report uses Indeterminate for the same underlying idea. Both express the conservative posture the project's analysis principle requires; aligning the vocabulary across the two modes, or recording the divergence deliberately, is a governance item for the planning phase rather than a change in behaviour here.
- **New external endpoints.** This mode contacts Cisco authentication and advisory endpoints the tool does not contact today. The project's constraints treat any additional endpoint the analyzer contacts as a reviewed change, so the planning phase must record these before implementation.
- **Offline verification.** FR-006 (exercising a run without contacting Cisco) derives from the project's existing quality gate that user-facing changes to analysis flow should be verifiable without network calls. It was not requested in the BRD, but it keeps this mode testable on the same terms as the existing one.
