---

description: "Task list for decommissioning the FueliX AI analyzer"
---

# Tasks: Decommission the FueliX AI Analyzer

**Input**: Design documents from `/specs/007-decommission-ai-analyzer/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md),
[data-model.md](./data-model.md), [contracts/](./contracts/), [quickstart.md](./quickstart.md)

**Tests**: Test tasks are included and are **not optional** here. The constitution's Tests gate
requires the logic behind every verdict to have tests, requires the suite to pass before merge, and
requires analysis-flow changes to be covered by tests that run with no credentials and no network.
FR-032 additionally requires the suite to contain no reference to the retired mode.

**Organization**: Tasks are grouped by user story. Note that this is a *removal*: the stories are
independently testable, but the product is not releasable until all of them land — a
half-decommissioned tool would still describe itself as AI-driven. See Implementation Strategy.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependency on an incomplete task)
- **[Story]**: Which user story the task belongs to (US1–US6)
- Exact file paths are given in every task

## Path Conventions

Single-project CLI. Package at `caia/`, tests at `tests/`, docs at `README.md` and `docs/`,
packaging at `pyproject.toml` and `VERSION`. No directory is added or moved by this feature.

---

## Phase 1: Setup & Baseline

**Purpose**: Capture the evidence needed to prove the surviving check did not move. Nothing here
edits source.

**⚠️ T001 MUST complete before any source file is edited.** Once the advisory path is deleted the
baseline can no longer be produced from this working tree.

- [ ] T001 Capture the pre-change equivalence baseline per [quickstart.md](./quickstart.md) Scenario 0: run the current `--api` path and keep the resulting report plus printed output at `/tmp/caia-baseline/`
- [ ] T002 [P] Record the current full-suite result as the regression reference: `python -m unittest discover -s tests` output saved to `/tmp/caia-baseline/suite-before.txt`

**Checkpoint**: A golden report and a known-green suite exist to diff against.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Sever every dependency on the AI code path. Until this is done the modules cannot be
deleted and the configuration cannot be reshaped.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [ ] T003 [P] Remove the advisory-driven analysis from `caia/analyzer.py`: delete `CISCO_HOST`, `is_valid_cisco_url`, `prompt_for_url`, `download_and_extract`, `_dumps`, `assessment_text`, `_assessment_label`, `run()`, `_dry_run()`, and the `cisco` / `fuelix` / `write_report` imports; rename `run_api()` to `run()`. Leave the shared helpers (`die`, `default_output_dir`, `ensure_dirs`, `_is_valid_inventory`, `_xlsx_candidates`, `resolve_inventory`, `_pick_inventory`, `_result_line`) **untouched** — research D6
- [ ] T004 [P] Reduce the managed key set in `caia/config.py`: delete the `API_KEY` / `MODEL` / `BASE_URL` constants, set `KEYS` to the two Cisco keys, empty `DEFAULTS`, and drop the `fuelix` import — research D5, [contracts/config-file.md](./contracts/config-file.md) §2
- [ ] T005 [P] Delete the AI-only inventory compaction from `caia/inventory.py`: `build_combos()` and `expand_combo_ids()`, and correct the module docstring that describes sending combos to the AI
- [ ] T006 Drop the now-dead `validate_alias` parameter from `resolve_device()` and `build_checks()` in `caia/matching.py`, leaving the `True` behaviour as the only path. Mechanical only — no other change to this module (Principle IV). Depends on T003 removing its sole caller

**Checkpoint**: The AI code path is unreachable and nothing outside the doomed modules imports them.

---

## Phase 3: User Story 1 - Run the check with one command (Priority: P1) 🎯 MVP

**Goal**: `caia` with no options performs the inventory-driven check and writes the HTML report,
producing byte-identical results to the previous `--api` path.

**Independent Test**: Run `caia` in a folder with an inventory and configured credentials; a
timestamped HTML report appears, and it diffs clean against the T001 baseline.

- [ ] T007 [US1] Remove the five retired options from `build_parser()` in `caia/cli.py`: `--api`, `--url`, `--dry-run`, `--keep-temp`, `--no-keep-temp`
- [ ] T008 [US1] Simplify dispatch in `caia/cli.py`: `cmd_run()` calls `analyzer.run(args)` directly; delete the `--api`-plus-`--url` mutual-exclusion branch and its exit-2 path
- [ ] T009 [US1] Apply the update-offer rule in `_start_of_run_update_nudge()` in `caia/cli.py`: delete the `args.url` condition, keeping only the suppression check and the TTY check (FR-015, research D4)
- [ ] T010 [US1] Replace the parser description in `caia/cli.py` with the canonical one-line description from [contracts/product-copy.md](./contracts/product-copy.md) §1
- [ ] T011 [P] [US1] Prune `tests/test_api_flow.py`: remove the four dry-run cases and `test_ai_service_key_is_never_consulted`. **Change nothing else in this file** — the remaining 33 cases are the frozen regression guard for FR-006
- [ ] T012 [US1] Replace `ApiFlagTests` in `tests/test_cli.py` with cases asserting that `caia` with no mode option dispatches to `analyzer.run`, and that the removed options are absent from the parser
- [ ] T013 [US1] Run the equivalence diff from [quickstart.md](./quickstart.md) Scenario 1 against the T001 baseline. Any difference other than the timestamp is an FR-006 violation and blocks this story

**Checkpoint**: `caia` alone produces the report, and it is provably the same report.

---

## Phase 4: User Story 2 - Set up with one credential set (Priority: P1)

**Goal**: `caia --config` asks only for Cisco credentials; values from an earlier version are inert
and disappear on the next save.

**Independent Test**: Run `caia --config` on a machine whose stored configuration still holds AI
settings; only Cisco values are prompted, and the saved file afterwards contains only the two
managed keys with owner-only permissions.

- [ ] T014 [US2] Remove the FueliX section from `run_config()` in `caia/config.py` — API key prompt, model selection, and the base-URL note in the completion output. Keep the Cisco flow, its verification, and its three outcomes exactly as they are (FR-017)
- [ ] T015 [US2] Update the configuration screen title and the trailing hints in `caia/config.py` to name the current product and only the Cisco settings
- [ ] T016 [US2] Rewrite the configuration file header comments emitted by `save()` in `caia/config.py` per [contracts/config-file.md](./contracts/config-file.md) §4
- [ ] T017 [US2] Reword `_report_preserved_config()` in `caia/cli.py` so the post-uninstall message names Cisco credentials rather than "API key and model" (FR-020)
- [ ] T018 [US2] Prune `tests/test_config.py`: remove the AI key/model/base-URL resolution cases, the defaults cases, and the FueliX prompt cases. Keep every Cisco credential, verification, and permissions case untouched
- [ ] T019 [P] [US2] Add cases to `tests/test_config.py` proving obsolete keys are inert: a file containing `FUELIX_*` produces no error on read, and those lines are absent after a save (FR-018, FR-019)

**Checkpoint**: One credential set, and upgrading users meet no error from what they already had.

---

## Phase 5: User Story 3 - A retired option says so (Priority: P2)

**Goal**: Every withdrawn option refuses by name, before anything else happens, outranking even
`--help` and `--uninstall`.

**Independent Test**: Run the tool with each removed option in turn; each exits 2 with a message
naming the option, and no analysis, report, or management action occurs.

- [ ] T020 [US3] Add the removed-option registry and guard to `caia/cli.py` per [contracts/cli-surface.md](./contracts/cli-surface.md) §3–§4, invoked from `main()` **before** the banner and before the parser is built. Match option names exactly, including the `--url=<value>` form; exit 2 (research D1, D2, D3)
- [ ] T021 [US3] Add guard tests to `tests/test_cli.py`: each of the five removed options refuses with exit 2 and a message naming that option and stating what to run instead
- [ ] T022 [P] [US3] Add precedence tests to `tests/test_cli.py`: `--api --help`, `--help --api`, and `--uninstall --dry-run` all refuse; assert specifically that the uninstall case performs no uninstall (FR-011)
- [ ] T023 [P] [US3] Add a resembling-option test to `tests/test_cli.py`: `--dry` and `--urls` produce argparse's unrecognised-argument error, **not** the removal message (FR-012)

**Checkpoint**: Old command lines fail informatively instead of confusingly or dangerously.

---

## Phase 6: User Story 4 - The tool describes itself accurately (Priority: P2)

**Goal**: Every user-facing surface describes a deterministic Cisco-data tool under the new name,
with no AI claim and one credential in the prerequisites.

**Independent Test**: Search the product, docs, samples, and packaging for any AI reference or the
old product name; nothing is found. `caia --help` shows the new name, tagline, and description.

- [ ] T024 [P] [US4] Update `_NAME` and `_SLOGAN` in `caia/ui.py` to the canonical product name and tagline (with the ` · TELUS Digital` suffix) from [contracts/product-copy.md](./contracts/product-copy.md)
- [ ] T025 [P] [US4] Update the `--config` and `--yes` help strings in `caia/cli.py` per [contracts/cli-surface.md](./contracts/cli-surface.md) §2 — `--yes` must state that it skips the uninstall confirmation (FR-014)
- [ ] T026 [P] [US4] Update the package docstring in `caia/__init__.py` and the docstring cross-reference to the deleted siblings in `caia/psirt.py`
- [ ] T027 [P] [US4] Update `description` in `pyproject.toml` to the canonical tagline (without the attribution suffix)
- [ ] T028 [P] [US4] Rewrite `.env.example` to document only `CISCO_CLIENT_ID` and `CISCO_CLIENT_SECRET` (FR-035)
- [ ] T029 [P] [US4] Restructure `README.md` per research D11: remove the mode-comparison table, the advisory-mode run section, the FueliX key section, and the AI troubleshooting entries as units; re-sequence to one path (prerequisites → install → configure → run → read the report → update/uninstall); correct the h1, tagline, prerequisites, flag table, and maintainer module table; add the removal notice (FR-027)
- [ ] T030 [P] [US4] Restructure `docs/index.html`: `<title>`, meta description, hero tagline, the "AI impact analysis" feature card, prerequisites, and run steps; remove the "Get your FueliX API key" section and renumber the remaining steps
- [ ] T031 [P] [US4] Update the product-name assertion in `tests/test_banner.py` (it asserts the old name literally, so it fails until T024 lands — intentional)
- [ ] T032 [US4] Verify `README.md` and `docs/index.html` agree with each other and with the product, and that each presents exactly one way to run the tool (FR-026, SC-012). Depends on T029 and T030

**Checkpoint**: The tool's description matches what it does.

---

## Phase 7: User Story 5 - Governance matches the product (Priority: P2)

**Goal**: The constitution describes the tool that exists.

**Independent Test**: Search the constitution for AI-provider assumptions; matches appear only in
the amendment history.

- [ ] T033 [US5] Verify the committed constitution v3.0.0 satisfies FR-028 to FR-031 per [quickstart.md](./quickstart.md) Scenario 5. **No code change expected** — the amendment landed in commit `e043d41` as a prerequisite of this feature; this task confirms it and records the result

**Checkpoint**: The Constitution Check in future planning is a meaningful gate.

---

## Phase 8: User Story 6 - Nothing left behind (Priority: P3)

**Goal**: The retired mode is gone from the codebase, not merely unreachable.

**Independent Test**: The deleted modules do not exist, the suite passes with no reference to the
retired mode, and every declared dependency is reachable from surviving code.

- [ ] T034 [P] [US6] Delete `caia/fuelix.py`
- [ ] T035 [P] [US6] Delete `caia/cisco.py`
- [ ] T036 [P] [US6] Delete `caia/report.py`
- [ ] T037 [P] [US6] Delete `tests/test_extraction.py`
- [ ] T038 [US6] Remove `WriteReportTests` from `tests/test_folders.py`, keeping `ResolveInventoryTests`, `PickerTests`, and `OutputDirTests` — they cover shared helpers that survive
- [ ] T039 [US6] Reduce `tools/install-test.sh` to surviving flows: drop the advisory-mode checks and the dry-run steps; keep install, `--help`, the credential-refusal path, and a run invoked with no mode option (FR-034)
- [ ] T040 [P] [US6] Set `VERSION` to `4.0.0` (FR-037)
- [ ] T041 [US6] Confirm each runtime dependency in `pyproject.toml` is still reachable from surviving code — `openpyxl` from `caia/inventory.py`, `python-dotenv` from `caia/config.py` — and remove any that is not (FR-036, research D7)
- [ ] T042 [US6] Run the residue search from [quickstart.md](./quickstart.md) Scenario 6 across `caia/`, `tests/`, `tools/`, `docs/`, `README.md`, `.env.example`, and `pyproject.toml` (SC-005)

**Checkpoint**: The removal is complete rather than partial.

---

## Phase 9: Polish & Cross-Cutting Concerns

- [ ] T043 Run the full test suite over `tests/` (`python -m unittest discover -s tests -v`) and diff the result against `/tmp/caia-baseline/suite-before.txt` from T002, accounting for exactly the cases removed by T011, T018, T037, and T038
- [ ] T044 [P] Run `tools/install-test.sh` end to end and confirm every step applies to the surviving tool
- [ ] T045 Walk every scenario in [quickstart.md](./quickstart.md) and record the outcome, including the network confirmation that no AI endpoint is contacted (SC-004)
- [ ] T046 Re-check the change against the Constitution Check table in [plan.md](./plan.md), confirming all twelve gates still pass against the delivered code

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: no dependencies. **T001 must precede every source edit in the repository.**
- **Foundational (Phase 2)**: depends on Phase 1 — blocks all user stories
- **US1 (Phase 3)**: depends on Phase 2
- **US2 (Phase 4)**: depends on Phase 2 (specifically T004, which reshapes the same file)
- **US3 (Phase 5)**: depends on T007 having removed the options from the parser
- **US4 (Phase 6)**: depends on Phase 2 only; the copy edits are independent of the behaviour work
- **US5 (Phase 7)**: no dependencies — already satisfied, verification only
- **US6 (Phase 8)**: depends on Phase 2 **and** on US1 and US2 — `caia/fuelix.py` cannot be deleted until neither `analyzer.py` (T003) nor `config.py` (T004) imports it
- **Polish (Phase 9)**: depends on all stories

### Story Dependency Graph

```text
Phase 1 (baseline)
      │
