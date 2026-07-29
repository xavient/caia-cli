"""HTML report writer for a bundle-scoped run: one row per advisory in the bundle.

The second report layout, alongside `html_report`'s one-row-per-device view. Both are
rendered from the same assessment and can never disagree about a device — they differ only
in aggregation and scope.

One self-contained file per run: all CSS and JavaScript inlined, nothing fetched at render
time, so the report survives being emailed or archived with no network at all.

Escaping is load-bearing. Advisory content from Cisco is known to carry raw HTML, and this
layout additionally interpolates values scraped from a published page — the least
trustworthy input in the system. Everything goes through `esc()`.

The undetermined-device rules here are not cosmetic. A device whose assessment reached no
conclusion is rendered in yellow **and** labelled in words, appears in every row whose
advisory covers its family, and is counted in neither the impacted nor the unaffected
figure — anywhere, including totals. A reader must not be able to reach a count in which
such a device looks clean (Constitution IV).

Standard library only: string composition and `html.escape`.
"""

from __future__ import annotations

import datetime as _dt
import html
from pathlib import Path

from caia import bundle as b
from caia import csaf
from caia import matching as m
from caia.html_report import COVERAGE_NOTES, FILENAME_PREFIX, esc, reason_text

# Beyond this many devices in one grouping the list is placed behind a disclosure control.
# Collapsed, never truncated: one advisory in the reference bundle impacts 50 of 70 devices,
# and a hidden device is an unpatched device.
COLLAPSE_ABOVE = 8

# One short sentence per unavailability cause (spec 009 FR-044). The mapping is total over
# `csaf.CAUSES` and asserted so by a test: an unmapped cause would render as an empty cell, and an
# empty cell reads as "Cisco affects no products".
#
# The words live here rather than in `csaf` because they are presentation — the same split the
# whole-fleet report already makes with `reason_text`. They are written so a reader can tell whose
# side the problem is on: `unreachable` is theirs to chase, `unreadable` and `identity-mismatch`
# mean Cisco changed something and the tool needs a look.
CAUSE_TEXT = {
    csaf.UNREACHABLE: "Cisco could not be reached to ask.",
    csaf.NO_CONTENT: "Cisco published no such statement for this advisory.",
    csaf.UNREADABLE: "Cisco's advisory document could not be read.",
    csaf.IDENTITY_MISMATCH: "Cisco returned a document for a different advisory.",
    csaf.NOT_REACHED: "This run stopped before this advisory was asked about.",
}


# --------------------------------------------------------------------------- #
# Output path
# --------------------------------------------------------------------------- #
def report_path(output_dir, bundle_id, now=None):
    """A timestamped path carrying the bundle identifier, which does not already exist.

    Keeps the `impact_report_` prefix so the constitution's recorded `impact_report_*.html`
    output pattern and `.gitignore`'s existing rule both still match, while making the two
    layouts distinguishable once filed or emailed (FR-032, FR-033).
    """
    stamp = (now or _dt.datetime.now()).strftime("%Y%m%d_%H%M%S")
    safe = html.escape(str(bundle_id or "bundle"), quote=True).replace("/", "-")
    safe = "".join(c for c in safe if c.isalnum() or c in "-_")
    directory = Path(output_dir)
    path = directory / f"{FILENAME_PREFIX}{safe}_{stamp}.html"
    n = 1
    while path.exists():
        path = directory / f"{FILENAME_PREFIX}{safe}_{stamp}_{n}.html"
        n += 1
    return path


# --------------------------------------------------------------------------- #
# Device chips
# --------------------------------------------------------------------------- #
def _device_label(device):
    name = esc(device.get("name") or "")
    model = esc(device.get("model") or "")
    release = esc(device.get("version") or "")
    return (f'<span class="dev"><span class="dev-name">{name}</span>'
            f'<span class="dev-meta">{model} · {release}</span></span>')


def _device_list(devices, css_class, label_when_empty=""):
    """A device list, collapsed behind a disclosure when long. Never truncated."""
    if not devices:
        return f'<span class="none">{esc(label_when_empty)}</span>' if label_when_empty else ""
    items = "".join(f'<li class="{css_class}">{_device_label(d)}</li>' for d in devices)
    if len(devices) <= COLLAPSE_ABOVE:
        return f'<ul class="devlist">{items}</ul>'
    return (f'<details class="devlist-wrap"><summary>{len(devices)} devices</summary>'
            f'<ul class="devlist">{items}</ul></details>')


def _fix_html(fix):
    return (f'<span class="fix">fixed in {esc(fix)}</span>' if fix
            else '<span class="nofix">no fixed release published</span>')


