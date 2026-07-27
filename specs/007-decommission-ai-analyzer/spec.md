# Feature Specification: Decommission the FueliX AI Analyzer

**Feature Branch**: `007-decommission-ai-analyzer`

**Created**: 2026-07-26

**Status**: Draft

**Input**: User description: "BRD-004 — Decommission the FueliX AI Analyzer: the Cisco API check becomes the only mode (`brds/004-decommission-fuelix-ai-analyzer.md`)"

## Clarifications

### Session 2026-07-26

- Q: When a removed option is combined with a management option (`--help`, `--version`, `--update`, `--uninstall`, `--config`), which wins? → A: Removed options are checked first and refuse regardless of what else is on the command line, so a stale option can never silently trigger an unintended action.
- Q: Should a removed option exit with a distinct status so automation can tell it from a mistyped option? → A: No — reuse the existing argument-error status (`2`), since a removed option is an argument error; the message names the option for anything that needs to distinguish the two.
- Q: What replaces "an advisory URL was supplied" as the test for skipping the start-of-run update offer? → A: The interactive-terminal check alone — an interactive run always gets the offer, a non-interactive run never does, and `--no-update-check` / the environment variable remain the explicit opt-outs.
- Q: SC-012 said documentation would be "measurably shorter" without naming a metric. What should it measure? → A: A structural claim rather than a size one — each document presents exactly one way to run the tool, with no mode-comparison table, no mode-selection decision, and no second report format described.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Run the check with one command (Priority: P1)

A security analyst puts their firewall inventory in a folder, types `caia`, and gets back the fleet-wide HTML impact report. There is no mode to choose, no advisory link to supply, and no AI service key to have obtained first. The behaviour previously reached only by adding `--api` is now simply what the tool does.

**Why this priority**: This is the feature. Everything else in this spec supports, documents, or cleans up after it. Without it there is no change.

**Independent Test**: Run `caia` with a valid inventory and configured Cisco credentials in a folder, and confirm a timestamped HTML report appears in `output/` with the same content the previous `--api` run produced for the same inputs. Delivers the whole value of the change on its own.

**Acceptance Scenarios**:

1. **Given** a valid inventory in the working folder and configured Cisco credentials, **When** the analyst runs `caia` with no other options, **Then** the inventory-driven check runs and a new timestamped HTML report is written to the output folder and its path is printed.
2. **Given** the same inventory and credentials, **When** the run completes, **Then** every device's verdict, reason, advisory list, the report's content, the printed progress, and the process exit status are identical to what `caia --api` produced before this change.
3. **Given** any run, **When** it completes, **Then** no spreadsheet report is produced, no advisory URL is requested or accepted, and no advisory CSAF file or temporary working folder is created.
4. **Given** any run, **When** its outbound network activity is observed, **Then** it reaches only Cisco's advisory and token services and — unless suppressed — the version-check service, and no AI service.
5. **Given** no Cisco credentials are configured, **When** the analyst runs `caia`, **Then** it refuses before making any request, names which credential is missing, and directs the user to `caia --config`.
6. **Given** any option the product retains is supplied, **When** the tool runs, **Then** that option behaves exactly as it does today for the inventory-driven check, and its description in the help matches what it actually does.
7. **Given** an interactive session on an out-of-date version, **When** the analyst runs `caia` with any combination of analysis options, **Then** the start-of-run update offer appears; **and given** the same in a non-interactive session, **Then** it does not.

---

### User Story 2 - Set up with one credential set (Priority: P1)

A new user runs `caia --config` and is asked only for their Cisco client identifier and client secret. Nothing prompts for an AI key. A user upgrading from an earlier version, whose stored configuration still holds AI settings, sees those values quietly stop mattering rather than causing an error or a stale prompt.

**Why this priority**: Configuration is the first thing every user touches, and the AI key is currently the first obstacle a new user hits. Halving the credential surface is a large part of the change's value and is testable on its own, independent of whether the run itself has been simplified yet.

**Independent Test**: Run `caia --config` on a machine with a pre-existing configuration containing AI settings; confirm only Cisco values are prompted, the saved file afterwards carries only managed settings with owner-only permissions, and a run is unaffected by AI values left in the environment.

**Acceptance Scenarios**:

