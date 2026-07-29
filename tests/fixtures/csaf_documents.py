"""Recorded Cisco CSAF `document` objects, for tests that need no network and no credentials.

Every scope-statement string here was fetched from Cisco on 2026-07-28 and is stored verbatim,
including its `\r\n` line endings, its two-space sub-heading indentation, and its `["#fs"]` link
markup. **Do not tidy them.** The whole point of these fixtures is that the faithfulness tests
(spec 009 FR-012 through FR-017) compare against text Cisco actually published; hand-written
substitutes would make those tests prove nothing.

Notes other than the two scope statements are stored as short recorded excerpts only. They exist
so a test can prove they are *ignored* (FR-010, FR-021), not to be rendered.
"""

from __future__ import annotations


VULNERABLE = "Vulnerable Products"
NOT_VULNERABLE = "Products Confirmed Not Vulnerable"


# --------------------------------------------------------------------------- #
# cisco-sa-onprem-fmc-authbypass-5JPp45V2
# The two-paragraph shape from the originating request. 6 of 25 advisories look like this.
# --------------------------------------------------------------------------- #
WORKED_EXAMPLE_ID = 'cisco-sa-onprem-fmc-authbypass-5JPp45V2'
WORKED_EXAMPLE_REVISION = '1.0.0'
WORKED_EXAMPLE_VULNERABLE = (
    'This vulnerability affects Cisco Secure FMC Software, regardless of device configuration.\r\n\r\nFor information about which Cisco software releases are vulnerable, see the Fixed Software ["#fs"] section of this advisory.'
)
WORKED_EXAMPLE_NOT_VULNERABLE = (
    'Only products listed in the Vulnerable Products ["#vp"] section of this advisory are known to be affected by this vulnerability.\r\n\r\nCisco has confirmed that this vulnerability does not affect the following Cisco products:\r\n\r\nCloud-Delivered FMC (cdFMC)\r\nSecure Firewall Adaptive Security Appliance (ASA) Software\r\nSecure Firewall Threat Defense (FTD) Software\r\nSecurity Cloud Control (SCC), formerly Defense Orchestrator'
)
# Recorded excerpts of the notes that MUST NOT be rendered.
WORKED_EXAMPLE_OTHER_NOTES = (
    {"category": 'summary', "title": 'Summary',
     "text": 'A vulnerability in the web interface of Cisco Secure Firewall Management Center (FMC) Software could allow an unauthenti'},
    {"category": 'general', "title": 'Workarounds',
     "text": 'There are no workarounds that address this vulnerability.'},
    {"category": 'general', "title": 'Fixed Software',
     "text": 'Cisco considers any workarounds and mitigations (if applicable) to be temporary solutions until an upgrade to a fixed so'},
    {"category": 'general', "title": 'Vulnerability Policy',
     "text": 'To learn about Cisco security vulnerability disclosure policies and publications, see the Security Vulnerability Policy '},
)