def _impacted_block(row):
    """Impacted devices, with the release Cisco lists as first fixing this advisory.

    When every impacted device shares one fixing release, it is stated once. When they do
    not — devices on different releases can be given different upgrade targets — each
    release group carries its own, because one release shown for all of them would send
    somebody to the wrong version (FR-023).
    """
    if not row.impacted:
        return '<span class="none">No inventory device is impacted.</span>'
    rollup = row.release_rollup()
    releases = ", ".join(esc(release) for release, _, _ in rollup)
    shared = row.first_fix()
    if shared or len(rollup) == 1:
        tail = _fix_html(shared or rollup[0][2])
    else:
        tail = " · ".join(f'{esc(release)} → {_fix_html(fix)}'
                          for release, _, fix in rollup)
    summary = (f'<div class="rollup"><strong>{len(row.impacted)} '
               f'device{"" if len(row.impacted) == 1 else "s"}</strong> · '
               f'{len(rollup)} affected release{"" if len(rollup) == 1 else "s"} '
               f'({releases}) · {tail}</div>')
    return summary + _device_list(row.impacted, "d-impacted")


def _undetermined_block(row):
    """Undetermined devices for this advisory — yellow, and said in words.

    The words matter as much as the colour: the report must survive greyscale, print, and a
    reader with a colour-vision deficiency.
    """
    if not row.undetermined:
        return ""
    count = len(row.undetermined)
    return ('<div class="undet">'
            f'<span class="undet-mark">▲</span> '
            f'<strong>{count} device{"" if count == 1 else "s"} undetermined</strong> — '
            'Cisco could not be asked about these, so whether this advisory affects them is '
            '<em>unknown</em>. They are not counted as unaffected.'
            + _device_list(row.undetermined, "d-undet") + "</div>")


# --------------------------------------------------------------------------- #
# Affected Products — Cisco's own scope statements (spec 009)
# --------------------------------------------------------------------------- #
def _blocks_html(blocks):
    """Render a statement's blocks, preserving the structure Cisco encoded in whitespace.

    One element per block, so a product list written one item per line stays one item per line.
    Joining them into a paragraph would turn four named products into a sentence (FR-017).

    Every character goes through `esc()`. That is correctness here, not only safety: 7 of 25
    statements in the reference bundle contain raw `<`, `>` or `&` in CLI placeholders such as
    `<interface_name>` and interface paths such as `Devices > VPN > Remote Access`. Rendered
    unescaped, a browser treats the placeholder as an unknown tag and swallows it *and the text up to
    the next `>`* — the report would quietly omit part of Cisco's scope with nothing to show it had.
    """
    out = []
    for block in blocks:
        if block.kind == csaf.Block.BREAK:
            out.append('<div class="aff-gap"></div>')
        elif block.kind == csaf.Block.HEADING:
            out.append(f'<div class="aff-sub">{esc(block.text)}</div>')
        else:
            out.append(f'<div class="aff-line">{esc(block.text)}</div>')
    return "".join(out)


def _unavailable_html(statement):
    """An unavailable statement, said in words as well as colour.

    Reuses the yellow the report already uses for undetermined devices, because it already teaches
    the reader that yellow-plus-words means *unknown, not safe* — and this is the same claim. Never
    blank, never "none": either would read as "Cisco affects no products" (FR-026, FR-044).
    """
    cause = CAUSE_TEXT.get(statement.unavailable, CAUSE_TEXT[csaf.UNREADABLE])
    return ('<div class="aff-unavail"><span class="undet-mark">▲</span> '
            "Cisco's statement could not be shown — "
            f'<em>{esc(cause)}</em> Whether this advisory affects other products is '
            '<strong>unknown</strong>; it is not a statement that none are affected.</div>')


def _statement_html(statement):
    """One scope statement: its heading, an extract, and the remainder behind a disclosure.

    The disclosure appears if and only if text lies beyond the extract, so its presence always means
    text is hidden (FR-031). `<details>` is what keeps the remainder *in the document* — findable by
    the reader's search and present in print — where a scroll box or a character cap would not
    (FR-032).
    """
    head = f'<div class="aff-head">{esc(statement.title)}</div>'
    if not statement.available:
        return f'<div class="aff">{head}{_unavailable_html(statement)}</div>'
    extract, remainder = csaf.split_extract(statement.blocks)
    body = f'<div class="aff-extract">{_blocks_html(extract)}</div>'
    if remainder:
        body += ('<details class="aff-more"><summary>show full statement</summary>'
                 f'{_blocks_html(remainder)}</details>')
    return f'<div class="aff">{head}{body}</div>'


def _scope_cell(row, scopes):
    """The Affected Products cell for one advisory row.

    A missing `scopes` mapping, or an advisory absent from it, renders as explicitly unavailable
    rather than blank — so a caller that never retrieved cannot produce a report that reads as an
    all-clear (FR-026).
    """
    scope = (scopes or {}).get(row.advisory_id)
    if scope is None:
        scope = csaf.unavailable_scope(row.advisory_id, csaf.NOT_REACHED)
    return _statement_html(scope.vulnerable) + _statement_html(scope.not_vulnerable)


