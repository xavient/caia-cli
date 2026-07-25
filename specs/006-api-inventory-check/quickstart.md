# Quickstart & Validation: Inventory-Driven Vulnerability Check via the Cisco PSIRT API

## Prerequisites

- A source checkout with the test suite runnable (`pytest`).
- For live scenarios only: a Cisco API client identifier and secret, obtained per user from
  Cisco's developer portal. Automated validation needs neither.
- An inventory `.xlsx` in the working folder. Scenarios below reference a fixture inventory
  covering every verdict path; see [Fixture inventory](#fixture-inventory).

## Automated validation (primary)

The verdict logic is pure and must be provable without touching Cisco's API:

```bash
python -m pytest -q
```

Everything in the outcome table of [`data-model.md`](./data-model.md) is expected to be covered
by table-driven unit tests over the matching module — release normalisation, model→alias
mapping, catalogue lookups, and each of the ten outcome rows — with no network access. The
report writer is likewise testable offline by rendering a fabricated result set and asserting
against the produced file.

If a change to release normalisation, alias mapping, or verdict derivation is not accompanied by
tests, the Development Workflow gate in the constitution is not satisfied.

## Offline flow check

Exercise the whole run path with no credentials and no network:

```bash
caia --api --dry-run
```

Expected: devices load, each resolves to the check that *would* be made (family, platform
alias, normalised release), nothing is sent to Cisco, no report is written, exit 0.

## Live end-to-end scenarios

### Scenario A — Full inventory run (US1 · P1)

```bash
caia --api
```

Expected: a device count, a distinct-check count lower than the device count, visible progress,
then a written report path. Open the report: every inventory row appears once with exactly one
verdict; Impacted devices list advisories with severities, links, and fixed releases.

### Scenario B — Negatives are earned, not assumed (US2 · P1)

Using the fixture inventory's unanswerable rows, confirm each is **Needs review** and none is
Not impacted:

| Fixture row | Expected reason |
| --- | --- |
| ASA 5525 @ `9.14(4)24` | Cisco does not recognise that release |
| ASA 5515 @ `9.18(4)22` | Release recognised but not listed for that model; the platforms Cisco *does* list are named |
| ISA-3000 @ FTD `7.4.0` | Release recognised but not listed for that model |
| Model `Unknown Appliance 9` | Model could not be identified |
| Blank release | Missing field named |

This is the scenario that matters most. On the team's real 70-row inventory, 15 rows land here
and **zero** are genuinely clean — a build that reports any of them Not impacted has failed,
regardless of what else works.

### Scenario C — Shorthand releases are matched (US2 · P1)

Confirm `9.16(4)67` is assessed rather than reported unrecognised: it must normalise to
`9.16.4.67` and return advisories.

### Scenario D — Report is usable and portable (US3 · P2)

Open the report, filter to Impacted, sort by priority, expand a device with many advisories,
follow an advisory link. Then:

```bash
cp output/impact_report_*.html /tmp/ && open /tmp/impact_report_*.html
```

Disconnect from the network first. Expected: layout, filtering, sorting and expanding all still
work; no element fails to load.

### Scenario E — Credential setup (US4 · P2)

```bash
caia --config
```

Expected: the identifier prompt echoes; the secret prompt does not, and is followed by a
confirmation naming the captured character count and nothing else; valid values report as valid.
Then re-run and submit empty at each Cisco prompt — the saved values must be unchanged.

### Scenario F — Rejected vs unreachable credentials (US4 · P2)

Rejected — supply a deliberately wrong secret at `caia --config`. Expected: Cisco's own reason
is shown, re-entry is offered, and the wrong value is not silently saved.

Unreachable — block egress to `id.cisco.com`, then run `caia --config`. Expected: a message that
distinguishes "could not reach Cisco" from "invalid", and an offer to save unverified with a
warning. Setup must remain completable; a proxy outage must never make correct credentials
unusable.

### Scenario G — Refusal without credentials (US4 · P2)

With no Cisco credentials in the environment or config:

```bash
caia --api
```

Expected: refusal naming which value is missing, pointing at `caia --config`, zero requests to
Cisco, non-zero exit, no report.

### Scenario H — Modes stay separate (US1 · P1)

```bash
caia --api --url https://sec.cloudapps.cisco.com/security/center/viewErp.x?alertId=ERP-75736
```

Expected: refusal stating the two modes are mutually exclusive, no requests, non-zero exit.

Then confirm the existing mode is untouched:

```bash
caia --url <ERP URL>
```

Expected: identical behaviour and an `.xlsx` report, exactly as before this feature.

### Scenario I — Coverage disclosure (US5 · P3)

Open any report and confirm, without reading a single device row, that the summary carries the
run timestamp, inventory filename, device count, per-verdict counts, and both coverage
statements.

### Scenario J — Interrupt (FR-052)

Press `Ctrl-C` during the check phase. Expected: prompt stop, exit 130, no partial report left
behind.

### Scenario K — Untrusted advisory content (FR-033)

Render a report from a fabricated result set whose advisory `summary` and `title` contain
`<script>alert(1)</script>` and an `<a href>`. Expected: both appear as visible text; no script
executes and no live anchor is created from that content. This is not hypothetical — every
advisory Cisco returned during the spike carried raw HTML in `summary`.

## Fixture inventory

A committed fixture must cover, at minimum: one device per verdict path (Impacted, Not
impacted, Needs review × each reason kind), one FMC row (no platform alias — different response
shape), one row whose release uses parenthetical shorthand, one row with an `/ASDM` annotation,
one row with a `-nn` build suffix, and two rows sharing a family/platform/release so
deduplication is observable.

## Acceptance mapping

| Scenario | User story | Key requirements |
| --- | --- | --- |
| A | US1 | FR-001, FR-007, FR-020, FR-022, FR-051 |
| B | US2 | FR-009, FR-010, FR-011, FR-012, SC-003 |
| C | US2 | FR-017 |
| D | US3 | FR-026, FR-029, FR-030 |
| E | US4 | FR-034, FR-037, FR-038, FR-040 |
| F | US4 | FR-041, FR-042, FR-043 |
| G | US4 | FR-048, FR-005 |
| H | US1 | FR-002, FR-003 |
| I | US5 | FR-031, FR-032 |
| J | — | FR-052 |
| K | — | FR-033 |

## Success signal

The feature is validated when the automated suite passes, `--dry-run` resolves every fixture
device without network access, and Scenarios A–K behave as described — with Scenario B treated
as the gate: no unanswerable device may ever be labelled Not impacted.
