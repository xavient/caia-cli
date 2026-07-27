# Quickstart: Validating the Decommission

**Feature**: [spec.md](./spec.md) | **Plan**: [plan.md](./plan.md) | **Date**: 2026-07-26

Runnable scenarios that prove the feature works. Each maps to a user story. Scenario 0 must be done
**before any code is deleted** — it is the baseline that proves the surviving check didn't move.

Prerequisites: a source checkout, Python 3.9+, the test inventory used by the suite, and (for the
live scenarios only) Cisco PSIRT credentials.

---

## Scenario 0 — Capture the equivalence baseline (do this first)

**Proves**: FR-006 / SC-003 — the surviving check is unchanged. See research D9.

On the **current** code, before deleting anything:

```bash
git stash list && git rev-parse --short HEAD > /tmp/caia-baseline-rev.txt
python -m unittest tests.test_api_flow -v 2>&1 | tail -5
```

Then produce a golden report from the faked client the suite already uses, and keep it:

```bash
mkdir -p /tmp/caia-baseline && python -m unittest tests.test_api_flow -v > /tmp/caia-baseline/suite.txt 2>&1
```

Record the report the suite writes (its temp output dir is printed by the test harness), or generate
one against a real inventory if you have credentials:

```bash
caia --api --inventory inventory/inventory.xlsx --output-dir /tmp/caia-baseline --no-update-check
```

**Expected**: a report at `/tmp/caia-baseline/impact_report_*.html`. Keep it; Scenario 1 diffs
against it.

---

## Scenario 1 — One command, one answer (User Story 1)

**Proves**: FR-001 to FR-007.

```bash
cd /path/to/folder/with/inventory.xlsx
caia
```

**Expected**:
- The inventory-driven check runs with no mode flag.
- A new `output/impact_report_<timestamp>.html` is written and its path printed.
- No `analysis_output_*.xlsx` anywhere.
- No temp folder is created (previously announced as "Downloading CSAF files to: …").

Then the equivalence diff against Scenario 0:

```bash
diff <(sed -E 's/[0-9]{8}_[0-9]{6}//g; s/Generated.*//' /tmp/caia-baseline/impact_report_*.html) \
     <(sed -E 's/[0-9]{8}_[0-9]{6}//g; s/Generated.*//' output/impact_report_*.html)
```

**Expected**: no differences. Any diff other than the timestamp is a FR-006 violation and must be
explained before merge.

Network confirmation (FR-032 / SC-004) — run with the update check off and watch outbound hosts:

**Expected**: connections to `id.cisco.com` and `apix.cisco.com` only. Nothing to `api.fuelix.ai`.

---

## Scenario 2 — One credential set (User Story 2)

**Proves**: FR-016 to FR-020.

```bash
caia --config
```

**Expected**: prompts for the Cisco client ID (visible) and client secret (hidden, with capture
confirmation), verification against Cisco, then a save. **No AI key or model prompt at any point.**

Then check the file the save produced:

```bash
cat "$HOME/Library/Application Support/caia/config"   # macOS
```

**Expected**: only `CISCO_CLIENT_ID` and `CISCO_CLIENT_SECRET`, a header naming the current product
and only the Cisco overrides, and `-rw-------` permissions.

Obsolete-value inertness (FR-019 / SC-007):

```bash
printf 'FUELIX_API_KEY=leftover\nFUELIX_MODEL=whatever\n' >> "$HOME/Library/Application Support/caia/config"
FUELIX_API_KEY=alsoleftover caia --version
```

**Expected**: normal output. No error, no warning, no mention of either value.

Uninstall disclosure and the `--yes` path (FR-014, FR-020) — in a throwaway environment:

```bash
caia --uninstall --yes
```

**Expected**: completes without a prompt; the preserved-config message names Cisco credentials, not
"API key and model".

---

## Scenario 3 — Retired options refuse (User Story 3)

**Proves**: FR-008 to FR-012 and the precedence rule.