# --------------------------------------------------------------------------- #
# Rows
# --------------------------------------------------------------------------- #
def _row_html(row, index, scopes=None):
    advisory_id = esc(row.advisory_id)
    url = esc(row.url)
    # New tab so a reader working through a list keeps their place; `rel` denies the opened
    # page any reference back to this document.
    link = (f'<a href="{url}" target="_blank" rel="noreferrer noopener">{advisory_id}</a>'
            if url else advisory_id)
    severity = row.severity or "Unrated"
    cvss = f' <span class="cvss">CVSS {esc(row.cvss)}</span>' if row.cvss else ""
    cves = (f'<div class="cves">{esc(", ".join(row.cves))}</div>' if row.cves else "")
    # The publication date sits beside the score rather than in a column of its own: it is part of
    # the advisory's identity, and the 12% a column spent on one timestamp is better spent on scope
    # (spec 009 FR-001, FR-002). Cisco's value is shown as published — trimming it would state a
    # different instant (FR-003).
    # The value is held in its own nowrap span so it can move to the next line but never break
    # *inside* the timestamp: `published 2026-03-` / `04T16:00:00` reads as two different facts.
    published = (f' <span class="pubdate">published '
                 f'<span class="pubval">{esc(row.published)}</span></span>'
                 if row.published
                 else ' <span class="pubdate none">publication date not stated</span>')

    families = ", ".join(f.upper() for f in row.families) or "none"
    scope = (f'<div class="scope">Evaluated against '
             f'<strong>{len(row.population)}</strong> device'
             f'{"" if len(row.population) == 1 else "s"} '
             f'({esc(families)})</div>')
    counts = (f'<div class="counts">'
              f'<span class="c-imp">{len(row.impacted)} impacted</span>'
              f'<span class="c-una">{len(row.unaffected)} not impacted</span>'
              f'<span class="c-und">{len(row.undetermined)} undetermined</span>'
              f'</div>')

    return (
        f'<tr data-severity="{esc(severity.lower())}" '
        f'data-impacted="{len(row.impacted)}" data-order="{index}">'
        f'<td class="c-adv"><span class="sev sev-{esc(severity.lower())}">{esc(severity)}'
        f'</span>{cvss}{published}<div class="advid">{link}</div>'
        f'<div class="advtitle">{esc(row.title)}</div>{cves}</td>'
        f'<td class="c-aff">{_scope_cell(row, scopes)}</td>'
        f'<td class="c-prod">{scope}{counts}{_impacted_block(row)}'
        f'{_undetermined_block(row)}</td>'
        "</tr>"
    )


def _table(rows, scopes=None):
    """Three columns. The second is Cisco's stated scope; the third is the reader's own fleet.

    The third column's title says "Your impacted devices" rather than "Impacted products" because
    the two headings would otherwise be near-synonyms for very different things, and the mistake that
    invites — reading Cisco's generic scope as a finding about your own estate — is the one worth
    designing out (spec 009 FR-005, FR-006).
    """
    head = ('<thead><tr><th class="sortable" data-sort="severity">Advisory</th>'
            '<th>Affected Products</th>'
            '<th class="sortable" data-sort="impacted">Your impacted devices</th></tr></thead>')
    body = "\n".join(_row_html(row, i, scopes) for i, row in enumerate(rows))
    return f'<table id="advisories">\n{head}\n<tbody>\n{body}\n</tbody>\n</table>'


def _provenance_html():
    """Says once, in the report, whose statement the middle column carries (spec 009 FR-007)."""
    return ('<p class="affnote"><strong>Affected Products</strong> is Cisco\'s own published '
            'statement about each advisory — what Cisco says the advisory applies to, and which '
            'Cisco products it has confirmed are not vulnerable. It is reproduced in Cisco\'s '
            'words and is <em>not</em> a finding about your inventory. Your inventory is the '
            '<strong>Your impacted devices</strong> column.</p>')


