#!/usr/bin/env python3
"""
Cisco Advisory Impact Analyzer
==============================
Check every firewall in the inventory against Cisco's published advisory data. Each
device's product family, hardware platform and software release are put to Cisco's
PSIRT advisory API — the same data behind Cisco's public Software Checker — and the
answer is reported directly. Writes one timestamped, self-contained HTML report.

This module holds the *terminal* run flow: credential resolution, inventory discovery and
its prompts, progress output, and writing the report into the current working folder (an
`output/` subfolder), so the tool works from any folder once installed. The command-line
entry point is `caia.cli`.

The assessment itself lives in `caia.assessment` and is shared with any other consumer of
this package, so a verdict cannot differ between the terminal and anything else.
"""

from __future__ import annotations

import datetime as _dt
import sys
from pathlib import Path

from caia import (assessment, bundle_report, config, csaf, erp, html_report, matching,
                  psirt)
from caia import inventory as inv
from caia import ui

# Exit codes, reusing the vocabulary the tool already has rather than adding to it:
# 2 is an argument error (argparse's own convention, see `cli`), 1 is a run failure.
EXIT_BAD_ARGUMENT = 2
EXIT_RUN_FAILED = 1


def die(msg, hint=None, code=EXIT_RUN_FAILED):
    ui.fail(msg)
    if hint:
        ui.plain(ui.dim(hint))
    sys.exit(code)


def default_output_dir():
    """Reports go to ./output in the current working folder (Assumptions, FR-020)."""
    return Path.cwd() / "output"


# --------------------------------------------------------------------------- #
# Folders
# --------------------------------------------------------------------------- #
def ensure_dirs(*dirs):
    """Create each folder (and parents) if missing. A missing folder is never an
    error; an already-existing folder is left untouched."""
    for d in dirs:
        Path(d).mkdir(parents=True, exist_ok=True)


# --------------------------------------------------------------------------- #
# Inventory discovery & selection
# --------------------------------------------------------------------------- #
def _is_valid_inventory(path, sheet):
    """True if `path` parses as an inventory with the required structure and rows."""
    try:
        return bool(inv.load_inventory(path, sheet))
    except Exception:  # noqa: BLE001 - InventoryError, BadZipFile, empty file, etc.
        return False


def _xlsx_candidates(folder):
    """The .xlsx files in `folder`, ignoring Excel lock/temp files (~$*.xlsx)."""
    return sorted(p for p in folder.glob("*.xlsx") if not p.name.startswith("~$"))


def resolve_inventory(explicit=None, interactive=True, folder=None, sheet="FW_List"):
    """Return the inventory .xlsx to analyze.

    With --inventory (explicit) the given file is used directly (validated when loaded).
    Otherwise the current working folder is searched: exactly one valid inventory is used
    silently; if there is not exactly one, an interactive session lists the folder's files
    and lets the user pick (validating and re-prompting), while a non-interactive session
    fails with an actionable error (FR-015, FR-016, FR-025).
    """
    if explicit:
        p = Path(explicit)
        if not p.exists():
            die(f"Inventory file not found: {p}")
        return p

    folder = Path(folder) if folder else Path.cwd()
    valid = [p for p in _xlsx_candidates(folder) if _is_valid_inventory(p, sheet)]
    if len(valid) == 1:
        return valid[0]

    if not interactive:
        if not valid:
            die(f"No valid inventory .xlsx found in {folder}.",
                hint="Place your firewall inventory .xlsx (sheet 'FW_List') here, or pass "
                     "--inventory PATH.")
        die(f"More than one valid inventory .xlsx found in {folder}.",
            hint="Choose one with --inventory PATH.")
    return _pick_inventory(folder, sheet)


def _pick_inventory(folder, sheet):
    """Interactively list the folder's files and let the user pick a valid inventory."""
    files = sorted(
        p for p in folder.iterdir()
        if p.is_file() and not p.name.startswith("~$") and not p.name.startswith(".")
    )
    if not files:
        die(f"No files to analyze in {folder}.",
            hint="Place your firewall inventory .xlsx (sheet 'FW_List') here, then run again.")

    ui.plain()
    ui.system("Select the inventory file to analyze:")
    names = [p.name for p in files]
    while True:
        choice = ui.select("Inventory", names)
        chosen = folder / choice
        if _is_valid_inventory(chosen, sheet):
            return chosen
        ui.warn(f"'{choice}' is not a valid inventory (need an .xlsx with sheet "
                f"'{sheet}' and the expected columns). Please choose another.")


def _result_line(adv_id, label, color, stream=None):
    line = (f"{ui.dim('-')} {ui.bold(adv_id)} {ui.dim('->')} {color(label)}")
    print(line, file=stream or sys.stdout)