# --------------------------------------------------------------------------- #
# cisco-sa-ftd-snort3-vbavuls-96UcVVed
# Multi-section, sub-headings name PRODUCTS. Longest Vulnerable Products in the bundle (4,783 chars).
# --------------------------------------------------------------------------- #
PRODUCT_HEADINGS_ID = 'cisco-sa-ftd-snort3-vbavuls-96UcVVed'
PRODUCT_HEADINGS_REVISION = '1.0.0'
PRODUCT_HEADINGS_VULNERABLE = (
    'For information about which products were affected by these vulnerabilities at the time of publication, see the following sections.\r\n  Open Source Snort 3\r\nAt the time of publication, these vulnerabilities affected Open Source Snort 3.\r\n\r\nFor information about which Snort releases were vulnerable at the time of publication, see the Fixed Software ["#fs"] section of this advisory. For more information on Snort, see the Snort website ["https://www.snort.org/"].\r\n  Cisco Secure Firewall Threat Defense Software\r\nAt the time of publication, these vulnerabilities affected Cisco Secure Firewall Threat Defense (FTD) Software if Snort 3 was configured and at least one Snort 3 Detector was configured for VBA macro decompression.\r\n\r\nFor information about which Cisco software releases are vulnerable, see the Fixed Software ["#fs"] section of this advisory.\r\n\r\nMore information about VBA macro decompression configurations is as follows:\r\n\r\nVBA macro decompression is not enabled by default.\r\nThe first Cisco FTD Software release to support VBA decompression is Release 7.2.0. For more information, see the Firewall Management Center Features in Version 7.2.0 ["https://www.cisco.com/c/en/us/td/docs/security/secure-firewall/release-notes/threat-defense/720/threat-defense-release-notes-72.html#Cisco_Concept.dita_c09a8957-13ac-4b4e-bcae-a141acadd92d"] table.\r\nVBA macro decompression is supported for IMAP, SMTP, HTTP, and POP3 Snort Inspector Engines. For more information, see the Snort 3 Inspector Reference ["https://www.cisco.com/go/snort3-inspectors"] and the Cisco Secure Firewall Management Center Snort 3 Configuration Guide, Version 7.2 ["https://www.cisco.com/c/en/us/td/docs/security/secure-firewall/management-center/snort/720/snort3-configuration-guide-v72.html"].\r\n\r\nDetermine the Snort Configuration on Cisco Secure FTD Software\r\n\r\nOn new installations of Cisco Secure FTD Software releases 7.0.0 and later, Snort 3 is running by default. On devices that were running Cisco Secure FTD Software Release 6.7.0 or earlier and were upgraded to Release 7.0.0 or later, Snort 2 is running by default.\r\n\r\nTo determine if Snort 3 is running on Cisco Secure FTD Software, see Determine the Active Snort Version that Runs on Firepower Threat Defense (FTD) ["https://www.cisco.com/c/en/us/support/docs/security/secure-firewall-threat-defense/220415-determine-the-active-snort-version-that.html"]. Snort 3 has to be active for these vulnerabilities to be exploited.\r\n  Cisco IOS XE Software\r\nAt the time of publication, these vulnerabilities affected the following Cisco products if they were running a vulnerable release of Unified Threat Defense (UTD) Snort IPS Engine for Cisco IOS XE Software or UTD Engine for Cisco IOS XE SD-WAN Software:\r\n\r\n1000 Series Integrated Services Routers (ISRs)\r\n4000 Series ISRs\r\n8100 Series Secure Routers\r\n8200 Series Secure Routers\r\n8300 Series Secure Routers\r\n8400 Series Secure Routers\r\nCatalyst 8000V Edge Software\r\nCatalyst 8200 Series Edge Platforms\r\nCatalyst 8300 Series Edge Platforms\r\nCatalyst 8500L Edge Platforms\r\nCatalyst IR1800 Rugged Series Routers\r\nCatalyst IR8340 Rugged Routers\r\nCloud Services Routers 1000V\r\nIntegrated Services Virtual Routers\r\n\r\nNote: UTD is not installed on these devices by default. If the UTD file is not installed, the device is not affected by these vulnerabilities.\r\n\r\nFor information about which Cisco software releases were vulnerable at the time of publication, see the Fixed Software ["#fs"] section of this advisory. See the Details section in the bug ID(s) at the top of this advisory for the most complete and current information.\r\n\r\nDetermine Whether UTD Is Enabled\r\n\r\nTo determine whether UTD is enabled on a device, use the show utd engine standard status command. If the output shows a Yes under Running, UTD is enabled. If there is no output, the device is not affected. The following example shows the output on a device that has UTD enabled:\r\n\r\n\r\nRouter# show utd engine standard status\r\nEngine version       : 1.0.19_SV2.9.16.1_XE17.3\r\nProfile              : Cloud-Low\r\nSystem memory        :\r\nUsage  : 6.00 %\r\nStatus : Green\r\nNumber of engines    : 1\r\nEngine        Running    Health     Reason\r\n===========================================\r\nEngine(#1):   Yes        Green      None\r\n=======================================================\r\n.\r\n.\r\n.\r\n\r\n   Impact to Other Cisco Products\r\nAt the time of publication, the vulnerabilities CVE-2026-20053, CVE-2026-20054, and CVE-2026-20057 affected Cisco Cyber Vision.\r\n\r\nFor information about which Cisco software releases were vulnerable at the time of publication, see the Fixed Software ["#fs"] section of this advisory. See the Details section in the bug ID(s) at the top of this advisory for the most complete and current information.'
)
PRODUCT_HEADINGS_NOT_VULNERABLE = (
    'Only products listed in the Vulnerable Products ["#vp"] section of this advisory are known to be affected by these vulnerabilities.\r\n\r\nCisco has confirmed that these vulnerabilities do not affect Open Source Snort 2.\r\n\r\nCisco also has confirmed that these vulnerabilities do not affect the following Cisco products:\r\n\r\nMeraki products\r\nSecure Access - Secure Internet Access (SIA) Advantage\r\nSecure Access - Secure Private Access (SPA) Advantage\r\nSecure Firewall Adaptive Security Appliance (ASA) Software\r\nSecure Firewall Management Center (FMC) Software\r\nUmbrella Cloud-delivered Firewall (CDFW), formerly Umbrella Secure Internet Gateway (SIG)'
)
# Recorded excerpts of the notes that MUST NOT be rendered.
PRODUCT_HEADINGS_OTHER_NOTES = (
    {"category": 'summary', "title": 'Summary',
     "text": 'Multiple Cisco products are affected by vulnerabilities in the Snort 3 Visual Basic for Applications (VBA) Decompression'},
    {"category": 'general', "title": 'Details',
     "text": 'The vulnerabilities are not dependent on one another. Exploitation of one of the vulnerabilities is not required to expl'},
    {"category": 'general', "title": 'Workarounds',
     "text": 'There is a workaround that addresses these vulnerabilities.\r\n\r\nThe vulnerabilities described in this advisory are due to'},
    {"category": 'general', "title": 'Fixed Software',
     "text": 'Cisco considers any workarounds and mitigations (if applicable) to be temporary solutions until an upgrade to a fixed so'},
)