# --------------------------------------------------------------------------- #
# Header, totals, appendices
# --------------------------------------------------------------------------- #
def _header_html(bundle, totals, generated_at, inventory_file):
    generated = (generated_at.strftime("%Y-%m-%d %H:%M:%S")
                 if hasattr(generated_at, "strftime") else str(generated_at or "unknown"))
    link = (f'<a href="{esc(bundle.url)}" target="_blank" rel="noreferrer noopener">'
            f'{esc(bundle.bundle_id)}</a>') if bundle.url else esc(bundle.bundle_id)
    version = (f' · page version {esc(bundle.version)}' if bundle.version else "")
    facts = [
        ("Run", generated),
        ("Inventory", inventory_file or "unknown"),
        ("Devices assessed", str(totals.get("devices_assessed", 0))),
        ("Undetermined", str(totals.get("devices_undetermined", 0))),
        ("Questions asked", str(totals.get("questions_asked") or "—")),
        ("Advisories in bundle", str(len(bundle))),
        # Stated even when zero (spec 009 FR-030). A stated zero is evidence that every scope
        # statement was obtained; an omitted zero is just an absence, and a reader cannot tell an
        # absence from an oversight.
        ("Scope statements missing", str(totals.get("scope_missing", 0))),
    ]
    cells = "".join(f'<div class="fact"><dt>{esc(label)}</dt><dd>{esc(value)}</dd></div>'
                    for label, value in facts)

    suppressed = totals.get("suppressed_advisories") or 0
    scope_note = (
        '<p class="scopenote"><strong>This report is scoped to one bundle.</strong> '
        f'{suppressed} further advisor{"y" if suppressed == 1 else "ies"} '
        f'{"affects" if suppressed == 1 else "affect"} this inventory but '
        f'{"is" if suppressed == 1 else "are"} not published in '
        f'{esc(bundle.bundle_id)}, and {"is" if suppressed == 1 else "are"} therefore not '
        'shown here. This is not a whole-fleet assessment.</p>'
    ) if suppressed else (
        '<p class="scopenote"><strong>This report is scoped to one bundle.</strong> '
        'No other advisory currently affects this inventory. This is not a whole-fleet '
        'assessment.</p>')

    partial = ""
    if totals.get("partial_cause"):
        partial = ('<p class="partial"><strong>This run was partial.</strong> '
                   + esc(totals["partial_cause"])
                   + " Devices that were not reached are undetermined; they are not known "
                     "to be unaffected.</p>")

    return (
        f'<h1>Cisco Advisory Impact Report — bundle {esc(bundle.bundle_id)}</h1>\n'
        f'<p class="bundletitle">{esc(bundle.title)}</p>\n'
        f'<p class="bundlemeta">Bundle {link} · published '
        f'{esc(bundle.published) or "date not stated"}{version}</p>\n'
        f'<section class="summary"><dl class="facts">{cells}</dl>'
        f'{scope_note}{partial}</section>'
    )


def _undetermined_appendix(devices):
    """Every undetermined device, once, with what to correct (FR-030)."""
    undetermined = [d for d in devices if d.get("verdict") == m.NEEDS_REVIEW]
    if not undetermined:
        return ""
    rows = "".join(
        f"<tr><td>{esc(d.get('name'))}</td><td>{esc(d.get('model'))}</td>"
        f"<td>{esc(d.get('version'))}</td>"
        f"<td>{esc(reason_text(d.get('reason')))}</td></tr>"
        for d in undetermined)
    return (
        f'<section class="appendix"><h2>Devices that could not be assessed '
        f'({len(undetermined)})</h2>'
        '<p>Each appears above as <em>undetermined</em> against every advisory that covers '
        'its product family, and nowhere as unaffected. Correcting the inventory values '
        'below is what makes the next bundle review conclusive.</p>'
        '<div class="tscroll"><table class="plain table-fixed"><thead><tr>'
        '<th class="col-dev">Device</th><th class="col-model">Model recorded</th>'
        '<th class="col-rel">Release recorded</th><th class="col-why">Why</th>'
        "</tr></thead>"
        f'<tbody>{rows}</tbody></table></div></section>')


def _scope_appendix(bundle):
    """The advisory identifiers as resolved at run time, so the scope is auditable (FR-034)."""
    items = "".join(f"<li>{esc(a)}</li>" for a in bundle.advisory_ids)
    return (f'<section class="appendix"><h2>Resolved scope ({len(bundle)} advisories)</h2>'
            f'<p>Read from {esc(bundle.url)} at run time. Advisory facts shown above come '
            'from Cisco\'s advisory API, never from that page.</p>'
            f'<ol class="scopelist">{items}</ol></section>')


def _revision_appendix(rows, scopes):
    """Which revision of each Cisco document the scope statements came from (spec 009 FR-035).

    Cisco revises advisories after publication, so two reports can legitimately disagree. Recording
    the revision is what lets a reader tell which one they are holding.
    """
    if not scopes:
        return ""
    entries = []
    for row in rows:
        scope = scopes.get(row.advisory_id)
        if scope is None:
            revision, note = "—", "not retrieved"
        elif scope.fully_available:
            revision, note = (scope.revision or "not stated"), "both statements"
        else:
            missing = [s.title for s in scope.statements if not s.available]
            revision = scope.revision or "—"
            note = "unavailable: " + ", ".join(missing)
        entries.append(f"<tr><td>{esc(row.advisory_id)}</td>"
                       f"<td>{esc(revision)}</td><td>{esc(note)}</td></tr>")
    return ('<section class="appendix"><h2>Scope statement provenance</h2>'
            "<p>The two Affected Products statements come from Cisco's published advisory document "
            "for each advisory, located by following the pointer Cisco's advisory API returns. "
            "Cisco revises advisories after publication; the revision read at run time is recorded "
            "here so two reports can be told apart.</p>"
            '<div class="tscroll"><table class="plain"><thead><tr><th>Advisory</th>'
            "<th>Document revision</th><th>Statements</th></tr></thead>"
            f'<tbody>{"".join(entries)}</tbody></table></div></section>')


