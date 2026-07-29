<!--
Sync Impact Report
==================
Version change: 3.3.0 → 3.3.1
Rationale: Discharges the follow-up TODO 3.3.0 recorded against itself. 3.3.0 broadened Principle VI's
           defining criterion to cover "modules that … retrieve Cisco-published content a report
           attributes to Cisco", but could not name the module that would do so, because the design
           decision had not been taken: naming one would have meant inventing a module before it
           existed, letting a governance document pre-decide architecture.

           Spec 009's Phase 0 research settled it. Retrieval of an advisory's published scope
           statements lands in a new module, `caia/csaf.py`, rather than extending either existing
           candidate, for reasons stronger than tidiness. `erp` is deliberately built with no route to
           supplying an advisory fact — its own docstring states both the rule and the enforcement
           ("the cheapest way to keep a rule is to leave no route to breaking it") — so putting
           content retrieval inside it would dismantle a safeguard in order to avoid creating a file.
           `psirt` owns the API credentials, which the Advisory scope statements bullet forbids a
           scope request from carrying; hosting an unauthenticated path there would invert the
           separation that prohibition exists to create.

           So this amendment only makes the enumeration accurate. It adds no permission, widens no
           bound, and changes no rule: every obligation now attaching to `csaf` already attached to it
           under 3.3.0's criterion. That is a non-semantic refinement, hence PATCH.

           Note on ordering: this names a module that does not yet exist in the codebase. That is
           deliberate and matches 3.2.0, which added `erp` and `bundle` to the enumeration as a
           prerequisite of the spec that created them. The amendment and the module land in one pull
           request, so `main` never observes an inconsistent state. `README.md` and `docs/index.html`
           are deliberately NOT updated here — the Documentation gate forbids describing a capability
           the tool does not have, so the shared-surface table changes in the commit that adds the
           module, still within the same pull request.

Modified principles:
  - VI. Headless Shared Surface (module enumeration extended from six to seven, adding `csaf`; no
    change to the criterion, the obligations, or the public contract, all of which already covered it)
Added sections: (none)
Modified sections:
  - Technology & Data Constraints → Consumers (the released-interface enumeration now names all seven)
Removed sections: (none)

Templates requiring updates:
  - .specify/templates/plan-template.md ✅ aligned (Constitution Check resolves gates dynamically)
  - .specify/templates/spec-template.md ✅ aligned (no constitution references)
  - .specify/templates/tasks-template.md ✅ aligned (no constitution references)
  - .specify/templates/checklist-template.md ✅ aligned (no constitution references)
  - .claude/skills/speckit-*/SKILL.md ✅ aligned (reference the constitution generically)
  - README.md ⚠️ pending by design — the shared-surface table gains a `csaf.py` row and its `erp.py`
    row ("the only module that talks to Cisco's Security Center") must be corrected, in the commit
    that adds the module rather than this one (see the ordering note above)
  - docs/index.html ⚠️ pending by design — same commit, to the extent it describes the sources read

Follow-up TODOs: none. This discharges 3.3.0's only outstanding item.

Previous version 3.3.0 (2026-07-28): enacted as a prerequisite of BRD-006. Added the Advisory scope
statements bullet admitting Cisco's per-advisory published CSAF document for two named statements
only, located by the API-supplied `csafUrl`, with an identity cross-check, API-wins conflict
resolution, and a faithful-rendering obligation; extended the Networking bullet to that resource;
stated that Scope selectors is not relaxed by it; and added a per-normalisation Tests obligation.
MINOR.
-->

