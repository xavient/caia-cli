# Phase 0 Research: Decommission the FueliX AI Analyzer

**Feature**: [spec.md](./spec.md) | **Plan**: [plan.md](./plan.md) | **Date**: 2026-07-26

No `NEEDS CLARIFICATION` markers entered this phase — the spec's four `/speckit-clarify` decisions
and eleven assumptions closed them. The research below is therefore codebase archaeology and
mechanism design: what exactly comes out, what must not move, and how the one new behaviour works.

---

## D1 — The removed-option guard must run before `parse_args`

**Decision**: Scan `sys.argv` for removed option names in `cli.main()` *before* the parser is built,
and refuse there. Do not rely on argparse to report them.

**Rationale**: FR-011 requires a removed option to outrank every other option, including `--help`.
Argparse cannot express that. Verified empirically against a parser with `--api` simply absent:

| Command line | argparse result | FR-011 requires |
|---|---|---|
| `--api --help` | exit **0**, prints help | exit 2, refusal naming `--api` |
| `--help --api` | exit **0**, prints help | exit 2, refusal naming `--api` |
| `--api` | exit 2, "unrecognized arguments" | exit 2, refusal naming `--api` |

The reason is ordering: argparse's `help` action fires the moment it is encountered during parsing
and calls `sys.exit(0)`, whereas unrecognised arguments are collected and only reported after the
whole line is parsed. So `--help` always wins against a merely-absent option. Since `--dry-run` on
an uninstall line is the case the clarification session specifically wanted to refuse
(`caia --uninstall --dry-run` must not uninstall), leaving precedence to argparse is not an option.

**Alternatives considered**:
- *Register the removed options with `help=argparse.SUPPRESS` and a custom action.* Rejected: the
  action still fires in parse order, so `--help` first on the line still wins, and it puts dead
  options back into the parser the feature is trying to empty.
- *Subclass `ArgumentParser.parse_known_args` to pre-filter.* Rejected: same ordering problem, more
  machinery, and it hides the rule inside a subclass rather than stating it once in `main()`.
- *Accept argparse's behaviour and weaken FR-011 to "except `--help`".* Rejected: it re-opens the
  `--uninstall --dry-run` footgun, which is the whole reason the rule exists.

---

## D2 — The guard matches exact option names only

**Decision**: The guard compares each argv element against the exact removed names — and, for
value-taking options, the `--name=value` form — and nothing else. Abbreviations, misspellings, and
near-misses fall through to argparse.

**Rationale**: FR-012 requires an option that merely resembles a removed one to produce the ordinary
unknown-argument error, so the removal notice keeps its meaning. Exact matching delivers this with
no extra logic: `--dry` was a valid abbreviation of `--dry-run` before, and afterwards argparse
reports it as unrecognised (verified: exit 2, generic message). Attempting to be helpful about
abbreviations would mean re-implementing argparse's prefix matching against a list of options that
no longer exist.

**Removed names the guard recognises**: `--api`, `--url`, `--keep-temp`, `--no-keep-temp`,
`--dry-run`, plus `--url=<value>`. `--url` is the only one that took a value; the guard refuses on
the option itself and never inspects the value.

**Alternatives considered**: fuzzy/prefix matching (rejected — contradicts FR-012); matching only
the first occurrence (rejected — no benefit, and the first removed option encountered is the one to
name anyway).

---

## D3 — Reuse exit status 2; the message carries the distinction

**Decision**: The guard exits with `2`, the status argparse already uses for argument errors.

**Rationale**: Settled in clarification Q2. A removed option *is* an argument error, so a separate
status would be a new permanent public contract in service of a message that exists to be
temporary. Automation that needs to distinguish "retired" from "mistyped" reads the message, which
always names the option. Verified that argparse's own unrecognised-argument path also exits 2, so
the two cases stay consistent in status and differ only in text — which is exactly the intent.

**Exit-code table is unchanged otherwise**: `0` success, `1` declined confirmation, `2` argument
error (now including removed options), `3` version lookup failed, `4` update/uninstall failed,
`130` interrupt.

---

## D4 — The update offer keys on the terminal check alone

**Decision**: `_start_of_run_update_nudge` skips only when the update check is suppressed
(`--no-update-check` / `CAIA_NO_UPDATE_CHECK`) or when stdin is not a TTY. The `args.url` condition
is deleted, not replaced.