def _device_index(rows, devices):
    """Per-device cross-reference: one device to every bundle advisory affecting it (FR-036).

    The advisory identifiers link to Cisco, matching the per-advisory rows above — a reader
    working device by device should not have to scroll back up to reach the advisory.

    Column widths are fixed (`table-fixed`) so expanding a device's disclosure does not
    reflow the table: the rows above and below the one being read would otherwise shift
    under the cursor, which is exactly when a reader is trying to compare them.
    """
    by_device = {}
    for row in rows:
        for device in row.impacted:
            entry = by_device.setdefault(id(device), (device, []))
            entry[1].append((row.advisory_id, row.url))
    if not by_device:
        return ""
    entries = []
    for device, advisories in sorted(by_device.values(),
                                     key=lambda pair: str(pair[0].get("name") or "")):
        links = []
        for advisory_id, url in sorted(advisories):
            label = esc(advisory_id)
            links.append(
                f'<li><a href="{esc(url)}" target="_blank" rel="noreferrer noopener">'
                f'{label}</a></li>' if url else f"<li>{label}</li>")
        entries.append(
            f'<tr><td>{esc(device.get("name"))}</td>'
            f'<td>{esc(device.get("model"))}</td><td>{esc(device.get("version"))}</td>'
            f'<td>{len(advisories)}</td>'
            f'<td><details><summary>show</summary><ul class="idlist">{"".join(links)}</ul>'
            "</details></td></tr>")
    return ('<section class="appendix"><h2>By device</h2>'
            '<p>The same findings, inverted, for working device by device. Devices that '
            'could not be assessed are listed separately above.</p>'
            '<div class="tscroll"><table class="plain table-fixed"><thead><tr>'
            '<th class="col-dev">Device</th><th class="col-model">Model</th>'
            '<th class="col-rel">Release</th><th class="col-count">Advisories</th>'
            '<th class="col-which">Which</th></tr></thead>'
            f'<tbody>{"".join(entries)}</tbody></table></div></section>')


def _controls(rows):
    total = len(rows)
    with_impact = sum(1 for r in rows if r.impacted)
    buttons = [("all", f"All ({total})", "true"),
               ("impacting", f"Impacting ({with_impact})", "false"),
               ("clean", f"No impact ({total - with_impact})", "false")]
    html_buttons = "".join(
        f'<button type="button" data-filter="{esc(v)}" aria-pressed="{p}">{esc(l)}</button>'
        for v, l, p in buttons)
    return ('<div class="controls">' + html_buttons
            + '<span class="spacer"></span>'
            + '<button type="button" id="sort-severity" aria-pressed="true">'
              'Sort: severity</button>'
            + '<button type="button" id="sort-impacted" aria-pressed="false">'
              'Sort: most devices</button>'
            + '<button type="button" id="expand-all" aria-pressed="false">'
              'Expand all</button></div>')