# --------------------------------------------------------------------------- #
# cisco-sa-ftd-tcp-dos-rHfqnwRg
# Multi-section, sub-headings name DIAGNOSTIC PROCEDURES and the scope claim sits ABOVE the first
# heading. The case that broke the original FR-031 extract rule (research Decision 5).
# --------------------------------------------------------------------------- #
PROCEDURE_HEADINGS_ID = 'cisco-sa-ftd-tcp-dos-rHfqnwRg'
PROCEDURE_HEADINGS_REVISION = '1.0.0'
PROCEDURE_HEADINGS_VULNERABLE = (
    'At the time of publication, this vulnerability affected Cisco products if they were running a vulnerable release of Cisco Secure FTD Software or Cisco FirePOWER Services and the following conditions were met:\r\n\r\nSnort 3 was enabled.\r\n\r\nAn SSL or decryption policy was deployed with a rule that blocked traffic from a specific TLS version.\r\n\r\nAn SSL or decryption policy was set to not decrypt traffic for unsupported ciphers.\r\n\r\nFor information about which Cisco software releases are vulnerable, see the Fixed Software ["#fs"] section of this advisory.\r\n    Determine the Snort Configuration on Cisco Secure FTD Software\r\nTo determine if Snort 3 is running on Cisco Secure FTD Software, see Determine the Active Snort Version that Runs on Firepower Threat Defense (FTD) ["https://www.cisco.com/c/en/us/support/docs/security/secure-firewall-threat-defense/220415-determine-the-active-snort-version-that.html"]. Snort 3 has to be active for this vulnerability to be exploited.\r\n    Determine the Cisco Secure FTD Software SSL or Decryption Policy Configuration\r\nTo determine whether an SSL or decryption policy is configured on a device that is managed by Cisco Secure Firewall Management Center (FMC) Software, use the following steps:\r\n\r\nLog in to the Cisco Secure FMC Software web-based management interface.\r\nFrom the Policies menu, choose Access Control > SSL or Access Control > Decryption.\r\n\r\nIf no policy is listed, the device is not affected by this vulnerability.\r\nIf a policy name is listed, the device has an SSL or decryption policy applied and could be affected by this vulnerability. Continue to the next configuration check.\r\n\r\n\r\n   Determine Whether a Cisco Secure FTD Software SSL or Decryption Policy Configuration Blocks Traffic from a Specific TLS Version\r\nTo determine if the SSL or decryption policy that was identified in the preceding section blocks traffic from a specific TLS version, use the following steps:\r\n\r\nLog in to the Cisco Secure FMC Software web-based management interface.\r\nFrom the Policies menu, choose Access Control > SSL or Access Control > Decryption.\r\nChoose the appropriate SSL or decryption policy.\r\nClick the Edit pencil icon.\r\nChoose the appropriate rule.\r\nClick the Edit pencil icon.\r\nClick the Version tab.\r\n\r\nIf all check boxes are checked, the device is not affected by this vulnerability.\r\nIf TLS v1.0, TLS v1.1, or TLS v1.2 is unchecked and the action is blocked, the device blocks traffic from a specific TLS version and could be affected by this vulnerability. Continue to the next configuration check.\r\n\r\n\r\n   Determine Whether a Cisco Secure FTD Software SSL or Decryption Policy Configuration Decrypts Traffic for Unsupported Ciphers\r\nTo determine if the SSL or decryption policy is configured to not decrypt traffic for unsupported ciphers, use the following steps:\r\n\r\nLog in to the Cisco Secure FMC Software web-based management interface.\r\nFrom the Policies menu, choose Access Control > SSL or Access Control > Decryption.\r\nChoose the appropriate SSL or decryption policy.\r\nClick the Edit pencil icon.\r\nClick the Undecryptable Actions tab.\r\n\r\nThe device is affected by this vulnerability if Unsupported Cipher Suite is Do not decrypt.\r\nThe device is affected by this vulnerability if Unsupported Cipher Suite is Inherit Default Action and Default Action is Do not decrypt.\r\nThe device is not affected by this vulnerability if Unsupported Cipher Suite is Inherit Default Action and Default Action is Block or Block with reset.\r\nThe device is not affected by this vulnerability if Unsupported Cipher Suite is not Do not decrypt or Inherit Default Action.\r\n\r\n\r\n   Determine the Cisco Secure FTD Software SSL or Decryption Policy Default Action Configuration\r\nTo determine the SSL or decryption policy default action, use the following steps:\r\n\r\nLog in to the Cisco Secure FMC Software web-based management interface.\r\nFrom the Policies menu, choose Access Control > SSL or Access Control > Decryption.\r\nChoose the appropriate SSL or decryption policy.\r\nClick the Edit pencil icon.\r\nClick the Rules tab.\r\nView the Default Action.'
)
PROCEDURE_HEADINGS_NOT_VULNERABLE = (
    'Only products listed in the Vulnerable Products ["#vp"] section of this advisory are known to be affected by this vulnerability.\r\n\r\nCisco has confirmed that this vulnerability does not affect the following products:\r\n\r\nCisco Secure Access\r\nCisco Secure Firewall Adaptive Security Appliance (ASA) Software\r\nCisco Secure FMC Software\r\nCisco Cyber Vision\r\nCisco Meraki products\r\nCisco Secure Access - Secure Internet Access (SIA) Advantage\r\nCisco Secure Access - Secure Private Access (SPA) Advantage\r\nCisco Umbrella Cloud-delivered Firewall (CDFW), formerly Umbrella Secure Internet Gateway (SIG)\r\nCisco Unified Threat Defense (UTD)\r\nOpen Source Snort 2\r\nOpen Source Snort 3'
)
# Recorded excerpts of the notes that MUST NOT be rendered.
PROCEDURE_HEADINGS_OTHER_NOTES = (
    {"category": 'summary', "title": 'Summary',
     "text": 'A vulnerability in the TLS cryptography functionality of the Snort 3 Detection Engine of Cisco Secure Firewall Threat De'},
    {"category": 'general', "title": 'Workarounds',
     "text": 'As a workaround for this vulnerability, configure the device so that traffic from a specific TLS version is not blocked.'},
    {"category": 'general', "title": 'Fixed Software',
     "text": 'Cisco considers any workarounds and mitigations (if applicable) to be temporary solutions until an upgrade to a fixed so'},
    {"category": 'general', "title": 'Vulnerability Policy',
     "text": 'To learn about Cisco security vulnerability disclosure policies and publications, see the Security Vulnerability Policy '},
)