```bash
for opt in --api --url=X --keep-temp --no-keep-temp --dry-run; do
  caia "$opt" >/dev/null 2>&1; echo "$opt -> $?"
done
```

**Expected**: every line reports `2`, and each message names the option and says what to run
instead.

Precedence — the cases argparse would otherwise get wrong:

```bash
caia --api --help;            echo "rc=$?"   # expect 2 + refusal, NOT help
caia --help --api;            echo "rc=$?"   # expect 2 + refusal
caia --uninstall --dry-run;   echo "rc=$?"   # expect 2 + refusal, MUST NOT uninstall
```

Resembling options still get the ordinary error (FR-012):

```bash
caia --dry;  echo "rc=$?"    # expect 2 + argparse's "unrecognized arguments"
caia --urls; echo "rc=$?"    # expect 2 + argparse's "unrecognized arguments"
```

**Expected**: these two say *unrecognized*, not *removed*.

Help is clean (FR-009):

```bash
caia --help | grep -E -- "--api|--url|--keep-temp|--dry-run" && echo "FAIL" || echo "OK: no removed options listed"
```

---

## Scenario 4 — Accurate self-description (User Story 4)

**Proves**: FR-021 to FR-027 and SC-005 / SC-008 / SC-012.

```bash
grep -rniE "fuelix|agentic|ai-driven|ai-assisted|Impact Agent" \
  caia/ tests/ tools/ docs/ README.md .env.example pyproject.toml
```

**Expected**: no matches.

```bash
caia --help | head -20
```

**Expected**: the banner shows *Cisco Advisory Impact Analyzer* and the canonical tagline; the
description line is the canonical one-line description; `--config` help names Cisco credentials.

Documentation structure (SC-012): open `README.md` and `docs/index.html` and confirm each presents
exactly one way to run the tool — no mode-comparison table, no mode choice, no second report format
— and that the only credential in the prerequisites is Cisco PSIRT access. Both must also carry the
statement that the advisory-URL mode was removed.

---

## Scenario 5 — Governance matches the product (User Story 5)

**Proves**: FR-028 to FR-031. Already satisfied on this branch by the v3.0.0 amendment.

```bash
grep -niE "fuelix|\bAI\b|dry.run|analysis_output|api\.fuelix|sec\.cloudapps" \
  .specify/memory/constitution.md | grep -v "^[0-9]*:.*Sync Impact\|^[1-7][0-9]:"
```

**Expected**: matches only inside the Sync Impact Report comment block (the amendment history,
which must name what it removed). Nothing in the principles, constraints, or gates.

---

## Scenario 6 — Nothing left behind (User Story 6)

**Proves**: FR-032 to FR-038 and SC-010 / SC-011.

```bash
python -m unittest discover -s tests -v 2>&1 | tail -5
```

**Expected**: all pass. No test references the retired mode.

```bash
ls caia/fuelix.py caia/cisco.py caia/report.py tests/test_extraction.py 2>&1
```

**Expected**: all four report "No such file or directory".

```bash
cat VERSION
python -c "import caia, tomllib; print(caia.__version__)"
```

**Expected**: `4.0.0` from both.

Dependency re-justification (FR-035) — confirm each remaining dependency is still reachable from
surviving code:

```bash
grep -rn "openpyxl\|dotenv" caia/
```

**Expected**: `openpyxl` in `inventory.py` (reading the workbook), `dotenv` in `config.py` (loading
`.env`). Nothing orphaned.

Clean-room install test (FR-034):

```bash
tools/install-test.sh
```

**Expected**: completes end to end, exercising install, `--help`, the credential-refusal path, and a
run invoked with no mode option. No step references the retired mode.

---

## Definition of done

| Scenario | User story | Blocking? |
|---|---|---|
| 0 + 1 diff | US1 | **Yes** — a diff is a FR-006 violation |
| 2 | US2 | Yes |
| 3 | US3 | Yes |
| 4 | US4 | Yes |
| 5 | US5 | Already done (v3.0.0 committed) |
| 6 | US6 | Yes |