# --------------------------------------------------------------------------- #
# Bundle scope
# --------------------------------------------------------------------------- #
BUNDLE_PROMPT = ("Cisco advisory bundle URL (press Enter for a whole-fleet report)")


def _announce_bundle(resolved):
    """Show what was resolved, before the run spends anything.

    The advisory count is the load-bearing part: it is the check that catches a page-structure
    change silently yielding 24 of 25, because the person reading it knows the answer.
    """
    ui.ok(f"Bundle {ui.bold(resolved.bundle_id)} — "
          f"{ui.bold(str(len(resolved)))} advisories.")
    if resolved.title:
        ui.plain(ui.dim(f"  {resolved.title}"))
    if resolved.published:
        ui.plain(ui.dim(f"  published {resolved.published}"))


def resolve_bundle(reference=None, interactive=True, opener=None):
    """Resolve the bundle to scope this run to, or None for a whole-fleet report.

    With `--erp` (reference) the value is used directly and any failure is fatal, so an
    unattended caller gets a status it can act on rather than a silently different report.
    Interactively, each of the three failures is reported distinguishably and another attempt
    is offered; declining falls back to the whole-fleet report rather than exiting with no
    output (FR-003, FR-010, FR-011).
    """
    if reference:
        try:
            resolved = erp.resolve(reference, opener=opener)
        except erp.ErpNotABundleError as e:
            die(str(e), code=EXIT_BAD_ARGUMENT)
        except erp.ErpError as e:
            die(str(e), hint="No report was written.", code=EXIT_RUN_FAILED)
        _announce_bundle(resolved)
        return resolved

    if not interactive:
        return None

    while True:
        answer = (ui.ask(BUNDLE_PROMPT) or "").strip()
        if not answer:
            return None
        try:
            resolved = erp.resolve(answer, opener=opener)
        except erp.ErpNotABundleError as e:
            ui.warn(str(e))
            continue
        except erp.ErpUnreachableError as e:
            ui.warn(str(e))
            continue
        except erp.ErpBundleMismatchError as e:
            ui.warn(str(e))
            continue
        except erp.ErpNoAdvisoriesError as e:
            ui.warn(str(e))
            continue
        _announce_bundle(resolved)
        return resolved


def fetch_missing_records(client, bundle, devices):
    """Facts for bundle advisories that impact nothing, which no device's result carries.

    One request each; measured at 1 of 25 for the reference bundle. A lookup that fails
    leaves the row without facts rather than inventing them, which is the conservative
    behaviour Principle IV requires.
    """
    from caia import bundle as bundle_logic

    missing = bundle_logic.missing_records(bundle.advisory_ids, devices)
    if not missing:
        return {}
    ui.plain()
    one = len(missing) == 1
    ui.system(f"Fetching details for {len(missing)} bundle "
              f"advisor{'y' if one else 'ies'} that "
              f"{'impacts' if one else 'impact'} nothing ...")
    records = {}
    for advisory_id in missing:
        try:
            record = client.get_advisory(advisory_id)
        except psirt.PsirtError:
            record = None
        if record:
            records[advisory_id] = record
    return records


def fetch_scope_statements(bundle, devices, records, opener=None):
    """Cisco's own product-scope statements for every advisory in the bundle (spec 009).

    Unauthenticated, and it sends nothing about any device — the advisory identifier inside the URL
    Cisco's API supplied is the only value that leaves the machine.

    Never fails a run. A statement that could not be retrieved renders as an explicit cause, so the
    report says what it does not know rather than leaving a cell a reader would take as "Cisco
    affects no products" (FR-026, FR-029). Progress is reported because ~25 sequential retrievals is
    long enough that silence reads as a hang (FR-047).
    """
    from caia import bundle as bundle_logic

    targets = bundle_logic.scope_targets(bundle.advisory_ids, devices, records=records)
    if not targets:
        return {}
    ui.plain()
    ui.system(f"Reading Cisco's product-scope statements for {len(targets)} "
              f"advisor{'y' if len(targets) == 1 else 'ies'} ...")

    def report(index, total, advisory_id):
        ui.plain(ui.dim(f"  [{index}/{total}] {advisory_id}"))

    scopes = csaf.retrieve_many(targets, on_progress=report, opener=opener)
    missing = csaf.missing_count(scopes, bundle.advisory_ids)
    if missing:
        ui.info(f"{missing} advisor{'y' if missing == 1 else 'ies'} could not supply a "
                "product-scope statement; the report says so per advisory.")
    return scopes


