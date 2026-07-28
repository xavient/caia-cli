# Interface Contract: the command-line surface for a bundle-scoped run

Extends the run contract in spec 006 (`contracts/api-run-cli.md`). Everything not stated here is
unchanged.

## Invocation

```bash
# interactive — prompts for the bundle after locating the inventory
caia

# flag-driven — never prompts
caia --erp https://sec.cloudapps.cisco.com/security/center/viewErp.x?alertId=ERP-75736

# a bare bundle identifier is accepted and expanded
caia --erp ERP-75736
```

| Option | Behaviour | Requirement |
| --- | --- | --- |
| `--erp URL\|ERP-#####` | Scope the run to this bundle. Suppresses the prompt entirely | FR-002, FR-005 |
| *(absent, interactive)* | Prompt for a bundle; declining produces the whole-fleet report | FR-001, FR-003 |
| *(absent, non-interactive)* | Whole-fleet report, no prompt | FR-002 |

Existing options — `--inventory`, `--sheet`, `--output-dir`, `--config`, `--version`, `--update`,
`--uninstall` — are unchanged and compose with `--erp` as they do with each other.

Principle III requires this dual surface: a capability reachable only by typing is not scriptable,
so `--erp` is a constitutional requirement rather than a convenience.

## Run sequence

```
1. resolve credentials                    (unchanged — refuses to run without them)
2. locate the inventory                   (unchanged)
3. resolve the bundle                     ← new, and BEFORE any advisory request
4. confirm: bundle id, title, N advisories ← new
5. fetch catalogues, assess the inventory (unchanged)
6. metadata lookup for zero-impact bundle advisories  ← new
7. filter to the bundle, build rows, write the report  ← new layout
```

Step 3 precedes step 5 deliberately: a wrong link must cost nothing (FR-001, FR-009). A bundle
failure at step 3 means no advisory request was made, so no quota is spent and no partial state
exists.

Step 6 runs only for bundle advisories that appeared in no device's result — measured at 1 of 25 for
the reference bundle, worst case the bundle size.

## Confirmation before the run

Step 4 reports what was resolved, so a wrong bundle is caught by the person who knows:

```
Bundle ERP-75736 — Cisco Event Response: March 2026 Cisco Secure Firewall ASA,
Secure FMC, and Secure FTD Software Security Advisory Bundled Publication
25 advisories · published 2026 March 4 16:00 GMT
```

The advisory count is the load-bearing part: it is the check that catches a markup change silently
yielding 24 of 25 (`erp-access.md` § Stability).

## Prompt behaviour

| Input | Result | Requirement |
| --- | --- | --- |
| A bundle URL | resolve and proceed | FR-001 |
| A bare `ERP-#####` | expand, resolve, proceed | FR-005 |
| Empty / declined | whole-fleet report | FR-003 |
| Not a Cisco Event Response address | rejected **before** any request; re-prompt | FR-004, FR-010 |
| Anything, when resolution then fails | state which failure; offer another attempt | FR-010 |
| Declining after a failed attempt | whole-fleet report, not an exit with no output | US5 §4 |

The prompt is never reached when `--erp` is supplied, and never shown in a non-interactive run.

## Exit codes

Reuses the existing vocabulary rather than adding to it (research Decision 13).

| Code | Meaning |
| --- | --- |
| `0` | Report written — including a bundle where nothing is impacted, and a partial run |
| `1` | Bundle unreachable, no advisory identified, `Doc ID` mismatch; or an existing run failure |
| `2` | `--erp` value is not a bundle address; or an existing argument error |
| `130` | Interrupt |

A malformed value is a bad argument (`2`); a failed fetch is a failed run (`1`). Both are
distinguishable from success, as FR-011 requires.

**No report is written on any non-zero bundle-resolution outcome** (FR-011). An empty bundle is an
error, never an empty report.

## Partial runs

Unchanged from spec 006 (FR-038). If Cisco becomes unreachable or rejects the token *after* the
assessment begins, every answer already obtained is kept, unreached devices are undetermined, the
report is written, and it states that the run was partial and why. Exit stays `0`.

A bundle-resolution failure is **not** a partial run — it happens before any answer exists, so there
is nothing to keep.

## Headless boundary (Principle VI)

| Concern | Belongs to | Requirement |
| --- | --- | --- |
| Resolving a bundle; filtering; building rows | shared surface — no print, prompt, working-folder access, file write, or process exit | FR-039 |
| Prompting, confirmation output, progress, report writing, exit codes | the terminal program | FR-039 |

A failure to *reach* Cisco surfaces as a raised error, never as an empty bundle or a set of
undetermined verdicts, so a caller can always tell "we could not ask" from "we asked and could not
decide" (FR-040).

## What is unchanged

- Verdict rules, verdict vocabulary, reason kinds.
- The whole-fleet report, byte-for-byte equivalent in content for the same inputs (FR-003, SC-006).
- Inventory format and discovery; credential handling and storage.
- Request pacing, and the existing quota discipline (FR-041).
- Cross-platform behaviour (FR-042).
