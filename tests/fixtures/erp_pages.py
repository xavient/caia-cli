"""Canned bundle-page markup for the bundle-resolution tests.

Mirrors the structure verified against the live ERP-75736 page on 2026-07-28 (HTTP 200,
181,576 bytes, 0.54 s): 25 advisory identifiers reachable only through the `href` of the
advisory links in the details table, with `Doc ID`, `First Published` and `Version` carried
as page text. Hand-authored rather than a raw capture, following the precedent set by
`tests/fixtures/psirt_responses.py` — the shapes the parser depends on are reproduced
faithfully without vendoring ~180 KB of Cisco's page into the repository.

The properties these fixtures exist to pin down:

* identifiers live in link targets, **not** in the visible text (`REAL_TITLES` shows what
  text extraction alone would yield);
* the same advisory may be linked more than once and must collapse to one;
* an identifier mentioned only in prose must **not** be treated as in scope;
* the page displays advisory titles, CVEs, severities and CVSS scores, none of which may be
  taken from it.
"""

ADVISORY_BASE = ("https://sec.cloudapps.cisco.com/security/center/content/"
                 "CiscoSecurityAdvisory/")

# The 25 advisories ERP-75736 publishes, in page order.
ERP_75736_IDS = (
    "cisco-sa-onprem-fmc-authbypass-5JPp45V2",
    "cisco-sa-fmc-rce-NKhnULJh",
    "cisco-sa-asaftd-vpn-m9sx6MbC",
    "cisco-sa-asaftd-vpn-dos-SpOFF2Re",
    "cisco-sa-asa-dos-FCvLD6vR",
    "cisco-sa-fmc-sql-injection-2qH6CcJd",
    "cisco-sa-asaftd-ikev2-dos-eBueGdEG",
    "cisco-sa-asaftd-esp-dos-uv7yD8P5",
    "cisco-sa-asa-scpcxt-filecpy-rgeP73nE",
    "cisco-sa-asaftd-ospf-ZH8PhbSW",
    "cisco-sa-ftd-dnd-dos-bpEcg7B7",
    "cisco-sa-ftd-cmd-inj-mTzGZexf",
    "cisco-sa-asaftd-saml-LktTrwZP",
    "cisco-sa-asaftd-webvpn-xss-uwjc4HR",
    "cisco-sa-asaftd-luainject-VescqgmS",
    "cisco-sa-fmc-cmd-inject-S9ZM4EJf",
    "cisco-sa-ftdfmc-dir-trav-wERgjhWq",
    "cisco-sa-asaftd-aclbypass-dos-CVxVRSvQ",
    "cisco-sa-ftd-snort3ssl-FBEKYXpH",
    "cisco-sa-ftd-snort-bypass-rLggKzVF",
    "cisco-sa-ftd-tcp-dos-rHfqnwRg",
    "cisco-sa-snort3-multi-dos-XFWkWSwz",
    "cisco-sa-ftd-snort3-vbavuls-96UcVVed",
    "cisco-sa-asa-ssh-keybypass-cr5xPUSf",
    "cisco-sa-asaftd-desync-n5AVzEQw",
)

BUNDLE_TITLE = ("Cisco Event Response: March 2026 Cisco Secure Firewall ASA, Secure FMC, "
                "and Secure FTD Software Security Advisory Bundled Publication")

# What the page shows as link text: titles, never identifiers.
REAL_TITLES = (
    "Cisco Secure Firewall Management Center Software Authentication Bypass Vulnerability",
    "Cisco Secure Firewall Management Center Software Remote Code Execution Vulnerability",
)


def _row(advisory_id, index):
    """One details-table row: the identifier appears only in the link target."""
    title = (REAL_TITLES[index] if index < len(REAL_TITLES)
             else f"Cisco Secure Firewall Vulnerability {index + 1}")
    return (
        "<tr>"
        f'<td><a href="{ADVISORY_BASE}{advisory_id}">{title}</a></td>'
        f"<td>CVE-2026-{20000 + index}</td>"
        "<td>Critical</td>"
        "<td>10</td>"
        "</tr>"
    )


def page(advisory_ids=ERP_75736_IDS, doc_id="ERP-75736", title=BUNDLE_TITLE,
         published="2026 March 4 16:00 GMT", version="1.0", prose_extra=None,
         duplicate_rows=False):
    """A bundle page. Every knob exists to drive one specific test."""
    rows = "".join(_row(a, i) for i, a in enumerate(advisory_ids))
    if duplicate_rows:
        # The live page links each advisory once in raw markup, but a revision could link
        # the same advisory twice; it must still yield one entry.
        rows += "".join(_row(a, i) for i, a in enumerate(advisory_ids))

    # An identifier in prose only, never in an href. Must NOT widen the bundle's scope.
    prose = ""
    if prose_extra:
        prose = (f"<p>This publication supersedes the earlier advisory {prose_extra}, "
                 f"which is documented at CiscoSecurityAdvisory/{prose_extra} "
                 "and is not part of this bundle.</p>")

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>{title}</title>
<style>.x {{ color: red; }}</style>
<script>var pageData = {{ id: "{doc_id}" }};</script>
</head><body>
<div class="breadcrumb">Home / Cisco Security / Event Responses</div>
<h1>Cisco Event Response Page</h1>
<h2>{title}</h2>
<div class="docinfo">
  <p>Doc ID: {doc_id}</p>
  <p>First Published: {published}</p>
  <p>Version: {version}</p>
</div>
<h3>Summary</h3>
<p>The March 4, 2026, release of the Cisco Secure Firewall ASA, Secure FMC, and Secure FTD
Software Security Advisory Bundled Publication includes {len(advisory_ids)} Cisco Security
Advisories.</p>
{prose}
<h3>Details</h3>
<table><thead><tr><th>Cisco Security Advisory</th><th>CVE ID</th>
<th>Security Impact Rating</th><th>CVSS Base Score</th></tr></thead>
<tbody>{rows}</tbody></table>
<h3>Related Resources</h3>
<ul><li><a href="https://sec.cloudapps.cisco.com/security/center/resources/security_vulnerability_policy.html">Cisco Security Vulnerability Policy</a></li></ul>
</body></html>
"""


# A page whose title and link text carry hostile markup, and which mentions an advisory in
# prose only. Proves escaping (FR-012) and that prose never widens scope (FR-006).
HOSTILE_TITLE = '<script>alert(1)</script>"><img src=x onerror=alert(2)>'


def hostile_page():
    body = page(advisory_ids=ERP_75736_IDS[:3], title=HOSTILE_TITLE,
                prose_extra="cisco-sa-not-in-this-bundle-XXXXXXXX")
    # A javascript: link alongside the real advisory links.
    return body.replace(
        "<h3>Related Resources</h3>",
        '<p><a href="javascript:alert(3)">click</a></p><h3>Related Resources</h3>')


def no_advisories_page():
    """Reachable, well-formed, but links no advisory — must be an error, not an empty scope."""
    return page(advisory_ids=())
