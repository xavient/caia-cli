"""Canned Cisco PSIRT openVuln API payloads (spec 006).

Every shape here was copied from what the live API actually returned during the
feasibility spike — see specs/006-api-inventory-check/contracts/psirt-access.md. Two
details matter and are easy to get wrong from the documentation alone:

* the `fmc` catalogue rows carry **no** `platform_name` key at all, unlike asa/ftd;
* every advisory `summary` contains raw HTML, so the report must escape it.
"""

from __future__ import annotations

TOKEN = {
    "access_token": "fixture-token-value",
    "token_type": "Bearer",
    "expires_in": 3600,
    "scope": "customscope",
}

PLATFORMS = {
    "asa": [
        {"platformAlias": "ISA3000", "id": "1",
         "name": "Cisco 3000 Series Industrial Security Appliances (ISA)"},
        {"platformAlias": "ASAV", "id": "2",
         "name": "Cisco Adaptive Security Virtual Appliance (ASAv)"},
        {"platformAlias": "ASA5500X", "id": "3",
         "name": "Cisco ASA 5500-X Series Firewalls"},
        {"platformAlias": "ASASM", "id": "4", "name": "Cisco ASA Service Module"},
        {"platformAlias": "FPR1000", "id": "5", "name": "Cisco Firepower 1000 Series"},
        {"platformAlias": "FPR2100", "id": "6", "name": "Cisco Firepower 2100 Series"},
        {"platformAlias": "FPR4100", "id": "7", "name": "Cisco Firepower 4100 Series"},
        {"platformAlias": "FPR9000", "id": "8", "name": "Cisco Firepower 9000 Series"},
        {"platformAlias": "FWL3100", "id": "9",
         "name": "Cisco Secure Firewall 3100 Series"},
    ],
    "ftd": [
        {"platformAlias": "ISA3000", "id": "1",
         "name": "Cisco 3000 Series Industrial Security Appliances (ISA)"},
        {"platformAlias": "ASA5500", "id": "2",
         "name": "Cisco ASA 5500-X Series Firewalls"},
        {"platformAlias": "FPR1000", "id": "3", "name": "Cisco Firepower 1000 Series"},
        {"platformAlias": "FPR2100", "id": "4", "name": "Cisco Firepower 2100 Series"},
        {"platformAlias": "FPR4100", "id": "5", "name": "Cisco Firepower 4100 Series"},
        {"platformAlias": "FPR9000", "id": "6", "name": "Cisco Firepower 9000 Series"},
        # /platforms calls this "NGFW Virtual" while OS_data calls the same platform
        # "Threat Defense Virtual" — the mismatch research Decision 5 documents.
        {"platformAlias": "FPRNGFW", "id": "7", "name": "Cisco Firepower NGFW Virtual"},
        {"platformAlias": "FWL3100", "id": "8",
         "name": "Cisco Secure Firewall 3100 Series"},
    ],
}

_ASA_PLATS = [
    "Cisco 3000 Series Industrial Security Appliances (ISA)",
    "Cisco Adaptive Security Virtual Appliance (ASAv)",
    "Cisco Firepower 1000 Series",
    "Cisco Firepower 2100 Series",
    "Cisco Firepower 4100 Series",
    "Cisco Firepower 9000 Series",
    "Cisco Secure Firewall 3100 Series",
]


def _asa_rows():
    rows = []
    # 9.16.4.67 runs on the 5500-X series as well (spike: 24 advisories returned).
    for plat in _ASA_PLATS + ["Cisco ASA 5500-X Series Firewalls"]:
        rows.append({"nos_version": "9.16.4.67", "nos_type": "ASA", "platform_name": plat})
    # 9.18.4.22 exists but NOT for the 5500-X series (ASA 9.18 dropped that hardware).
    for plat in _ASA_PLATS:
        rows.append({"nos_version": "9.18.4.22", "nos_type": "ASA", "platform_name": plat})
    for plat in ["Cisco Firepower 4100 Series", "Cisco Secure Firewall 3100 Series"]:
        rows.append({"nos_version": "9.20.4.7", "nos_type": "ASA", "platform_name": plat})
    # Note: no 9.14.x rows at all — that train is end-of-support and purged.
    return rows


