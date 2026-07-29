# Quickstart: validating the Affected Products column

**Feature**: 009-affected-products-column · **Date**: 2026-07-28

The automated suite is the primary validation. Every rule in this feature — retrieval classification,
the two normalisations, the extract, escaping, unavailability — is provable with **no credentials and
no network**, from recorded documents. The live run at the end confirms the wiring, not the logic.

## Prerequisites

```bash
uv sync
```

Credentials are needed only for the live run (§4). Sections 1–3 need neither.

## 1. The automated suite

```bash
.venv/bin/python -m unittest discover -s tests
```

Expected: `OK`, with the pre-feature baseline of **402 tests** plus this feature's additions. The
constitution's Tests gate requires every one of these to run without credentials or network access.

Coverage this feature must add:

| Area | What is asserted | Requirement |
| --- | --- | --- |
| `tests/test_csaf.py` — normalisation | One test **per normalisation**, plus one asserting no other alteration occurs | FR-013, FR-014, FR-015 |
| — worked example | Rendered text matches the expected output **character for character** | SC-003 |
| — structure | Paragraphs, sub-headings and one-item-per-line lists all survive | FR-017 |
| — extract | Leads with the scope claim; sub-heading titles only; procedure-heading advisory does not lose its scope claim | FR-031, FR-048 |
| — guard | A statement Cisco published non-empty is never emptied | FR-016 |
| — incremental read | `document` parses from a partial buffer; strict decode treats a split character as "read more" | FR-040 |
| — classification | Each of the five causes is reached, and each is distinct | FR-027, FR-044, FR-045 |
| — retry | Retried once on transport failure; **not** retried on empty body, unreadable content, or identity mismatch; never more than two attempts | FR-043 |
| — pacing | Sequential with a delay, asserted via an injected clock — no real waiting | FR-046 |
| — identity | A document naming another advisory is rejected, not rendered | FR-020 |
| — headless | Prints nothing, does not exit, writes no file, consults no working folder | FR-038 |
| `tests/test_bundle.py` | `Row.csaf_url`; `scope_targets()` covers every bundle advisory; accounting invariant unchanged | FR-019, SC-011 |
| `tests/test_bundle_report.py` | Three column titles; no `Published` column; date beside CVSS; both headings; provenance line; unavailable renders with cause and never blank; `<details>` used so text stays searchable | FR-001–FR-009, FR-026, FR-032 |
| — escaping | A statement containing `<interface_name>` and `Devices > VPN` renders those characters **and** loses no surrounding text | FR-018, SC-005 |
| — hostile input | Script-like content in a statement cannot alter structure, styling or behaviour | FR-018 |
| `tests/test_bundle_flow.py` | Verdicts, reasons and counts byte-identical with retrieval succeeding, failing partially, and failing entirely | FR-029, SC-006 |
| — no disk writes | No retrieved document reaches disk; no temporary folder created | FR-025 |
| — progress | Progress reported through the callback | FR-047 |

New fixture: `tests/fixtures/csaf_documents.py` — recorded `document` objects covering the worked
example, a multi-section product-heading advisory, the procedure-heading advisory
(`cisco-sa-ftd-tcp-dos-rHfqnwRg`), one with raw `<`/`>`/`&`, and the four failure bodies.

## 2. Prove the escaping trap is closed

The one failure that is invisible in a passing test suite if you only check that text *appears*.
`FR-018` is about text that **disappears**:

```bash
.venv/bin/python -m unittest tests.test_bundle_report -k escap -v
```

Then confirm by eye in a rendered report that a statement containing `<interface_name>` shows the
placeholder **and** the words after it. An unescaped render deletes both silently — the test must
assert the trailing text is present, not merely that nothing crashed.

## 3. Render a report offline and read it

```bash
.venv/bin/python -m unittest tests.test_bundle_report -v
```

Then open the report a test wrote (or generate one from fixtures) and check, by eye:

- [ ] Headers read `Advisory`, `Affected Products`, `Your impacted devices` — no `Published` column.
- [ ] The publication date sits beside `CVSS 10.0`, smaller and subordinate.
- [ ] Each cell shows `Vulnerable Products` then `Products Confirmed Not Vulnerable`.
- [ ] The column says, once, that this is Cisco's own statement and not a finding about your fleet.
- [ ] A long statement shows the scope claim then its sub-heading titles, with `show full statement`.
- [ ] A short statement has **no** disclosure control at all.
- [ ] Ctrl+F for a phrase that appears only inside a collapsed statement — it is found.
- [ ] Print preview (or Cmd+P → PDF): every statement is present in full.
- [ ] Expand one row: no other row's columns shift width or position.
- [ ] `Expand all` opens the scope disclosures too.
- [ ] An unavailable cell names its cause in words and could not be read as "no products affected".
- [ ] Render in greyscale: every distinction still legible.

## 4. Live run

```bash
caia --erp https://sec.cloudapps.cisco.com/security/center/viewErp.x?alertId=ERP-75736
```

Expected against the reference bundle:

| Observation | Expected |
| --- | --- |
| Advisory-API requests | **Unchanged** from a 4.2.1 run — scope retrieval adds none (FR-024) |
| Scope retrievals | 25, sequential, with a courtesy delay (FR-046) |
| Bytes transferred for them | ~424 KB, **not** 12.9 MB (FR-040) |
| Added elapsed time | A small fraction of the assessment — measured ~12 s against ~72 s (FR-039, SC-009) |
| Progress | Visible during retrieval; no silent pause (FR-047) |
| Rows with both statements | 25 of 25 (FR-009) |
| Header | States the missing-statement count, **including zero** (FR-030) |

Then verify provenance by hand for one advisory (SC-004): open Cisco's page for
`cisco-sa-onprem-fmc-authbypass-5JPp45V2` and compare its two sections against the rendered cell. Every
difference must be attributable to FR-014 (link markup removed) or FR-015 (navigational sentence
removed). Anything else is a defect.

## 5. Prove failure is non-fatal

Point retrieval at an unreachable host (or block the host) and re-run:

- [ ] The run completes and writes a report.
- [ ] Every device verdict, reason and count is identical to the successful run (SC-006).
- [ ] All 25 cells state unavailable with the `unreachable` cause — none is blank (FR-026).
- [ ] The header reports 25 missing (FR-030).
- [ ] Each advisory identifier is still a link to Cisco.

Then request a non-existent advisory's document directly to confirm the trap in the contract:

```bash
curl -sS -o /dev/null -w "HTTP %{http_code}, %{size_download} bytes\n" "https://sec.cloudapps.cisco.com/security/center/contentjson/CiscoSecurityAdvisory/cisco-sa-does-not-exist-XXXX/csaf/cisco-sa-does-not-exist-XXXX.json"
```

Expected: **`HTTP 200, 0 bytes`**. This is why FR-027 forbids classifying on status alone — and the
`no-content` path must be reached from the empty body, not from a `404` that never arrives.

## 6. Gates before the PR

- [ ] `.venv/bin/python -m unittest discover -s tests` → `OK`.
- [x] Constitution bumped to **3.3.1** — `csaf` added to Principle VI's module enumeration and to the
      Consumers released-interface list. *(Done ahead of implementation; see the ordering note in that
      amendment's Sync Impact Report.)*
- [ ] `README.md` shared-surface table: `csaf.py` row added, `erp.py` row corrected (it currently
      claims to be the only module that talks to Cisco's Security Center).
- [ ] `docs/index.html` consistent with `README.md`.
- [ ] `VERSION` → **4.3.0** (additive report change plus a shared-surface addition).
- [ ] No new runtime dependency (FR-042); `pyproject.toml` unchanged.