**Rationale**: Settled in clarification Q3. The `args.url` clause was a proxy for "this is a scripted
run"; the TTY check already covers that case directly, and the surviving analysis options
(`--inventory`, `--sheet`, `--output-dir`) are ordinary inputs rather than signals of automation.
An interactive user who keeps their inventory elsewhere is precisely the person who should be told
an update exists.

**Consequence to accept**: an interactive run that would previously have skipped the prompt (because
it passed `--url`) now sees it. This is a visible behaviour change, but not to the surviving check —
it is to the update nudge, which FR-006's equivalence requirement does not cover, and the prompt
remains skippable and time-bounded.

---

## D5 — Obsolete configuration keys: ignored on read, dropped on save

**Decision**: `config.KEYS` shrinks to `(CISCO_CLIENT_ID, CISCO_CLIENT_SECRET)` and `DEFAULTS`
becomes empty. `load_file()` keeps parsing every `KEY=value` line it finds (it is a generic parser),
but nothing ever asks it for an AI key, so those values are inert. `save()` writes only the keys in
`KEYS`, so a file rewritten by the new version silently loses the obsolete lines.

**Rationale**: Settled in the spec's assumptions. No migration step, no pruning pass, no warning:
the file belongs to the user, and rewriting it during an ordinary run would be surprising. Because
`save()` already builds its output from the `KEYS` tuple rather than from the loaded dict, the drop
is a consequence of shrinking `KEYS` and needs no dedicated code — which is the cheapest possible
implementation of FR-012 and the reason it can be a P2.

**Note for implementation**: `DEFAULTS` currently imports `fuelix.DEFAULT_MODEL` and
`fuelix.DEFAULT_BASE_URL`. Emptying `DEFAULTS` is what lets `config.py` drop its `fuelix` import —
the last import of the deleted module outside `analyzer.py`.

---

## D6 — `run_api` becomes `run`; `_dry_run` and `validate_alias` go

**Decision**: Delete `analyzer.run()` (the advisory flow) and rename `analyzer.run_api()` to
`analyzer.run()`. Delete `analyzer._dry_run()`. Drop the `validate_alias` parameter from
`matching.resolve_device()` and `matching.build_checks()`.

**Rationale**: With one mode, `run_api` is a name that describes a distinction that no longer
exists. `validate_alias=False` has exactly one caller — `_dry_run` — confirmed by grep; with the dry
run gone the parameter is dead, and `tests/test_matching.py` never references it, so removing it
costs nothing and satisfies the no-residue requirement (FR-032).

**Care required**: `matching.py` is verdict logic governed by Principle IV. The parameter removal
must be purely mechanical — delete the parameter and the branch that reads it, leaving the
`validate_alias=True` behaviour as the only path. Any other edit to that module is out of scope for
this feature.

**Shared helpers in `analyzer.py` that must survive untouched**: `die`, `default_output_dir`,
`ensure_dirs`, `_is_valid_inventory`, `_xlsx_candidates`, `resolve_inventory`, `_pick_inventory`,
`_result_line`. These are used by both flows today; touching them while deleting the other flow is
the single most likely way to breach FR-006.

**Deleted from `analyzer.py`**: `CISCO_HOST`, `is_valid_cisco_url`, `prompt_for_url`,
`download_and_extract`, `_dumps`, `assessment_text`, `_assessment_label`, `run`, `_dry_run`, and the
`cisco`, `fuelix`, and `write_report` imports.

---

## D7 — Both runtime dependencies are re-justified and both stay

**Decision**: Keep `openpyxl` and `python-dotenv`. Remove neither.

**Rationale**: Principle I's amended text requires a dependency that outlives its purpose to be
removed, so each was checked against surviving behaviour rather than retained by inertia.

| Dependency | Was used for | Still needed because |
|---|---|---|
| `openpyxl` | reading the inventory **and** writing the Excel report | `inventory.load_inventory` reads the user's `.xlsx`; only the writer (`report.py`) is deleted |
| `python-dotenv` | loading a working-folder `.env` | `.env` support is retained for automation (spec Assumptions); only its AI variables are withdrawn |

**Alternative considered**: dropping `python-dotenv` and having automation use environment variables
only. Rejected here because the spec places removing `.env` support out of scope (BRD-004 §5.2). It
remains a reasonable follow-up once the single-mode tool has been in use.

---

## D8 — Test suite disposition

**Decision**: One file deleted, five pruned, four untouched.

