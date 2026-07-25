# CLI Contract: `caia --api`

## Invocation

```bash
caia --api
caia --api --inventory PATH --sheet NAME --output-dir DIR
caia --api --dry-run
```

`--api` selects the inventory-driven mode. It takes no argument and requires no URL.

### Mode precedence

Existing lifecycle flags keep their current precedence and are unaffected:
`--version` → `--update` → `--uninstall` → `--config` → run. `--api` is a modifier of the
*run* mode, evaluated only when no lifecycle flag is present.

### Mutual exclusion

`--api` and the advisory-driven mode are mutually exclusive (FR-003). Supplying `--api`
together with `--url` is refused before any network access:

- message names both flags and states that the two modes answer different questions
- no request is made to Cisco or to the AI service
- exit non-zero

`--api` with no `--url` never prompts for a URL. The advisory-driven mode's URL prompt is
reached only when `--api` is absent.

### Flags honoured in this mode

| Flag | Behaviour |
| --- | --- |
| `--inventory PATH` | Same as today: use this file instead of discovering one |
| `--sheet NAME` | Same as today |
| `--output-dir DIR` | Report destination; default `./output` |
| `--dry-run` | Resolve every device to the check that would be made and report it; contact Cisco not at all; write no report (FR-006) |
| `--no-update-check` | Unchanged |

A fully flag-driven `caia --api --inventory ... --output-dir ...` run requires no interactive
input (FR-004, Principle III).

`--keep-temp` / `--no-keep-temp` have no effect in this mode — it downloads no advisory files.

## Preconditions, in order

Checked before any request to Cisco:

1. **Mutual exclusion** — `--api` with `--url` → refuse, exit non-zero.
2. **Credentials** — client identifier and client secret both resolvable (environment, then
   per-user config; empty or whitespace-only counts as absent). Missing → name which one is
   missing, direct the user to `caia --config`, make no request, exit non-zero (FR-047, FR-048).
   The AI service key is **not** required and is not consulted (FR-005).
3. **Inventory** — discovered or supplied, loadable, and containing at least one usable row.
   Otherwise an actionable message, exit non-zero (FR-055).
4. **Output folder** — creatable and writable. Otherwise report the attempted path, exit
   non-zero (FR-054).

## Run sequence

1. Acquire an access token. Rejected credentials → report an authentication problem, distinct
   in wording from "no advisories apply", produce no verdicts and no report, exit non-zero
   (FR-014).
2. Fetch the platform catalogue and release catalogue for each family present in the
   inventory (Decision 11).
3. Collapse devices to distinct checks (FR-020).
4. Ask Cisco once per check, paced within quota (FR-050), reporting progress (FR-051).
5. Derive each device's verdict from the outcome table in `data-model.md`.
6. Write one timestamped report and print its path.

## Progress output

Progress must make a multi-minute run legible (FR-051): the number of devices loaded, the
number of distinct checks to perform, and advancement through those checks. It must never
include a credential value or any fragment of one (FR-049).

## Outcomes and exit codes

| Outcome | Report | Exit |
| --- | --- | --- |
| Completed — any mix of verdicts, including every device Needs review | written | 0 |
| Completed partially — Cisco unreachable or quota reached mid-run; remaining devices Needs review, summary flagged partial | written | 0 |
| `--dry-run` completed | none | 0 |
| `--api` with `--url` | none | non-zero |
| Credentials missing | none | non-zero |
| Credentials rejected | none | non-zero |
| Inventory unusable or empty | none | non-zero |
| Output folder unwritable | none | non-zero |
| Interrupted by operator | none | 130 |

A run that produced a report is a success even when nothing could be determined (FR-053) —
the exit status reports whether the run completed, not what the verdicts were.

## Invariants (every outcome)

- No credential value appears in printed output, in the report, in an error message, or in a
  filename (FR-049).
- No existing report is modified or overwritten (FR-023).
- The inventory file is never written to.
- No call is made to the AI service (FR-005).
- Running without `--api` produces exactly what it did before this feature existed (FR-002, SC-020).

## Test-observable assertions

| Assertion | Maps to |
| --- | --- |
| `--api --url ...` exits non-zero with no network access | FR-003, US1 §10 |
| Missing client secret → non-zero, message names it and `--config`, zero requests | FR-048, US4 §13 |
| Missing AI key with valid Cisco credentials → run proceeds | FR-005, FR-036, US4 §12 |
| Report path printed and file exists after a successful run | FR-022, US1 §1 |
| Row count in report equals usable row count in inventory | FR-007, SC-002, US1 §2 |
| Two runs in the same second produce two files | FR-023, US1 §7 |
| N devices sharing a check produce exactly one request | FR-020, SC-008, US1 §8 |
| Every-device-Needs-review run still exits 0 with a report | FR-053 |
| Cisco unreachable mid-run → report written, partial flag set, exit 0 | FR-016, SC-019 |
| `SIGINT` during checks → exit 130, no report | FR-052 |
| `--dry-run` makes zero requests and writes no report | FR-006 |
