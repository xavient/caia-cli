# Business Requirements Document (BRD): Decommission the FueliX AI Analyzer — the Cisco API Check Becomes the Only Mode

## Document Control

| Field             | Value                                                        |
| ----------------- | ------------------------------------------------------------ |
| BRD ID            | BRD-004                                                      |
| Title             | Decommission the FueliX AI Analyzer (`caia` becomes the inventory-driven Cisco API check) |
| Author            | Ali Bahaloo / TELUS Digital                                  |
| Status            | Draft                                                        |
| Version           | 0.1.0                                                        |
| Created           | 2026-07-26                                                   |
| Last updated      | 2026-07-26                                                   |
| Related documents | Repo: https://github.com/xavient/caia-cli · BRD-003 (Inventory-Driven Vulnerability Check via the Cisco PSIRT API): `brds/003-api-inventory-check.md` · BRD-001 (Self-Update Mechanism): `brds/001-auto-updater.md` · BRD-002 (Self-Uninstall Command): `brds/002-uninstall.md` · Constitution: `.specify/memory/constitution.md` · Spec 006: `specs/006-api-inventory-check/spec.md` · Cisco PSIRT openVuln API: https://developer.cisco.com/docs/psirt/ |

## 1. Executive Summary

The tool ships two modes today: an advisory-driven analysis that asks a FueliX-hosted AI model to read one Cisco advisory and infer which firewalls it affects, and an inventory-driven check (`caia --api`, delivered by BRD-003) that asks Cisco's own PSIRT API, per device, which advisories apply. The second mode answers the more useful question, from the authoritative source, deterministically. This BRD retires the first one entirely. After this change there is exactly one mode: running `caia` checks the whole inventory against Cisco's published advisory data and writes the HTML impact report. The AI capability is removed root and branch — the FueliX client, the advisory-URL flow, the Excel report, the AI credential and its configuration prompts, every documentation claim of AI-driven or agentic analysis, and every constitutional rule that assumed an AI provider existed. The product is renamed **Cisco Advisory Impact Analyzer**, keeping the `caia` command and the `caia-cli` distribution unchanged, and the product version moves to **4.0.0** to mark the removal.

## 2. Business Context & Problem Statement

BRD-003 shipped a check that gets its verdicts from Cisco directly. That made the older AI-driven mode the weaker of the two on every axis that matters for a security decision, while the cost of keeping it is paid continuously.

- **Inference where an authority exists.** The AI mode reads an advisory's "Vulnerable Products" prose and infers version overlap against the inventory. Cisco publishes the per-platform, per-release answer — and the release that fixes it. Keeping an inferential path alongside an authoritative one invites the wrong one to be used, and leaves two differently-derived answers to reconcile when they disagree.
- **A per-person credential and a third-party dependency for no unique benefit.** Every user must obtain and configure a FueliX API key before the default command works at all. That is the first thing a new user hits, and it buys them a result the Cisco path produces without it.
- **Inventory context leaves the organisation.** The AI mode sends advisory text plus the inventory's model/type/version combinations to an external AI endpoint. The Cisco path sends strictly less — a derived family, platform, and release, never a firewall name. Removing the AI mode removes the larger disclosure entirely.
- **Double surface, permanently.** Two modes mean two credential sets, two report formats (`analysis_output_*.xlsx` and `impact_report_*.html`), two undecided labels (`Indeterminate` and `Needs review`), two documented setup paths, and a mode-comparison table a reader must work through before they can run anything. Roughly 25 FueliX references in `README.md` and 7 on the landing page exist only to serve the mode being retired.
- **The description is now wrong.** The product is presented as "Cisco Advisory Impact **Agent**" with the tagline "Agentic firewall impact analysis" and an "AI impact analysis" feature card. Once the AI path is gone, that misdescribes the tool to every reader — and for a security tool, overstating how the answer is reached is a trust problem, not a marketing one.
- **Governance is out of step.** Five separate clauses of the constitution — the standard-library principle, the conservative-analysis principle, the secrets/data-locality principle, the AI-provider and networking constraints, and the dry-run quality gate — are written around an AI provider. Until they are amended, the governing document and the product contradict each other, and every future feature's Constitution Check inherits that contradiction.

The cost of inaction is a tool that is harder to adopt than it needs to be, describes itself inaccurately, discloses more inventory data than its own capability requires, and carries a maintenance tax on every document and test for a mode nobody should choose.

## 3. Business Objectives & Goals