| File | Action | Reason |
|---|---|---|
| `test_extraction.py` | **delete** (75 lines) | tests CSAF extraction in `cisco.py` only |
| `test_api_flow.py` | prune 5 of 38 cases | drop the four dry-run cases and `test_ai_service_key_is_never_consulted`; **everything else frozen** (see D9) |
| `test_cli.py` | prune + add | `ApiFlagTests` (6 cases) becomes removed-option guard tests; `UninstallTests` untouched — it covers the `--yes` path FR-014 preserves |
| `test_config.py` | prune | AI key/model/base-URL resolution, defaults, and the FueliX prompt cases; the Cisco credential and verification cases are untouched |
| `test_folders.py` | prune | `WriteReportTests` (Excel writer); `ResolveInventoryTests`, `PickerTests`, `OutputDirTests` untouched — they cover shared helpers |
| `test_banner.py` | prune | the assertion on the old product name |
| `test_matching.py`, `test_psirt.py`, `test_html_report.py`, `test_version.py` | **untouched** | no AI dependency; `test_html_report.py` in particular guards the surviving report |

**New coverage required**: the guard refuses each of the five removed options; the guard outranks
`--help` and `--uninstall`; a resembling option still gets the generic error; the guard exits 2; the
guard runs before any inventory load.

---

## D9 — Proving behavioural equivalence (FR-006 / SC-003)

**Decision**: Capture a baseline before deleting anything, and diff against it after.

1. On the current code, run the `--api` path against a fixed inventory with a recorded/faked Cisco
   client and keep the resulting HTML report plus the printed output.
2. After the change, run `caia` against the same inventory with the same fake client.
3. Diff the two reports ignoring only the generated-at timestamp and the filename, and diff the
   printed output.

**Rationale**: FR-006 is the requirement most likely to be violated by accident, because the
deletion runs through shared code. A golden-report diff catches a changed verdict, a dropped
column, a reordered row, or a reworded reason — none of which a unit test asserting "a report was
written" would catch. `tests/test_api_flow.py` already builds devices through a `FakeClient`, so the
baseline is reproducible without network or credentials.

**Alternatives considered**: relying on the unit suite alone (rejected — it asserts properties, not
the full artifact); a snapshot test committed to the repo (rejected for now — a 400-row HTML fixture
is a maintenance burden beyond this feature; the diff is a one-time verification step recorded in
[quickstart.md](./quickstart.md)).

---

## D10 — Canonical copy lives in one place per surface

**Decision**: The tagline and the one-line description each have exactly one authoritative
definition per artifact type: `ui._SLOGAN` for the banner, `pyproject.toml`'s `description` for
package metadata, and literal text in `README.md` and `docs/index.html`. The contract file
[contracts/product-copy.md](./contracts/product-copy.md) is the source both are copied from.

**Rationale**: FR-023 requires verbatim reuse across four surfaces. Python code cannot share a
string with `pyproject.toml` or with HTML, so "one constant" is not achievable across the whole set;
what is achievable is one written source of truth plus a check that all four match it. The contract
makes that check mechanical.

**Note**: the banner appends ` · TELUS Digital`; the package description does not. That difference
is deliberate and recorded in the contract so it is not "fixed" later by someone tidying up.

---

## D11 — Documentation restructure, not search-and-replace

**Decision**: `README.md` is restructured, not patched. The mode-comparison table, the advisory-mode
run section, the FueliX key section, and the AI troubleshooting entries are removed as units, and
the remaining flow is re-sequenced as a single path: prerequisites → install → configure → run →
read the report → update/uninstall.

**Rationale**: 25 FueliX references are spread across sections that only exist because there were
two modes. Deleting the references sentence-by-sentence would leave a document shaped around a
choice the reader no longer has, which fails SC-012's structural test ("exactly one way to run the
tool, no mode-comparison table, no mode-selection decision"). `docs/index.html` needs the same
treatment on a smaller scale, including renumbering its steps once the "Get your FueliX API key"
section is removed.

**Surfaces and their edits**:

| Surface | Edit |
|---|---|
| `README.md` | restructure as above; correct h1, tagline, prerequisites, flag table, maintainer module table; add the removal notice |
| `docs/index.html` | `<title>`, meta description, hero tagline, feature card, prerequisites, run steps, remove section 03 and renumber |
| `.env.example` | Cisco variables only |
| `pyproject.toml` | `description` |
| `caia/__init__.py` | module docstring |
| `caia/psirt.py` | docstring cross-reference to the deleted siblings |
| `tools/install-test.sh` | drop advisory-mode and dry-run steps; keep install, help, credential-refusal, and a real run |
| `VERSION` | `4.0.0` |