<!--
Superseded Sync Impact Report (3.2.0 → 3.3.0), retained for history
==================
Version change: 3.2.0 → 3.3.0
Rationale: Enacted as a prerequisite of BRD-006 (affected-product scope in the bundle-scoped report),
           which shows, beside each advisory in a reviewed bundle, Cisco's own published statements of
           which products the advisory affects ("Vulnerable Products") and which it does not
           ("Products Confirmed Not Vulnerable"). Neither statement exists in the advisory API: the
           API returns an advisory's title, severity, score, CVEs, publication date, affected
           platforms and fixing releases, but not its prose product scope. Cisco publishes that scope
           in a per-advisory machine-readable document (CSAF) and — this is what makes the feature
           admissible at all — returns a pointer to that document (`csafUrl`) in every advisory record
           the tool already retrieves. Verified against live sources on 2026-07-28 across 29
           advisories: the pointer was present in 100% of records, and both statements in 100% of
           documents.

           Two constraints blocked the feature. Networking admitted `sec.cloudapps.cisco.com` only for
           "a published bundle page, read solely to resolve a bundle to its advisory identifiers and
           its own identity"; retrieving per-advisory documents from that host exceeds "solely".
           Source of truth named only the PSIRT openVuln API and ended "No scraped or
           cached-as-authoritative alternatives" — and while a CSAF document is neither scraped nor
           cached, and is reached by following the API's own pointer rather than a URL the tool
           invents, it was not named, and a governance document should not be satisfied on that
           technicality.

           Both are amended, narrowly. The new Advisory scope statements bullet is bounded to the two
           named statements, requires the document to be located by the API-supplied pointer rather
           than a constructed URL, requires the document's own advisory identifier to match the
           advisory it was fetched for, forbids the statements from informing any determination, and
           resolves disagreement with the API in the API's favour. It carries one obligation that did
           not previously need stating: content admitted as prose MUST be rendered faithfully — no
           summarising, paraphrasing, translating, or generating. Principle IV already forbade
           inventing an advisory fact; admitting a prose source makes the mirror rule necessary,
           because silently editing a security advisory is the same harm reached from the other
           direction.

           The Scope selectors bullet is deliberately NOT relaxed. Its prohibition attaches to the
           bundle page, which may still supply only membership and its own identity, and still may not
           supply an affected product. The new permission attaches to a different resource reached a
           different way, and both bullets now say so explicitly so they cannot be conflated.

           This reverses part of a decommission, recorded here rather than discovered in review:
           BRD-004 / spec 007 removed CSAF retrieval outright, and spec 007's plan cited "ERP pages
           and CSAF JSON are no longer fetched" as its evidence of compliance with Source of truth.
           Retrieval returns for a different purpose under narrower terms — no on-disk retention, no
           temporary folder, and no AI processing, each of which was the actual objection in 2026-07.

           Principle VI gains the capability in its public contract, because a second consumer that
           reimplemented the retrieval or the display normalisation would attribute different words to
           Cisco about the same advisory. The Tests gate gains a per-normalisation obligation, which
           is what makes "faithfully" checkable rather than aspirational.

           A new permission plus materially expanded guidance, with no principle removed or redefined
           and no existing permission widened, so the bump is MINOR. The product version moves
           separately to 4.3.0 when the feature lands.

Modified principles:
  - VI. Headless Shared Surface (the criterion defining the surface now also covers modules that
    retrieve Cisco-published content a report attributes to Cisco; the public contract now also names
    the retrieval of an advisory's published product-scope statements and their normalisation for
    display)
Added sections:
  - Technology & Data Constraints → Advisory scope statements (new bullet, with its own rationale)
Modified sections:
  - Technology & Data Constraints → Source of truth (the closing prohibition now points at the two
    narrow permissions that follow it, so it is not read as absolute against the code)
  - Technology & Data Constraints → Scope selectors (states that its prohibition attaches to the
    bundle page and is unchanged by the new bullet; no permission widened)
  - Technology & Data Constraints → Networking (`sec.cloudapps.cisco.com` additionally admitted for a
    per-advisory published advisory document; both requests remain unauthenticated and carry no
    inventory-derived data; advisory-document retrieval must be time-bounded and non-fatal)
  - Technology & Data Constraints → Inputs/outputs (the untrusted-text rule now states that unescaped
    rendering deletes surrounding text rather than merely misformatting it, making it a correctness
    rule and not only a safety one)
  - Development Workflow & Quality Gates → Tests (a normalisation applied to Cisco-published prose
    must have a test per normalisation, plus a test that no other alteration occurs)
Removed sections: (none)

Templates requiring updates:
  - .specify/templates/plan-template.md ✅ aligned (Constitution Check resolves gates dynamically)
  - .specify/templates/spec-template.md ✅ aligned (no constitution references)
  - .specify/templates/tasks-template.md ✅ aligned (no constitution references)
  - .specify/templates/checklist-template.md ✅ aligned (no constitution references)
  - .claude/skills/speckit-*/SKILL.md ✅ aligned (reference the constitution generically)
  - README.md ⚠️ pending — the shared-surface table's `erp.py` row reads "the only module that talks
    to Cisco's Security Center", which the new retrieval makes inaccurate wherever it lands; MUST be
    corrected in the pull request that adds the capability (Documentation gate)
  - docs/index.html ⚠️ pending — same pull request, to the extent it describes the sources the tool
    reads

Follow-up TODOs: if the feature introduces a new module for advisory-document retrieval, Principle
VI's module enumeration MUST be extended in the pull request that adds it — a PATCH amendment carried
as a feature task rather than amendment debt, mirroring how 3.2.0 handled its README item.
  → DISCHARGED in 3.3.1: spec 009's research chose a new module, `csaf`, and the enumeration was
    extended accordingly.