Phase 2 (sever AI dependencies)  ── T003, T004, T005 in parallel → T006
      │
      ├─→ US1 (P1) ─┐
      ├─→ US2 (P1) ─┼─→ US6 (P3) ─→ Polish
      ├─→ US4 (P2) ─┘        ▲
      │                      │
      └─→ US3 (P2) ──────────┘   (needs T007 from US1)

    US5 (P2) — already complete, verify at any point
```

### Within Each Story

- Source changes before the tests that assert them, except `tests/test_banner.py` (T031), which
  is expected to fail until T024 lands
- `caia/cli.py` tasks are sequential among themselves — same file
- Documentation verification (T032) after both documents are restructured

### Parallel Opportunities

- **Phase 1**: T002 alongside T001
- **Phase 2**: T003, T004, T005 — three different modules, no shared symbols
- **US1**: T011 (test pruning) alongside the `cli.py` sequence
- **US2**: T019 alongside T018 once the prune lands
- **US3**: T022 and T023 alongside T021 — independent cases in the same file, so coordinate if one
  person is editing
- **US4**: T024 through T031 are eight different files and can all run at once
- **US6**: T034, T035, T036, T037, T040 — four deletions and a version bump, all independent
- **Across stories**: US4 (copy) can proceed alongside US1/US2/US3 (behaviour) with no conflict

---

## Parallel Example: User Story 4

```bash
# Eight independent files — launch together:
Task: "Update _NAME and _SLOGAN in caia/ui.py"
Task: "Update --config and --yes help strings in caia/cli.py"
Task: "Update package docstring in caia/__init__.py and cross-reference in caia/psirt.py"
Task: "Update description in pyproject.toml"
Task: "Rewrite .env.example for Cisco variables only"
Task: "Restructure README.md per research D11"
Task: "Restructure docs/index.html"
Task: "Update the product-name assertion in tests/test_banner.py"
```

## Parallel Example: Phase 2

```bash
# Three modules, no shared symbols:
Task: "Remove the advisory-driven analysis from caia/analyzer.py"
Task: "Reduce the managed key set in caia/config.py"
Task: "Delete build_combos and expand_combo_ids from caia/inventory.py"
# then, once analyzer.py no longer calls it:
Task: "Drop the validate_alias parameter from caia/matching.py"
```

---

## Implementation Strategy

### MVP scope

**Phase 1 + Phase 2 + US1** is the demonstrable MVP: `caia` with no options produces the report and
diffs clean against the baseline. At that point the tool works the way this feature intends.

**But the MVP is not releasable.** After US1 alone the tool still prompts for an AI key, still
describes itself as agentic, and still contains `fuelix.py`. A removal feature only pays off when
it completes — so treat US1 as the checkpoint that proves the approach, not as a shipping boundary.
The releasable set is US1 + US2 + US3 + US4 + US6.

### Recommended order

1. **Phase 1** — capture the baseline. Everything downstream depends on this evidence existing.
2. **Phase 2** — sever the dependencies. Small, mechanical, and it unblocks everything.
3. **US1** — then immediately run T013. If the report diffs clean here, the riskiest part of the
   feature is behind you; if it does not, stop and find out why before deleting anything else.
4. **US2 and US3** — the remaining behaviour changes.
5. **US4** — copy and documentation; can be done in parallel by a second person from step 3 onward.
6. **US6** — the deletions, last, once nothing imports the doomed modules.
7. **Phase 9** — full validation, then bump and release.

### Why the deletions come last

`caia/fuelix.py`, `caia/cisco.py`, and `caia/report.py` are deleted in US6 rather than Phase 2 on
purpose. Keeping them on disk while the rest of the change lands means that if T013's equivalence
diff fails, the old code path is still available to compare against. They become unreachable in
Phase 2 and disappear in Phase 8 — unreachable is enough to make every user-facing story true.

---

## Notes

- 46 tasks: 2 setup, 4 foundational, 7 US1, 6 US2, 4 US3, 9 US4, 1 US5, 9 US6, 4 polish
- T001 is a hard ordering constraint, not a suggestion — the baseline cannot be recreated later
- T011's instruction to change nothing else in `tests/test_api_flow.py` is load-bearing: that file
  is the evidence for FR-006
- T006 and T031 are the two tasks most likely to be done carelessly — one touches verdict logic
  under Principle IV, the other is a test that must fail before its partner lands
- Commit after each story so a bisect can isolate a behavioural regression to one phase