- **G1** — Make the deterministic, Cisco-sourced check the tool's single behaviour, reachable by typing `caia` with nothing else.
- **G2** — Remove the AI capability completely, so no run can contact an AI service, require an AI credential, or produce an AI-derived verdict.
- **G3** — Reduce what a new user must obtain and configure before their first successful run to one credential set: Cisco PSIRT API access.
- **G4** — Shrink the data the tool discloses externally to only what the Cisco check needs.
- **G5** — Make every user-facing description — command, documentation, landing page, package metadata, product name — an accurate account of a deterministic tool.
- **G6** — Bring the governing constitution back into agreement with the product, with no residual reference to an AI provider or an AI-derived determination.
- **G7** — Preserve the inventory-driven check's behaviour exactly: same verdicts, same report, same reasons, same exit statuses. Only the way it is invoked changes.
- **G8** — Leave no residue: no dead code, tests, sample files, automated checks, or documentation belonging to the retired mode.

## 4. Stakeholders & Users

| Stakeholder / user | Role in this product | What they need from it |
| ------------------ | -------------------- | ---------------------- |
| Security / network analyst | Primary user | One command that answers "what is my exposure?"; no AI key to obtain; no choice to make between two modes |
| Existing user of the advisory-driven mode | Affected user | To be told plainly that the mode is gone and what replaces it, rather than meeting a confusing error |
| Firewall / patching engineer | Downstream actor | The same HTML worklist they use today, unchanged by this removal |
| Team lead / security manager | Reviewer, reporting | Confidence that every verdict now comes from Cisco's published data, and an accurate description of the tool to pass on |
| IT / security review | Reviewer | Evidence that the external AI dependency and its data disclosure are gone, and that the credential surface has shrunk |
| Maintainers | Owners | A single-mode codebase, documentation set, and constitution with no dual-mode caveats to keep in sync |
| New user | Onboarding | A prerequisites list, install path, and first run with no AI service in it |

## 5. Scope

### 5.1 In Scope

- Making the inventory-driven Cisco API check the behaviour of `caia` invoked with no mode flag.
- Removing the advisory-driven analysis: the advisory/ERP URL flow, the AI assessment of advisory content, the downloading and retention of advisory CSAF files, and the Excel report it produced.
- Removing every command-line option that existed only to serve that mode — the mode selector, the advisory URL, and the two options controlling retention of downloaded CSAF files — and refusing any removed option with a clear, actionable message rather than a generic argument error.
- Removing the dry run entirely, including its preview of the checks that would be made, and removing the constitutional quality gate that requires user-facing changes to be exercisable through it. Every invocation therefore requires Cisco credentials and contacts Cisco.
- Correcting the description of every option that survives, so none of them describes the retired mode's behaviour.
- Removing the AI service credential and its related settings from configuration entirely: no prompt, no read, no honouring of an existing stored or environment value.
- Ensuring `caia --config` collects only the Cisco client identifier and client secret, preserving its existing verification behaviour.
- Renaming the product to **Cisco Advisory Impact Analyzer**, keeping the `caia` command, the `caia-cli` distribution name, and the repository name unchanged.
- Correcting every user-facing description — the startup banner's product name and slogan, the command help and its option descriptions, the interactive configuration screen, the message shown after uninstalling, the comments written into the per-user configuration file, `README.md`, `docs/index.html`, package metadata, and the sample environment file — to describe a deterministic, Cisco-data-driven tool with no AI claim.
- Adopting one canonical tagline and one canonical command description (given verbatim in BR-17) and using each one everywhere it appears, so the four copies of today's tagline cannot drift apart again.
- Redefining what counts as an unattended or flag-driven run wherever that was previously inferred from the presence of the advisory URL.
- Amending the constitution so that no principle, constraint, or quality gate refers to an AI provider, an AI-derived determination, the AI endpoint, or the Excel report.
- Removing the retired mode's tests, sample values, and clean-room install-test steps, and confirming the surviving suite passes.
- Bumping the product version to 4.0.0 and cutting the release through the project's existing release process.

### 5.2 Out of Scope

- Any change to how the inventory-driven check reaches its verdicts — matching, catalogues, quotas, verdict rules, reasons, or report content. That behaviour is fixed by BRD-003 and must survive untouched.
- Any new capability, output format, or flag. This is a removal, not a redesign.
- Re-introducing AI for the judgement Cisco's data cannot make (whether a vulnerable feature is enabled). Explicitly not replaced by anything.
- Migration tooling for users of the retired mode. User communication is handled directly by the product owner; the product's only obligation is a clear message on a retired flag.
- Renaming the `caia` command, the `caia-cli` distribution, or the GitHub repository. Only the product's descriptive name changes.
- Rewriting historical specs and BRDs (`specs/001`–`006`, `brds/001`–`003`). They are a record of decisions made at the time and stay as written.
- Removing the ability to read a working-folder `.env` for automation; only its AI variables go away.
- Changing the inventory format, its discovery, or the `output/` folder conventions.

## 6. User Journeys *(feeds the spec's prioritized user stories)*

### Journey 1 — One command, one answer (Priority: P1)