Previous version 3.2.0 (2026-07-28): enacted as a prerequisite of spec 008 (bundle-scoped impact
reporting). Admitted `sec.cloudapps.cisco.com` for bundle resolution, added the Scope selectors
bullet granting a bundle page the narrow right to supply membership and its own identity and nothing
else, and extended Principle VI's shared surface from four modules to six (`erp`, `bundle`). MINOR.
-->

<!--
Superseded Sync Impact Report (3.1.0 → 3.2.0), retained for history
==================
Version change: 3.1.0 → 3.2.0
Rationale: Enacted as a prerequisite of spec 008 (bundle-scoped impact reporting), which scopes a
           run to a Cisco Event Response bundle and reports one row per advisory in it. Cisco
           publishes no API equivalent of a bundle — a request for one returns HTTP 404 — so a
           bundle's membership can only be learned from its published page. That made two existing
           constraints block the feature and one principle's text go stale.

           The Networking constraint permitted only `apix.cisco.com` and `id.cisco.com` and stated
           that "adding any further external endpoint the analyzer itself contacts remains a reviewed
           change"; `sec.cloudapps.cisco.com` is now admitted, with the request explicitly
           unauthenticated and forbidden from carrying any inventory-derived data — a stricter bound
           than the advisory API's, which may carry the derived family/platform/release triple.

           The Source of truth constraint ended "No scraped or cached-as-authoritative alternatives."
           Reading a published page could be argued to survive that on a technicality, which is
           exactly the kind of reasoning a governance document should foreclose. Rather than relax
           the prohibition, a new Scope selectors bullet grants a narrow, enumerated permission: a
           bundle page may supply *which* advisories are in scope and the bundle's own identity, and
           is forbidden from supplying any advisory fact — title, severity, score, CVE, affected
           product, fixing release, or an advisory's publication date — every one of which the page
           actually displays. Disagreement resolves in the API's favour without exception, and a page
           yielding no advisory is an error rather than an empty scope, because an empty result
           rendered as a report reads as an all-clear. This narrows the tool's latitude while
           unblocking the feature.

           Principle VI named its shared surface as four modules. Spec 008 adds two — `erp` (bundle
           resolution) and `bundle` (family derivation, filtering, row construction) — because both
           are fragile, safety-bearing logic a second consumer would otherwise reimplement, and a
           second divergent answer about which advisories are in scope is the harm the principle
           exists to prevent. `bundle_report` joins the terminal-side list beside `html_report`.

           A new constraint bullet plus materially expanded guidance, with no principle removed or
           redefined and no existing permission widened, so the bump is MINOR. The product version
           moves separately to 4.2.0 when the feature lands.

Modified principles:
  - VI. Headless Shared Surface (shared surface extended from four modules to six, adding `erp` and
    `bundle`; `bundle_report` added to the terminal-side list; the public contract now also names
    bundle resolution and covered-family derivation)
Added sections:
  - Technology & Data Constraints → Scope selectors (new bullet, with its own rationale)
Modified sections:
  - Technology & Data Constraints → Networking (`sec.cloudapps.cisco.com` admitted, scoped to bundle
    resolution; the request is unauthenticated and carries no inventory-derived data at all)
  - Technology & Data Constraints → Consumers (the released interface now enumerates all six modules)
Removed sections: (none)

Templates requiring updates:
  - .specify/templates/plan-template.md ✅ aligned (Constitution Check resolves gates dynamically)
  - .specify/templates/spec-template.md ✅ aligned (no constitution references)
  - .specify/templates/tasks-template.md ✅ aligned (no constitution references)
  - .specify/templates/checklist-template.md ✅ aligned (no constitution references)
  - .claude/skills/speckit-*/SKILL.md ✅ aligned (reference the constitution generically)
  - README.md ⚠️ pending — the shared-surface table lists four modules and MUST list six; carried as
    task T051 of spec 008, in the same pull request as the code (Documentation gate)
  - docs/index.html ⚠️ pending — carried as task T052 of spec 008

Follow-up TODOs: none for this document. The two ⚠️ items above are feature tasks, not amendment
debt; the Documentation gate requires them in the pull request that changes the surface.

Previous version 3.1.0 (2026-07-27): enacted after product 4.1.0, which extracted the assessment
into `caia/assessment.py`. Added Principle VI (Headless Shared Surface) naming four modules as a
shared surface, made that surface a released interface, and extended three quality gates to enforce
it. MINOR.
-->