1. **Given** a fresh machine, **When** the user runs `caia --config`, **Then** they are prompted only for the Cisco client identifier and the Cisco client secret, and never for an AI key, model, or endpoint.
2. **Given** a per-user configuration containing AI settings written by an earlier version, **When** any command runs, **Then** those values are ignored, nothing about the run changes, and no error or warning references them.
3. **Given** that same configuration, **When** `caia --config` saves, **Then** the written file contains only the settings the product still manages, and retains its owner-only permissions and hand-editable format.
4. **Given** an AI-related environment variable is set in the shell or present in a working-folder `.env`, **When** any command runs, **Then** it has no effect on behaviour and no message references it.
5. **Given** Cisco rejects the credentials, or cannot be reached to verify them, **When** `caia --config` completes, **Then** it behaves exactly as it does today for each case — a rejection shows Cisco's reason and does not save, and an unreachable service is distinguished from a rejection and may be saved unverified.
6. **Given** the per-user configuration file is opened by hand, **When** its header comments are read, **Then** they document only the settings and environment overrides the product still honours, under the product's current name.
7. **Given** the user uninstalls the product, **When** it reports which saved settings were left behind, **Then** it names only credentials the product actually stores.
8. **Given** a non-interactive session, **When** the product is uninstalled with the unattended-confirmation option, **Then** it completes without a prompt exactly as it does today.

---

### User Story 3 - A retired option says so (Priority: P2)

A user or a script still passes an option that belonged to the retired mode. Instead of a bare "unrecognized argument", they get a refusal that names the option as removed and says what the tool does now.

**Why this priority**: It protects everyone who already uses the tool from a confusing failure, but the product is correct without it — the options are gone either way. It is a quality-of-transition story, not a capability.

**Independent Test**: Run the tool with each removed option in turn and confirm each produces a non-zero exit, a message naming that option as removed, and no analysis, no report, and no outbound request.

**Acceptance Scenarios**:

1. **Given** the former mode selector (`--api`) is supplied, **When** the tool runs, **Then** it exits non-zero with a message naming the option as removed and stating that the product now performs that check by default, and no analysis runs.
2. **Given** the former advisory-URL option (`--url`) is supplied, **When** the tool runs, **Then** it exits non-zero with a message naming the option as removed and stating that the advisory-driven analysis no longer exists, and nothing is written and no advisory is fetched.
3. **Given** either CSAF-retention option (`--keep-temp`, `--no-keep-temp`) is supplied, **When** the tool runs, **Then** it exits non-zero with a message naming the option as removed and stating that the product no longer downloads advisory files.
4. **Given** the dry-run option (`--dry-run`) is supplied, **When** the tool runs, **Then** it exits non-zero with a message naming the option as removed, and no preview of the checks that would be made is produced.
5. **Given** any removed option is supplied, **When** the tool refuses, **Then** the message is distinguishable from a generic unknown-argument error and tells the user what to run instead.
6. **Given** a removed option is supplied alongside valid options, **When** the tool runs, **Then** it refuses on the removed option before loading the inventory or contacting anything.
7. **Given** an unrecognised option that merely resembles a removed one is supplied, **When** the tool runs, **Then** it produces the ordinary unknown-argument error rather than the removal message.
8. **Given** a removed option is supplied alongside any management option, **When** the tool runs, **Then** it refuses on the removed option and performs no management action — in particular `caia --uninstall --dry-run` refuses and does not uninstall.
9. **Given** the help is displayed, **When** the options are listed, **Then** no removed option appears, and no listed option's description refers to the retired mode.

---

### User Story 4 - The tool describes itself accurately (Priority: P2)

A prospective user reads the landing page or the README, or runs `caia --help`, and learns what the tool actually is: a deterministic checker that reports Cisco's own published verdicts, under a name that does not imply AI, with a prerequisites list containing no AI service.

**Why this priority**: For a security tool, overstating how an answer is reached is a trust problem. It is separable from the code change and testable on its own, but the code change is what makes it true.

**Independent Test**: Search every user-facing surface — product name, banner, help text, README, landing page, package metadata, sample environment file — for any AI claim or AI-provider reference, and confirm the prerequisites name only Cisco credentials.

**Acceptance Scenarios**:

1. **Given** any user-facing text, **When** it is read, **Then** it contains no claim of AI-driven or agentic analysis and no reference to an AI provider.
2. **Given** the prerequisites in either document, **When** a new user follows them, **Then** the only credential they are told to obtain is Cisco PSIRT API access.
3. **Given** the README and the landing page, **When** their install, configure, run, and update instructions are compared, **Then** they agree with each other and with the product's actual behaviour.
4. **Given** the product name appears anywhere, **When** it is read, **Then** it is "Cisco Advisory Impact Analyzer", while the `caia` command, the `caia-cli` distribution, and the repository name are unchanged.
5. **Given** the startup banner is shown on an interactive terminal, **When** it is read, **Then** it carries the current product name and the canonical tagline, and the banner still renders correctly with colour disabled and stays suppressed when not attached to a terminal.
6. **Given** a returning user reads the documentation, **When** they look for the advisory-URL mode, **Then** they find a plain statement that it was removed and what replaces it.

---

### User Story 5 - Governance matches the product (Priority: P2)

A maintainer planning the next feature finds that the project's constitution describes the tool that exists, so its Constitution Check is a meaningful gate rather than something to explain away.

**Why this priority**: It unblocks all future planning and is a prerequisite of this feature's own plan, but it governs the work rather than being the work.

**Independent Test**: Search the constitution for any AI-provider assumption and confirm none remains, that the conservative-analysis rules survive intact, and that the recorded network destinations match what the tool contacts.

**Acceptance Scenarios**:

1. **Given** the amended constitution, **When** it is searched, **Then** no principle, constraint, or quality gate references an AI provider, an AI-derived determination, the AI endpoint, or the spreadsheet report.
2. **Given** the conservative-analysis principle, **When** it is read after amendment, **Then** it still forbids presenting an undecidable device as safe, still requires positive confirmation from Cisco's data before "not impacted", and uses a single undecided label.
3. **Given** the quality gate requiring changes to be exercisable through a dry run, **When** the amended constitution is read, **Then** that gate has been deleted rather than reworded, because the capability it depended on is removed.
4. **Given** any illustrative list of command-line options in the principles, **When** it is read, **Then** it cites only options that still exist.
5. **Given** the recorded network destinations, **When** they are read, **Then** they list only the destinations the tool still contacts.
6. **Given** the amendment, **When** it is committed, **Then** it carries an updated Sync Impact Report, a MAJOR version bump, and confirmation that the dependent templates remain aligned.

---

### User Story 6 - Nothing left behind (Priority: P3)

A maintainer reviewing the change finds the removal is complete rather than partial: no dormant code that could be re-enabled by accident, no tests exercising a capability that no longer exists, no dependency retained for a reason that has gone.

**Why this priority**: The product is already correct for users once the earlier stories land. This protects the codebase from carrying a retired mode as latent weight, which is a maintainer concern rather than a user-visible one.

**Independent Test**: Search the codebase, samples, tests, and automated checks for the retired capability, and run the full test suite and the clean-room install test.

**Acceptance Scenarios**:

1. **Given** the completed change, **When** the codebase is searched for the AI provider's name, **Then** it appears nowhere outside the historical `specs/` and `brds/` records and the constitution's amendment history.
2. **Given** the test suite, **When** it runs, **Then** it passes with no test referencing the retired mode.
3. **Given** the clean-room install test, **When** it runs end to end, **Then** every step it performs applies to the surviving tool.
4. **Given** the declared runtime dependencies, **When** they are reviewed, **Then** each is still required by surviving behaviour and any that is not has been removed.
5. **Given** the released version, **When** it is inspected, **Then** it is 4.0.0 and the committed version, the git tag, and the version the installed tool reports agree.

---

### Edge Cases