- **Actor:** Security / network analyst with their inventory in the working folder and Cisco credentials configured.
- **Trigger:** They run `caia`.
- **Outcome / value:** The fleet-wide impact report, with no mode to choose, no URL to supply, and no AI key to have obtained first.
- **Flow:**
  1. The analyst runs `caia` in the folder holding their inventory.
  2. The tool loads the inventory and reports how many devices it will assess.
  3. It asks Cisco which advisories apply to each distinct family / platform / release combination.
  4. It assigns every device Impacted, Not impacted, or Needs review.
  5. It writes a timestamped HTML report to the output folder and prints its location.
- **Acceptance:**
  - **Given** a valid inventory and configured Cisco credentials, **When** the analyst runs `caia` with no other flags, **Then** the inventory-driven check runs and a new timestamped HTML report is written and its path reported.
  - **Given** the same inventory and credentials, **When** the run completes, **Then** its verdicts, reasons, report content, and exit status are identical to what `caia --api` produced before this change.
  - **Given** any run, **When** it completes, **Then** no Excel report is produced, no advisory URL was requested or accepted, and no advisory CSAF file or temporary working folder was created.
  - **Given** a run, **When** its network activity is observed, **Then** it contacts only Cisco's advisory and token services and — unless suppressed — GitHub for the version check, and no AI service.
  - **Given** any option the product retains is supplied, **When** the tool runs, **Then** it behaves exactly as it does today for the inventory-driven check, and its description in the help matches what it actually does.
  - **Given** an interactive run on a version that is out of date, **When** the tool starts, **Then** the update offer behaves per a stated rule that no longer depends on an advisory URL having been supplied.

### Journey 2 — Set up with one credential set (Priority: P1)

- **Actor:** New user, or an existing user reconfiguring.
- **Trigger:** They run `caia --config`.
- **Outcome / value:** Setup asks only for the Cisco client identifier and secret. Nothing prompts for an AI key, and nothing about a previously-stored AI key affects their runs.
- **Flow:**
  1. The user runs `caia --config`.
  2. The tool prompts for the Cisco client identifier (visible) and the Cisco client secret (not echoed, with the existing capture confirmation).
  3. It verifies the credentials with Cisco, distinguishing a rejection from an unreachable service exactly as it does today.
  4. It saves the settings it still manages to the per-user configuration and reports where.
- **Acceptance:**
  - **Given** a fresh machine, **When** the user runs `caia --config`, **Then** they are prompted only for the Cisco client identifier and client secret, and never for an AI key, model, or endpoint.
  - **Given** a per-user configuration containing AI settings from an earlier version, **When** any command runs, **Then** those values are ignored and change nothing about the run.
  - **Given** that same configuration, **When** `caia --config` saves, **Then** the written file contains only the settings the product still manages, with its owner-only permissions and hand-editable format preserved.
  - **Given** an AI-related environment variable is set, **When** any command runs, **Then** it has no effect and no message references it.
  - **Given** Cisco rejects the credentials, or cannot be reached, **When** `caia --config` completes, **Then** it behaves exactly as it does today for each case.
  - **Given** a user who has never configured an AI key, **When** they run `caia`, **Then** the run proceeds on Cisco credentials alone and never refuses for a missing AI key.
  - **Given** the per-user configuration file is opened by hand, **When** its header comments are read, **Then** they document only the settings and environment overrides the product still honours, under the product's current name.
  - **Given** the user uninstalls the product, **When** it reports which saved settings were left behind, **Then** it names only credentials the product actually stores.
  - **Given** a non-interactive session, **When** the product is uninstalled with the unattended-confirmation option, **Then** it completes without a prompt exactly as it does today, and the option's description names the uninstall confirmation as the prompt it skips.

### Journey 3 — A retired option says so (Priority: P2)

- **Actor:** An existing user, or a script, still passing an option that belonged to the retired mode.
- **Trigger:** They run the tool with the mode selector, an advisory URL, or one of the CSAF-retention options.
- **Outcome / value:** An immediate, self-explanatory refusal — never a silent fall-through to a different behaviour, and never a bare "unrecognized argument" that leaves them guessing.
- **Flow:**
  1. The user runs the tool with a removed option.
  2. The tool refuses before doing any work, naming the option as removed.
  3. It states what the tool now does instead — `caia` checks the whole inventory against Cisco's published data.
  4. It exits non-zero.
- **Acceptance:**
  - **Given** the former mode selector is supplied, **When** the tool runs, **Then** it exits non-zero with a message naming the option as removed and stating that the product now performs that check by default, and no analysis runs.
  - **Given** the former advisory-URL option is supplied, **When** the tool runs, **Then** it exits non-zero with a message naming the option as removed and stating that the advisory-driven analysis no longer exists, and nothing is written and no advisory is fetched.
  - **Given** either CSAF-retention option is supplied, **When** the tool runs, **Then** it exits non-zero with a message naming the option as removed and stating that the product no longer downloads advisory files.
  - **Given** the dry-run option is supplied, **When** the tool runs, **Then** it exits non-zero with a message naming the option as removed, and no preview of the checks that would be made is produced.
  - **Given** any removed option is supplied, **When** the tool refuses, **Then** the message is distinguishable from a generic unknown-argument error and tells the user what to run instead.
  - **Given** the help is displayed, **When** the options are listed, **Then** no removed option appears, and no listed option's description refers to the retired mode.