<!--
Superseded Sync Impact Report (3.0.0 → 3.1.0), retained for history
==================
Version change: 3.0.0 → 3.1.0
Rationale: Enacted after product 4.1.0, which extracted the assessment into `caia/assessment.py`
           and established four modules — `assessment`, `matching`, `psirt`, `inventory` — as a
           shared surface callable without a terminal. That boundary exists to protect the safety
           property in Principle IV: it is implemented in this code exactly once, and a second
           consumer that reimplements it produces a second, divergent answer about the same
           firewall. Until now the boundary was recorded only in a module docstring and enforced
           only by one test, so nothing prevented a future change from reintroducing a print, a
           prompt, or a `sys.exit` into the surface and quietly making it terminal-only again.
           This amendment adds Principle VI to state the boundary, names the surface as a released
           interface in Technology & Data Constraints, and extends three quality gates to enforce
           it (tests for the headless property, versioning for its public contract, documentation
           for the README table that describes it). A new principle plus materially expanded
           guidance, with no principle removed or redefined, so the bump is MINOR. No product
           behaviour changes; the product version is unaffected and remains 4.1.0.

Modified principles: (none — Principle IV is referenced by the new principle but not restated)
Added sections:
  - VI. Headless Shared Surface (new Core Principle)
Modified sections:
  - Technology & Data Constraints (new "Consumers" bullet: the package is both the `caia` command
    and an importable library; the shared surface is a released interface, while modules outside
    it carry no such guarantee)
  - Development Workflow & Quality Gates → Tests (the headless property of the shared surface must
    be covered: prints nothing, does not exit, does not mutate the caller's inventory, and raises
    rather than returning verdicts when Cisco cannot be reached at all)
  - Development Workflow & Quality Gates → Review (Principle VI added to the principles a pull
    request must specifically confirm)
  - Development Workflow & Quality Gates → Documentation (the README shared-surface table must
    stay accurate within the same pull request)
  - Development Workflow & Quality Gates → Versioning & releases (a change to the shared surface's
    public contract must drive the version bump, because other products pin a released version)
Removed sections: (none)

Templates requiring updates:
  - .specify/templates/plan-template.md ✅ aligned (Constitution Check resolves gates dynamically)
  - .specify/templates/spec-template.md ✅ aligned (no constitution references)
  - .specify/templates/tasks-template.md ✅ aligned (no constitution references)
  - .specify/templates/checklist-template.md ✅ aligned (no constitution references)
  - .claude/skills/speckit-*/SKILL.md ✅ aligned (reference the constitution generically, not by
    principle)
  - README.md ✅ aligned (the maintainers section already carries the shared-surface table this
    amendment now requires)

Follow-up TODOs: (none)

Previous version 3.0.0 (2026-07-26): enacted as a prerequisite of BRD-004 (decommission the
FueliX AI analyzer). Every rule written around an AI provider was removed — Principle I dropped
the AI endpoint from permitted network access, Principle IV dropped the AI-normalization clause
and collapsed to a single `Needs review` label, Principle V replaced the AI-endpoint data
minimization rule with a stricter Cisco-bounded one, the "AI provider" constraint was deleted, and
the dry-run quality gate was deleted with the capability it depended on. The product was renamed
"Cisco Advisory Impact Agent" → "Cisco Advisory Impact Analyzer". Removing principles and a
governance gate is a backward-incompatible redefinition. MAJOR.
Previous version 2.2.1 (2026-07-25): the GitHub repository and the distribution were renamed to
`caia-cli`; only the example install command changed. PATCH.
Previous version 2.2.0 (2026-07-25): enacted as a prerequisite of spec 006 (inventory-driven
vulnerability check via the Cisco PSIRT API). Principle IV made the undecided label mode-appropriate
but mandatory and required positive confirmation for "not affected"; Technology & Data Constraints
admitted the PSIRT openVuln API as a source of truth, `apix.cisco.com`/`id.cisco.com` as scoped
network destinations, and the `impact_report_*.html` output. MINOR.
Previous version 2.1.0 (2026-07-18): relaxed Principle II so a `uv` tool install is the primary,
recommended distribution rather than the sole one, adding `pip install .` from a source checkout
as a supported fallback; Technology & Data Constraints Distribution bullet updated to match. MINOR.
Previous version 2.0.0 (2026-07-18): redefined Principle II for uv-tool distribution (dropped the
install.py/run.py/.venv mandate); updated Principle V (per-user config secrets) and Technology &
Data Constraints (uv-based updates, working-folder I/O). Enacted spec 004 (FR-024). MAJOR.
Previous version 1.4.0 (2026-07-17): added the "Versioning & releases" quality gate — the
committed VERSION file is the single source of truth and the Release workflow enforces tag == VERSION.
Previous version 1.3.0 (2026-07-17): allowed the self-updater's GitHub release endpoints
over HTTPS in Technology & Data Constraints.
Previous version 1.2.0 (2026-07-16): expanded the Documentation quality gate to cover
docs/index.html and README consistency.
Previous version 1.1.0 (2026-07-14): added the "Branching Strategy" section.
Previous version 1.0.0 (2026-07-14): initial ratification — Core Principles I–V,
Technology & Data Constraints, Development Workflow & Quality Gates, Governance.
-->

