# Implementation Plan: Decommission the FueliX AI Analyzer

**Branch**: `007-decommission-ai-analyzer` | **Date**: 2026-07-26 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/007-decommission-ai-analyzer/spec.md`

## Summary

Retire the advisory-driven, AI-assisted analysis so the inventory-driven Cisco PSIRT check
delivered by spec 006 becomes the tool's only behaviour. Running `caia` with no options now does
what `caia --api` used to do; the FueliX client, the ERP/CSAF fetch-and-extract path, the Excel
report writer, the AI credential, and five command-line options are deleted outright.

This is a subtraction, and the design's centre of gravity is **not changing the surviving check
while removing the mode it shares plumbing with**. `analyzer.py` holds both flows and they share
inventory discovery, output-directory resolution, and error helpers; `cli.py` holds one parser for
both; `config.py` holds both credential sets. The risk is not that the deletion is hard — it is
that a shared helper gets altered in passing and a verdict changes. FR-006 makes behavioural
equivalence a requirement and SC-003 measures it, so the existing `tests/test_api_flow.py` suite is
treated as a frozen regression guard: it must pass with no substantive edit beyond dropping the
four dry-run cases and the AI-key case.

Three modules are deleted (`fuelix.py`, `cisco.py`, `report.py` — 476 lines), `analyzer.py` loses
roughly its first half, and `inventory.py` loses the AI-only combo compaction. One genuinely new
piece of behaviour is added: a **removed-option guard**. FR-011 requires a retired option to
outrank every other option including `--help`, and argparse cannot express that — verified
empirically, `caia --api --help` prints help and exits 0 once `--api` is simply absent from the
parser. The guard is therefore an explicit scan of `argv` before the parser is built.

No new runtime dependency; two are re-justified and both stay. The constitution was amended to
3.0.0 as a prerequisite (already committed on this branch), removing every AI-provider rule and
deleting the dry-run quality gate.

## Technical Context

**Language/Version**: Python 3.9+ (matches `requires-python` in `pyproject.toml`)

**Primary Dependencies**: None added; none removed. `openpyxl` is re-justified — it is still
required to *read* the inventory workbook (`inventory.load_inventory`) even though the Excel
*writer* is deleted with `report.py`. `python-dotenv` is re-justified — working-folder `.env`
support is retained for automation (spec Assumptions), with only its AI variables withdrawn.
Standard library only for everything this feature touches: `argparse` (option surface), `sys`
(argv scan, TTY checks), `pathlib`/`os` (config paths, unchanged).

**Storage**: The per-user configuration file, whose managed key set shrinks from five keys to two.
No format change, no migration step — obsolete keys are ignored on read and dropped on the next
save. See [contracts/config-file.md](./contracts/config-file.md).

**Testing**: `unittest` + `unittest.mock` under `tests/`. `tests/test_extraction.py` is deleted
whole (it tests CSAF extraction only). `tests/test_api_flow.py` is the frozen regression guard for
FR-006 — five cases removed, the remaining 33 must pass unchanged. Pruned: `tests/test_config.py`
(AI settings and prompts), `tests/test_cli.py` (`ApiFlagTests` → removed-option guard tests),
`tests/test_folders.py` (`WriteReportTests`), `tests/test_banner.py` (product name assertion).
New coverage: the removed-option guard, including precedence over `--help` and the
resembling-option case.

**Target Platform**: macOS, Windows, Linux (Constitution II).

**Project Type**: Single-project CLI (installed as the `caia` console script).

**Performance Goals**: Unchanged. This feature adds no work to a run; the argv scan is O(number of
arguments) and runs before anything else. The surviving check's timing profile is entirely spec
006's and must not move.

**Constraints**: Behavioural equivalence of the surviving check is a hard constraint, not a goal
(FR-006, SC-003). Reports written by earlier versions must remain readable and untouched. Every
invocation now requires Cisco credentials and contacts Cisco — there is no offline path left, which
is the accepted cost of removing the dry run.

**Scale/Scope**: ~800 lines deleted across 3 whole modules and 4 partial ones; ~40 lines of new
guard logic; 5 command-line options withdrawn; 5 documentation and packaging surfaces corrected;
1 constitutional amendment (already landed).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Evaluated against constitution **v3.0.0** (amended on this branch as a prerequisite of this
feature; see [.specify/memory/constitution.md](../../.specify/memory/constitution.md)).

| Principle / gate | Verdict | Evidence |
|---|---|---|
| **I. Standard-Library-First & Minimal Dependencies** | ✅ Pass | Net removal of code and of one external service. No dependency added. Both surviving dependencies are re-justified per the principle's new "a dependency that outlives its purpose MUST be removed" clause: `openpyxl` still reads the inventory, `python-dotenv` still loads `.env` (research D7). |
| **II. Cross-Platform Parity** | ✅ Pass | No OS-conditional code added or removed. Config path resolution, the only OS-aware logic touched, is untouched in substance — only its managed key set changes. |
| **III. CLI-First, Scriptable Interface** | ✅ Pass | Every surviving capability stays reachable from the command line, flag-driven operation is preserved, exit codes keep their meanings (FR-010 reuses the argument-error status; `130` on interrupt unchanged). The principle's clause that a withdrawn option MUST be refused by name rather than falling through to a generic error is satisfied by FR-010/FR-011 and is the reason the removed-option guard exists. |
| **IV. Conservative & Traceable Analysis (NON-NEGOTIABLE)** | ✅ Pass | The verdict logic in `matching.py` is not touched except to drop a now-dead parameter (research D6). `Needs review` becomes the sole undecided label, as the amended principle requires. Positive confirmation before `Not impacted` is untouched. FR-006 forbids any observable change to verdicts, and SC-003 measures it. |
| **V. Secrets Hygiene & Data Locality** | ✅ Pass | Strictly improved: one credential instead of two, one fewer external destination, and the AI endpoint — which received the largest disclosure — is gone. The principle's bound (only family, platform, release may leave the machine) is now the tool's actual maximum rather than its minimum. |
| **Source of truth** (Cisco PSIRT API only) | ✅ Pass | ERP pages and CSAF JSON are no longer fetched; `sec.cloudapps.cisco.com` survives only as link text inside the report. |
| **Inputs/outputs** (one timestamped HTML report) | ✅ Pass | The Excel writer is deleted; `impact_report_*.html` becomes the only output. Never-overwrite and self-contained rendering are untouched. |
| **Networking** (declared destinations only) | ✅ Pass | Contacted destinations reduce to `apix.cisco.com`, `id.cisco.com`, and GitHub for version checks. No destination is added. |
| **Tests gate** | ✅ Pass | The surviving verdict logic keeps its tests, and the new guard gets its own. The amended gate's requirement that analysis-flow changes be covered by tests running with no credentials and no network is met — the whole `test_api_flow.py` suite uses a fake client and touches no network. |
| **Documentation gate** | ✅ Pass | FR-026 and FR-027 require `README.md` and `docs/index.html` to be corrected and mutually consistent within this same change. |
| **Versioning & releases gate** | ✅ Pass | FR-037 sets `VERSION` to 4.0.0; the tag is pushed only after the PR merges. |
| **Branching Strategy** | ✅ Pass | Work is on `007-decommission-ai-analyzer`, cut from `main`, reaching `main` by pull request. |

**Result: no violations.** The Complexity Tracking section is therefore omitted.

*Post-Phase 1 re-check: still passing. The design added one guard function and three contracts; it
introduced no dependency, no new external destination, no new persisted data, and no change to the
verdict path. See the re-check note at the end of this document.*

## Project Structure

### Documentation (this feature)

```text
specs/007-decommission-ai-analyzer/
├── plan.md              # This file
├── research.md          # Phase 0 output — 11 decisions
├── data-model.md        # Phase 1 output — entities that change, and those that must not
├── quickstart.md        # Phase 1 output — validation scenarios
├── contracts/
│   ├── cli-surface.md   # The complete post-change command surface
│   ├── config-file.md   # Per-user configuration format and key set
│   └── product-copy.md  # The canonical tagline and description, and where each appears
├── checklists/
│   └── requirements.md  # Spec quality checklist (from /speckit-specify)
└── tasks.md             # Phase 2 output (/speckit-tasks — NOT created here)
```

### Source Code (repository root)

```text
caia/
├── __init__.py          # EDIT   docstring: drop "AI-driven"
├── cli.py               # EDIT   remove 5 options; add removed-option guard; reword
│                        #        description, --config and --yes help; simplify dispatch
├── config.py            # EDIT   drop 3 AI keys, DEFAULTS, fuelix import; Cisco-only prompts
├── analyzer.py          # EDIT   delete run() and the advisory path; run_api() -> run()
├── inventory.py         # EDIT   delete build_combos() and expand_combo_ids()
├── matching.py          # EDIT   drop the now-dead validate_alias parameter
├── ui.py                # EDIT   _NAME and _SLOGAN
├── psirt.py             # EDIT   docstring only (references the deleted siblings)
├── html_report.py       # KEEP   untouched
├── version.py           # KEEP   untouched
├── fuelix.py            # DELETE (217 lines)
├── cisco.py             # DELETE (198 lines)
└── report.py            # DELETE (61 lines)