### Journey 4 — The tool describes itself accurately (Priority: P2)

- **Actor:** A prospective or new user reading the landing page or README before installing.
- **Trigger:** They open `docs/index.html` or `README.md`, or run `caia --help`.
- **Outcome / value:** They learn what the tool actually is — a deterministic checker that reports Cisco's own published verdicts — under a name that does not imply AI, and a prerequisites list containing no AI service.
- **Flow:**
  1. The reader sees the product name and one-line description.
  2. They read the prerequisites and obtain Cisco PSIRT API credentials.
  3. They install, run `caia --config`, then `caia`.
  4. Nothing they read mentions an AI provider, an AI key, a second mode, or an Excel report.
- **Acceptance:**
  - **Given** any user-facing text — product name, command help, README, landing page, package metadata, sample environment file — **When** it is read, **Then** it contains no claim of AI-driven or agentic analysis and no reference to an AI provider.
  - **Given** the prerequisites, **When** a new user follows them, **Then** the only credential they are told to obtain is Cisco PSIRT API access.
  - **Given** the README and the landing page, **When** they are compared, **Then** their install, configure, run, and update instructions agree with each other and with the code.
  - **Given** the product name, **When** it appears anywhere, **Then** it is the agreed non-AI name and the `caia` command and `caia-cli` distribution are unchanged.
  - **Given** a returning user reads the documentation, **When** they look for the advisory-URL mode, **Then** they find a plain statement that it was removed and what replaces it.

### Journey 5 — Governance matches the product (Priority: P2)

- **Actor:** Maintainer or reviewer planning the next feature.
- **Trigger:** A feature enters `/speckit-plan` and its Constitution Check runs.
- **Outcome / value:** The constitution describes the tool that exists, so the check is meaningful rather than something to explain away.
- **Flow:**
  1. The constitution is amended to remove every AI-provider assumption.
  2. Its Sync Impact Report records what changed and why, and the version is bumped as a MAJOR amendment.
  3. The next feature's Constitution Check runs against rules that hold.
- **Acceptance:**
  - **Given** the amended constitution, **When** it is searched, **Then** no principle, constraint, or gate references an AI provider, an AI-derived determination, the AI endpoint, or the Excel report.
  - **Given** the conservative-analysis principle, **When** it is read after amendment, **Then** it still forbids presenting an undecidable device as safe and still requires positive confirmation from Cisco data before "not impacted", with a single undecided label.
  - **Given** the recorded network destinations, **When** they are read, **Then** they list only the destinations the tool still contacts.
  - **Given** the amendment, **When** it is committed, **Then** it carries an updated Sync Impact Report and a MAJOR version bump, and any dependent templates are confirmed aligned.

### Journey 6 — Nothing left behind (Priority: P3)

- **Actor:** Maintainer reviewing the change, and CI.
- **Trigger:** The pull request is opened.
- **Outcome / value:** The removal is complete, not partial — no dormant code that could be re-enabled by accident, no tests exercising a capability that no longer exists, no dependency retained for a reason that has gone.
- **Flow:**
  1. Every component belonging solely to the retired mode is deleted.
  2. Tests covering only the retired mode are removed; tests covering shared behaviour are retained and still pass.
  3. Sample files and the clean-room install test exercise only the surviving flows.
  4. Each remaining runtime dependency is confirmed still necessary.
- **Acceptance:**
  - **Given** the merged change, **When** the codebase is searched for the AI provider's name, **Then** it appears nowhere outside the historical `specs/` and `brds/` records.
  - **Given** the test suite, **When** it runs, **Then** it passes with no test referencing the retired mode.
  - **Given** the clean-room install test, **When** it runs end to end, **Then** every step it performs applies to the surviving tool.
  - **Given** the declared runtime dependencies, **When** they are reviewed, **Then** each is still required by surviving behaviour and any that is not has been removed.
  - **Given** the released version, **When** it is inspected, **Then** it is 4.0.0 and the tag, the committed version, and the version the installed tool reports agree.

## 7. Business Requirements