# --------------------------------------------------------------------------- #
# cisco-sa-asaftd-vpn-m9sx6MbC
# Contains raw '<', '>' and '&' in CLI placeholders and interface paths. Unescaped rendering
# deletes the placeholder AND the text after it (FR-018).
# --------------------------------------------------------------------------- #
ANGLE_BRACKETS_ID = 'cisco-sa-asaftd-vpn-m9sx6MbC'
ANGLE_BRACKETS_REVISION = '1.0.0'
ANGLE_BRACKETS_VULNERABLE = (
    'These vulnerabilities affect Cisco devices that are running a vulnerable release of Cisco Secure Firewall ASA Software or Secure FTD Software and if the Internet Key Exchange version 2 (IKEv2) Remote Access VPN with client services or Remote Access SSL VPN functionality is enabled. CVE-2026-20106 also affects the management HTTP server and Mobile User Security (MUS) features if they are enabled. For information about the vulnerable conditions for each product, see the following tables.\r\n\r\nFor information about which Cisco software releases are vulnerable, see the Fixed Software ["#fs"] section of this advisory.\r\n\r\nCisco Secure Firewall ASA Software Vulnerable Configurations\r\n\r\nIn the following table, the left column lists Cisco Secure Firewall ASA Software features that are potentially vulnerable. The right column indicates the basic configuration for the feature from the show running-config CLI command. These features could enable the SSL listen sockets.\r\n        Cisco Secure Firewall ASA Software Feature  Possible Vulnerable Configuration          IKEv2 Remote Access VPN (with client services)\r\ncrypto ikev2 enable <interface name> client-services port <port_numbers>\r\n      Management Web Server Access, including Cisco Adaptive Security Device Manager (ASDM) and Cisco Security Manager access1\r\nhttp server enable\r\nhttp <IPv4_address> <IPv4_mask> <interface_name>\r\n      Mobile User Security (MUS)\r\nwebvpn\r\nmus password\r\nmus server enable <port_number>\r\nmus <IPv4_address> <IPv4_mask> <interface_name>\r\n      SSL VPN\r\nwebvpn\r\nenable <interface_name>\r\n\r\n1. This feature is vulnerable only from an IP address that is in the configured access hosts.\r\nCisco Secure FTD Software Vulnerable Configurations\r\n\r\nIn the following table, the left column lists Cisco Secure Firewall FTD Software features that are potentially vulnerable. The right column indicates the basic configuration for the feature from the show running-config CLI command. These features could enable the SSL listen sockets.\r\n        Cisco Secure FTD Software Feature  Possible Vulnerable Configuration          IKEv2 Remote Access VPN (with client services)1\r\ncrypto ikev2 enable <interface_name> client-services port <port_numbers>\r\n      SSL VPN1\r\nwebvpn\r\nenable <interface_name>\r\n      HTTP server enabled2,3\r\nhttp server enable\r\nhttp <IPv4_address> <IPv4_mask> <interface_name>\r\n\r\n1. For Cisco Secure FTD Software, remote access VPN features are enabled from Devices > VPN > Remote Access in Cisco Secure Firewall Management Center (FMC) Software or from Remote Access VPN in Cisco Secure Firewall Device Manager (FDM).\r\n2. For Cisco Secure FTD Software, the HTTP feature is enabled from Devices > Platform Settings > HTTP Access in the Cisco Secure FMC Console.\r\n3. This feature is vulnerable only from an IP address that is in the configured access hosts.'
)
ANGLE_BRACKETS_NOT_VULNERABLE = (
    'Only products listed in the Vulnerable Products ["#vp"] section of this advisory are known to be affected by these vulnerabilities.\r\n\r\nCisco has confirmed that these vulnerabilities do not affect Cisco Secure FMC Software.'
)
# Recorded excerpts of the notes that MUST NOT be rendered.
ANGLE_BRACKETS_OTHER_NOTES = (
    {"category": 'summary', "title": 'Summary',
     "text": 'Multiple vulnerabilities in the Remote Access SSL VPN functionality of Cisco Secure Firewall Adaptive Security Appliance'},
    {"category": 'general', "title": 'Details',
     "text": 'The vulnerabilities are not dependent on one another. Exploitation of one of the vulnerabilities is not required to expl'},
    {"category": 'general', "title": 'Workarounds',
     "text": 'There are no workarounds that address these vulnerabilities.'},
    {"category": 'general', "title": 'Fixed Software',
     "text": 'Cisco considers any workarounds and mitigations (if applicable) to be temporary solutions until an upgrade to a fixed so'},
)


