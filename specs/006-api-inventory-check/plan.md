# Implementation Plan: Inventory-Driven Vulnerability Check via the Cisco PSIRT API

**Branch**: `006-api-inventory-check` | **Date**: 2026-07-25 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/006-api-inventory-check/spec.md`

## Summary

Add a `caia --api` mode that inverts the tool's question: instead of "given this advisory, which
firewalls are affected?", it asks "given my inventory, which firewalls does Cisco list as
vulnerable, and to what?". Each device's software release and hardware platform are put to
Cisco's PSIRT openVuln API — the same data behind Cisco's public Software Checker — and the
answer is reported directly, so the mode needs no advisory URL and makes no AI call. Output is
one self-contained, timestamped HTML report per run.

The design's centre of gravity is the negative verdict. A feasibility spike against the team's
real 70-row inventory found 15 rows that Cisco could not answer at all — end-of-support releases
purged from its catalogue, and model/release pairings Cisco never shipped — and **zero** rows
that were genuinely clean. Those 15 return the same "empty" answer as a patched device would.
So `Not impacted` is only ever assigned when Cisco positively confirms both that it recognises
the release and that the release runs on that model; every other path, including every failure
mode, resolves to `Needs review` with a specific reason. Local matching heuristics (release
normalisation, model→alias mapping) can only ever *reduce* the number of `Needs review` rows —
they can never manufacture a `Not impacted`.

Three new standard-library-only modules (`psirt.py` for API access, `matching.py` for pure
verdict logic, `html_report.py` for rendering) plus edits to `cli.py`, `config.py` and
`analyzer.py`. No new runtime dependency. The constitution has been amended to 2.2.0 as a
prerequisite — admitting the two new Cisco hosts and the PSIRT API as source data, recording the
HTML report, and reworking Principle IV so the undecided label is mode-appropriate while promoting
this design's positive-confirmation rule into the principle itself.

## Technical Context

**Language/Version**: Python 3.9+ (matches `requires-python` in `pyproject.toml`)

**Primary Dependencies**: None new. Standard library only — `urllib.request`/`urllib.parse`
(token request, API calls, form encoding), `json` (responses), `html` (`escape`, for report
rendering), `re` (release normalisation, model matching), `time` (request pacing),
`datetime`/`pathlib` (report naming and location), `getpass` via the existing `ui.ask_secret`
(secret prompt). Existing runtime deps (`openpyxl`, `python-dotenv`) are untouched and unused by
the new code paths except for inventory loading.

**Storage**: None added. The two Cisco credentials are stored in the existing per-user
configuration file; catalogues are held in memory for the duration of a run and never persisted
(research Decision 11). The only file written is the report.

**Testing**: `unittest` + `unittest.mock` (existing suite under `tests/`, run via `pytest`). The
verdict logic lives in a pure module so all ten rows of the outcome table are covered by
table-driven tests with no network. New: `tests/test_matching.py`, `tests/test_psirt.py`,
`tests/test_html_report.py`; extended: `tests/test_config.py` (Cisco keys, prompts,
verification outcomes), `tests/test_cli.py` (`--api` parsing, mutual exclusion, exit codes).

**Target Platform**: macOS, Windows, Linux (Constitution II).

**Project Type**: Single-project CLI (installed as the `caia` console script).

**Performance Goals**: Bounded by Cisco's quota, not by local work. 30 requests/minute binds →
pace at ~1 request per 2.1 s. Real 70-row inventory: 27 checks + 5 catalogue + 1 token = 33
requests ≈ 70 s (measured ~83 s at 2.5 s spacing). A 1,000-row inventory collapsing at the same
ratio: ~385 checks ≈ 14 min. Pathological all-distinct 1,000 rows: ~35 min, still inside the
5,000/day cap. Progress reporting is required precisely because these are minutes, not seconds.

**Constraints**: Never assign `Not impacted` without positive confirmation (Principle IV, the
feature's core safety property); no new runtime dependency (Principle I); identical behaviour on
all three platforms (Principle II); report must be a single file that works offline and after
being emailed; all Cisco-supplied content escaped at interpolation (every advisory observed
carried raw HTML in `summary`); no credential fragment in any output; existing advisory-driven
mode bit-for-bit unchanged.

**Scale/Scope**: 3 new modules (~600–800 lines total, majority in the pure matching module and
the report writer), 3 modified modules, 3 new test modules + 2 extended, 1 committed fixture
inventory, docs updates in `README.md` and `docs/index.html`, and a constitution amendment. No
new directories beyond `specs/`.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Evaluated against the Cisco Advisory Impact Agent Constitution **v2.2.0**, which was amended as
a prerequisite of this feature (see [Constitution amendment](#constitution-amendment-applied)
below). All gates now pass unconditionally.

- **I. Standard-Library-First & Minimal Dependencies** — PASS. No new runtime dependency. HTTP
  via `urllib`, JSON via `json`, escaping via `html.escape`, report composed by string
  templating. A template engine and a CDN-hosted table-sort library were both considered and
  rejected (research Decision 12); neither is needed and the second would break the offline
  requirement.

- **II. Cross-Platform Parity** — PASS. All network and parsing code is platform-neutral;
  `pathlib` handles report paths; the per-user config location already resolves per-OS.
  Per-keystroke secret masking — the one place platform-specific terminal handling would have
  been required — is deliberately **not** implemented (Decision 13): it would need `termios`/
  `tty` on Unix and `msvcrt` on Windows plus per-platform handling of backspace, `Ctrl-C` and
  bracketed paste, which is exactly the divergence this principle treats as a correctness bug.
  FR-039's documented fallback (a non-echoing prompt) is used instead, and FR-038's length
  confirmation delivers the actual assurance the user asked for on every terminal.

- **III. CLI-First, Scriptable Interface** — PASS. `--api` is reachable from the CLI and works
  fully flag-driven with `--inventory`/`--sheet`/`--output-dir`, so it needs no interactive
  input. `--dry-run` exercises the flow with no network (FR-006), satisfying the workflow gate
  below. Exit codes are meaningful: 0 for a completed run including an all-`Needs review` one,
  non-zero for missing/rejected credentials, unusable inventory, unwritable output, and mode
  conflict, 130 on interrupt. Every refusal states what failed and how to fix it.

- **IV. Conservative & Traceable Analysis (NON-NEGOTIABLE)** — PASS, and this principle drove
  the design rather than merely permitting it.
  - *Never overstate risk*: `Impacted` is reported as "Cisco lists this release on this platform
    as affected", explicitly not "exploitable", and the report says so (FR-032).
  - *Insufficient data must not be a guess*: `Not impacted` requires two positive confirmations;
    all ten failure paths in the outcome table resolve to `Needs review` (data-model.md). The
    tool never substitutes a nearby release or drops the platform to obtain an answer (FR-013) —
    both were considered and rejected as guesses.
  - *Traceable to official Cisco source data*: every verdict comes from Cisco's published
    advisory data, and each advisory carries its `publicationUrl` so a reader can verify it.
  - *AI output normalised*: N/A by construction — this mode makes no AI call, and the amended
    clause is now scoped to modes that use AI.
  - *Label*: the amended principle accepts `Needs review` for the inventory-driven check
    explicitly, and now also states the positive-confirmation rule this feature depends on —
    "not affected" may never rest on the mere absence of a result.

- **V. Secrets Hygiene & Data Locality** — PASS. Both Cisco values live only in the existing
  per-user config file (owner-only where the OS supports it, outside any working folder) or the
  environment; neither is ever logged, printed, or written to the report or a filename (FR-049),
  including in verification failure messages, where Cisco's error text is surfaced without
  echoing request parameters. The tool refuses to run when a required secret is missing (FR-048).
  Inventory data stays local: **only** the derived triple (family, platform alias, normalised
  release) is sent to Cisco — never a firewall name, never a whole row — which is a strictly
  smaller disclosure than the existing mode makes to the AI endpoint. `.gitignore` already
  excludes secrets, inventory and reports; the new `impact_report_*.html` output lands in the
  already-ignored `output/`, to be confirmed as a task.

- **Technology & Data Constraints** — PASS (as amended). The pre-amendment constraints named only
  `sec.cloudapps.cisco.com` and `api.fuelix.ai`, and required that "adding any further external
  endpoint the analyzer itself contacts remains a reviewed change". That review was carried out
  and the amendment applied: `apix.cisco.com` and `id.cisco.com` are now permitted, scoped to
  advisory data and token issuance, with an explicit constraint that only the derived
  family/platform/release triple may be sent — never a firewall name or other inventory
  identifier. The "Source of truth" and "Inputs/outputs" bullets were aligned in the same edit.

- **Development Workflow & Quality Gates** — PASS (obligations captured as tasks). Release
  normalisation, alias mapping and verdict derivation are inventory-matching logic and therefore
  *must* have tests; the pure `matching.py` boundary exists to make that exhaustive and
  network-free. `--dry-run` keeps verification cheap. `README.md` and `docs/index.html` must both
  document the new mode, its credential prerequisite and its HTML output, mirrored in the same
  PR. Work proceeds on `006-api-inventory-check` off `main` and merges via PR.

### Constitution amendment (applied)

Applied as one edit to `.specify/memory/constitution.md`, bumping **2.1.0 → 2.2.0** (MINOR:
materially expanded guidance, no principle removed or redefined), with a Sync Impact Report and
`Last Amended` set to 2026-07-25. Four clauses:

1. **Networking** — add `apix.cisco.com` and `id.cisco.com` as endpoints the analyzer contacts,
   scoped to advisory data and token issuance, and note that only the derived
   family/platform/release triple is sent — no inventory identifiers.
2. **Source of truth** — record Cisco's PSIRT advisory API alongside ERP pages and CSAF JSON as
   official Cisco source data.
3. **Inputs/outputs** — record that `--api` writes `impact_report_*.html` beside the existing
   `analysis_output_*.xlsx`.
4. **Principle IV wording** — the undecidable result now carries a mode-appropriate label, with
   both `Indeterminate` (advisory-driven report) and `Needs review` (inventory-driven report)
   named as conforming. The requirement itself is unchanged: an undecidable device must be
   labelled undecidable and never guessed. The AI-normalization clause is scoped to modes that
   use AI, since this one does not.

   The amendment also **strengthens** the principle beyond what this feature strictly needed, by
   promoting the design's central safety property into the constitution itself: a determination
   that a device is *not* affected must rest on positive confirmation from Cisco's data, never on
   the mere absence of a result, and an undecided device must never be presented as unaffected.
   That rule was previously implicit. Making it explicit is what stops the next feature — or the
   next contributor — from reintroducing the failure mode the spike found, where 15 of 70 real
   inventory rows returned "nothing found" for reasons that had nothing to do with being clean.

   The alternative — renaming this mode's verdict to `Indeterminate` — was considered and not
   chosen, because `Needs review` states what the reader should *do*, and the reason attached to
   it is a data-quality action item rather than an analytical dead end.

**Result (pre-Phase 0)**: PASS. The amendment has been applied, so no gate is conditional and no
principle is violated. Complexity Tracking is empty.

**Re-check (post-Phase 1 design)**: PASS — unchanged, with two design decisions strengthening
rather than weakening the gates. (a) Principle IV: research Decisions 4 and 5 make every
heuristic fail *closed* — an unmappable model, an unreconcilable platform name, a `429`, or an
unparseable body all land in `Needs review`, so no local guess can produce a false all-clear;
Decision 5 also documents the observed `FPRNGFW` platform-name mismatch between two Cisco
endpoints that would have broken a naive name comparison. (b) Principle I: the final design adds
no dependency, and Decision 12's escaping requirement is grounded in the observation that all
103 advisories returned during the spike carried raw HTML in `summary`. With the amendment applied
there are no outstanding prerequisites; the remaining gate obligations (tests for matching logic,
mirrored README/`docs/index.html` updates) are ordinary tasks. Complexity Tracking remains empty.

## Project Structure

### Documentation (this feature)

```text
specs/006-api-inventory-check/
├── plan.md                      # This file (/speckit-plan command output)
├── research.md                  # Phase 0 output — 15 decisions, spike-verified
├── data-model.md                # Phase 1 output — entities + outcome/exit state maps
├── quickstart.md                # Phase 1 output — validation scenarios A–K
├── contracts/
│   ├── api-run-cli.md           # Phase 1 output — `caia --api` CLI contract
│   ├── config-cli.md            # Phase 1 output — extended `caia --config` contract
│   ├── psirt-access.md          # Phase 1 output — external Cisco API contract
│   └── html-report.md           # Phase 1 output — report output contract
├── checklists/
│   └── requirements.md          # Spec quality checklist (from /speckit-specify)
└── tasks.md                     # Phase 2 output (/speckit-tasks — NOT created by /speckit-plan)
```

### Source Code (repository root)

```text
cisco_advisory_impact_agent/
├── psirt.py          # NEW: token acquisition, paced requests, the three endpoints,
│                     #      status→outcome classification. Only module talking to the API.
├── matching.py       # NEW: pure functions — release normalisation, model→alias mapping,
│                     #      catalogue lookups, verdict derivation. No I/O.
├── html_report.py    # NEW: single-file report rendering; escapes all Cisco content.
├── analyzer.py       # MODIFIED: add run_api() beside run(); reuse inventory loading,
│                     #           output-dir handling, and ui conventions.
├── cli.py            # MODIFIED: --api flag, mutual-exclusion guard, dispatch.
├── config.py         # MODIFIED: Cisco credential keys, two prompts, verification call-out,
│                     #           AI key no longer mandatory.
├── inventory.py      # REUSED unchanged: discovery, column tolerance, combo grouping.
├── ui.py             # REUSED: ask/ask_secret/select/ok/warn/fail/info; may add a
│                     #         secret-length confirmation helper.
├── cisco.py          # UNTOUCHED (ERP/CSAF path).
├── fuelix.py         # UNTOUCHED (not called in this mode).
└── report.py         # UNTOUCHED (xlsx report for the existing mode).