| ID    | Requirement                          | Priority |
| ----- | ------------------------------------ | -------- |
| BR-01 | Invoked with no mode flag, the product MUST perform the inventory-driven check against Cisco's published advisory data and write the HTML impact report — the behaviour previously reached only via `--api`. | P1 |
| BR-02 | The product MUST NOT offer any advisory-URL or Event-Response-driven analysis; that capability is removed, not hidden or deprecated. It MUST NOT download, retain, or create temporary storage for advisory CSAF files. | P1 |
| BR-03 | The product MUST NOT contact any AI service, and MUST NOT require, prompt for, read, or honour an AI service credential from any source — per-user configuration, environment variable, or working-folder `.env`. | P1 |
| BR-04 | The product MUST NOT produce a spreadsheet report; the single output of a run is the timestamped, self-contained HTML impact report. | P1 |
| BR-05 | The verdicts, reasons, report content, progress output, and exit statuses of the inventory-driven check MUST be unchanged by this decommission; only the way it is invoked changes. | P1 |
| BR-06 | Every option belonging to the retired mode MUST be removed and MUST NOT appear in the product's help: the mode selector (`--api`), the advisory URL (`--url`), the two CSAF-retention options (`--keep-temp`, `--no-keep-temp`), and the dry run (`--dry-run`). | P1 |
| BR-07 | The dry-run capability MUST be removed outright rather than restated for the surviving check: the product MUST NOT offer any way to preview the checks it would make without performing them. Every invocation consequently requires Cisco credentials and contacts Cisco, and the product MUST continue to refuse clearly and before any request when those credentials are absent. | P1 |
| BR-08 | Supplying a removed option MUST cause the product to refuse before performing any work, exit non-zero, name the option as removed, and state what the product does instead — distinguishably from a generic unknown-argument error. | P1 |
| BR-09 | Every option the product retains — including those selecting the inventory, its sheet and the output folder, and those covering unattended confirmation, configuration, version, update, uninstall, and update-check suppression — MUST keep its current behaviour, and every retained option's description MUST state what that option actually does under the surviving check, with no reference to an AI call, an advisory URL, or downloaded advisory files. | P1 |
| BR-10 | The unattended-confirmation option (`--yes`, `-y`) MUST be retained with its behaviour intact, so uninstalling without a prompt in a non-interactive session remains possible as defined by BRD-002. Its description MUST be narrowed to state that it skips the uninstall confirmation, which is the only prompt it governs once the retired mode's confirmation is gone. | P1 |
| BR-11 | Where the product previously inferred that a run was flag-driven or unattended from the presence of an advisory URL, it MUST adopt a stated replacement rule, and that rule MUST be documented in the option's description where it is user-visible. | P2 |
| BR-12 | The interactive configuration command MUST prompt only for the Cisco client identifier and the Cisco client secret, and MUST NOT prompt for an AI key, model, or endpoint. | P1 |
| BR-13 | The interactive configuration command MUST preserve its existing behaviour for Cisco credentials: visible identifier prompt, non-echoing secret prompt with capture confirmation, skippable prompts, retention of an existing value on empty input, verification with Cisco before saving, and the distinction between a rejection and an unreachable service. | P1 |
| BR-14 | When configuration is saved, the resulting per-user configuration file MUST contain only settings the product still manages, so obsolete AI settings do not persist; the file MUST retain its owner-only protection and remain hand-editable, and encountering obsolete values MUST NOT produce an error. | P2 |
| BR-15 | The product MUST be presented under a name that does not imply AI or agentic behaviour, while the `caia` command, the `caia-cli` distribution name, and the repository name remain unchanged. | P1 |
| BR-16 | Every user-facing description — product name, command help, README, landing page, package metadata, sample environment file, and in-product text — MUST describe the product as producing deterministic verdicts from Cisco's published advisory data, and MUST contain no claim of AI-driven or agentic analysis and no reference to an AI provider. | P1 |
| BR-17 | The product's tagline and its one-line command description MUST be the agreed copy below, and each MUST be used verbatim wherever it appears so the two strings cannot drift apart again. Tagline: **Fleet-wide firewall impact analysis, straight from Cisco** — the single canonical string for the startup banner, the package metadata, the README tagline, and the landing page, carrying the ` · TELUS Digital` attribution on the surfaces that already include it. One-line description: **Checks every firewall in your inventory against Cisco's published advisory data, and writes an HTML impact report.** Neither string may characterise the result as a binary affected/unaffected answer, since the product returns three verdicts. | P1 |
| BR-18 | Documentation MUST list Cisco PSIRT API credentials as the only credential a user obtains, and MUST NOT list an AI service key among the prerequisites, the configuration steps, or the troubleshooting guidance. | P1 |
| BR-19 | The README and the landing page MUST remain consistent with each other and with the product — one mode, one report, one credential set, and the current set of network destinations — within the same change. | P1 |
| BR-20 | Documentation MUST state plainly that the advisory-URL mode has been removed and what a returning user should run instead. | P2 |
| BR-21 | The project constitution MUST be amended so that no principle, constraint, or quality gate references an AI provider, an AI-derived determination, the AI endpoint, or the spreadsheet report. The quality gate requiring user-facing changes to be exercisable through a dry run MUST be deleted rather than reworded, since the capability it depends on is removed, and any illustrative list of command-line options in the principles MUST cite only options that still exist. | P1 |
| BR-22 | The amended constitution MUST retain the conservative-analysis principle in substance: an undecidable device MUST never be presented as safe, "not impacted" MUST rest on positive confirmation from Cisco's published data, every determination MUST be traceable to that data, and a single unambiguous undecided label MUST be used. | P1 |
| BR-23 | The amended constitution MUST record only the network destinations the product still contacts, and MUST retain the rule that the product sends Cisco only the derived product family, hardware platform, and software release — never a firewall name or other inventory identifier. | P1 |
| BR-24 | The constitutional amendment MUST carry an updated Sync Impact Report, MUST bump the constitution's own version as a MAJOR amendment, and MUST confirm the dependent Spec Kit templates remain aligned. | P1 |
| BR-25 | No component, sample file, automated test, or clean-room install check may retain a dependency on the removed capability, and the surviving test suite MUST pass. | P1 |
| BR-26 | A completed run MUST demonstrably contact only Cisco's advisory and token services and — unless suppressed — the version-check service, with no request to any AI endpoint. | P1 |
| BR-27 | The clean-room install test MUST exercise only surviving flows, including a run invoked with no mode flag and a refusal when credentials are absent. | P2 |
| BR-28 | The sample environment file MUST document only the variables the product still honours. | P2 |
| BR-29 | Each declared runtime dependency MUST be confirmed still required by surviving behaviour, and any dependency retained solely for the removed capability MUST be removed. | P2 |
| BR-30 | The product version MUST be raised to 4.0.0, reflecting the removal of documented options and a documented mode, and released through the project's existing tag-and-release process. | P1 |
| BR-31 | Historical specification and BRD records MUST be left as written; correcting the product's description MUST NOT involve rewriting the record of past decisions. | P3 |