_CSS = """
:root { color-scheme: light; }
* { box-sizing: border-box; }
body { margin: 0; padding: 2rem 1.5rem; font: 15px/1.5 -apple-system, BlinkMacSystemFont,
       "Segoe UI", Roboto, Helvetica, Arial, sans-serif; color: #1b1b1b;
       background: #f7f7f8; }
h1 { margin: 0 0 .25rem; font-size: 1.45rem; }
h2 { font-size: 1rem; margin: 0 0 .5rem; }
.bundletitle { margin: .1rem 0 .3rem; font-size: 1rem; color: #333; max-width: 70ch; }
.bundlemeta { margin: 0 0 .5rem; font-size: .85rem; color: #6b7076; }
table { width: 100%; border-collapse: collapse; background: #fff;
        box-shadow: 0 1px 3px rgba(0,0,0,.08); }
th, td { padding: .55rem .65rem; text-align: left; vertical-align: top;
         border-bottom: 1px solid #e6e6e8; font-size: .9rem; }
th { background: #1f4e78; color: #fff; font-weight: 600; position: sticky; top: 0; }
tbody tr:nth-child(even) { background: #fbfbfc; }
table.plain { box-shadow: none; border: 1px solid #e2e4e7; }
/* Fixed layout so expanding a row's disclosure cannot reflow the columns. Without it the
   rows a reader is comparing shift sideways at the moment they open one.
   `min-width` keeps the columns usable on a narrow window: the table scrolls horizontally
   inside .tscroll rather than squeezing the advisory column until identifiers break across
   four lines each. */
/* 900px is not arbitrary: the longest advisory identifier measures 316px in this monospace
   at this size, and 40% of 900 leaves 360px — enough for one line plus the list indent.
   Narrower and every identifier wraps across three or four lines. */
table.table-fixed { table-layout: fixed; width: 100%; min-width: 900px; }
.tscroll { overflow-x: auto; }
table.table-fixed th, table.table-fixed td { overflow-wrap: anywhere; }
/* Identifiers are meant to be read and copied whole, so they wrap between words only —
   never mid-token like the prose cells above. */
table.table-fixed .idlist a { overflow-wrap: normal; word-break: keep-all; }
/* Both fixed tables share the first three columns; each set sums to 100%. */
.col-dev   { width: 16%; }
.col-model { width: 23%; }
.col-rel   { width: 12%; }
.col-count { width: 9%; }
.col-which { width: 40%; }
.col-why   { width: 49%; }
/* Explicit widths on all three columns so expanding one row's disclosure cannot reflow another's
   (spec 009 FR-033) — the same reason the appendix tables were made fixed. Without them, opening a
   long scope statement shifts the neighbouring rows sideways at exactly the moment a reader is
   comparing them. The 12% the old Published column held goes to Affected Products. */
#advisories { table-layout: fixed; }
/* All three stated explicitly and summing to 100%. Leaving the last one implicit would work, but a
   later edit to either of the others would move it silently. */
.c-adv { width: 30%; } .c-aff { width: 34%; } .c-prod { width: 36%; }
.advid { font-weight: 600; margin-top: .3rem; font-family: ui-monospace, SFMono-Regular,
         Menlo, monospace; font-size: .85rem; }
.advtitle { color: #555; font-size: .85rem; margin-top: .15rem; }
.cves { color: #666; font-size: .78rem; margin-top: .2rem;
        font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
.sev { display: inline-block; min-width: 5.2em; padding: 0 .35rem; border-radius: 3px;
       font-size: .72rem; font-weight: 700; text-align: center; text-transform: uppercase;
       border: 1px solid currentColor; }
.sev-critical { color: #7a1512; } .sev-high { color: #a3231d; }
.sev-medium { color: #8a5a00; } .sev-low { color: #4a5a6a; }
.cvss { font-size: .75rem; color: #6b7076; margin-left: .3rem; }
/* The relocated publication date: subordinate to the score it sits beside, and allowed to wrap so a
   narrow window does not force a horizontal scroll on every row. */
.pubdate { font-size: .72rem; color: #6b7076; margin-left: .3rem; }
.pubval { white-space: nowrap; }
/* Affected Products — Cisco's own words. No meaning is carried by colour alone (FR-034): the
   sub-heading is distinguished by weight, and unavailability is stated in words. */
.aff { margin-bottom: .55rem; }
.aff:last-child { margin-bottom: 0; }
.aff-head { font-size: .72rem; text-transform: uppercase; letter-spacing: .04em;
            color: #1f4e78; font-weight: 700; border-bottom: 1px solid #e6e6e8;
            padding-bottom: .1rem; margin-bottom: .25rem; }
.aff-line { font-size: .82rem; line-height: 1.45; overflow-wrap: break-word; }
.aff-sub { font-size: .82rem; font-weight: 700; color: #333; margin-top: .3rem;
           overflow-wrap: break-word; }
.aff-gap { height: .45rem; }
.aff-more > summary { cursor: pointer; font-size: .78rem; color: #1f4e78; margin-top: .3rem; }
.aff-more[open] > summary { margin-bottom: .2rem; }
.aff-unavail { padding: .4rem .55rem; border-radius: 4px; background: #fff6e0;
               border: 1px solid #e8cf94; color: #6b4c00; font-size: .8rem; }
.affnote { margin: 0 0 .75rem; padding: .55rem .7rem; border-radius: 4px; background: #eef4fa;
           border: 1px solid #cadcee; color: #234; font-size: .85rem; max-width: 100ch; }
.scope { font-size: .8rem; color: #6b7076; }
.counts { display: flex; gap: .6rem; flex-wrap: wrap; margin: .25rem 0 .45rem;
          font-size: .78rem; }
.counts span { padding: 0 .35rem; border-radius: 3px; border: 1px solid currentColor; }
.c-imp { color: #a3231d; } .c-una { color: #1e6b34; } .c-und { color: #8a5a00; }
.rollup { font-size: .85rem; margin-bottom: .3rem; }
.fix { font-weight: 600; color: #1e6b34; }
.nofix { font-style: italic; color: #8a5a00; }
.none { color: #6b7076; font-style: italic; font-size: .85rem; }
.devlist { margin: .2rem 0 0; padding-left: 1.1rem; }
.devlist li { margin-bottom: .15rem; }
.devlist-wrap > summary { cursor: pointer; font-size: .85rem; color: #1f4e78; }
.dev-name { font-weight: 600; }
.dev-meta { color: #6b7076; font-size: .8rem; margin-left: .4rem; }
/* Undetermined: yellow AND labelled. The words carry the meaning on their own, so the
   report survives greyscale, print, and a reader with a colour-vision deficiency. */
.undet { margin-top: .5rem; padding: .45rem .6rem; border-radius: 4px;
         background: #fff6e0; border: 1px solid #e8cf94; color: #6b4c00;
         font-size: .82rem; }
.undet-mark { font-weight: 700; }
.undet .dev-meta { color: #7a5c1a; }
li.d-undet { color: #6b4c00; }
.controls { margin: .75rem 0 1rem; display: flex; gap: .5rem; flex-wrap: wrap;
            align-items: center; }
.controls button { font: inherit; font-size: .85rem; padding: .3rem .7rem; cursor: pointer;
                   border: 1px solid #c3c7cc; border-radius: 4px; background: #fff;
                   color: #1b1b1b; }
.controls button:hover { background: #eef1f4; border-color: #9aa1a9; }
.controls button:focus-visible { outline: 2px solid #1f4e78; outline-offset: 1px; }
.controls button[aria-pressed="true"] { background: #1f4e78; color: #fff;
                                        border-color: #1f4e78; }
.controls .spacer { flex: 1 1 auto; }
.summary { background: #fff; border: 1px solid #e2e4e7; border-radius: 6px;
           padding: 1rem 1.1rem; margin: 1rem 0; }
.facts { display: flex; flex-wrap: wrap; gap: 1.5rem; margin: 0 0 .5rem; }
.facts .fact { margin: 0; }
.facts dt { font-size: .72rem; text-transform: uppercase; letter-spacing: .04em;
            color: #6b7076; }
.facts dd { margin: .1rem 0 0; font-size: 1.05rem; font-weight: 600; }
.scopenote { margin: .5rem 0 0; padding: .55rem .7rem; border-radius: 4px;
             background: #eef4fa; border: 1px solid #cadcee; color: #234; font-size: .85rem; }
.partial { margin: .6rem 0 0; padding: .6rem .75rem; border-radius: 4px;
           background: #fff6e0; border: 1px solid #e8cf94; color: #6b4c00; }
.appendix { background: #fff; border: 1px solid #e2e4e7; border-radius: 6px;
            padding: 1rem 1.1rem; margin: 1.25rem 0; }
.appendix p { font-size: .85rem; color: #4a4a4a; margin: 0 0 .6rem; max-width: 80ch; }
.scopelist { columns: 2; font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
             font-size: .78rem; margin: 0; }
.idlist { margin: .2rem 0 0; padding-left: 1.1rem; font-size: .78rem;
          font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
.coverage { margin-top: 1rem; border-top: 1px solid #ebedef; padding-top: .75rem; }
.coverage h2 { font-size: .85rem; text-transform: uppercase; letter-spacing: .04em;
               color: #6b7076; }
.coverage ul { margin: 0; padding-left: 1.1rem; color: #4a4a4a; font-size: .85rem; }
th.sortable { cursor: pointer; }
th.sortable::after { content: " \\2195"; opacity: .55; }
tr.hidden { display: none; }
"""