# --------------------------------------------------------------------------- #
# Run flow
# --------------------------------------------------------------------------- #
def _resolve_cisco_credentials():
    """Return (client_id, client_secret) or exit with an actionable message.

    Refuses before any request is made, naming exactly what is missing (spec 007 FR-007).
    """
    client_id = config.resolve(config.CISCO_CLIENT_ID)
    client_secret = config.resolve(config.CISCO_CLIENT_SECRET)
    missing = [name for name, value in
               ((config.CISCO_CLIENT_ID, client_id),
                (config.CISCO_CLIENT_SECRET, client_secret)) if not value]
    if missing:
        die("No Cisco API credentials are configured: " + ", ".join(missing) + " not set.",
            hint="Run 'caia --config' to set your Cisco client ID and client secret.\n"
                 "Get them from https://developer.cisco.com/psirt/ (one per person).")
    return client_id, client_secret


def run(args):
    """Assess the whole inventory against Cisco's published advisory data.

    Returns a process exit code. Writes one self-contained HTML report per run. Every run
    needs credentials and contacts Cisco; there is no offline path (spec 007 FR-009).
    """
    config.load_local_env()

    output_dir = Path(args.output_dir) if args.output_dir else default_output_dir()
    interactive = sys.stdin.isatty()

    # 1. Credentials.
    client_id, client_secret = _resolve_cisco_credentials()

    # 2. Inventory.
    inv_path = resolve_inventory(args.inventory, interactive, sheet=args.sheet)
    try:
        inventory = inv.load_inventory(inv_path, args.sheet)
    except inv.InventoryError as e:
        die(str(e))
    if not inventory:
        die(f"Inventory {inv_path} has no firewall rows.")
    ui.ok(f"Loaded {ui.bold(str(len(inventory)))} firewalls from {ui.bold(inv_path.name)}.")

    # 3. Bundle scope — resolved before any advisory request, so a wrong link costs nothing.
    ui.plain()
    scope = resolve_bundle(getattr(args, "erp", None), interactive)

    # 4. Catalogues, then one question per distinct check.
    client = psirt.Client(client_id, client_secret)
    ui.plain()
    ui.system("Fetching Cisco platform and release catalogues ...")

    def report_plan(check_count, unresolved_count):
        ui.ok(f"{len(inventory)} firewalls collapse to {ui.bold(str(check_count))} distinct "
              f"checks.")
        if unresolved_count:
            ui.info(f"{unresolved_count} firewall(s) need review before Cisco can be asked.")

    def report_progress(index, total, check):
        ui.plain(ui.dim(f"  [{index}/{total}] {assessment.describe_check(check)}"))

    # Only the catalogue fetch can raise here; a failure once they are in hand comes back
    # as `partial_cause` so the answers already obtained survive (assessment.analyze).
    try:
        devices, partial_cause = assessment.analyze(
            inventory, client, on_plan=report_plan, on_progress=report_progress)
    except psirt.PsirtAuthError as e:
        die(f"Cisco rejected the configured credentials: {e}",
            hint="Re-check them with 'caia --config'.")
    except psirt.PsirtUnreachableError as e:
        die(f"Could not reach Cisco: {e}",
            hint="Check your connection or proxy and try again.")

    # 5. Verdicts.
    summary = _build_summary(inv_path, devices, partial_cause)
    _print_verdict_tally(summary)

    # 6. Report — bundle-scoped when a bundle was resolved, whole-fleet otherwise.
    records = fetch_missing_records(client, scope, devices) if scope else {}
    scopes = fetch_scope_statements(scope, devices, records) if scope else None
    try:
        ensure_dirs(output_dir)
        if scope:
            out = bundle_report.build_and_write(
                scope, devices, records=records, output_dir=str(output_dir),
                questions_asked=client.request_count, partial_cause=partial_cause,
                generated_at=summary["generated_at"], inventory_file=inv_path.name,
                scopes=scopes)
        else:
            out = html_report.write_report(devices, summary, str(output_dir))
    except OSError as e:
        die(f"Could not write the report to {output_dir}: {e}",
            hint="Check that the current folder is writable, or pass --output-dir DIR.")
    ui.plain()
    ui.ok("Wrote " + ui.bold(str(out)))
    return 0


def _build_summary(inv_path, devices, partial_cause):
    counts = {matching.IMPACTED: 0, matching.NOT_IMPACTED: 0, matching.NEEDS_REVIEW: 0}
    for device in devices:
        counts[device["verdict"]] = counts.get(device["verdict"], 0) + 1
    return {
        "generated_at": _dt.datetime.now(),
        "inventory_file": inv_path.name,
        "device_count": len(devices),
        "counts": counts,
        "partial_cause": partial_cause,
    }


def _print_verdict_tally(summary):
    counts = summary["counts"]
    ui.plain()
    _result_line("Impacted", str(counts.get(matching.IMPACTED, 0)), ui.green)
    _result_line("Not impacted", str(counts.get(matching.NOT_IMPACTED, 0)), ui.gray)
    _result_line("Needs review", str(counts.get(matching.NEEDS_REVIEW, 0)), ui.yellow)
    if summary.get("partial_cause"):
        ui.plain()
        ui.warn("This run was partial: " + summary["partial_cause"])