## 8. Success Metrics & Measurable Outcomes

- **SC-01** — A user with Cisco credentials configured obtains a complete impact report by typing one command with no flags.
- **SC-02** — A new user reaches their first successful run having obtained exactly one credential set.
- **SC-03** — 100% of runs produce verdicts, reasons, and report content identical to what the previous `--api` mode produced for the same inventory and credentials.
- **SC-04** — 0 requests to any AI endpoint across any run, in any mode of invocation, including with AI environment variables set.
- **SC-05** — 0 occurrences of the AI provider's name in the product, its documentation, its samples, its tests, and its governing constitution, outside the historical `specs/` and `brds/` records.
- **SC-06** — 100% of invocations using a removed option are refused before any work is done, with a message that names the option and states what to run instead.
- **SC-07** — A user whose stored configuration or environment still carries AI settings sees no change in behaviour and no error attributable to them.
- **SC-08** — 0 references to an AI service key remain in the prerequisites, configuration steps, or troubleshooting guidance of either the README or the landing page, and their instructions agree with each other and with the product.
- **SC-09** — The constitution's Constitution Check can be answered affirmatively for the product as shipped, with no gate requiring an exception or explanation.
- **SC-10** — The test suite passes with no test exercising the removed capability, and the clean-room install test completes end to end.
- **SC-11** — The released version is 4.0.0, and the committed version, the git tag, and the version the installed tool reports all agree.
- **SC-12** — The volume of user-facing documentation needed to explain how to run the tool is measurably smaller, with no mode-comparison decision left for the reader to make.

## 9. Assumptions

- Users of the retired advisory-driven mode are known to the product owner and will be told directly; the product's only obligation to them is a clear refusal message and an accurate document.
- Nobody depends on the spreadsheet report as a machine-readable artifact for downstream tooling; the HTML report is the accepted output.
- The inventory-driven check as delivered by BRD-003 is fit for purpose as the tool's sole behaviour, and its known coverage limits (per-family advisory publication cut-offs; verdicts that do not account for whether a vulnerable feature is enabled) remain acceptable and disclosed.
- Reading the inventory spreadsheet remains necessary, so the spreadsheet-reading dependency stays even though the spreadsheet-writing capability goes.
- Working-folder `.env` support stays for automation convenience; only its AI variables disappear.
- Obsolete settings left in an existing per-user configuration file are harmless once nothing reads them, so no migration step or cleanup command is required — the next save simply stops carrying them forward.
- Retaining `caia`, `caia-cli`, and the repository name means no user's install, PATH, scripts, or bookmarks break on the rename; only the descriptive product name changes.
- The GitHub repository description and any external listing of the product are updated by the product owner outside this change.
- Removing a documented mode and two documented options is a breaking change under semantic versioning, making 4.0.0 the correct product version.
- Removing an AI-provider assumption from a principle, and removing a named constraint, is a backward-incompatible redefinition under the constitution's own amendment rules, making a MAJOR constitutional bump correct.

## 10. Constraints

