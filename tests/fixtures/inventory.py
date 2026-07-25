"""Fixture inventory covering every verdict path (spec 006, quickstart.md).

`write_fixture_inventory(dir)` writes an .xlsx with the same shape the real inventory has
(sheet `FW_List`; name / model / type / version / priority columns) and one row per
situation the outcome table in data-model.md distinguishes.

The releases and models here are the real ones the feasibility spike exercised, so the
expectations in the tests are grounded in what Cisco actually answered.
"""

from __future__ import annotations

from pathlib import Path

import openpyxl

HEADERS = ["FirewallName", "Model", "Firewalltype", " IOS version",
           "Priority* (1-High 3-Low)"]

# (name, model, family, raw_version, priority, why-this-row-exists)
ROWS = [
    # --- Impacted: Cisco returns advisories -------------------------------- #
    ("FW-IMPACT-1", "ISA-3000", "FTD", "7.4.2.3", 1),
    # Shares (ftd, ISA3000, 7.4.2.3) with the row above -> one request for two devices.
    ("FW-IMPACT-2", "ISA-3000", "FTD", "7.4.2.3", 2),
    # Parenthetical shorthand must normalise to 9.16.4.67 and be assessed.
    ("FW-SHORTHAND", "ASA 5506", "ASA", "9.16(4)67", 1),
    # Companion-product annotation must be dropped -> 9.20.4.7.
    ("FW-ASDM", "Firepower 4110", "ASA", "9.20(4)7/ASDM 7.22.1", 2),
    # Build suffix must be stripped -> 7.4.2.1.
    ("FW-BUILDSUFFIX", "Cisco Firepower 1010 Threat Defense", "FTD", "7.4.2.1-30", 3),
    # FMC takes no platform alias and its catalogue rows carry no platform_name.
    ("FW-FMC", "Secure FMC 1600", "FMC", "7.4.2.3", 2),

    # --- Not impacted: release and platform both confirmed, no advisories --- #
    ("FW-CLEAN", "ISA-3000", "FTD", "7.9.9", 3),

    # --- Needs review: release_unknown (purged end-of-support train) -------- #
    ("FW-RELUNKNOWN", "ASA 5525", "ASA", "9.14(4)24", 2),

    # --- Needs review: release_not_on_platform ----------------------------- #
    # ASA 9.18 dropped the 5500-X series; the release exists for other platforms.
    ("FW-NOTONPLAT", "ASA 5515", "ASA", "9.18(4)22", 3),

    # --- Needs review: model_unmapped -------------------------------------- #
    ("FW-BADMODEL", "Unknown Appliance 9", "ASA", "9.16.4.67", 2),

    # --- Needs review: field_missing --------------------------------------- #
    ("FW-NOVERSION", "ISA-3000", "FTD", "", 1),
    ("FW-NOMODEL", "", "FTD", "7.4.2.3", 3),

    # --- Needs review: family_unsupported ---------------------------------- #
    ("FW-BADFAMILY", "Catalyst 9300", "SWITCH", "17.9.4", 3),
]


def write_fixture_inventory(directory, filename="inventory.xlsx"):
    """Write the fixture workbook into `directory` and return its Path."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "FW_List"
    ws.append(HEADERS)
    for name, model, family, ver, prio in ROWS:
        ws.append([name, model, family, ver, prio])
    path = Path(directory) / filename
    wb.save(path)
    return path


def usable_row_count():
    """Rows the inventory loader will return (it skips rows with no name)."""
    return len([r for r in ROWS if r[0]])
