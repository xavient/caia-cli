#!/usr/bin/env python3
"""
Cisco Advisory Impact Agent (AI-driven)
=======================================
Given a Cisco Event Response (ERP) URL, find every referenced security advisory,
download its CSAF, extract the "Vulnerable Products" / "Products Confirmed Not
Vulnerable" sections plus the enumerated affected releases, and ask the FueliX AI
which firewalls in your inventory are impacted. Writes a timestamped Excel report.

This module holds the analysis run flow; the command-line entry point is
`cisco_advisory_impact_agent.cli`. Inputs are read from, and the report is written
to, the current working folder (an `output/` subfolder), so the tool works from any
folder once installed.
"""

from __future__ import annotations

import datetime as _dt
import shutil
import sys
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from cisco_advisory_impact_agent import cisco, config, fuelix, html_report, matching, psirt
from cisco_advisory_impact_agent import inventory as inv
from cisco_advisory_impact_agent import ui
from cisco_advisory_impact_agent.report import write_report

CISCO_HOST = "sec.cloudapps.cisco.com"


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


# --------------------------------------------------------------------------- #
# URL validation / prompting
# --------------------------------------------------------------------------- #
def is_valid_cisco_url(url):
    try:
        u = urlparse(url.strip())
    except Exception:  # noqa: BLE001
        return False
    if u.scheme not in ("http", "https") or u.netloc.lower() != CISCO_HOST:
        return False
    if "viewErp" in u.path:
        alert = parse_qs(u.query).get("alertId", [""])[0]
        return alert.upper().startswith("ERP-")
    return bool(cisco.SLUG_RE.search(u.path))


def prompt_for_url():
    ui.plain()
    ui.system("Paste the Cisco Event Response (ERP) URL.")
    ui.plain(ui.dim("Example: https://sec.cloudapps.cisco.com/security/center/"
                    "viewErp.x?alertId=ERP-75736"))
    for _ in range(5):
        url = ui.ask("URL")
        if not url:
            die("No URL provided. Exiting.")
        if is_valid_cisco_url(url):
            return url
        ui.warn(f"That doesn't look like a Cisco advisory/ERP URL on {CISCO_HOST}. "
                "Please try again.")
    die("Too many invalid attempts. Exiting.")