# Cisco Advisory Impact Analyzer Constitution

## Core Principles

### I. Standard-Library-First & Minimal Dependencies
All network access (HTTP to Cisco) and core logic MUST use the Python standard library. A
third-party package MAY be added ONLY when the standard library cannot reasonably provide the
capability, and each such dependency MUST be justified in the pull request that introduces it.
The runtime dependency set is deliberately small (currently `openpyxl` to read the user's
inventory spreadsheet and `python-dotenv` for `.env` loading); growing it is a reviewed
decision, not a default, and a dependency that outlives its purpose MUST be removed.

Rationale: A small, standard-library-based footprint keeps the tool portable, trivially
installable behind corporate proxies, and low in supply-chain attack surface — essential
for a security tool run on operators' machines.

### II. Cross-Platform Parity
The tool MUST behave identically on macOS, Windows, and Linux. Code MUST NOT assume a
specific OS, path separator, or shell; use `pathlib` and `os.name` guards rather than
hardcoded paths. The tool's primary, recommended distribution is a `uv` tool: installation
exposes a single `caia` command on the user's PATH that runs from
any working folder, without the user cloning the repository or creating or activating a
virtual environment. For environments where `uv` cannot be installed, the tool MUST also be
installable from a source checkout with standard Python tooling (`pip install .` into a
virtual environment) as a supported fallback; no bespoke installer scripts are reintroduced.
Any per-user paths (configuration, output) MUST resolve to OS-appropriate locations.

Rationale: Operators run this on whatever machine they have; a determination that
differs by platform is a correctness bug, not a cosmetic one. A single uv-installed command
gives every platform the same install/run/update experience with no manual environment setup.

### III. CLI-First, Scriptable Interface
Every capability MUST be reachable through the command line. The tool MUST support both
an interactive mode and a fully flag-driven mode (e.g. `--inventory`, `--sheet`,
`--output-dir`) so it can be automated without human input. Human-readable output goes to the
user via the `ui` module; errors MUST be actionable (state what failed and how to fix it).
Exit codes MUST be meaningful (non-zero on failure; `130` on interrupt). An option that is
withdrawn MUST be refused with a message naming it as removed and stating what to run instead,
rather than falling through to a generic argument error.

Rationale: Scriptability enables automation and repeatable tests; clear text I/O keeps
the tool debuggable and honest about what it did. A withdrawn option is a promise the tool
once made, so breaking it deserves an explanation rather than a shrug.

### IV. Conservative & Traceable Analysis (NON-NEGOTIABLE)
Impact determinations MUST NOT overstate risk. When the available data is insufficient
to decide — for example when Cisco does not recognize a device's software release, does not
list that release for the device's hardware platform, or cannot be reached — the result MUST be
labelled `Needs review`, never guessed. A determination that a device is *not* affected MUST
rest on positive confirmation from official Cisco source data, never on the mere absence of a
result; a device labelled `Needs review` MUST NOT be presented as unaffected, and every such
device MUST carry a human-readable reason. Every determination MUST be traceable to official
Cisco source data — the PSIRT advisory API and the platform and release catalogues it publishes;
the tool MUST NOT invent advisory facts, infer a verdict Cisco has not given, or derive one from
any source other than Cisco's published data.

Rationale: People act on these reports to protect firewalls. A false "Not Affected" is
dangerous and a fabricated "Affected" erodes trust; conservative, source-anchored
results are the only acceptable posture. The positive-confirmation rule exists because an
authoritative source can return "nothing found" both for a device that is genuinely clean and
for one it cannot recognize at all — treating those alike would silently convert a data-quality
problem into a clean bill of health. Requiring the verdict to come from Cisco rather than from
inference is what makes each finding reproducible and defensible to the person who has to act
on it.

### V. Secrets Hygiene & Data Locality
API keys and other secrets MUST live only in the per-user configuration file (or in
environment variables) and MUST NEVER be committed, logged, or printed. The per-user
configuration file MUST be stored outside any working folder and, where the OS supports
it, restricted to owner-only permissions. The tool MUST refuse to run when a required
secret is missing rather than proceeding insecurely, and MUST make no external request in that
case. Inventory data MUST stay local: the only inventory-derived facts that may leave the
machine are the product family, hardware platform, and software release being checked — never a
firewall name, a priority, or any other identifying detail. `.gitignore` MUST continue to
exclude secrets, inventory, and generated reports.