tests/
├── test_api_flow.py     # PRUNE  frozen regression guard; remove 4 dry-run + 1 AI-key case
├── test_cli.py          # PRUNE  ApiFlagTests -> removed-option guard tests
├── test_config.py       # PRUNE  AI settings, prompts, and defaults
├── test_folders.py      # PRUNE  WriteReportTests (Excel writer)
├── test_banner.py       # PRUNE  product name assertion
├── test_matching.py     # KEEP   untouched
├── test_psirt.py        # KEEP   untouched
├── test_html_report.py  # KEEP   untouched
├── test_version.py      # KEEP   untouched
└── test_extraction.py   # DELETE (75 lines — CSAF extraction only)

tools/install-test.sh    # EDIT   drop advisory-mode and dry-run steps
docs/index.html          # EDIT   title, meta, hero, feature card, prerequisites, run steps
README.md                # EDIT   the largest single edit; see research D11
.env.example             # EDIT   Cisco variables only
pyproject.toml           # EDIT   description
VERSION                  # EDIT   3.0.0 -> 4.0.0
```

**Structure Decision**: Single-project CLI, unchanged. This feature adds no module and no
directory; it deletes three modules and edits eight. The package layout, the console-script entry
point, and the test layout all stay exactly as they are — a removal that reorganised the tree would
make the behavioural-equivalence review harder for no benefit.

## Phase 0 — Research

See [research.md](./research.md). Eleven decisions, the load-bearing ones being:

- **D1** — the removed-option guard must run before `parse_args`, because argparse gives `--help`
  precedence over an unrecognised argument (verified empirically). This is the only new behaviour
  in the feature.
- **D2** — the guard matches option names exactly, so abbreviations and misspellings fall through
  to argparse's ordinary unknown-argument error, satisfying FR-012 for free.
- **D9** — behavioural equivalence is proven by capturing a report from the current `--api` path
  before the change and diffing it against the post-change `caia` output for the same inputs.

## Phase 1 — Design & Contracts

- [data-model.md](./data-model.md) — the three entities that change shape, and an explicit list of
  the entities that must **not** change (device, verdict, reason, advisory, report), since this is
  a removal and the unchanged set is the part under threat.
- [contracts/cli-surface.md](./contracts/cli-surface.md) — every surviving option, every removed
  option with its refusal message, the precedence rule, and the exit-code table.
- [contracts/config-file.md](./contracts/config-file.md) — the managed key set, the on-disk format,
  and the read/write behaviour for files written by earlier versions.
- [contracts/product-copy.md](./contracts/product-copy.md) — the canonical tagline and one-line
  description with the exact surfaces each appears on, so FR-023's "verbatim" requirement is
  checkable rather than aspirational.
- [quickstart.md](./quickstart.md) — validation scenarios covering each user story, including the
  before/after report diff that proves FR-006.

## Post-Design Constitution Re-check

Re-evaluated after Phase 1: **still no violations.**

The design introduces one function (the removed-option guard), no dependency, no external
destination, no persisted data, and no change to the verdict path. Two points were checked
specifically because a removal can quietly breach a principle:

- **Principle III** requires every capability to stay reachable from the command line. Removing the
  dry run removes a capability rather than hiding one, which the amended constitution now
  contemplates — the gate that depended on it was deleted in the same amendment. No surviving
  capability becomes unreachable.
- **Principle I's** minimal-dependency rule cuts both ways after a removal. Both surviving
  dependencies were re-justified against surviving behaviour (research D7) rather than retained by
  inertia; neither is now unused.