- **A configuration holding only obsolete settings**: a per-user file that contains AI values and no Cisco credentials. The run must refuse for missing Cisco credentials without mentioning the obsolete values, and the uninstall message must not claim to have preserved settings the product no longer manages.
- **Obsolete values in the environment or a working-folder `.env`**: AI variables set in the shell, or present in a `.env` that is still loaded for automation. They must be inert — no effect, no message, no error.
- **A removed option combined with valid options**: refusal must happen before the inventory is loaded or any request is made, so a removed option can never partially run.
- **A removed option combined with a management option** (`--version`, `--update`, `--uninstall`, `--config`, `--help`): the removed option wins and the command refuses. Notably `caia --uninstall --dry-run` must refuse rather than uninstall, since a script author who wrote `--dry-run` there plausibly meant "rehearse this".
- **An option that resembles a removed one** (for example a misspelling): must produce the ordinary unknown-argument error, not the "this was removed" message, so the removal notice stays meaningful.
- **A terminal narrower than the banner's tagline**: the banner must still render sensibly, as it does today.
- **A configuration saved by an older version, then read but never re-saved**: obsolete lines remain in the file indefinitely and must stay harmless; they are dropped only when the user next saves.
- **An inventory that is empty, malformed, or undiscoverable**: must fail exactly as it does today, before any request is made — this is now the only pre-request validation the user gets.
- **A user skipping both Cisco prompts during configuration**: setup must still complete, and the next run must refuse with a message naming what is missing.
- **A run interrupted with Ctrl+C**: must still exit 130 with no traceback.

## Requirements *(mandatory)*

### Functional Requirements

#### Single surviving mode

- **FR-001**: System MUST, when invoked with no mode option, perform the inventory-driven check against Cisco's published advisory data and write the HTML impact report — the behaviour previously reached only via `--api`.
- **FR-002**: System MUST NOT offer any advisory-URL or Event-Response-driven analysis; the capability is removed rather than hidden or deprecated.
- **FR-003**: System MUST NOT download, retain, or create temporary storage for advisory CSAF files.
- **FR-004**: System MUST NOT contact any AI service, and MUST NOT require, prompt for, read, or honour an AI service credential from any source — per-user configuration, environment variable, or working-folder `.env`.
- **FR-005**: System MUST NOT produce a spreadsheet report; the single output of a run is the timestamped, self-contained HTML impact report.
- **FR-006**: System MUST preserve the inventory-driven check's verdicts, reasons, advisory detail, report content, progress output, and exit statuses exactly; only the way the check is invoked changes.
- **FR-007**: System MUST refuse to run, before making any request, when Cisco credentials are absent, naming what is missing and directing the user to the configuration command.

#### Command-line surface

- **FR-008**: System MUST remove every option belonging to the retired mode, and none MUST appear in the help: `--api`, `--url`, `--keep-temp`, `--no-keep-temp`, and `--dry-run`.
- **FR-009**: System MUST remove the dry-run capability outright rather than restating it for the surviving check: no option may preview the checks that would be made without performing them. Every invocation consequently requires credentials and contacts Cisco.
- **FR-010**: System MUST, when a removed option is supplied, refuse before performing any work, exit with the same status it already uses for an argument error, name the option as removed, and state what the product does instead, in a form distinguishable from a generic unknown-argument error. No new exit status is introduced; the message is what lets automation tell a retired option from a mistyped one.
- **FR-011**: The check for removed options MUST take precedence over every other option, including the management options (`--help`, `--version`, `--update`, `--uninstall`, `--config`). A command line carrying a removed option MUST refuse and do nothing else, so a stale option can never silently trigger an action the user did not intend.
- **FR-012**: System MUST continue to produce the ordinary unknown-argument error for an unrecognised option that is not one of the removed options.
- **FR-013**: System MUST keep the current behaviour of every retained option, and every retained option's description MUST state what that option actually does under the surviving check, with no reference to an AI call, an advisory URL, or downloaded advisory files.
- **FR-014**: System MUST retain the unattended-confirmation option (`--yes`, `-y`) with its behaviour intact, so uninstalling without a prompt in a non-interactive session remains possible, and MUST narrow its description to the uninstall confirmation, which is the only prompt it governs.
- **FR-015**: System MUST decide whether to make the start-of-run update offer on the interactive-terminal check alone, replacing the withdrawn inference that a run is flag-driven because an advisory URL was supplied. An interactive run MUST receive the offer regardless of which analysis options were supplied; a non-interactive run MUST NOT. The existing explicit opt-outs — the update-check suppression option and its environment variable — MUST continue to work unchanged.

#### Configuration