# Vanilla JS, inlined. The report must filter and sort with no network access, so no CDN and
# no framework — the same constraint the whole-fleet report already works under.
_JS = """
(function () {
  var table = document.getElementById('advisories');
  if (!table) return;
  var tbody = table.tBodies[0];
  var rows = Array.prototype.slice.call(tbody.rows);

  function press(id, on) {
    var b = document.getElementById(id);
    if (b) b.setAttribute('aria-pressed', String(on));
  }

  Array.prototype.forEach.call(
    document.querySelectorAll('.controls button[data-filter]'),
    function (button) {
      button.addEventListener('click', function () {
        var want = button.getAttribute('data-filter');
        rows.forEach(function (row) {
          var n = parseInt(row.getAttribute('data-impacted'), 10) || 0;
          var show = (want === 'all') || (want === 'impacting' && n > 0) ||
                     (want === 'clean' && n === 0);
          row.classList.toggle('hidden', !show);
        });
        Array.prototype.forEach.call(
          document.querySelectorAll('.controls button[data-filter]'),
          function (b) { b.setAttribute('aria-pressed', String(b === button)); });
      });
    });

  function reorder(key) {
    var sorted = rows.slice().sort(function (a, b) {
      if (key === 'impacted') {
        var d = (parseInt(b.getAttribute('data-impacted'), 10) || 0) -
                (parseInt(a.getAttribute('data-impacted'), 10) || 0);
        if (d) return d;
      }
      return (parseInt(a.getAttribute('data-order'), 10) || 0) -
             (parseInt(b.getAttribute('data-order'), 10) || 0);
    });
    sorted.forEach(function (row) { tbody.appendChild(row); });
  }

  var bySeverity = document.getElementById('sort-severity');
  var byImpacted = document.getElementById('sort-impacted');
  if (bySeverity) bySeverity.addEventListener('click', function () {
    reorder('severity'); press('sort-severity', true); press('sort-impacted', false); });
  if (byImpacted) byImpacted.addEventListener('click', function () {
    reorder('impacted'); press('sort-impacted', true); press('sort-severity', false); });

  var expand = document.getElementById('expand-all');
  if (expand) expand.addEventListener('click', function () {
    var open = expand.getAttribute('aria-pressed') !== 'true';
    Array.prototype.forEach.call(document.querySelectorAll('details'),
      function (d) { d.open = open; });
    expand.setAttribute('aria-pressed', String(open));
  });
})();
"""


