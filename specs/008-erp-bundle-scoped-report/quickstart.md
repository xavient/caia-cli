# Quickstart: validating Bundle-Scoped Impact Reporting

**Feature**: 008-erp-bundle-scoped-report · **Date**: 2026-07-28

Runnable scenarios that prove the feature works end to end. Details live in
[data-model.md](./data-model.md) and [contracts/](./contracts/) — this file is the run guide.

## Prerequisites

| # | Requirement | Notes |
| - | ----------- | ----- |
| 1 | Cisco PSIRT API credentials | `caia --config`, or `CISCO_CLIENT_ID` / `CISCO_CLIENT_SECRET` |
| 2 | An inventory `.xlsx` (sheet `FW_List`) in the working folder | The 70-row reference inventory reproduces every number below |
| 3 | Reachable `apix.cisco.com`, `id.cisco.com`, `sec.cloudapps.cisco.com` | The third is new to this feature |
| 4 | A bundle URL | Reference: `https://sec.cloudapps.cisco.com/security/center/viewErp.x?alertId=ERP-75736` |

Install from a checkout:

```bash
uv tool install --from . caia-cli --force
```

## Scenario 1 — Interactive bundle review (US1)

```bash
caia
```

Paste the reference bundle URL at the prompt.

**Expect** — before any inventory work, a confirmation naming the bundle and **25 advisories**;
then the existing progress output; then a report at
`output/impact_report_ERP-75736_<timestamp>.html`.

In the report:

| Check | Expected | Requirement |
| --- | --- | --- |
| Advisory rows | exactly **25** | FR-017, FR-019, SC-002 |
| Rows with ≥1 impacted device | **24** | — |
| Rows with 0 impacted | **1** (`cisco-sa-asa-dos-FCvLD6vR`), present with its population stated | FR-017 |
| `cisco-sa-onprem-fmc-authbypass-5JPp45V2` | 5 devices · 2 affected releases · fixed in 7.4.4 | FR-022, FR-022a, FR-023 |
| Every row's counts | impacted + unaffected + undetermined == population | FR-025, SC-003 |
| Run totals | 70 assessed · 15 undetermined · 27 questions | FR-026a |
| Suppressed count | stated and non-zero | FR-016, SC-009 |
| Undetermined devices | 15, each once, each with a reason | FR-030 |

## Scenario 2 — Undetermined devices are never clean (US1, US4 — the safety property)

```bash
caia --erp ERP-75736
```

Inspect the `cisco-sa-asa-dos-FCvLD6vR` row: **0 impacted, 17 unaffected, 11 undetermined**, out of
an ASA population of 28.

| Check | Expected | Requirement |
| --- | --- | --- |
| The 11 undetermined devices are named in the row | not hidden behind the zero | FR-027 |
| They are yellow **and** labelled in words | remove colour and the meaning survives | FR-024 |
| No count anywhere treats them as unaffected | totals included | FR-028 |
| The row states its population and families | so "0 impacted" cannot read as an all-clear | FR-026 |

**This is the scenario to run first after any report change.** A row showing "0 impacted" without
its 11 undetermined devices is the feature's worst failure mode.

## Scenario 3 — Family scoping (FR-025, FR-027a)

Compare two rows from the same run:

| Row | Covered families | Population | Requirement |
| --- | --- | --- | --- |
| `cisco-sa-onprem-fmc-authbypass-5JPp45V2` | FMC | 5 | FR-026 |
| `cisco-sa-asaftd-ikev2-dos-eBueGdEG` | ASA, FTD | 65 | FR-026 |

**Expect** the FMC row to contain no ASA or FTD device in any of its three groupings — not even as
undetermined. If all 15 undetermined devices appear on the FMC row, scoping is not being applied.

Also confirm the inverse safety property: no device Cisco listed as impacted is ever absent from its
row, whatever the derived family set (FR-027b).

## Scenario 4 — Non-interactive run (US2)

```bash
caia --erp ERP-75736 < /dev/null
echo "exit=$?"
```

**Expect** no prompt, the same report as Scenario 1, `exit=0`.

## Scenario 5 — Declining keeps today's behaviour (US3)

```bash
caia
```

Press Enter at the bundle prompt.

**Expect** the existing whole-fleet report — one row per device — with verdicts and reasons matching
the pre-change product for the same inputs, and **no request to `sec.cloudapps.cisco.com`**
(FR-003, SC-006).

## Scenario 6 — Bundle resolution failures (US5)

Each must be distinguishable, and none may write a report (FR-010, FR-011, SC-007).

```bash
caia --erp https://example.invalid/nope        # not a bundle address  -> exit 2, no request made
caia --erp ERP-00000000                        # reachable, no advisories -> exit 1
caia --erp ERP-75736                           # with the host blocked  -> exit 1, connectivity
```

| Check | Expected |
| --- | --- |
| The first makes **no** network request | rejected on the value alone (FR-004) |
| The connectivity failure says so | not "bad link" (FR-010) |
| No `output/` file appears for any of the three | FR-011 |
| Interactive equivalents re-prompt, and declining falls back to the whole-fleet report | US5 §4 |

## Scenario 7 — Offline, non-overwriting, safe (FR-012, FR-033)

```bash
ls -l output/
```

| Check | Expected | Requirement |
| --- | --- | --- |
| Open the report with networking disabled | renders completely | FR-033 |
| Two runs against the same bundle | two files; neither overwritten | FR-033 |
| Filename | `impact_report_ERP-75736_*.html` | FR-032 |
| Search the file for `<script` from Cisco or page content | none executable | FR-012 |
| Advisory links | new tab, no access to the report document | FR-020 |

## Scenario 8 — Determinism (FR-029)

```bash
caia --erp ERP-75736 && caia --erp ERP-75736
```

**Expect** the advisory rows in the same order in both files. Diffing the two reports should show
only the timestamp and generation metadata.

## Test-suite validation (no credentials, no network)

Per the constitution's Tests gate, every analysis-flow change must be covered without credentials or
network access:

```bash
python -m unittest discover -s tests
```

> If this reports fewer than the full test count or errors on `openpyxl`, the interpreter is missing
> the runtime dependencies. Use `uv run --with openpyxl --with python-dotenv python -m unittest
> discover -s tests`. Baseline before this feature: **272 tests, OK**.

Expected new coverage:

| Area | Must cover |
| --- | --- |
| Bundle page parsing | identifiers from `href`; duplicates collapse to one; identifiers absent from visible text; `Doc ID` cross-check; hostile markup |
| Family derivation | union of both sources; fail-open to every family; the FR-027b invariants |
| Row building | the accounting invariant for every row; zero-impact rows present; release rollup |
| Undetermined handling | never unaffected in any count; present in every covered row; labelled not just coloured |
| Report rendering | escaping of page-derived values; long rows collapsed never truncated; deterministic order |
| Headless property | resolution and filtering print nothing, do not exit, do not mutate the caller's inventory, and raise rather than returning verdicts when Cisco is unreachable |
| CLI | `--erp` parsing, prompt suppression, the three failure exit codes, decline path |

## Constitutional prerequisite

The amendment admitting `sec.cloudapps.cisco.com` and extending the shared surface **must merge
before implementation begins** (research Decision 9). Until it does, Scenario 1 cannot legitimately
run — the tool would be contacting an endpoint its own constitution does not permit.