Rationale: The inventory describes an organization's security posture and the API key is
a personal credential; leaking either is a direct harm. Bounding the disclosure to three derived
values means an observer of the tool's traffic learns what software is being asked about, but
nothing about who runs it or where.

### VI. Headless Shared Surface
The modules that produce a verdict, determine the scope one is produced for, or retrieve
Cisco-published content a report attributes to Cisco — `assessment`,
`matching`, `psirt`, `inventory`, `erp`, `bundle`, and `csaf` — are this
package's **shared surface** and MUST remain callable without a terminal. They MUST NOT print,
prompt, consult the current working folder, write a file, or exit the process; the caller supplies
the credentials, the inventory, and whatever progress reporting it wants. Terminal behaviour —
prompts, colour, progress output, inventory discovery, report writing, exit codes — belongs to
`cli`, `analyzer`, `ui`, `config`, `version`, `html_report`, and `bundle_report`, which are outside
the shared
surface and MUST NOT be required by any consumer other than this CLI. Anything that consumes this
package MUST reuse the shared surface rather than reimplement any part of it. The surface's public
contract — `analyze`, `load_catalogues`, `families_in`, `describe_check`, the verdict vocabulary
and reason kinds, the `psirt` client and its error types, `load_inventory`, the resolution of a
published bundle to the advisories it contains, the derivation of an advisory's covered product
families, the retrieval of an advisory's published product-scope statements and their normalisation
for display, and the shape of a device record — MUST NOT change incompatibly without a MAJOR product
version bump. A shared-surface
function MUST report a failure to *reach* Cisco as an error rather than as a set of undecided
verdicts, so a caller can always tell "we could not ask" apart from "we asked and could not decide".

Rationale: the safety property in Principle IV is implemented in this code exactly once. A second
consumer that reimplements release normalization, platform resolution, or the verdict rules creates
a second, divergent answer about the same firewall — and that divergence reaches a customer as two
products contradicting each other about their own security posture. Keeping the surface headless is
what makes reuse possible at all: logic that prints, prompts, or exits the process cannot be called
by anything but a terminal, so the pressure to reimplement it comes from the coupling rather than
from the consumer. This does not weaken Principle III — every capability remains reachable from the
command line; the requirement is that the verdict logic must not *depend* on one. The
error-versus-undecided rule exists because an empty catalogue turns every device into an unmapped
model: a caller handed verdicts instead of an error would publish a report that reads as a customer
data-quality problem when the real cause was a rejected credential.

## Technology & Data Constraints

- Language/runtime: Python 3.9 or newer.
- Distribution: the recommended path installs, runs, and updates the tool as a `uv` tool
  (`uv tool install caia-cli --from git+<repo>`); `uv` is an external
  prerequisite on the user's machine, not a bundled runtime dependency. A `pip install .` from a
  source checkout (into a virtual environment) is a supported fallback where `uv` is unavailable;
  `--update` is uv-specific and does not apply on that path. The product version is single-sourced
  from the committed `VERSION` file into the package metadata at build time.
- Source of truth: Cisco's PSIRT openVuln advisory API — the same published data that backs
  Cisco's public Software Checker — for release- and platform-scoped advisory lookups and for the
  platform/release catalogues those lookups are validated against. Catalogues MUST be retrieved
  from Cisco rather than hardcoded, so newly published releases and platforms are picked up
  without a tool release. No scraped or cached-as-authoritative alternatives, except as narrowly
  granted by the two bullets that follow — each of which enumerates what it may supply and, more
  importantly, what it may not.
- Scope selectors: a published Cisco bundle page (an Event Response page announcing a bundled
  advisory publication) MAY be read for two things only — *which* advisories a bundle contains, and
  that bundle's own identity (its identifier, title, publication date and revision). It MUST NOT
  supply any advisory fact: not a title, severity, score, CVE identifier, affected product, fixing
  release, or publication date of an advisory. Every such fact MUST come from the advisory API even
  when the page also displays it, and a disagreement between the two is resolved in the API's favour
  without exception. A page that cannot be resolved to at least one advisory MUST be an error, never
  an empty scope, because an empty result rendered as a report reads as an all-clear. This
  prohibition attaches to the bundle **page** and is unchanged by the Advisory scope statements
  bullet below, which admits a different resource, reached a different way, for values the API does
  not carry. Neither permission may be read as widening the other.

  Rationale: this is what keeps the preceding bullet's prohibition substantive rather than merely
  survived on a technicality. Cisco publishes no API equivalent of a bundle, so the page is the only
  way to learn a bundle's membership — but membership is a *selector*, not a finding. Granting
  exactly that and naming every field it may not supply prevents the page from becoming a second
  authority over facts the API already owns, which is the failure Principle IV forbids.