def _document(title, body):
    return ("<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n"
            "<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
            f"<title>{esc(title)}</title>\n"
            f"<style>{_CSS}</style>\n"
            "</head>\n<body>\n"
            f"{body}\n"
            f"<script>{_JS}</script>\n"
            "</body>\n</html>\n")


BUNDLE_COVERAGE_NOTES = COVERAGE_NOTES + (
    "This report covers only the advisories published in the named bundle. An advisory "
    "affecting this inventory from any other publication is deliberately absent.",
    "Undetermined is not a statement of safety, and it is not \"probably fine\". It means "
    "Cisco could not be asked about that device at all, so whether a given advisory "
    "affects it is unknown.",
    "The Affected Products column reproduces Cisco's own published statements about each "
    "advisory, in Cisco's words. It describes what Cisco says the advisory applies to — not "
    "what was found in this inventory. Where a statement could not be retrieved the column says "
    "so; that is not a statement that no products are affected.",
)


def _coverage_html():
    notes = "".join(f"<li>{esc(note)}</li>" for note in BUNDLE_COVERAGE_NOTES)
    return ('<section class="appendix coverage">'
            "<h2>What this report does and does not cover</h2>"
            f"<ul>{notes}</ul></section>")


# --------------------------------------------------------------------------- #
# Render / write
# --------------------------------------------------------------------------- #
def render(bundle, rows, devices, totals, generated_at=None, inventory_file=None,
           scopes=None):
    """Render the bundle-scoped report as a string.

    `scopes` is `{advisory_id: csaf.AdvisoryScope}`. Omitting it does not omit the column: every
    cell renders as explicitly unavailable instead, so a caller that never retrieved cannot produce
    a report a reader would take as "Cisco affects no products" (spec 009 FR-026).
    """
    title = f"Cisco Advisory Impact Report — bundle {bundle.bundle_id}"
    totals = dict(totals or {})
    totals.setdefault("scope_missing",
                      csaf.missing_count(scopes, [r.advisory_id for r in rows]))
    body = "\n".join([
        _header_html(bundle, totals, generated_at, inventory_file),
        _provenance_html(),
        _controls(rows),
        _table(rows, scopes),
        _undetermined_appendix(devices),
        _device_index(rows, devices),
        _revision_appendix(rows, scopes),
        _scope_appendix(bundle),
        _coverage_html(),
    ])
    return _document(title, body)


def write_report(bundle, rows, devices, totals, output_dir="output",
                 generated_at=None, inventory_file=None, now=None, scopes=None):
    """Write the bundle-scoped report and return the path written."""
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    path = report_path(directory, bundle.bundle_id, now=now)
    path.write_text(
        render(bundle, rows, devices, totals,
               generated_at=generated_at, inventory_file=inventory_file, scopes=scopes),
        encoding="utf-8")
    return path


def build_and_write(bundle, devices, records=None, output_dir="output",
                    questions_asked=None, partial_cause=None,
                    generated_at=None, inventory_file=None, now=None, scopes=None):
    """Convenience wrapper: build rows and totals, then write. Used by the terminal flow."""
    rows = b.build_rows(bundle.advisory_ids, devices, records=records)
    totals = b.run_totals(bundle.advisory_ids, devices,
                          questions_asked=questions_asked, partial_cause=partial_cause)
    totals["scope_missing"] = csaf.missing_count(scopes, bundle.advisory_ids)
    return write_report(bundle, rows, devices, totals, output_dir=output_dir,
                        generated_at=generated_at, inventory_file=inventory_file, now=now,
                        scopes=scopes)