- **FR-016**: The configuration command MUST prompt only for the Cisco client identifier and the Cisco client secret, and MUST NOT prompt for an AI key, model, or endpoint.
- **FR-017**: The configuration command MUST preserve its existing behaviour for Cisco credentials: a visible identifier prompt, a non-echoing secret prompt with capture confirmation, skippable prompts, retention of an existing value on empty input, verification with Cisco before saving, and the distinction between a rejection and an unreachable service.
- **FR-018**: When configuration is saved, the resulting per-user file MUST contain only settings the product still manages, MUST retain owner-only protection and its hand-editable format, and MUST carry header comments documenting only the settings and environment overrides still honoured, under the product's current name.
- **FR-019**: System MUST NOT treat obsolete settings found in an existing configuration file or in the environment as an error, and MUST NOT reference them in any message.
- **FR-020**: The message shown after uninstalling MUST name only credentials the product actually stores.

#### Naming and description

- **FR-021**: System MUST be presented as "Cisco Advisory Impact Analyzer", while the `caia` command, the `caia-cli` distribution name, and the repository name remain unchanged.
- **FR-022**: Every user-facing description — product name, startup banner, command help, README, landing page, package metadata, sample environment file, and in-product text — MUST describe the product as producing deterministic verdicts from Cisco's published advisory data, and MUST contain no claim of AI-driven or agentic analysis and no reference to an AI provider.
- **FR-023**: System MUST use one canonical tagline and one canonical one-line description, each verbatim wherever it appears. The tagline is **Fleet-wide firewall impact analysis, straight from Cisco**, used by the startup banner, the package metadata, the README tagline, and the landing page, carrying the ` · TELUS Digital` attribution on the surfaces that already include it. The one-line description is **Checks every firewall in your inventory against Cisco's published advisory data, and writes an HTML impact report.**
- **FR-024**: Neither the tagline nor the one-line description may characterise the result as a binary affected/unaffected answer, since the product returns three verdicts.
- **FR-025**: Documentation MUST list Cisco PSIRT API credentials as the only credential a user obtains, and MUST NOT list an AI service key among the prerequisites, the configuration steps, or the troubleshooting guidance.
- **FR-026**: The README and the landing page MUST remain consistent with each other and with the product — one mode, one report, one credential set, and the current network destinations — within the same change.
- **FR-027**: Documentation MUST state plainly that the advisory-URL mode has been removed and what a returning user should run instead.

#### Governance

- **FR-028**: The project constitution MUST be amended so that no principle, constraint, or quality gate references an AI provider, an AI-derived determination, the AI endpoint, or the spreadsheet report; the dry-run quality gate MUST be deleted rather than reworded; and any illustrative list of command-line options MUST cite only options that still exist.
- **FR-029**: The amended constitution MUST retain the conservative-analysis principle in substance: an undecidable device MUST never be presented as safe, "not impacted" MUST rest on positive confirmation from Cisco's published data, every determination MUST be traceable to that data, and a single unambiguous undecided label MUST be used.
- **FR-030**: The amended constitution MUST record only the network destinations the product still contacts, and MUST retain the rule that only the derived product family, hardware platform, and software release may leave the machine — never a firewall name or other inventory identifier.
- **FR-031**: The constitutional amendment MUST carry an updated Sync Impact Report, a MAJOR version bump, and confirmation that the dependent templates remain aligned.

#### Completeness and release

- **FR-032**: No component, sample file, automated test, or clean-room install check may retain a dependency on the removed capability, and the surviving test suite MUST pass.
- **FR-033**: A completed run MUST demonstrably contact only Cisco's advisory and token services and — unless suppressed — the version-check service, with no request to any AI endpoint.
- **FR-034**: The clean-room install test MUST exercise only surviving flows, including a run invoked with no mode option and a refusal when credentials are absent.
- **FR-035**: The sample environment file MUST document only the variables the product still honours.
- **FR-036**: Each declared runtime dependency MUST be confirmed still required by surviving behaviour, and any dependency retained solely for the removed capability MUST be removed.
- **FR-037**: The product version MUST be raised to 4.0.0, reflecting the removal of documented options and a documented mode.
- **FR-038**: Historical specification and BRD records MUST be left as written; correcting the product's description MUST NOT involve rewriting the record of past decisions.

### Key Entities