def _ftd_rows():
    rows = []
    for plat in [
        "Cisco 3000 Series Industrial Security Appliances (ISA)",
        "Cisco Firepower 1000 Series",
        "Cisco Firepower 2100 Series",
        "Cisco Firepower 4100 Series",
        "Cisco Secure Firewall 3100 Series",
        # OS_data's name for the FPRNGFW platform.
        "Cisco Secure Firewall Threat Defense Virtual",
    ]:
        rows.append({"nos_version": "7.4.2.3", "nos_type": "FTD", "platform_name": plat})
    rows.append({"nos_version": "7.4.2.1", "nos_type": "FTD",
                 "platform_name": "Cisco Firepower 1000 Series"})
    # 7.9.9 is catalogued for the ISA 3000 but no advisory affects it -> Not impacted.
    rows.append({"nos_version": "7.9.9", "nos_type": "FTD",
                 "platform_name": "Cisco 3000 Series Industrial Security Appliances (ISA)"})
    return rows


OS_DATA = {
    "asa": _asa_rows(),
    "ftd": _ftd_rows(),
    # FMC rows carry no platform_name key whatsoever.
    "fmc": [
        {"nos_version": "7.4.2.3", "nos_type": "FMC"},
        {"nos_version": "7.4.2.4", "nos_type": "FMC"},
    ],
}


def advisory(advisory_id="cisco-sa-asaftd-cmd-inj-ZJV8Wysm",
             platform_name="Cisco 3000 Series Industrial Security Appliances (ISA)",
             first_fix="7.4.3", sir="High"):
    """One advisory object shaped like the live API's, summary HTML included."""
    return {
        "advisoryId": advisory_id,
        "advisoryTitle": "Cisco Secure Firewall Command Injection Vulnerability",
        "bugIDs": ["CSCwn12345"],
        "cves": ["CVE-2026-20012"],
        "cvssBaseScore": 8.6,
        "cwe": ["CWE-78"],
        "firstPublished": "2026-03-25T16:00:00",
        "lastUpdated": "2026-03-25T16:00:00",
        "publicationUrl":
            "https://sec.cloudapps.cisco.com/security/center/content/"
            f"CiscoSecurityAdvisory/{advisory_id}",
        # The live API returns a per-advisory path. Spec 009 follows this pointer and verifies the
        # document it fetches identifies the advisory asked for, so a placeholder that does not
        # encode the identifier would be rejected as a mismatch — correctly, but for the wrong
        # reason in a test.
        "csafUrl": ("https://sec.cloudapps.cisco.com/security/center/contentjson/"
                    f"CiscoSecurityAdvisory/{advisory_id}/csaf/{advisory_id}.json"),
        "sir": sir,
        "status": "Final",
        "version": "1.0",
        # Raw HTML, exactly as Cisco returns it. All 103 advisories in the spike did.
        "summary": "\r\n<p>A vulnerability in the CLI of Cisco Secure Firewall could "
                   "allow an <strong>authenticated</strong> attacker to "
                   "<a href=\"https://example.invalid/x\">execute commands</a>.</p>",
        "platforms": [{
            "id": "277437",
            "name": platform_name,
            "firstFixes": [{"id": "306612", "name": first_fix}] if first_fix else [],
            "vulnerabilityState": "vulnerable",
        }],
    }


def advisories_response(count=2, platform_name=None, first_fix="7.4.3"):
    """A 200 body carrying `count` advisories."""
    plat = platform_name or "Cisco 3000 Series Industrial Security Appliances (ISA)"
    return {"advisories": [
        advisory(advisory_id=f"cisco-sa-fixture-{i:02d}", platform_name=plat,
                 first_fix=first_fix, sir=("Critical" if i == 0 else "High"))
        for i in range(count)
    ]}


NO_DATA_FOUND = {"errorCode": "NO_DATA_FOUND",
                 "errorMessage": "No advisories found for the given criteria"}

INVALID_ASA_VERSION = {
    "errorCode": "INVALID_ASA_VERSION",
    "errorMessage": "No Cisco Security Advisories affect the Cisco ASA Software release; "
                    "ASA version not found",
}

INVALID_FTD_VERSION = {
    "errorCode": "INVALID_FTD_VERSION",
    "errorMessage": "No Cisco Security Advisories affect the Cisco FTD Software release; "
                    "FTD version not found",
}

TOO_MANY_REQUESTS = {"errorCode": "TOO_MANY_REQUESTS",
                     "errorMessage": "Rate limit exceeded"}