- Advisory scope statements: Cisco's per-advisory published machine-readable advisory document (CSAF)
  MAY be read for two values only — that advisory's `Vulnerable Products` statement and its
  `Products Confirmed Not Vulnerable` statement — and solely to display them to a human reader. The
  document MUST be located by following the pointer the advisory API returns for that advisory
  (`csafUrl`), never a URL the tool constructs, and the tool MUST verify that the retrieved document
  identifies the advisory it was fetched for before using any part of it. No other value from that
  document may be used: not a title, severity, score, CVE identifier, publication date, fixing
  release, affected platform, or product tree — every one of which the document also carries and the
  API already owns. A disagreement between the document and the API is resolved in the API's favour
  without exception. Neither statement may inform a verdict, a device count, a row's population, or
  the derivation of an advisory's covered product families: it is context for a reader, never an
  input to a determination. A statement that cannot be retrieved MUST be reported as unavailable and
  MUST NOT be rendered in any form a reader could take to mean that no product is affected; a
  retrieval failure MUST NOT change any verdict or prevent a report from being written.

  Text admitted under this bullet MUST be rendered faithfully. The tool MUST NOT summarise,
  paraphrase, translate, reorder, or generate any part of it, and every alteration it does make —
  such as removing Cisco's inline link markup — MUST be one of a short, enumerated, individually
  tested set declared in the feature's specification.

  Rationale: the product scope is the one decision-relevant fact about an advisory that the API does
  not return, so a reader must currently leave the report to find it. Admitting the document is safe
  only because the API itself supplies the pointer to it — this is following Cisco's own reference,
  not discovering a second source — and because the permission is bounded to two values the API does
  not carry, leaving every field it does carry in the API's hands. The faithful-rendering rule is the
  counterpart to Principle IV's prohibition on inventing an advisory fact: once prose is admitted,
  quietly editing a security advisory becomes the available failure, and it is the same harm reached
  from the other side. Requiring each permitted alteration to be enumerated and tested is what makes
  "faithfully" a reviewable claim rather than an intention.
- Inputs/outputs: the inventory is a user-provided `.xlsx` (sheet `FW_List`) located in the
  current working folder; the report is written into an `output/` folder inside that same
  working folder as a timestamped `impact_report_*.html` file. The report MUST be a single
  self-contained file that renders with no network access, so it survives being emailed or
  archived. Reports MUST never be overwritten. Header matching MUST stay tolerant of minor
  naming variation. Advisory content received from Cisco MUST be treated as untrusted text that
  cannot alter the report's structure, styling, or behaviour. This is a correctness rule as much as a
  safety one: Cisco's advisory text contains characters a browser interprets — CLI placeholders in
  angle brackets, interface paths written with `>` — and rendering them unescaped silently deletes
  the surrounding text rather than merely misformatting it, so the report would omit part of what
  Cisco published without any visible sign that it had.
- Networking: the analyzer itself contacts only `apix.cisco.com` (Cisco PSIRT advisory data and
  platform/release catalogues), `id.cisco.com` (short-lived access token for that API), and
  `sec.cloudapps.cisco.com` — for two published resources: a bundle page, read solely to resolve a
  bundle to its advisory identifiers and its own identity, within the limits of the Scope selectors
  bullet above; and a per-advisory published advisory document, read solely for the two statements
  the Advisory scope statements bullet above permits. Both requests are unauthenticated — neither may
  carry the API credentials — and both MUST carry no inventory-derived data whatsoever, not even
  the derived family/platform/release triple the advisory API is permitted; the only value sent is
  the bundle identifier the user supplied, or the identifier of the advisory being asked about.
  Retrieval of an advisory document MUST be time-bounded and MUST NOT be able to fail a run.
  Version and update checks additionally contact
  GitHub — `api.github.com` and `github.com` — solely to discover the latest published
  release; they send no inventory or secrets and MUST be best-effort and time-bounded so
  they never block a run. Updating is delegated to `uv`, which reinstalls the tool from the
  git source (and, like any installer, may fetch build/runtime dependencies from the Python
  package index); the tool orchestrates this rather than overlaying files in place. Adding
  any further external endpoint the analyzer itself contacts remains a reviewed change.