- **Per-user configuration record**: the stored settings the product manages, kept in an OS-appropriate per-user location outside any working folder. Its managed set shrinks to the Cisco client identifier and client secret; values outside that set are neither read nor written, and are dropped from the file the next time it is saved.
- **Retired option**: a command-line option the product once accepted and no longer does. Each carries a refusal message naming it and pointing at current behaviour, distinguishing it from an option the product never had.
- **Canonical product copy**: the single tagline and single one-line description, each with exactly one authoritative wording reused across the banner, package metadata, README, and landing page, so the surfaces cannot drift apart.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A user with Cisco credentials configured obtains a complete impact report by typing one command with no options.
- **SC-002**: A new user reaches their first successful run having obtained exactly one credential set.
- **SC-003**: 100% of runs produce verdicts, reasons, and report content identical to what the previous `--api` mode produced for the same inventory and credentials.
- **SC-004**: 0 requests to any AI endpoint across any run, in any form of invocation, including with obsolete environment variables set.
- **SC-005**: 0 occurrences of the AI provider's name in the product, its documentation, its samples, its tests, and its governing constitution, outside historical records and the constitution's amendment history.
- **SC-006**: 100% of invocations using a removed option are refused before any work is done, with a message that names the option and states what to run instead.
- **SC-007**: A user whose stored configuration or environment still carries obsolete settings sees no change in behaviour and no error attributable to them.
- **SC-008**: 0 references to an AI service key remain in the prerequisites, configuration steps, or troubleshooting guidance of either the README or the landing page, and their instructions agree with each other and with the product.
- **SC-009**: The constitution's Constitution Check can be answered affirmatively for the product as shipped, with no gate requiring an exception or explanation.
- **SC-010**: The test suite passes with no test exercising the removed capability, and the clean-room install test completes end to end.
- **SC-011**: The released version is 4.0.0, and the committed version, the git tag, and the version the installed tool reports all agree.
- **SC-012**: The README and the landing page each present exactly one way to run the tool: no mode-comparison table, no mode-selection decision left to the reader, and no second report format described.

## Assumptions

Decisions taken as reasonable defaults where BRD-004 left a question open. Each can be revisited in `/speckit-clarify`.

- **Obsolete settings**: values the product no longer manages are dropped only when the user next saves configuration. Nothing is pruned during an ordinary run, because silently rewriting the user's file outside an explicit save would be surprising.
- **Removal notice placement**: the statement that the advisory-URL mode was removed appears in both the README and the release notes, so both a returning reader and an upgrading user meet it.
- **Working-folder `.env` support**: retained for automation, with only its AI variables removed. Removing `.env` support entirely is out of scope for this change (BRD-004 §5.2).
- **Report heading**: the report's own heading is already "Cisco Advisory Impact Report" — it carries no AI claim and no "Agent" — so it stays as written and does not track the product's new name.
- **Existing users**: users of the retired mode are known to the product owner and are told directly. The product's only obligation to them is a clear refusal message and accurate documentation; no migration tooling is provided.
- **Spreadsheet consumers**: nothing downstream depends on the Excel report as a machine-readable artifact.
- **Inventory reading**: reading the inventory spreadsheet remains necessary, so the spreadsheet-reading dependency stays even though spreadsheet writing is removed.
- **Version increment**: removing a documented mode and five documented options is breaking under semantic versioning, making 4.0.0 correct for the product and a MAJOR bump correct for the constitution.
- **Repository description**: the GitHub repository description and any external listing of the product are updated by the product owner outside this change.

### Dependencies

- **Constitution amendment (input, ordering)**: the amendment must be in place before this feature's Constitution Check can be answered honestly. This is the only ordering dependency in the change.
- **BRD-003 / spec 006 (input)**: define the behaviour being promoted to the product's only behaviour. This feature inherits those requirements rather than restating them.
- **Cisco PSIRT advisory and authentication services (input)**: now the product's only source of verdicts and its only analysis-time external dependency.
- **Self-update and self-uninstall capabilities (related)**: untouched by this change but sharing the command surface, so they must keep working after the option set changes.
- **Clean-room install test (output)**: currently exercises the retired mode and must be reduced to surviving flows.
- **README and landing page (output)**: must be corrected within the same change to satisfy the Documentation quality gate.