tests/
├── test_matching.py     # NEW: normalisation, alias mapping, all 10 outcome rows
├── test_psirt.py        # NEW: status→outcome classification, pacing, token reuse (mocked)
├── test_html_report.py  # NEW: structure, counts, escaping, no external references
├── test_config.py       # MODIFIED: Cisco keys, prompt visibility, 3 verification outcomes
├── test_cli.py          # MODIFIED: --api parsing, mutual exclusion, exit codes
└── fixtures/            # NEW: inventory covering every verdict path (see quickstart.md)

.specify/memory/constitution.md  # DONE: amended 2.1.0 → 2.2.0 (prerequisite, already applied)
README.md                        # MODIFIED: --api mode, Cisco credential prerequisite, HTML output
docs/index.html                  # MODIFIED: mirror the above (Documentation gate)
```

**Structure Decision**: Single-project CLI, extending the existing one-concern-per-module
layout. `psirt.py` parallels `cisco.py` (ERP/CSAF) and `fuelix.py` (AI) — one module per external
service, which is the shape the project already uses. The decisive choice is splitting
`matching.py` out as pure, I/O-free logic: every safety rule in this feature lives there, and
that boundary is what makes the ten-row outcome table provable by unit test rather than only
observable against Cisco's live API. `analyzer.py` gains a second flow rather than branching
inside the existing one, keeping FR-002's "existing mode unchanged" verifiable by inspection.

## Complexity Tracking

> No Constitution Check violations — this section is intentionally empty. The one conditional
> item (two new external endpoints) is a constraint that explicitly gates on review rather than
> a violation; the review and the required amendment are recorded in the Constitution Check
> above and carried as a prerequisite task.
