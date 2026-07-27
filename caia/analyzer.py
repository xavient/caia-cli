#!/usr/bin/env python3
"""
Cisco Advisory Impact Analyzer
==============================
Check every firewall in the inventory against Cisco's published advisory data. Each
device's product family, hardware platform and software release are put to Cisco's
PSIRT advisory API — the same data behind Cisco's public Software Checker — and the
answer is reported directly. Writes one timestamped, self-contained HTML report.

This module holds the run flow; the command-line entry point is `caia.cli`. Inputs are
read from, and the report is written to, the current working folder (an `output/`
subfolder), so the tool works from any folder once installed.
"""

from __future__ import annotations

import datetime as _dt
import sys
from pathlib import Path

from caia import config, html_report, matching, psirt
from caia import inventory as inv
from caia import ui


def die(msg, hint=None):
    ui.fail(msg)
    if hint:
        ui.plain(ui.dim(hint))
    sys.exit(1)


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


def _families_in(inventory):
    """Distinct lower-cased product families present in the inventory."""
    seen = []
    for device in inventory:
        family = str(device.get("family") or "").strip().lower()
        if family and family not in seen:
            seen.append(family)
    return seen


def _load_catalogues(client, families):
    """Fetch the platform and release catalogues Cisco publishes, per family.

    Only families Cisco can answer about are fetched; anything else is resolved locally to
    Needs review, so an inventory containing switches does not fail the run.
    """
    catalogues = matching.Catalogues()
    for family in families:
        if not matching.family_supported(family):
            continue
        catalogues.add_platforms(family, client.get_platforms(family))
        catalogues.add_releases(family, client.get_os_data(family))
    return catalogues


def _describe_check(check):
    os_type, alias, release = check
    return f"{os_type}/{alias or '-'}/{release}"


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

    # 3. Catalogues, then one question per distinct check.
    client = psirt.Client(client_id, client_secret)
    ui.plain()
    ui.system("Fetching Cisco platform and release catalogues ...")
    try:
        catalogues = _load_catalogues(client, _families_in(inventory))
    except psirt.PsirtAuthError as e:
        die(f"Cisco rejected the configured credentials: {e}",
            hint="Re-check them with 'caia --config'.")
    except psirt.PsirtUnreachableError as e:
        die(f"Could not reach Cisco: {e}",
            hint="Check your connection or proxy and try again.")

    checks, unresolved = matching.build_checks(inventory, catalogues)
    ui.ok(f"{len(inventory)} firewalls collapse to {ui.bold(str(len(checks)))} distinct "
          f"checks.")
    if unresolved:
        ui.info(f"{len(unresolved)} firewall(s) need review before Cisco can be asked.")

    results, partial_cause = _run_checks(client, checks)

    # 4. Verdicts.
    devices = _assemble_devices(inventory, catalogues, checks, unresolved, results)
    summary = _build_summary(inv_path, devices, partial_cause)
    _print_verdict_tally(summary)

    # 5. Report.
    try:
        ensure_dirs(output_dir)
        out = html_report.write_report(devices, summary, str(output_dir))
    except OSError as e:
        die(f"Could not write the report to {output_dir}: {e}",
            hint="Check that the current folder is writable, or pass --output-dir DIR.")
    ui.plain()
    ui.ok("Wrote " + ui.bold(str(out)))
    return 0


def _run_checks(client, checks):
    """Ask Cisco once per check. Returns ({check: (outcome, advisories)}, partial_cause).

    A failure part-way through stops further requests but keeps every answer already
    obtained: the remaining devices become Needs review and the report is flagged partial
    rather than the run being thrown away (FR-016).
    """
    results = {}
    total = len(checks)
    for index, check in enumerate(checks, 1):
        ui.plain(ui.dim(f"  [{index}/{total}] {_describe_check(check)}"))
        os_type, alias, release = check
        try:
            outcome, advisories = client.get_advisories(os_type, release, alias)
        except psirt.PsirtAuthError as e:
            return results, f"Cisco rejected the access token part-way through: {e}"
        except psirt.PsirtUnreachableError as e:
            return results, f"Cisco became unreachable part-way through: {e}"
        results[check] = (outcome, advisories)
    return results, None


def _assemble_devices(inventory, catalogues, checks, unresolved, results):
    """Attach a verdict, reason and advisories to every inventory row."""
    reasons = {id(device): reason for device, reason in unresolved}
    by_device = {}
    for check, members in checks.items():
        outcome, advisories = results.get(check, (None, None))
        for device in members:
            by_device[id(device)] = (check, outcome, advisories)

    devices = []
    for device in inventory:
        entry = dict(device)
        reason = reasons.get(id(device))
        if reason is not None:
            entry["verdict"] = matching.NEEDS_REVIEW
            entry["reason"] = reason
            entry["advisories"] = []
        else:
            check, outcome, advisories = by_device.get(id(device), (None, None, None))
            verdict, reason = matching.verdict_from_outcome(
                check, catalogues, outcome, advisories,
                raw_release=device.get("version"))
            entry["verdict"] = verdict
            entry["reason"] = reason
            entry["advisories"] = list(advisories or []) if verdict == matching.IMPACTED else []
        devices.append(entry)
    return devices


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