def document(advisory_id, vulnerable, not_vulnerable, revision="1.0.0", other_notes=()):
    """Build a CSAF `document` object shaped like the live API's.

    `other_notes` are placed *around* the two scope statements deliberately, so a selector that
    picks by position rather than by title fails the test.
    """
    notes = list(other_notes[:1])
    if vulnerable is not None:
        notes.append({"category": "general", "title": VULNERABLE, "text": vulnerable})
    notes.extend(other_notes[1:2])
    if not_vulnerable is not None:
        notes.append({"category": "general", "title": NOT_VULNERABLE,
                      "text": not_vulnerable})
    notes.extend(other_notes[2:])
    return {
        "category": "csaf_security_advisory",
        "csaf_version": "2.0",
        "notes": notes,
        "publisher": {"category": "vendor", "name": "Cisco",
                      "issuing_authority": "Cisco PSIRT"},
        "title": "A title the report must NOT take from here (FR-021)",
        "tracking": {"id": advisory_id, "version": revision, "status": "final",
                     "initial_release_date": "2026-03-04T16:00:00+00:00"},
    }


def worked_example():
    """The advisory whose rendered cell must match the expected text character for character."""
    return document(WORKED_EXAMPLE_ID, WORKED_EXAMPLE_VULNERABLE,
                    WORKED_EXAMPLE_NOT_VULNERABLE, WORKED_EXAMPLE_REVISION,
                    WORKED_EXAMPLE_OTHER_NOTES)