- Consumers: this package is both the `caia` command and an importable library. The shared surface
  defined in Principle VI — `assessment`, `matching`, `psirt`, `inventory`, `erp`, `bundle`, and
  `csaf` — is
  therefore a **released interface** — a consumer depends on a published
  release of it, never on a branch — so that surface MUST be documented in `README.md` and its
  changes MUST drive the version bump (see the versioning gate below). Modules outside the shared
  surface carry no such guarantee and MAY be reorganised freely.

## Branching Strategy

- `main` is the single long-lived branch and MUST always be in a working state.
- Every spec (feature) MUST be developed on its own branch created directly off `main`.
  Spec branches MUST NOT be branched off other feature branches.
- Changes MUST reach `main` only through a pull request that merges the spec's branch
  into `main`. Direct commits to `main` are not permitted.
- Each pull request MUST verify compliance with the Core Principles (see Governance)
  before it may be merged.

Rationale: Isolating each spec on a branch off `main` keeps features independent and
`main` releasable, while the mandatory pull request provides the review checkpoint where
constitutional compliance is enforced.

## Development Workflow & Quality Gates

- Tests: the logic behind every verdict — inventory loading and column matching, release
  normalization, platform and release catalogue handling, verdict assignment, and report
  generation — MUST have tests, and the existing test suite MUST pass before a change is merged.
  Changes to any of that logic MUST add or update tests covering the new behavior. Because the
  tool offers no offline preview and every run contacts Cisco, the test suite is the primary
  means of verifying an analysis-flow change without credentials: such changes MUST be covered
  by tests that run with no credentials and no network access. The headless property of the shared
  surface (Principle VI) MUST itself be covered by tests: that it prints nothing, does not exit the
  process, does not mutate the caller's inventory, and raises rather than returning verdicts when
  Cisco cannot be reached at all. Where the tool normalises Cisco-published prose for display
  (Technology & Data Constraints -> Advisory scope statements), each permitted normalisation MUST
  have its own test, and a further test MUST assert that no other alteration occurs — otherwise
  "rendered faithfully" is unfalsifiable and drifts one convenience at a time.
- Review: pull requests MUST confirm compliance with the Core Principles, especially
  Principle IV (conservative, traceable analysis), Principle V (secrets/data
  handling), and Principle VI (a change inside the shared surface MUST NOT introduce output, a
  prompt, working-folder access, or a process exit). Any new runtime dependency MUST be explicitly
  justified (Principle I).
- Documentation: the `README.md` and the GitHub Pages landing page (`docs/index.html`)
  MUST stay accurate for the uv install, run, update, and configuration steps whenever
  those flows change. Their instructions MUST remain consistent with each other and with
  the code — including the working-folder inventory and `output/` conventions and where
  files are read and written. A change to the instructions in one MUST be mirrored in the
  other within the same pull request. Neither may describe a capability the tool does not have.
  The `README.md` shared-surface table MUST stay accurate: a module added to or removed from the
  surface, or a change to its public contract, MUST be reflected there in the same pull request.
- Versioning & releases: the committed `VERSION` file is the single source of truth for the
  product version and MUST follow semantic versioning. A release is cut by pushing a git tag
  equal to the current `VERSION` and publishing a matching GitHub Release; the Release workflow
  MUST refuse to publish when the pushed tag does not match `VERSION`. The product version is
  single-sourced from `VERSION` into the package metadata at build time, so the committed
  version, the git tag, and the version the installed tool reports never drift. Bumping
  `VERSION` is an ordinary change that reaches `main` through a pull request (see Branching
  Strategy), and the tag is pushed only after that PR merges. A change to the shared surface's
  public contract (Principle VI) MUST be reflected in the bump — MINOR for an addition, MAJOR for
  an incompatible change — because another product pins a released version of that contract. This
  product version is independent of this constitution's own version. See `CONTRIBUTING.md` for the
  release runbook.

## Governance

This constitution supersedes ad-hoc practice for the Cisco Advisory Impact Analyzer. All
changes MUST comply with the Core Principles; when a change cannot, the reviewer MUST
require either a compliant alternative or an explicit, documented justification recorded
in the pull request.

Amendments to this constitution MUST be made by editing this file, MUST include an
updated Sync Impact Report, and MUST bump the version per semantic versioning:
- MAJOR: backward-incompatible removal or redefinition of a principle or governance rule.
- MINOR: a new principle/section, or materially expanded guidance.
- PATCH: clarifications, wording, and non-semantic refinements.

Compliance is verified at review time. Dependent Spec Kit artifacts (plan, spec, and
tasks templates and their generated documents) MUST remain consistent with the principles
above; the Constitution Check in the planning workflow enforces this on each feature.

**Version**: 3.3.1 | **Ratified**: 2026-07-14 | **Last Amended**: 2026-07-28