- The inventory-driven check's behaviour is fixed: this change may not alter its verdicts, reasons, report, or exit statuses. Any observable difference is a defect, not an improvement.
- The conservative-analysis posture is non-negotiable and survives the removal intact: no undecidable device may ever be presented as safe.
- Credential handling must keep its current posture — per-user storage outside any working folder, owner-only where the OS supports it, never printed, logged, or written into a report or filename.
- The product must behave identically on macOS, Windows, and Linux.
- The minimal-dependency posture applies in reverse here: a dependency that survives must still be justified by surviving behaviour.
- Documentation consistency is a merge gate: the README and the landing page must be corrected in the same change as the code.
- The constitutional amendment must be in place before the implementation's Constitution Check can pass, so it precedes or accompanies planning rather than following implementation.
- The change must reach `main` through a pull request from its own spec branch, per the project's branching rules.
- Reports written by earlier versions must remain readable and must not be touched.

## 11. Dependencies

- **Input** — The constitutional amendment (`/speckit-constitution`), which must land before `/speckit-plan`'s Constitution Check can be answered honestly. This is the one ordering dependency in the change.
- **Input** — BRD-003 and spec 006, which define the behaviour being promoted to the product's only behaviour; this BRD inherits their requirements rather than restating them.
- **Input** — Cisco's PSIRT advisory service and its authentication service, now the product's only source of verdicts and its only analysis-time external dependency.
- **Input** — The user's Cisco API credentials, captured through the interactive configuration command.
- **Output** — The corrected `README.md` and `docs/index.html`, which the Documentation quality gate requires to stay mutually consistent.
- **Output** — A 4.0.0 release cut through the existing tag-and-release process.
- **Related** — The version-check and self-update capability (BRD-001) and the self-uninstall capability (BRD-002), which are untouched but share the command surface and must keep working after the parser changes.
- **Related** — The clean-room install test, which currently exercises the retired mode and must be reduced to surviving flows.
- **External** — The product owner's direct communication to existing users of the retired mode, and any update to the repository's public description.

## 12. Risks & Mitigations