# --------------------------------------------------------------------------- #
# Per-advisory processing
# --------------------------------------------------------------------------- #
def download_and_extract(slug, temp_dir):
    """Fetch a CSAF, save it to temp_dir, and return the extracted advisory dict
    (or None if the CSAF could not be retrieved/parsed)."""
    csaf = cisco.fetch_json(cisco.csaf_url(slug))
    if not csaf:
        return None
    try:
        (temp_dir / f"{slug}.json").write_text(_dumps(csaf), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass  # saving the raw file is best-effort; extraction is what matters
    return cisco.extract_advisory(csaf, slug=slug)


def _dumps(obj):
    import json

    return json.dumps(obj, indent=2, ensure_ascii=False)


def assessment_text(result, combo_map):
    """Turn a fuelix result dict into the output cell text."""
    category = result["category"]
    if category == "affected":
        names = inv.expand_combo_ids(result["impacted_combo_ids"], combo_map)
        return "\n".join(names) if names else "Not Affected"
    if category == "not_affected":
        return "Not Affected"
    return "Indeterminate"


def _result_line(adv_id, label, color, stream=None):
    line = (f"{ui.dim('-')} {ui.bold(adv_id)} {ui.dim('->')} {color(label)}")
    print(line, file=stream or sys.stdout)


def _assessment_label(assessment):
    """Short colored label + color function for a per-advisory assessment cell."""
    if assessment == "Indeterminate":
        return "Indeterminate", ui.yellow
    if assessment == "Not Affected":
        return "Not Affected", ui.gray
    names = assessment.splitlines()
    label = names[0] + (f"  (+{len(names) - 1} more)" if len(names) > 1 else "")
    return label, ui.green


# --------------------------------------------------------------------------- #
# Run flow
# --------------------------------------------------------------------------- #
def run(args):
    """Execute the analysis flow for the parsed CLI args. Returns a process exit code.

    A supplied flag skips its interactive prompt; providing the URL makes the run fully
    flag-driven, which also skips the confirmation prompt (FR-025).
    """
    config.load_local_env()
    api_key = config.resolve(config.API_KEY)
    model = config.resolve(config.MODEL)
    base_url = config.resolve(config.BASE_URL)

    output_dir = Path(args.output_dir) if args.output_dir else default_output_dir()
    interactive = sys.stdin.isatty()
    fully_flag_driven = bool(args.url)

    # 1. API key check (skipped for dry-run so the pipeline can be tested offline).
    if not args.dry_run and not api_key:
        die("No FueliX API key is configured.",
            hint="Run 'caia --config' to set your FueliX API key.")

    # 2. Inventory (discover in the working folder or let the user pick).
    inv_path = resolve_inventory(args.inventory, interactive, sheet=args.sheet)
    try:
        inventory = inv.load_inventory(inv_path, args.sheet)
    except inv.InventoryError as e:
        die(str(e))
    if not inventory:
        die(f"Inventory {inv_path} has no firewall rows.")
    combos, combo_map = inv.build_combos(inventory)
    ui.ok(f"Loaded {ui.bold(str(len(inventory)))} firewalls "
          f"({len(combos)} distinct combos) from {ui.bold(inv_path.name)}.")

    # 3. URL (supplied via --url or prompted).
    if args.url:
        url = args.url.strip()
        if not is_valid_cisco_url(url):
            die(f"Invalid Cisco URL: {url}")
    else:
        url = prompt_for_url()

    # 4. Confirmation (skipped in a fully flag-driven run).
    if not fully_flag_driven:
        ui.plain()
        ui.system(f"The advisory URL will be analyzed and the report saved to "
                  f"{ui.bold(str(output_dir))} in this folder.")
        if not ui.confirm("Continue", default=False):
            ui.plain("No changes made.")
            return 0

    # 5. Discover advisories.
    ui.plain()
    ui.system("Discovering advisories ...")
    slugs = cisco.discover_advisories(url)
    if not slugs:
        die("No advisories found at that URL.")
    ui.ok(f"Found {ui.bold(str(len(slugs)))} advisory(ies).")

    # 6. Temp folder for CSAF downloads.
    temp_dir = Path(tempfile.mkdtemp(prefix="csaf_"))
    ui.info("Downloading CSAF files to: " + ui.dim(str(temp_dir)))

    if not args.dry_run:
        ui.system(f"Analyzing with FueliX model '{model}' ...")
    ui.plain()

    # 7. Process each advisory.
    results = []
    for slug in slugs:
        adv = download_and_extract(slug, temp_dir)
        if adv is None:
            _result_line(slug, "Indeterminate (CSAF unavailable)", ui.yellow)
            results.append((slug, "CSAF could not be retrieved.", "Indeterminate"))
            continue

        if args.dry_run:
            desc = (adv["vulnerable_products"] or adv["title"] or "")[:300]
            fams = ", ".join(sorted(adv["affected_versions"])) or "none"
            _result_line(adv["id"], f"DRY-RUN (families: {fams})", ui.cyan)
            results.append((adv["id"], desc, "DRY-RUN (no AI call)"))
            continue

        try:
            res = fuelix.assess_advisory(adv, combos, api_key, model=model,
                                         base_url=base_url)
            assessment = assessment_text(res, combo_map)
            desc = res["summary"] or (adv["vulnerable_products"] or adv["title"])
            label, color = _assessment_label(assessment)
            _result_line(adv["id"], label, color)
            results.append((adv["id"], desc, assessment))
        except Exception as e:  # noqa: BLE001
            _result_line(adv["id"], f"ERROR: {e}", ui.red, stream=sys.stderr)
            results.append((adv["id"],
                            adv["vulnerable_products"] or adv["title"],
                            f"ERROR: {e}"))

    # 8. Write the report (creating output/ if needed; fail clearly if it cannot be created).
    try:
        ensure_dirs(output_dir)
        out = write_report(results, str(output_dir))
    except OSError as e:
        die(f"Could not write the report to {output_dir}: {e}",
            hint="Check that the current folder is writable, or pass --output-dir DIR.")
    ui.plain()
    ui.ok("Wrote " + ui.bold(out))

    # 9. Temp cleanup.
    if args.keep_temp:
        ui.plain(ui.dim(f"CSAF files kept at: {temp_dir}"))
    else:
        shutil.rmtree(temp_dir, ignore_errors=True)
    return 0


# --------------------------------------------------------------------------- #
# Inventory-driven run (`--api`)
# --------------------------------------------------------------------------- #
def _resolve_cisco_credentials():
    """Return (client_id, client_secret) or exit with an actionable message.

    Refuses before any request is made, naming exactly what is missing (FR-048). The AI
    service key is deliberately not consulted — this mode never calls it (FR-005, FR-036).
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


def run_api(args):
    """Assess the whole inventory against Cisco's published advisory data.

    Returns a process exit code. Writes one self-contained HTML report per run.
    """
    config.load_local_env()

    output_dir = Path(args.output_dir) if args.output_dir else default_output_dir()
    interactive = sys.stdin.isatty()

    # 1. Credentials (skipped for a dry run, which contacts nothing).
    if not args.dry_run:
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

    # 3. Dry run: resolve every device to the question that would be asked, contact nothing.
    if args.dry_run:
        return _dry_run(inventory)

    # 4. Catalogues, then one question per distinct check.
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

    # 5. Verdicts.
    devices = _assemble_devices(inventory, catalogues, checks, unresolved, results)
    summary = _build_summary(inv_path, devices, partial_cause)
    _print_verdict_tally(summary)

    # 6. Report.
    try:
        ensure_dirs(output_dir)
        out = html_report.write_report(devices, summary, str(output_dir))
    except OSError as e:
        die(f"Could not write the report to {output_dir}: {e}",
            hint="Check that the current folder is writable, or pass --output-dir DIR.")
    ui.plain()
    ui.ok("Wrote " + ui.bold(str(out)))
    return 0


def _dry_run(inventory):
    """Show what a real run would ask Cisco, without contacting Cisco.

    Uses the same resolution the real run uses, so devices that would never reach the API
    are listed as such rather than shown as questions that would be asked. Alias
    validation is skipped because that needs Cisco's live platform catalogue — so a model
    shown here as mappable could still turn out to be one Cisco has not aliased yet.
    """
    ui.plain()
    ui.system("Dry run - resolving each firewall to the check that would be made. "
              "Cisco is not contacted.")

    catalogues = matching.Catalogues()  # empty: nothing to validate an alias against
    checks, unresolved = matching.build_checks(inventory, catalogues, validate_alias=False)

    ui.plain()
    ui.plain(ui.bold("Would ask Cisco:"))
    for check in sorted(checks, key=lambda c: (c[0], c[1] or "", c[2])):
        os_type, alias, release = check
        label = f"{os_type}/{alias or '(no platform)'}/{release}"
        count = len(checks[check])
        ui.plain(f"  {label:<46} {ui.dim(str(count) + ' device(s)')}")

    if unresolved:
        ui.plain()
        ui.plain(ui.bold("Would not reach Cisco - Needs review:"))
        grouped = {}
        for device, reason in unresolved:
            grouped.setdefault(reason.kind, []).append(device["name"])
        for kind in sorted(grouped):
            names = grouped[kind]
            shown = ", ".join(names[:4]) + (" ..." if len(names) > 4 else "")
            ui.plain(f"  {kind:<26} {len(names):>3} device(s)  {ui.dim(shown)}")

    ui.plain()
    ui.ok(f"{len(inventory)} firewalls would produce {ui.bold(str(len(checks)))} checks"
          + (f", with {len(unresolved)} resolved locally as Needs review" if unresolved
             else "")
          + ". No report written.")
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