def product_headings():
    return document(PRODUCT_HEADINGS_ID, PRODUCT_HEADINGS_VULNERABLE,
                    PRODUCT_HEADINGS_NOT_VULNERABLE, PRODUCT_HEADINGS_REVISION,
                    PRODUCT_HEADINGS_OTHER_NOTES)


def procedure_headings():
    """Scope claim sits above the first sub-heading. The extract must not lose it (FR-048)."""
    return document(PROCEDURE_HEADINGS_ID, PROCEDURE_HEADINGS_VULNERABLE,
                    PROCEDURE_HEADINGS_NOT_VULNERABLE, PROCEDURE_HEADINGS_REVISION,
                    PROCEDURE_HEADINGS_OTHER_NOTES)


def angle_brackets():
    """Raw `<`, `>` and `&`. Escaping is correctness here, not only safety (FR-018)."""
    return document(ANGLE_BRACKETS_ID, ANGLE_BRACKETS_VULNERABLE,
                    ANGLE_BRACKETS_NOT_VULNERABLE, ANGLE_BRACKETS_REVISION,
                    ANGLE_BRACKETS_OTHER_NOTES)


def as_body(doc, trailing=True):
    """Serialise a `document` into a full CSAF response body.

    `document` is emitted FIRST and `product_tree`/`vulnerabilities` after it, mirroring the live
    payload — which is what makes the incremental document-only read (FR-040) testable at all.
    `trailing` adds bulk after `document` so a test can prove the reader stopped early.
    """
    import json as _json
    # ensure_ascii=False so non-ASCII arrives as real multi-byte UTF-8, as Cisco serves it
    # (charset=UTF-8). With escaping on, no test could exercise a character split across a chunk
    # boundary, which is the trap the strict-decode rule exists to close.
    head = '{"document": ' + _json.dumps(doc, ensure_ascii=False)
    if not trailing:
        return (head + "}").encode("utf-8")
    filler = _json.dumps([{"product_id": f"CSCO-{n}", "name": "x" * 200}
                          for n in range(400)])
    return (head + ', "product_tree": {"full_product_names": ' + filler
            + '}, "vulnerabilities": []}').encode("utf-8")


# --------------------------------------------------------------------------- #
# Failure bodies. Each maps to exactly one cause in the closed set (FR-045).
# --------------------------------------------------------------------------- #
EMPTY_BODY = b""                       # -> no-content. Cisco serves a missing document as
#                                        HTTP 200 with a zero-length body, never a 404, so the
#                                        status code cannot detect absence (FR-027).
UNPARSEABLE_BODY = b'{"document": {"notes": ['   # -> unreadable (truncated mid-value)
NOT_JSON_BODY = b"<html><body>Service unavailable</body></html>"   # -> unreadable
NO_DOCUMENT_BODY = b'{"product_tree": {}, "vulnerabilities": []}'  # -> unreadable


def missing_notes_body(advisory_id):
    """A readable document carrying neither scope statement -> no-content, per statement."""
    return as_body(document(advisory_id, None, None,
                            other_notes=WORKED_EXAMPLE_OTHER_NOTES), trailing=False)


def mismatched_body(asked_for, actually):
    """A readable document describing a DIFFERENT advisory -> identity-mismatch (FR-020)."""
    return as_body(document(actually, WORKED_EXAMPLE_VULNERABLE,
                            WORKED_EXAMPLE_NOT_VULNERABLE), trailing=False)