| Risk   | Impact | Likelihood | Mitigation |
| ------ | ------ | ---------- | ---------- |
| Removing the shared parser and configuration plumbing changes the surviving check's behaviour without anyone noticing | H | M | Treat behavioural equivalence as an explicit acceptance criterion (BR-05, SC-03); keep the existing inventory-driven test suite as the regression guard and require it to pass unmodified in substance |
| An existing script runs `caia --api` and, on the new version, silently does something different or fails opaquely | M | H | Refuse removed options explicitly with a named, actionable message rather than relying on a generic argument error (BR-08, SC-06) |
| A partial removal leaves dormant AI code or configuration that can be re-entered by an unusual invocation | H | L | Delete rather than disable; assert absence by search across product, docs, samples, and tests (BR-25, SC-05) |
| Stored or environment AI settings on existing machines cause an error, a stale prompt, or unexpected behaviour after upgrade | M | M | Ignore obsolete values entirely and stop carrying them forward on the next save; never error on their presence (BR-03, BR-14, SC-07) |
| The constitution is amended too late, so the implementation is planned and reviewed against rules the product no longer satisfies | M | M | Sequence the amendment as a prerequisite of planning and record it as the change's only ordering dependency (BR-21, Section 11) |
| The conservative-analysis principle is weakened while editing the AI wording out of it | H | L | State its substance as a requirement in its own right so the amendment is checked against it, not just for what it removes (BR-22) |
| Documentation is corrected in one place but not the other, leaving contradictory instructions | M | M | Existing Documentation gate applies: README and landing page corrected in the same change and checked against each other (BR-19) |
| The rename ripples further than intended and breaks an install path, a script, or a link | M | L | Change only the descriptive product name; explicitly hold the command, distribution name, and repository name fixed (BR-15) |
| A user upgrades expecting the advisory-URL mode for an advisory older than Cisco's data cut-off and finds no substitute | M | M | Accepted and deliberate: state the removal and Cisco's coverage limits plainly so the gap is visible rather than discovered mid-incident (BR-20, and the report's existing coverage disclosure) |
| A dependency is dropped as "AI-only" when surviving behaviour still needs it, breaking installs | M | L | Require each dependency to be re-justified against surviving behaviour rather than removed by association (BR-29) |
| The clean-room install test is left asserting the retired mode and fails or, worse, is quietly skipped | L | M | Reduce it to surviving flows as part of the same change and run it end to end (BR-27, SC-10) |
| Removing the dry run leaves no way to exercise the product end to end without Cisco credentials, narrowing what the clean-room install test and any offline check can prove | M | H | Accepted as a deliberate consequence of the removal (BR-07): the credential-refusal path, inventory loading and its errors, and the unit test suite remain the credential-free coverage, and the install test is reduced to those |
| A user validating a new or corrected inventory has no preview, so they spend Cisco request quota on a run made only to test the file | L | M | Accepted: a malformed or undiscoverable inventory still fails before any request is made, and repeated checks of a valid inventory collapse to the same small set of requests |

## 13. Open Questions

- What replaces "an advisory URL was supplied" as the test for a flag-driven or unattended run, which currently governs whether the start-of-run update offer appears? (Leaning: rely on the interactive-terminal check alone.)
- Should the refusal for a removed option use the product's existing argument-error exit status, or a distinct status so automation can tell "you used a retired option" from "you mistyped an option"?
- Should the obsolete settings in an existing per-user configuration file be dropped only when the user next saves configuration, or actively pruned on first run of the new version? (Leaning: only on save — the file is the user's, and a silent rewrite on an ordinary run is surprising.)
- Where should the "this mode was removed, run `caia` instead" note live so a returning user actually meets it — the README, the release notes, or both?
- Now that only one mode remains, is working-folder `.env` support still earning its dependency, or should automation rely on environment variables alone?
- The report's own heading is already "Cisco Advisory Impact Report" — no AI claim and no "Agent" — so it needs no change. Confirm that it stays as written rather than tracking the product's new name.

_Resolved during BRD review:_ the product is renamed **Cisco Advisory Impact Analyzer**, retaining `caia`, `caia-cli`, and the repository name (BR-15); the mode selector, the advisory URL, both CSAF-retention options, and the dry run are **removed outright** rather than kept as deprecated aliases (BR-06); the dry run is removed as a **capability**, not merely renamed, taking the constitution's dry-run quality gate with it and accepting that every invocation now needs credentials and contacts Cisco (BR-07, BR-21); the unattended-confirmation option is **kept** — it belongs to BRD-002's uninstall, not to the retired mode — with its description narrowed to the uninstall confirmation it actually governs (BR-10); AI settings are **no longer read from any source** and configuration **no longer prompts for them**, with obsolete values simply not carried forward on the next save (BR-03, BR-12, BR-14); the **constitution is amended in scope of this change** so that no rule references an AI provider (BR-21); the product version moves to **4.0.0** (BR-30); and the tagline and one-line description are settled as the agreed copy in BR-17, deliberately framed inventory-first and around Cisco as the source of truth, since the product's framing flipped from "given this advisory, which firewalls?" to "given my fleet, what does Cisco list against it?" (BR-17).

## 14. Glossary

| Term | Definition |
| ---- | ---------- |
| `caia` | The command the product installs on the user's PATH; unchanged by this BRD. After this change, running it with no mode flag performs the inventory-driven check. |
| `caia-cli` | The distribution name the product is installed from; unchanged by this BRD. |
| Cisco Advisory Impact Analyzer | The product's name after this change, replacing "Cisco Advisory Impact Agent" so the name no longer implies AI or agentic behaviour. |
| Advisory-driven mode | The behaviour being retired: given an advisory or Event Response link, an AI model read the advisory and inferred which inventory firewalls were affected, producing a spreadsheet report. |
| Inventory-driven check | The behaviour delivered by BRD-003 and, after this change, the product's only behaviour: every inventory device is checked against Cisco's published advisory data and given a verdict. |
| AI service credential | The per-user key the retired mode required to reach its AI provider. Removed entirely: no longer prompted for, stored, read, or honoured. |
| Per-user configuration | The stored credentials and settings kept in an OS-appropriate per-user location outside any working folder, so a run from any folder finds them. |
| Impacted / Not impacted / Needs review | The three verdicts the surviving check assigns, unchanged by this BRD. "Needs review" is the single undecided label after the retired mode's "Indeterminate" disappears with it. |
| Impact report | The timestamped, self-contained HTML file the surviving check writes into the output folder — after this change, the product's only report. |
| Spreadsheet report | The timestamped Excel file the retired mode produced. Removed. |
| CSAF file | The machine-readable form of a Cisco advisory that the retired mode downloaded, saved to a temporary folder, and fed to the AI model. The surviving check never downloads one, so the options that controlled retaining or deleting them go with the mode. |
| Dry run | An invocation that resolved every inventory device to the question that would be asked of Cisco and reported it, without contacting Cisco and without writing a report. Removed by this BRD along with the constitutional quality gate built on it; after this change every invocation requires credentials and contacts Cisco. |
| Startup banner | The splash printed on an interactive terminal, carrying the wordmark, the product name, and the slogan. Both the name and the slogan currently assert agentic AI analysis. |
| Flag-driven run | A run whose inputs are all supplied as options rather than prompted for. The product currently infers this from the presence of an advisory URL, which disappears with the retired mode. |
| Constitution | The project's governing document, whose principles and gates every feature is checked against during planning. Amended by this change. |
| Sync Impact Report | The record at the head of the constitution describing what a given amendment changed, why, and how the version was bumped. |
| Constitution Check | The gate in the planning workflow that verifies a proposed feature complies with the constitution's principles. |
| Breaking change | A change that removes or alters documented behaviour users may depend on — here, the removal of a mode and two options — requiring a major version increment. |
